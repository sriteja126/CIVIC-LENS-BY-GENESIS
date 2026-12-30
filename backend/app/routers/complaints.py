import random
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..data.telangana_mandals import find_district_mandal_from_text
from ..services.location_service import validate_district_mandal_pair
from ..config import settings
from ..database import get_db
from ..models import (
    AdministrationPeriod,
    AuthorityWardAssignment,
    Complaint,
    ComplaintAssignment,
    ComplaintFeedback,
    ComplaintStatusHistory,
    Department,
    Municipality,
    Profile,
    ResolutionVerification,
    SystemActivityLog,
    Ward,
)
from ..schemas import (
    AssignDepartmentRequest,
    ComplaintCreateRequest,
    ConfirmDuplicateRequest,
    EscalateComplaintRequest,
    FeedbackCreateRequest,
    ResolveComplaintRequest,
    StatusUpdateRequest,
)
from ..services.auth_service import (
    assert_complaint_in_authority_jurisdiction,
    get_authority_assigned_ward_ids,
    get_current_user,
    get_optional_user,
    require_roles,
)
from ..services.duplicate_service import find_potential_duplicates, haversine_meters
from ..services.notification_service import create_notification
from ..services.priority_engine import priority_recommender

router = APIRouter(prefix="/api/complaints", tags=["Complaints"])

VALID_CATEGORIES = {"Pothole", "Garbage Overflow", "Damaged Streetlight", "Drainage Problem", "Other"}
VALID_STATUSES = {"Submitted", "Under Verification", "Assigned", "In Progress", "Resolved", "Rejected"}


def _priority_from_score(score: float) -> str:
    if score >= 82:
        return "Critical"
    if score >= 66:
        return "High"
    if score >= 48:
        return "Medium"
    return "Low"


def _apply_duplicate_weightage(db: Session, primary: Complaint, added_by_name: str, new_tracking_id: str) -> int:
    """Increases the primary complaint's priority weightage based on total grouped duplicate reports."""
    child_count = db.query(Complaint).filter(Complaint.confirmed_duplicate_of == primary.id).count()
    total_reports = 1 + child_count

    base_score = float(primary.priority_score or 50.0)
    factors = dict(primary.priority_factors or {})
    # Compute base score before duplicate boost so weightage stays idempotent
    base_unboosted = float(factors.get("base_before_duplicates", base_score))
    factors["base_before_duplicates"] = base_unboosted
    dup_boost = min(30.0, child_count * 8.0)
    factors["duplicate_report_count"] = total_reports
    factors["duplicate_priority_boost"] = dup_boost

    new_score = round(min(100.0, base_unboosted + dup_boost), 1)
    primary.priority_score = new_score
    primary.priority = _priority_from_score(new_score)
    primary.priority_factors = factors

    db.add(
        ComplaintStatusHistory(
            complaint_id=primary.id,
            previous_status=primary.status,
            new_status=primary.status,
            changed_by=primary.citizen_id,
            changed_by_name=added_by_name,
            note=f"Grouped duplicate report {new_tracking_id} added. Total supporter/report count: {total_reports}. Priority updated to {primary.priority} ({new_score}/100).",
        )
    )
    return total_reports


