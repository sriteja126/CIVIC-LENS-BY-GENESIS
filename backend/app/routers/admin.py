import re
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..data.telangana_mandals import TELANGANA_DISTRICTS_MANDALS
from ..database import get_db, hash_password
from ..models import (
    AdministrationPeriod,
    AuthorityWardAssignment,
    Department,
    IssueCategory,
    Municipality,
    Profile,
    SystemActivityLog,
    Ward,
)
from ..schemas import (
    AdminMunicipalityCreateRequest,
    AdminRegisterAuthorityRequest,
    AdminUpdateAuthorityJurisdictionRequest,
    AdminUserStatusRequest,
    AdminUserUpdateRequest,
    AdminWardCreateRequest,
    CategoryCreateRequest,
    DepartmentCreateRequest,
    PeriodCreateRequest,
    UserOut,
)
from ..services.auth_service import require_roles
from ..services.notification_service import create_notification

router = APIRouter(prefix="/api/admin", tags=["Administrator"])


def _serialize_admin_user(u: Profile, db: Session) -> dict:
    data = UserOut.model_validate(u).model_dump()
    muni = db.query(Municipality).filter(Municipality.id == u.municipality_id).first() if u.municipality_id else None
    ward = db.query(Ward).filter(Ward.id == u.ward_id).first() if u.ward_id else None
    dept = db.query(Department).filter(Department.id == u.department_id).first() if u.department_id else None

    data["municipality_name"] = muni.name if muni else None
    data["ward_name"] = ward.name if ward else None
    data["department_name"] = dept.name if dept else None

    assigned_wards = []
    if u.role == "authority":
        rows = (
            db.query(AuthorityWardAssignment, Ward)
            .join(Ward, AuthorityWardAssignment.ward_id == Ward.id)
            .filter(AuthorityWardAssignment.authority_id == u.id)
            .all()
        )
        for awa, w in rows:
            assigned_wards.append(
                {
                    "id": w.id,
                    "ward_number": w.ward_number,
                    "name": w.name,
                    "is_shared": awa.is_shared,
                }
            )
    data["assigned_wards"] = assigned_wards
    return data


def _validate_and_replace_authority_wards(
    db: Session,
    authority: Profile,
    municipality_id: str,
    ward_ids: list[str],
    allow_shared: bool,
    admin_id: str,
) -> list[Ward]:
    muni = db.query(Municipality).filter(Municipality.id == municipality_id).first()
    if not muni:
        raise HTTPException(status_code=404, detail="Selected municipality not found.")

    unique_ward_ids = list(dict.fromkeys(ward_ids))
    if not unique_ward_ids:
        raise HTTPException(status_code=400, detail="Assign at least one ward to the municipal authority.")

    wards = []
    for wid in unique_ward_ids:
        w = db.query(Ward).filter(Ward.id == wid).first()
        if not w:
            raise HTTPException(status_code=404, detail=f"Ward '{wid}' not found.")
        if w.municipality_id != municipality_id:
            raise HTTPException(
                status_code=400,
                detail=f"Ward '{w.name}' does not belong to municipality '{muni.name}'.",
            )
        if not allow_shared:
            conflict = (
                db.query(AuthorityWardAssignment, Profile)
                .join(Profile, AuthorityWardAssignment.authority_id == Profile.id)
                .filter(
                    AuthorityWardAssignment.ward_id == w.id,
                    AuthorityWardAssignment.authority_id != authority.id,
                    Profile.is_active.is_(True),
                )
                .first()
            )
            if conflict:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Ward '{w.name}' is already assigned to {conflict[1].full_name}. "
                        "Enable 'Allow shared ward responsibility' to assign overlapping ownership."
                    ),
                )
        wards.append(w)

    db.query(AuthorityWardAssignment).filter(AuthorityWardAssignment.authority_id == authority.id).delete()
    for w in wards:
        db.add(
            AuthorityWardAssignment(
                authority_id=authority.id,
                municipality_id=municipality_id,
                ward_id=w.id,
                is_shared=allow_shared,
                assigned_by=admin_id,
            )
        )
    authority.municipality_id = municipality_id
    authority.ward_id = wards[0].id
    return wards