def _serialize_complaint(c: Complaint, db: Session, include_details: bool = False) -> dict:
    dept = db.query(Department).filter(Department.id == c.assigned_department_id).first() if c.assigned_department_id else None
    ward = db.query(Ward).filter(Ward.id == c.ward_id).first() if c.ward_id else None
    citizen = db.query(Profile).filter(Profile.id == c.citizen_id).first()
    officer = db.query(Profile).filter(Profile.id == c.assigned_officer_id).first() if c.assigned_officer_id else None
    supporter_count = 1 + db.query(Complaint).filter(Complaint.confirmed_duplicate_of == c.id).count()

    data = {
        "id": c.id,
        "tracking_id": c.tracking_id,
        "citizen_id": c.citizen_id,
        "citizen_name": citizen.full_name if citizen else "Citizen",
        "municipality_id": c.municipality_id,
        "ward_id": c.ward_id,
        "ward_name": ward.name if ward else c.ward_name,
        "district": c.district,
        "mandal": c.mandal,
        "category": c.category,
        "report_count": supporter_count,
        "supporter_count": supporter_count,
        "is_grouped_duplicate": bool(c.confirmed_duplicate_of),
        "primary_complaint_id": c.confirmed_duplicate_of,
        "ai_predicted_category": c.ai_predicted_category,
        "ai_confidence": c.ai_confidence,
        "ai_model_mode": c.ai_model_mode,
        "user_corrected_category": c.user_corrected_category,
        "description": c.description,
        "before_image_url": c.before_image_url,
        "after_image_url": c.after_image_url,
        "latitude": c.latitude,
        "longitude": c.longitude,
        "address_label": c.address_label,
        "priority": c.priority,
        "priority_score": c.priority_score,
        "priority_factors": c.priority_factors,
        "status": c.status,
        "assigned_department_id": c.assigned_department_id,
        "assigned_department_name": dept.name if dept else None,
        "assigned_officer_id": c.assigned_officer_id,
        "assigned_officer_name": officer.full_name if officer else None,
        "administration_period_id": c.administration_period_id,
        "resolved_in_period_id": c.resolved_in_period_id,
        "potential_duplicate_of": c.potential_duplicate_of,
        "confirmed_duplicate_of": c.confirmed_duplicate_of,
        "duplicate_similarity_score": c.duplicate_similarity_score,
        "sla_deadline_at": c.sla_deadline_at,
        "is_overdue": bool(
            c.status not in ("Resolved", "Rejected")
            and c.sla_deadline_at
            and (
                (c.sla_deadline_at if c.sla_deadline_at.tzinfo else c.sla_deadline_at.replace(tzinfo=timezone.utc))
                < datetime.now(timezone.utc)
            )
        ),
        "is_escalated": bool(c.is_escalated),
        "escalated_at": c.escalated_at,
        "escalation_reason": c.escalation_reason,
        "escalation_count": c.escalation_count or 0,
        "is_sample_data": c.is_sample_data,
        "created_at": c.created_at,
        "updated_at": c.updated_at,
        "resolved_at": c.resolved_at,
    }

    if include_details:
        data["status_history"] = [
            {
                "id": h.id,
                "previous_status": h.previous_status,
                "new_status": h.new_status,
                "changed_by": h.changed_by,
                "changed_by_name": h.changed_by_name,
                "note": h.note,
                "created_at": h.created_at,
            }
            for h in c.status_history
        ]
        data["verifications"] = [
            {
                "id": v.id,
                "before_image_url": v.before_image_url,
                "after_image_url": v.after_image_url,
                "ai_verdict": v.ai_verdict,
                "ai_confidence": v.ai_confidence,
                "visual_change_score": v.visual_change_score,
                "ssim_score": v.ssim_score,
                "ai_notes": v.ai_notes,
                "human_confirmed": v.human_confirmed,
                "confirmed_at": v.confirmed_at,
                "created_at": v.created_at,
            }
            for v in c.verifications
        ]
        data["feedback"] = (
            {
                "id": c.feedback.id,
                "rating": c.feedback.rating,
                "comment": c.feedback.comment,
                "issue_resolved_satisfactorily": c.feedback.issue_resolved_satisfactorily,
                "created_at": c.feedback.created_at,
            }
            if c.feedback
            else None
        )
    return data


def _nearest_ward(db: Session, lat: float, lng: float) -> Optional[Ward]:
    wards = db.query(Ward).all()
    if not wards:
        return None
    return min(wards, key=lambda w: haversine_meters(lat, lng, w.center_lat, w.center_lng))


def _find_officer_for_location(
    db: Session,
    ward_id: Optional[str],
    municipality_id: Optional[str],
    district: Optional[str] = None,
    mandal: Optional[str] = None,
) -> Optional[Profile]:
    """Finds an active municipal authority officer allocated to the given mandal/district or ward."""
    if mandal:
        clean_m = mandal.strip().lower().removesuffix(" mandal").strip()
        for off in (
            db.query(Profile)
            .filter(Profile.role == "authority", Profile.is_active.is_(True), Profile.assigned_mandal.isnot(None))
            .all()
        ):
            off_m = off.assigned_mandal.strip().lower().removesuffix(" mandal").strip()
            if off_m == clean_m and (
                not district or not off.assigned_district or off.assigned_district.lower() == district.lower()
            ):
                return off
    if ward_id:
        awa_officer = (
            db.query(Profile)
            .join(AuthorityWardAssignment, AuthorityWardAssignment.authority_id == Profile.id)
            .filter(
                AuthorityWardAssignment.ward_id == ward_id,
                Profile.role == "authority",
                Profile.is_active.is_(True),
                Profile.account_status == "active",
            )
            .first()
        )
        if awa_officer:
            return awa_officer
        ward_officer = (
            db.query(Profile)
            .filter(
                Profile.role == "authority",
                Profile.is_active.is_(True),
                Profile.ward_id == ward_id,
            )
            .first()
        )
        if ward_officer:
            return ward_officer
    return None


@router.get("/authority/dashboard")
def authority_dashboard(
    ward_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(require_roles("authority", "admin")),
):
    """Returns strict jurisdiction-scoped KPIs, ward summaries, category breakdowns, monthly trends, and recent complaints."""
    if current_user.role == "authority" and current_user.assigned_mandal:
        officer_m = current_user.assigned_mandal.strip().lower().removesuffix(" mandal").strip()
        all_non_dup = db.query(Complaint).filter(Complaint.confirmed_duplicate_of.is_(None)).all()
        complaints = [
            c
            for c in all_non_dup
            if (c.mandal or "").strip().lower().removesuffix(" mandal").strip() == officer_m
            and (
                not current_user.assigned_district
                or not c.district
                or c.district.strip().lower() == current_user.assigned_district.strip().lower()
            )
        ]
        complaints.sort(key=lambda x: x.created_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
        wards_rows = []
        dept = db.query(Department).filter(Department.id == current_user.department_id).first() if current_user.department_id else None
        now = datetime.now(timezone.utc)
        def _ov(c: Complaint) -> bool:
            if c.status in ("Resolved", "Rejected") or not c.sla_deadline_at:
                return False
            dl = c.sla_deadline_at if c.sla_deadline_at.tzinfo else c.sla_deadline_at.replace(tzinfo=timezone.utc)
            return dl < now
        from collections import defaultdict
        cat_counts = defaultdict(int)
        status_counts = defaultdict(int)
        month_map = defaultdict(lambda: {"received": 0, "resolved": 0})
        for c in complaints:
            cat_counts[c.category] += 1
            status_counts[c.status] += 1
            if c.created_at:
                month_map[c.created_at.strftime("%Y-%m")]["received"] += 1
            if c.status == "Resolved" and c.resolved_at:
                month_map[c.resolved_at.strftime("%Y-%m")]["resolved"] += 1
        return {
            "jurisdiction": {
                "municipality_id": current_user.municipality_id,
                "municipality_name": f"{current_user.assigned_mandal} Mandal, {current_user.assigned_district}",
                "assigned_district": current_user.assigned_district,
                "assigned_mandal": current_user.assigned_mandal,
                "department_name": dept.name if dept else "General Operations",
                "designation": current_user.designation or "Municipal Officer",
                "assigned_wards": [],
            },
            "summary": {
                "total": len(complaints),
                "awaiting_verification": sum(1 for c in complaints if c.status == "Submitted"),
                "verified": sum(1 for c in complaints if c.status == "Under Verification"),
                "assigned": sum(1 for c in complaints if c.status == "Assigned"),
                "in_progress": sum(1 for c in complaints if c.status == "In Progress"),
                "resolved": sum(1 for c in complaints if c.status == "Resolved"),
                "overdue": sum(1 for c in complaints if _ov(c)),
                "escalated": sum(1 for c in complaints if c.is_escalated and c.status not in ("Resolved", "Rejected")),
            },
            "ward_summary": [],
            "category_breakdown": [{"category": k, "count": v} for k, v in sorted(cat_counts.items(), key=lambda x: -x[1])],
            "status_distribution": [{"status": k, "count": v} for k, v in status_counts.items()],
            "monthly_trends": [
                {"month": m, "received": vals["received"], "resolved": vals["resolved"]}
                for m, vals in sorted(month_map.items())[-12:]
            ],
            "recent_complaints": [_serialize_complaint(c, db) for c in complaints[:10]],
        }

    if current_user.role == "authority":
        assigned_ward_ids = get_authority_assigned_ward_ids(db, current_user)
        if not assigned_ward_ids:
            return {
                "jurisdiction": {
                    "municipality_name": None,
                    "department_name": None,
                    "designation": current_user.designation,
                    "assigned_wards": [],
                },
                "summary": {
                    "total": 0,
                    "awaiting_verification": 0,
                    "verified": 0,
                    "assigned": 0,
                    "in_progress": 0,
                    "resolved": 0,
                    "overdue": 0,
                    "escalated": 0,
                },
                "ward_summary": [],
                "category_breakdown": [],
                "status_distribution": [],
                "monthly_trends": [],
                "recent_complaints": [],
            }
        if ward_id and ward_id not in assigned_ward_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Requested ward is outside your assigned jurisdiction.",
            )
        target_ward_ids = {ward_id} if ward_id else assigned_ward_ids
        wards_rows = db.query(Ward).filter(Ward.id.in_(assigned_ward_ids)).order_by(Ward.ward_number.asc()).all()
        complaints = db.query(Complaint).filter(Complaint.ward_id.in_(target_ward_ids)).order_by(Complaint.created_at.desc()).all()
    else:
        wards_rows = db.query(Ward).order_by(Ward.ward_number.asc()).all()
        q = db.query(Complaint)
        if ward_id:
            q = q.filter(Complaint.ward_id == ward_id)
        complaints = q.order_by(Complaint.created_at.desc()).all()

    muni = db.query(Municipality).filter(Municipality.id == current_user.municipality_id).first() if current_user.municipality_id else None
    dept = db.query(Department).filter(Department.id == current_user.department_id).first() if current_user.department_id else None

    now = datetime.now(timezone.utc)
    def _is_overdue(c: Complaint) -> bool:
        if c.status in ("Resolved", "Rejected") or not c.sla_deadline_at:
            return False
        dl = c.sla_deadline_at if c.sla_deadline_at.tzinfo else c.sla_deadline_at.replace(tzinfo=timezone.utc)
        return dl < now

    summary = {
        "total": len(complaints),
        "awaiting_verification": sum(1 for c in complaints if c.status == "Submitted"),
        "verified": sum(1 for c in complaints if c.status == "Under Verification"),
        "assigned": sum(1 for c in complaints if c.status == "Assigned"),
        "in_progress": sum(1 for c in complaints if c.status == "In Progress"),
        "resolved": sum(1 for c in complaints if c.status == "Resolved"),
        "overdue": sum(1 for c in complaints if _is_overdue(c)),
        "escalated": sum(1 for c in complaints if c.is_escalated and c.status not in ("Resolved", "Rejected")),
    }

    # Ward-wise counts across assigned wards
    all_scope_complaints = (
        db.query(Complaint).filter(Complaint.ward_id.in_([w.id for w in wards_rows])).all()
        if wards_rows
        else []
    )
    ward_summary = []
    for w in wards_rows:
        wc = [c for c in all_scope_complaints if c.ward_id == w.id]
        ward_summary.append(
            {
                "ward_id": w.id,
                "ward_number": w.ward_number,
                "ward_name": w.name,
                "total": len(wc),
                "open": sum(1 for c in wc if c.status not in ("Resolved", "Rejected")),
                "resolved": sum(1 for c in wc if c.status == "Resolved"),
                "overdue": sum(1 for c in wc if _is_overdue(c)),
            }
        )

    from collections import defaultdict
    cat_counts = defaultdict(int)
    status_counts = defaultdict(int)
    month_map = defaultdict(lambda: {"received": 0, "resolved": 0})
    for c in complaints:
        cat_counts[c.category] += 1
        status_counts[c.status] += 1
        if c.created_at:
            month_map[c.created_at.strftime("%Y-%m")]["received"] += 1
        if c.status == "Resolved" and c.resolved_at:
            month_map[c.resolved_at.strftime("%Y-%m")]["resolved"] += 1

    return {
        "jurisdiction": {
            "municipality_id": muni.id if muni else None,
            "municipality_name": muni.name if muni else "All Municipalities",
            "municipality_district": muni.district if muni else None,
            "municipality_state": muni.state if muni else None,
            "department_name": dept.name if dept else "General Operations",
            "designation": current_user.designation or ("Administrator" if current_user.role == "admin" else "Municipal Officer"),
            "assigned_wards": [
                {"id": w.id, "ward_number": w.ward_number, "name": w.name}
                for w in wards_rows
            ],
        },
        "summary": summary,
        "ward_summary": ward_summary,
        "category_breakdown": [{"category": k, "count": v} for k, v in sorted(cat_counts.items(), key=lambda x: -x[1])],
        "status_distribution": [{"status": k, "count": v} for k, v in status_counts.items()],
        "monthly_trends": [
            {"month": m, "received": vals["received"], "resolved": vals["resolved"]}
            for m, vals in sorted(month_map.items())[-12:]
        ],
        "recent_complaints": [_serialize_complaint(c, db) for c in complaints[:10]],
    }