@router.get("/users")
def list_users(
    search: Optional[str] = None,
    role: Optional[str] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    municipality_id: Optional[str] = None,
    ward_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(require_roles("admin")),
):
    q = db.query(Profile)
    if role:
        q = q.filter(Profile.role == role)
    if status_filter:
        q = q.filter(Profile.account_status == status_filter)
    if municipality_id:
        q = q.filter(Profile.municipality_id == municipality_id)

    users = q.order_by(Profile.created_at.desc()).all()

    if ward_id:
        awa_authority_ids = {
            r[0]
            for r in db.query(AuthorityWardAssignment.authority_id)
            .filter(AuthorityWardAssignment.ward_id == ward_id)
            .all()
        }
        users = [u for u in users if u.ward_id == ward_id or u.id in awa_authority_ids]

    if search:
        term = search.strip().lower()
        digits = re.sub(r"\D", "", term)
        filtered = []
        for u in users:
            u_digits = re.sub(r"\D", "", u.phone or "")
            if (
                term in (u.full_name or "").lower()
                or term in (u.email or "").lower()
                or term in (u.phone or "").lower()
                or (digits and digits in u_digits)
            ):
                filtered.append(u)
        users = filtered

    return {"users": [_serialize_admin_user(u, db) for u in users], "count": len(users)}


@router.post("/authorities", status_code=status.HTTP_201_CREATED)
def register_authority(
    payload: AdminRegisterAuthorityRequest,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(require_roles("admin")),
):
    digits = re.sub(r"\D", "", payload.phone)
    for existing in db.query(Profile).all():
        ex_digits = re.sub(r"\D", "", existing.phone or "")
        if ex_digits and (ex_digits == digits or (len(digits) >= 10 and ex_digits.endswith(digits[-10:]))):
            raise HTTPException(status_code=400, detail="An account with this phone number already exists.")

    if payload.email and db.query(Profile).filter(Profile.email == payload.email.lower()).first():
        raise HTTPException(status_code=400, detail="An account with this email already exists.")

    if payload.department_id:
        dept = db.query(Department).filter(Department.id == payload.department_id).first()
        if not dept:
            raise HTTPException(status_code=404, detail="Department not found.")

    # Validate Telangana District & Mandal if provided
    assigned_district = (payload.assigned_district or "").strip() or None
    assigned_mandal = (payload.assigned_mandal or "").strip() or None
    if assigned_district or assigned_mandal:
        if not (assigned_district and assigned_mandal):
            raise HTTPException(status_code=400, detail="Both District and Mandal must be selected together.")
        valid_mandals = TELANGANA_DISTRICTS_MANDALS.get(assigned_district)
        if not valid_mandals:
            raise HTTPException(status_code=400, detail=f"Invalid Telangana district: '{assigned_district}'.")
        if assigned_mandal not in valid_mandals:
            raise HTTPException(
                status_code=400,
                detail=f"Mandal '{assigned_mandal}' does not belong to district '{assigned_district}'.",
            )
        if not payload.allow_shared_wards:
            dup_officer = (
                db.query(Profile)
                .filter(
                    Profile.role == "authority",
                    Profile.is_active.is_(True),
                    Profile.assigned_district == assigned_district,
                    Profile.assigned_mandal == assigned_mandal,
                )
                .first()
            )
            if dup_officer:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Mandal '{assigned_mandal}' ({assigned_district}) is already assigned to "
                        f"{dup_officer.full_name}. Enable shared responsibility to allow duplicate assignment."
                    ),
                )
    elif not payload.municipality_id or not payload.ward_ids:
        raise HTTPException(
            status_code=400,
            detail="Please assign either a Telangana District & Mandal OR a Municipality & Ward.",
        )

    authority = Profile(
        full_name=payload.full_name.strip(),
        phone=payload.phone,
        email=payload.email.lower() if payload.email else None,
        password_hash=hash_password(payload.password),
        role="authority",
        employee_id=(payload.employee_id or "").strip() or None,
        designation=payload.designation.strip() if payload.designation else "Municipal Officer",
        department_id=payload.department_id or None,
        municipality_id=payload.municipality_id or None,
        assigned_district=assigned_district,
        assigned_mandal=assigned_mandal,
        phone_verified=bool(payload.approve_immediately),
        email_verified=bool(payload.approve_immediately),
        account_status="active" if payload.approve_immediately else "pending_approval",
        is_active=True,
        token_version=1,
    )
    db.add(authority)
    db.flush()

    assigned_wards = []
    if payload.municipality_id and payload.ward_ids:
        assigned_wards = _validate_and_replace_authority_wards(
            db=db,
            authority=authority,
            municipality_id=payload.municipality_id,
            ward_ids=payload.ward_ids,
            allow_shared=payload.allow_shared_wards,
            admin_id=current_user.id,
        )

    jurisdiction_label = (
        f"{assigned_mandal} Mandal, {assigned_district}"
        if assigned_mandal
        else f"{len(assigned_wards)} ward(s)"
    )

    db.add(
        SystemActivityLog(
            actor_id=current_user.id,
            actor_email=current_user.email or current_user.phone,
            action="AUTHORITY_REGISTERED",
            entity_type="profile",
            entity_id=authority.id,
            details={
                "phone": authority.phone,
                "district": assigned_district,
                "mandal": assigned_mandal,
                "municipality_id": payload.municipality_id,
                "wards": [w.name for w in assigned_wards],
                "account_status": authority.account_status,
            },
        )
    )
    create_notification(
        db,
        authority.id,
        "Municipal Officer Account Created",
        f"You have been assigned to {jurisdiction_label}.",
        notif_type="info",
        entity_type="profile",
        entity_id=authority.id,
    )
    db.commit()
    db.refresh(authority)
    return _serialize_admin_user(authority, db)