@router.get("")
def list_complaints(
    category: Optional[str] = None,
    ward_id: Optional[str] = None,
    priority: Optional[str] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    mine: bool = False,
    my_location: bool = False,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    search: Optional[str] = None,
    include_sample: bool = True,
    limit: int = Query(default=100, le=500),
    db: Session = Depends(get_db),
    current_user: Optional[Profile] = Depends(get_optional_user),
):
    q = db.query(Complaint)
    if mine:
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to view your complaints.")
        q = q.filter(Complaint.citizen_id == current_user.id)

    # STRICT SERVER-SIDE REGION ENFORCEMENT: Municipal Authority ALWAYS sees only their assigned mandal or wards
    if current_user and current_user.role == "authority":
        if not current_user.phone_verified and not current_user.email_verified:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Municipal authority verification (OTP) is required.",
            )
        if current_user.assigned_mandal:
            if ward_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: You are restricted to your assigned mandal.",
                )
            q = q.filter(Complaint.mandal.ilike(current_user.assigned_mandal))
            if current_user.assigned_district:
                q = q.filter(Complaint.district.ilike(current_user.assigned_district))
        else:
            assigned_wards = get_authority_assigned_ward_ids(db, current_user)
            if not assigned_wards:
                return {"complaints": [], "count": 0}
            if ward_id and ward_id not in assigned_wards:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: You are not authorized to view complaints outside your assigned region.",
                )
            q = q.filter(Complaint.ward_id.in_(assigned_wards))
    elif my_location:
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to filter by allocated location.")
        if current_user.ward_id:
            q = q.filter(Complaint.ward_id == current_user.ward_id)
        elif current_user.municipality_id:
            q = q.filter(Complaint.municipality_id == current_user.municipality_id)

    # Consolidated view: hide grouped child duplicates on municipality/admin/public dashboards
    if not mine:
        q = q.filter(Complaint.confirmed_duplicate_of.is_(None))

    if category:
        if category == "Other":
            q = q.filter(Complaint.category.ilike("Other%"))
        else:
            q = q.filter(Complaint.category == category)
    if ward_id:
        q = q.filter(Complaint.ward_id == ward_id)
    if priority:
        q = q.filter(Complaint.priority == priority)
    if status_filter:
        q = q.filter(Complaint.status == status_filter)
    if date_from:
        try:
            q = q.filter(Complaint.created_at >= datetime.fromisoformat(date_from).replace(tzinfo=timezone.utc))
        except ValueError:
            pass
    if date_to:
        try:
            q = q.filter(
                Complaint.created_at
                <= datetime.fromisoformat(date_to).replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)
            )
        except ValueError:
            pass
    if not include_sample:
        q = q.filter(Complaint.is_sample_data.is_(False))
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(
            (Complaint.tracking_id.ilike(term))
            | (Complaint.description.ilike(term))
            | (Complaint.ward_name.ilike(term))
            | (Complaint.address_label.ilike(term))
        )

    rows = q.order_by(Complaint.created_at.desc()).limit(limit).all()
    return {"complaints": [_serialize_complaint(c, db) for c in rows], "count": len(rows)}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_complaint(
    payload: ComplaintCreateRequest,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(get_current_user),
):
    clean_cat = (payload.category or "").strip()
    if not clean_cat or len(clean_cat) < 2:
        raise HTTPException(status_code=400, detail="Please specify a valid complaint category.")
    if clean_cat not in VALID_CATEGORIES and not clean_cat.startswith("Other:"):
        clean_cat = f"Other: {clean_cat}"

    muni = db.query(Municipality).first()
    if not muni:
        raise HTTPException(status_code=500, detail="Municipality reference data missing.")

    ward = db.query(Ward).filter(Ward.id == payload.ward_id).first() if payload.ward_id else _nearest_ward(db, payload.latitude, payload.longitude)
    active_period = (
        db.query(AdministrationPeriod)
        .filter(AdministrationPeriod.is_current.is_(True))
        .order_by(AdministrationPeriod.start_date.desc())
        .first()
    )

    prio = priority_recommender.score(
        db=db,
        category=clean_cat,
        description=payload.description,
        latitude=payload.latitude,
        longitude=payload.longitude,
        ward_id=ward.id if ward else None,
    )

    # Check duplicate flag & auto-group strong duplicate reports into ONE consolidated complaint
    pot_dup = payload.potential_duplicate_of
    dup_score = payload.duplicate_similarity_score
    grouped_primary = None

    if pot_dup:
        cand = db.query(Complaint).filter(Complaint.id == pot_dup).first()
        if cand and cand.status not in ("Resolved", "Rejected"):
            grouped_primary = (
                db.query(Complaint).filter(Complaint.id == cand.confirmed_duplicate_of).first()
                if cand.confirmed_duplicate_of
                else cand
            )
    else:
        dups = find_potential_duplicates(
            db=db,
            category=clean_cat,
            description=payload.description,
            latitude=payload.latitude,
            longitude=payload.longitude,
            image_embedding=payload.image_embedding,
        )
        if dups:
            pot_dup = dups[0]["complaint_id"]
            dup_score = dups[0]["combined_score"]
            # Strong duplicate match (same category & close proximity or high combined score) -> group automatically
            if dups[0]["combined_score"] >= 0.58 or (dups[0]["category"] == clean_cat and dups[0]["distance_meters"] <= 150.0):
                cand = db.query(Complaint).filter(Complaint.id == pot_dup).first()
                if cand and cand.status not in ("Resolved", "Rejected"):
                    grouped_primary = (
                        db.query(Complaint).filter(Complaint.id == cand.confirmed_duplicate_of).first()
                        if cand.confirmed_duplicate_of
                        else cand
                    )

    # Generate unique tracking ID
    year = datetime.now(timezone.utc).year
    tracking_id = None
    for _ in range(10):
        candidate = f"CL-{year}-{random.randint(10000, 99999)}"
        if not db.query(Complaint).filter(Complaint.tracking_id == candidate).first():
            tracking_id = candidate
            break
    if not tracking_id:
        tracking_id = f"CL-{year}-{int(datetime.now(timezone.utc).timestamp())}"

    muni_id = ward.municipality_id if ward else muni.id
    comp_district = (payload.district or "").strip() or None
    comp_mandal = (payload.mandal or "").strip() or None
    if not comp_mandal:
        d_det, m_det = find_district_mandal_from_text(payload.address_label or (ward.name if ward else ""))
        comp_district = comp_district or d_det
        comp_mandal = comp_mandal or m_det

    # Strict backend validation that mandal belongs to district
    pair_err = validate_district_mandal_pair(comp_district, comp_mandal)
    if pair_err:
        raise HTTPException(status_code=400, detail=pair_err)

    matched_officer = _find_officer_for_location(
        db, ward.id if ward else None, muni_id, district=comp_district, mandal=comp_mandal
    )

    complaint = Complaint(
        tracking_id=tracking_id,
        citizen_id=current_user.id,
        municipality_id=muni_id,
        ward_id=ward.id if ward else None,
        ward_name=ward.name if ward else None,
        district=comp_district,
        mandal=comp_mandal,
        category=clean_cat,
        ai_predicted_category=payload.ai_predicted_category,
        ai_confidence=payload.ai_confidence,
        ai_model_mode=payload.ai_model_mode,
        user_corrected_category=payload.user_corrected_category,
        description=payload.description.strip(),
        before_image_url=payload.before_image_url,
        image_embedding=payload.image_embedding,
        latitude=payload.latitude,
        longitude=payload.longitude,
        address_label=payload.address_label,
        priority=prio["priority"],
        priority_score=prio["priority_score"],
        priority_factors=prio["factors"],
        status="Submitted",
        assigned_officer_id=matched_officer.id if matched_officer else None,
        sla_deadline_at=datetime.now(timezone.utc) + timedelta(hours=settings.DEFAULT_SLA_HOURS),
        administration_period_id=active_period.id if active_period else None,
        potential_duplicate_of=grouped_primary.id if grouped_primary else pot_dup,
        confirmed_duplicate_of=grouped_primary.id if grouped_primary else None,
        duplicate_similarity_score=dup_score,
        is_sample_data=False,
    )
    db.add(complaint)
    db.flush()

    total_reports_after_group = 1
    if grouped_primary:
        total_reports_after_group = _apply_duplicate_weightage(
            db, grouped_primary, current_user.full_name, tracking_id
        )
        if grouped_primary.assigned_officer_id:
            create_notification(
                db,
                grouped_primary.assigned_officer_id,
                f"Duplicate Report Added ({grouped_primary.tracking_id})",
                f"Now {total_reports_after_group} total reports! Priority adjusted to {grouped_primary.priority} ({grouped_primary.priority_score}/100).",
                notif_type="warning",
                entity_type="complaint",
                entity_id=grouped_primary.id,
            )

    route_note = (
        f" Automatically routed to {matched_officer.full_name} (allocated location: {ward.name if ward else 'municipality'})."
        if matched_officer
        else ""
    )
    db.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            previous_status=None,
            new_status="Submitted",
            changed_by=current_user.id,
            changed_by_name=current_user.full_name,
            note=f"Complaint submitted by citizen via CivicLens.{route_note}",
        )
    )
    db.add(
        SystemActivityLog(
            actor_id=current_user.id,
            actor_email=current_user.email or current_user.phone,
            action="COMPLAINT_CREATED",
            entity_type="complaint",
            entity_id=complaint.id,
            details={"tracking_id": tracking_id, "category": payload.category, "priority": prio["priority"]},
        )
    )
    create_notification(
        db,
        current_user.id,
        f"Complaint Submitted ({tracking_id})",
        f"Your {payload.category} report in {ward.name if ward else 'selected ward'} has been registered.",
        notif_type="success",
        entity_type="complaint",
        entity_id=complaint.id,
    )
    if matched_officer:
        create_notification(
            db,
            matched_officer.id,
            f"New Complaint in {ward.name if ward else 'Your Ward'} ({tracking_id})",
            f"{payload.category} ({prio['priority']} priority) awaiting verification.",
            notif_type="info",
            entity_type="complaint",
            entity_id=complaint.id,
        )
    db.commit()
    db.refresh(complaint)
    return _serialize_complaint(complaint, db, include_details=True)


@router.get("/track/{tracking_id}")
def track_by_id(tracking_id: str, db: Session = Depends(get_db)):
    c = db.query(Complaint).filter(Complaint.tracking_id == tracking_id.strip().upper()).first()
    if not c:
        raise HTTPException(status_code=404, detail=f"No complaint found with tracking ID '{tracking_id}'.")
    return _serialize_complaint(c, db, include_details=True)


@router.get("/{complaint_id}")
def get_complaint_detail(
    complaint_id: str,
    db: Session = Depends(get_db),
    current_user: Optional[Profile] = Depends(get_optional_user),
):
    c = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    # Strict cross-authority jurisdiction isolation: an authority CANNOT inspect another authority's complaint
    if current_user and current_user.role == "authority":
        assert_complaint_in_authority_jurisdiction(db, current_user, c)
    data = _serialize_complaint(c, db, include_details=True)
    # Attach potential duplicate summary if linked
    dup_ref_id = c.confirmed_duplicate_of or c.potential_duplicate_of
    if dup_ref_id:
        ref = db.query(Complaint).filter(Complaint.id == dup_ref_id).first()
        if ref:
            data["duplicate_reference"] = {
                "id": ref.id,
                "tracking_id": ref.tracking_id,
                "category": ref.category,
                "status": ref.status,
                "description": ref.description,
            }
    return data