@router.put("/authorities/{user_id}/jurisdiction")
def update_authority_jurisdiction(
    user_id: str,
    payload: AdminUpdateAuthorityJurisdictionRequest,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(require_roles("admin")),
):
    authority = db.query(Profile).filter(Profile.id == user_id).first()
    if not authority:
        raise HTTPException(status_code=404, detail="Authority account not found.")
    if authority.role != "authority":
        raise HTTPException(status_code=400, detail="Jurisdiction assignments apply only to municipal authority accounts.")

    wards = _validate_and_replace_authority_wards(
        db=db,
        authority=authority,
        municipality_id=payload.municipality_id,
        ward_ids=payload.ward_ids,
        allow_shared=payload.allow_shared_wards,
        admin_id=current_user.id,
    )
    if payload.department_id is not None:
        authority.department_id = payload.department_id or None
    if payload.designation is not None:
        authority.designation = payload.designation.strip() or None

    db.add(
        SystemActivityLog(
            actor_id=current_user.id,
            actor_email=current_user.email or current_user.phone,
            action="AUTHORITY_JURISDICTION_UPDATED",
            entity_type="profile",
            entity_id=authority.id,
            details={"municipality_id": payload.municipality_id, "wards": [w.name for w in wards]},
        )
    )
    create_notification(
        db,
        authority.id,
        "Jurisdiction Updated",
        f"An administrator updated your assigned wards to: {', '.join(w.name for w in wards)}.",
        notif_type="warning",
        entity_type="profile",
        entity_id=authority.id,
    )
    db.commit()
    db.refresh(authority)
    return _serialize_admin_user(authority, db)