@router.patch("/{complaint_id}/status")
def update_complaint_status(
    complaint_id: str,
    payload: StatusUpdateRequest,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(require_roles("authority", "admin")),
):
    if payload.status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid status. Must be one of: {', '.join(sorted(VALID_STATUSES))}")

    c = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    assert_complaint_in_authority_jurisdiction(db, current_user, c)

    prev = c.status
    c.status = payload.status
    if payload.status == "Resolved":
        c.resolved_at = c.resolved_at or datetime.now(timezone.utc)
        active_period = db.query(AdministrationPeriod).filter(AdministrationPeriod.is_current.is_(True)).first()
        c.resolved_in_period_id = active_period.id if active_period else c.administration_period_id

    db.add(
        ComplaintStatusHistory(
            complaint_id=c.id,
            previous_status=prev,
            new_status=payload.status,
            changed_by=current_user.id,
            changed_by_name=current_user.full_name,
            note=payload.note or f"Status updated from {prev} to {payload.status}.",
        )
    )
    db.add(
        SystemActivityLog(
            actor_id=current_user.id,
            actor_email=current_user.email or current_user.phone,
            action="COMPLAINT_STATUS_UPDATED",
            entity_type="complaint",
            entity_id=c.id,
            details={"tracking_id": c.tracking_id, "from": prev, "to": payload.status},
        )
    )
    create_notification(
        db,
        c.citizen_id,
        f"Status Updated: {payload.status} ({c.tracking_id})",
        payload.note or f"Your complaint moved from {prev} to {payload.status}.",
        notif_type="success" if payload.status == "Resolved" else "info",
        entity_type="complaint",
        entity_id=c.id,
    )
    db.commit()
    db.refresh(c)
    return _serialize_complaint(c, db, include_details=True)


@router.post("/{complaint_id}/assign")
def assign_complaint(
    complaint_id: str,
    payload: AssignDepartmentRequest,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(require_roles("authority", "admin")),
):
    c = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    assert_complaint_in_authority_jurisdiction(db, current_user, c)
    dept = db.query(Department).filter(Department.id == payload.department_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found.")

    prev = c.status
    c.assigned_department_id = dept.id
    if payload.assigned_to:
        c.assigned_officer_id = payload.assigned_to
    if c.status in ("Submitted", "Under Verification"):
        c.status = "Assigned"

    db.add(
        ComplaintAssignment(
            complaint_id=c.id,
            department_id=dept.id,
            assigned_by=current_user.id,
            assigned_to=payload.assigned_to,
            notes=payload.notes,
        )
    )
    db.add(
        ComplaintStatusHistory(
            complaint_id=c.id,
            previous_status=prev,
            new_status=c.status,
            changed_by=current_user.id,
            changed_by_name=current_user.full_name,
            note=payload.notes or f"Assigned to {dept.name}.",
        )
    )
    db.add(
        SystemActivityLog(
            actor_id=current_user.id,
            actor_email=current_user.email,
            action="COMPLAINT_ASSIGNED",
            entity_type="complaint",
            entity_id=c.id,
            details={"department": dept.name},
        )
    )
    db.commit()
    db.refresh(c)
    return _serialize_complaint(c, db, include_details=True)


@router.post("/{complaint_id}/confirm-duplicate")
def confirm_duplicate(
    complaint_id: str,
    payload: ConfirmDuplicateRequest,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(require_roles("authority", "admin")),
):
    c = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    assert_complaint_in_authority_jurisdiction(db, current_user, c)

    c.confirmed_duplicate_of = payload.duplicate_of_id
    if payload.duplicate_of_id:
        primary = db.query(Complaint).filter(Complaint.id == payload.duplicate_of_id).first()
        if primary:
            _apply_duplicate_weightage(db, primary, current_user.full_name, c.tracking_id)
    db.add(
        ComplaintStatusHistory(
            complaint_id=c.id,
            previous_status=c.status,
            new_status=c.status,
            changed_by=current_user.id,
            changed_by_name=current_user.full_name,
            note=payload.note
            or (
                f"Authority confirmed duplicate of {payload.duplicate_of_id}."
                if payload.duplicate_of_id
                else "Authority cleared potential duplicate flag."
            ),
        )
    )
    db.commit()
    db.refresh(c)
    return _serialize_complaint(c, db, include_details=True)


@router.post("/{complaint_id}/confirm-resolution")
def confirm_resolution(
    complaint_id: str,
    payload: ResolveComplaintRequest,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(require_roles("authority", "admin")),
):
    if not payload.human_confirmed:
        raise HTTPException(status_code=400, detail="Human officer confirmation is required before closing a complaint as Resolved.")

    c = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    assert_complaint_in_authority_jurisdiction(db, current_user, c)

    latest_ver = (
        db.query(ResolutionVerification)
        .filter(ResolutionVerification.complaint_id == c.id)
        .order_by(ResolutionVerification.created_at.desc())
        .first()
    )
    if latest_ver:
        latest_ver.human_confirmed = True
        latest_ver.confirmed_by = current_user.id
        latest_ver.confirmed_at = datetime.now(timezone.utc)

    prev = c.status
    c.after_image_url = payload.after_image_url
    c.status = "Resolved"
    c.resolved_at = datetime.now(timezone.utc)
    active_period = db.query(AdministrationPeriod).filter(AdministrationPeriod.is_current.is_(True)).first()
    c.resolved_in_period_id = active_period.id if active_period else c.administration_period_id

    db.add(
        ComplaintStatusHistory(
            complaint_id=c.id,
            previous_status=prev,
            new_status="Resolved",
            changed_by=current_user.id,
            changed_by_name=current_user.full_name,
            note=payload.note or "Resolution verified with after-photograph and human officer confirmation.",
        )
    )
    db.add(
        SystemActivityLog(
            actor_id=current_user.id,
            actor_email=current_user.email,
            action="COMPLAINT_RESOLVED_CONFIRMED",
            entity_type="complaint",
            entity_id=c.id,
            details={"tracking_id": c.tracking_id},
        )
    )
    db.commit()
    db.refresh(c)
    return _serialize_complaint(c, db, include_details=True)


@router.post("/{complaint_id}/feedback", status_code=status.HTTP_201_CREATED)
def submit_feedback(
    complaint_id: str,
    payload: FeedbackCreateRequest,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(get_current_user),
):
    c = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    if c.citizen_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Only the reporting citizen can submit resolution feedback.")
    if c.status != "Resolved":
        raise HTTPException(status_code=400, detail="Feedback can only be submitted after the complaint is Resolved.")
    if c.feedback:
        raise HTTPException(status_code=400, detail="Feedback has already been submitted for this complaint.")

    fb = ComplaintFeedback(
        complaint_id=c.id,
        citizen_id=current_user.id,
        rating=payload.rating,
        comment=payload.comment,
        issue_resolved_satisfactorily=payload.issue_resolved_satisfactorily,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return {
        "id": fb.id,
        "complaint_id": fb.complaint_id,
        "rating": fb.rating,
        "comment": fb.comment,
        "issue_resolved_satisfactorily": fb.issue_resolved_satisfactorily,
        "created_at": fb.created_at,
    }


@router.post("/{complaint_id}/escalate")
def escalate_complaint(
    complaint_id: str,
    payload: EscalateComplaintRequest,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(get_current_user),
):
    c = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    if current_user.role == "citizen" and c.citizen_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the reporting citizen or an administrator can escalate this complaint.")
    if current_user.role == "authority":
        assert_complaint_in_authority_jurisdiction(db, current_user, c)
    if c.status in ("Resolved", "Rejected"):
        raise HTTPException(status_code=400, detail="Resolved or rejected complaints cannot be escalated.")

    now = datetime.now(timezone.utc)
    c.is_escalated = True
    c.escalated_at = now
    c.escalated_by = current_user.id
    c.escalation_reason = payload.reason.strip()
    c.escalation_count = (c.escalation_count or 0) + 1
    if c.priority != "Critical":
        c.priority = "Critical"

    db.add(
        ComplaintStatusHistory(
            complaint_id=c.id,
            previous_status=c.status,
            new_status=c.status,
            changed_by=current_user.id,
            changed_by_name=current_user.full_name,
            note=f"Complaint ESCALATED (#{c.escalation_count}): {c.escalation_reason}",
        )
    )
    db.add(
        SystemActivityLog(
            actor_id=current_user.id,
            actor_email=current_user.email or current_user.phone,
            action="COMPLAINT_ESCALATED",
            entity_type="complaint",
            entity_id=c.id,
            details={"tracking_id": c.tracking_id, "reason": c.escalation_reason, "count": c.escalation_count},
        )
    )
    if c.assigned_officer_id:
        create_notification(
            db,
            c.assigned_officer_id,
            f"Escalated Complaint ({c.tracking_id})",
            f"{current_user.full_name} escalated this complaint: {c.escalation_reason}",
            notif_type="error",
            entity_type="complaint",
            entity_id=c.id,
        )
    db.commit()
    db.refresh(c)
    return _serialize_complaint(c, db, include_details=True)