@router.post("/users/{user_id}/status")
def update_user_account_status(
    user_id: str,
    payload: AdminUserStatusRequest,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(require_roles("admin")),
):
    user = db.query(Profile).filter(Profile.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    action = payload.action.strip().lower()
    if action not in ("activate", "deactivate", "approve"):
        raise HTTPException(status_code=400, detail="Action must be 'activate', 'deactivate', or 'approve'.")

    now = datetime.now(timezone.utc)
    if action == "deactivate":
        if user.id == current_user.id and not payload.confirm_self:
            raise HTTPException(
                status_code=400,
                detail="Self-deactivation requires explicit confirmation (confirm_self=true).",
            )
        reason = (payload.reason or "").strip()
        if not reason:
            raise HTTPException(status_code=400, detail="A deactivation reason is mandatory for audit compliance.")
        user.is_active = False
        user.account_status = "deactivated"
        user.deactivation_reason = reason
        user.deactivated_at = now
        user.deactivated_by = current_user.id
        # Immediately revoke all existing JWT sessions for this user
        user.token_version = (user.token_version or 1) + 1
        audit_action = "USER_DEACTIVATED"
        notif_title = "Account Deactivated"
        notif_msg = f"Your CivicLens account was deactivated by an administrator. Reason: {reason}"
    else:
        user.is_active = True
        user.account_status = "active"
        user.deactivation_reason = None
        user.deactivated_at = None
        user.deactivated_by = None
        audit_action = "AUTHORITY_APPROVED" if action == "approve" else "USER_ACTIVATED"
        notif_title = "Account Activated"
        notif_msg = "Your CivicLens account has been approved and activated by an administrator."

    db.add(
        SystemActivityLog(
            actor_id=current_user.id,
            actor_email=current_user.email or current_user.phone,
            action=audit_action,
            entity_type="profile",
            entity_id=user.id,
            details={"target_phone": user.phone, "target_role": user.role, "reason": payload.reason},
        )
    )
    create_notification(
        db,
        user.id,
        notif_title,
        notif_msg,
        notif_type="warning" if action == "deactivate" else "success",
        entity_type="profile",
        entity_id=user.id,
    )
    db.commit()
    db.refresh(user)
    return _serialize_admin_user(user, db)


@router.patch("/users/{user_id}")
def update_user(
    user_id: str,
    payload: AdminUserUpdateRequest,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(require_roles("admin")),
):
    user = db.query(Profile).filter(Profile.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    if payload.role is not None:
        if payload.role not in ("citizen", "authority", "admin"):
            raise HTTPException(status_code=400, detail="Invalid role.")
        user.role = payload.role
    if payload.department_id is not None:
        user.department_id = payload.department_id or None
    if payload.designation is not None:
        user.designation = payload.designation.strip() or None
    if payload.ward_id is not None:
        if payload.ward_id:
            ward = db.query(Ward).filter(Ward.id == payload.ward_id).first()
            if not ward:
                raise HTTPException(status_code=404, detail="Ward not found.")
            user.ward_id = ward.id
            user.municipality_id = ward.municipality_id
            if user.role == "authority":
                db.query(AuthorityWardAssignment).filter(AuthorityWardAssignment.authority_id == user.id).delete()
                db.add(
                    AuthorityWardAssignment(
                        authority_id=user.id,
                        municipality_id=ward.municipality_id,
                        ward_id=ward.id,
                        is_shared=True,
                        assigned_by=current_user.id,
                    )
                )
        else:
            user.ward_id = None
    if payload.is_active is not None:
        if not payload.is_active:
            user.is_active = False
            user.account_status = "deactivated"
            user.deactivation_reason = payload.reason or "Deactivated by administrator"
            user.deactivated_at = datetime.now(timezone.utc)
            user.deactivated_by = current_user.id
            user.token_version = (user.token_version or 1) + 1
        else:
            user.is_active = True
            user.account_status = "active"
            user.deactivation_reason = None

    db.add(
        SystemActivityLog(
            actor_id=current_user.id,
            actor_email=current_user.email or current_user.phone,
            action="USER_ROLE_OR_STATUS_UPDATED",
            entity_type="profile",
            entity_id=user.id,
            details={"role": user.role, "ward_id": user.ward_id, "is_active": user.is_active},
        )
    )
    db.commit()
    db.refresh(user)
    return _serialize_admin_user(user, db)


@router.post("/municipalities", status_code=status.HTTP_201_CREATED)
def create_municipality(
    payload: AdminMunicipalityCreateRequest,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(require_roles("admin")),
):
    if db.query(Municipality).filter(Municipality.name.ilike(payload.name.strip())).first():
        raise HTTPException(status_code=400, detail="Municipality with this name already exists.")
    muni = Municipality(
        name=payload.name.strip(),
        district=payload.district.strip() if payload.district else None,
        state=payload.state.strip(),
        country=payload.country.strip(),
        center_lat=payload.center_lat,
        center_lng=payload.center_lng,
    )
    db.add(muni)
    db.add(
        SystemActivityLog(
            actor_id=current_user.id,
            actor_email=current_user.email or current_user.phone,
            action="MUNICIPALITY_CREATED",
            entity_type="municipality",
            details={"name": muni.name, "district": muni.district, "state": muni.state},
        )
    )
    db.commit()
    db.refresh(muni)
    return muni


@router.post("/wards", status_code=status.HTTP_201_CREATED)
def create_ward(
    payload: AdminWardCreateRequest,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(require_roles("admin")),
):
    muni = db.query(Municipality).filter(Municipality.id == payload.municipality_id).first()
    if not muni:
        raise HTTPException(status_code=404, detail="Municipality not found.")
    existing = (
        db.query(Ward)
        .filter(Ward.municipality_id == muni.id, Ward.ward_number == payload.ward_number.strip())
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Ward number already exists in this municipality.")

    ward = Ward(
        municipality_id=muni.id,
        ward_number=payload.ward_number.strip(),
        name=payload.name.strip(),
        center_lat=payload.center_lat,
        center_lng=payload.center_lng,
        population=payload.population,
    )
    db.add(ward)
    db.commit()
    db.refresh(ward)
    return ward


@router.post("/departments", status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreateRequest,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(require_roles("admin")),
):
    if db.query(Department).filter((Department.code == payload.code.upper()) | (Department.name == payload.name)).first():
        raise HTTPException(status_code=400, detail="Department name or code already exists.")

    muni = db.query(Municipality).first()
    dept = Department(
        municipality_id=muni.id if muni else None,
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        description=payload.description,
        contact_email=payload.contact_email,
        sla_hours=payload.sla_hours,
    )
    db.add(dept)
    db.add(
        SystemActivityLog(
            actor_id=current_user.id,
            actor_email=current_user.email or current_user.phone,
            action="DEPARTMENT_CREATED",
            entity_type="department",
            details={"code": dept.code, "name": dept.name},
        )
    )
    db.commit()
    db.refresh(dept)
    return dept


@router.post("/categories", status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreateRequest,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(require_roles("admin")),
):
    if db.query(IssueCategory).filter((IssueCategory.slug == payload.slug) | (IssueCategory.name == payload.name)).first():
        raise HTTPException(status_code=400, detail="Issue category already exists.")

    cat = IssueCategory(
        name=payload.name.strip(),
        slug=payload.slug.strip().lower(),
        default_department_code=payload.default_department_code,
        base_severity_score=payload.base_severity_score,
        description=payload.description,
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return cat


@router.post("/periods", status_code=status.HTTP_201_CREATED)
def create_period(
    payload: PeriodCreateRequest,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(require_roles("admin")),
):
    muni = db.query(Municipality).first()
    if not muni:
        raise HTTPException(status_code=500, detail="Municipality reference missing.")

    if payload.is_current:
        db.query(AdministrationPeriod).update({AdministrationPeriod.is_current: False})

    period = AdministrationPeriod(
        municipality_id=muni.id,
        label=payload.label.strip(),
        term_name=payload.term_name.strip(),
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_current=payload.is_current,
        data_completeness_note=payload.data_completeness_note,
        is_sample_data=payload.is_sample_data,
    )
    db.add(period)
    db.add(
        SystemActivityLog(
            actor_id=current_user.id,
            actor_email=current_user.email or current_user.phone,
            action="ADMIN_PERIOD_CREATED",
            entity_type="administration_period",
            details={"label": period.label},
        )
    )
    db.commit()
    db.refresh(period)
    return period


@router.get("/activity-logs")
def list_activity_logs(
    limit: int = 80,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(require_roles("admin")),
):
    logs = db.query(SystemActivityLog).order_by(SystemActivityLog.created_at.desc()).limit(limit).all()
    return {
        "logs": [
            {
                "id": l.id,
                "actor_id": l.actor_id,
                "actor_email": l.actor_email,
                "action": l.action,
                "entity_type": l.entity_type,
                "entity_id": l.entity_id,
                "details": l.details,
                "created_at": l.created_at,
            }
            for l in logs
        ]
    }
