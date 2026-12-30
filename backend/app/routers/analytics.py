from collections import defaultdict
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..data.telangana_mandals import TELANGANA_DISTRICTS_MANDALS
from ..database import get_db
from ..models import AdministrationPeriod, Complaint, Department, IssueCategory, Municipality, Ward
from ..schemas import AssistantQueryRequest
from ..services.analytics_service import compare_administration_periods, get_governance_analytics
from ..services.assistant_service import answer_governance_question

router = APIRouter(prefix="/api/analytics", tags=["Governance Analytics"])


@router.get("/reference-data")
def get_reference_data(db: Session = Depends(get_db)):
    municipalities = db.query(Municipality).all()
    wards = db.query(Ward).order_by(Ward.ward_number.asc()).all()
    departments = db.query(Department).filter(Department.is_active.is_(True)).order_by(Department.name.asc()).all()
    categories = db.query(IssueCategory).filter(IssueCategory.is_active.is_(True)).order_by(IssueCategory.name.asc()).all()
    periods = db.query(AdministrationPeriod).order_by(AdministrationPeriod.start_date.asc()).all()

    return {
        "municipalities": [
            {
                "id": m.id,
                "name": m.name,
                "state": m.state,
                "country": m.country,
                "center_lat": m.center_lat,
                "center_lng": m.center_lng,
            }
            for m in municipalities
        ],
        "wards": [
            {
                "id": w.id,
                "municipality_id": w.municipality_id,
                "ward_number": w.ward_number,
                "name": w.name,
                "center_lat": w.center_lat,
                "center_lng": w.center_lng,
                "population": w.population,
                "boundary_geojson": w.boundary_geojson,
            }
            for w in wards
        ],
        "departments": [
            {
                "id": d.id,
                "name": d.name,
                "code": d.code,
                "description": d.description,
                "contact_email": d.contact_email,
                "sla_hours": d.sla_hours,
            }
            for d in departments
        ],
        "categories": [
            {
                "id": c.id,
                "name": c.name,
                "slug": c.slug,
                "default_department_code": c.default_department_code,
                "base_severity_score": c.base_severity_score,
                "description": c.description,
            }
            for c in categories
        ],
        "administration_periods": [
            {
                "id": p.id,
                "label": p.label,
                "term_name": p.term_name,
                "start_date": p.start_date.isoformat(),
                "end_date": p.end_date.isoformat() if p.end_date else None,
                "is_current": p.is_current,
                "data_completeness_note": p.data_completeness_note,
                "is_sample_data": p.is_sample_data,
            }
            for p in periods
        ],
    }


@router.get("/overview")
def analytics_overview(
    municipality_id: Optional[str] = None,
    ward_id: Optional[str] = None,
    ward_name: Optional[str] = None,
    district: Optional[str] = None,
    mandal: Optional[str] = None,
    category: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    period_id: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return get_governance_analytics(
        db=db,
        municipality_id=municipality_id,
        ward_id=ward_id,
        ward_name=ward_name,
        district=district,
        mandal=mandal,
        category=category,
        date_from=date_from,
        date_to=date_to,
        period_id=period_id,
    )


@router.get("/compare-periods")
def compare_periods_endpoint(
    period_a_id: Optional[str] = None,
    period_b_id: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return compare_administration_periods(db, period_a_id=period_a_id, period_b_id=period_b_id)


@router.post("/assistant")
def governance_assistant_endpoint(
    payload: AssistantQueryRequest,
    db: Session = Depends(get_db),
):
    return answer_governance_question(
        db=db,
        question=payload.question,
        ward_id=payload.ward_id,
        category=payload.category,
        period_id=payload.period_id,
    )


@router.get("/mandal-development")
def mandal_development_dashboard(
    district: str,
    mandal: str,
    db: Session = Depends(get_db),
):
    """
    Returns the Mandal-level Government Development Dashboard reusing the canonical
    Telangana district-mandal mapping. Never fabricates official government projects or budgets.
    """
    valid_mandals = TELANGANA_DISTRICTS_MANDALS.get(district)
    if not valid_mandals:
        raise HTTPException(status_code=404, detail=f"District '{district}' not found.")
    if mandal not in valid_mandals:
        raise HTTPException(
            status_code=400,
            detail=f"Mandal '{mandal}' does not belong to district '{district}'.",
        )

    # Query REAL verified CivicLens complaint/work records for this mandal
    clean_m = mandal.strip().lower().removesuffix(" mandal").strip()
    all_non_dup = db.query(Complaint).filter(Complaint.confirmed_duplicate_of.is_(None)).all()
    mandal_complaints = [
        c
        for c in all_non_dup
        if (c.mandal or "").strip().lower().removesuffix(" mandal").strip() == clean_m
        and (not c.district or c.district.strip().lower() == district.strip().lower())
    ]

    cat_map = defaultdict(int)
    status_map = defaultdict(int)
    for c in mandal_complaints:
        cat_map[c.category] += 1
        status_map[c.status] += 1

    completed_cl = status_map.get("Resolved", 0)
    ongoing_cl = status_map.get("In Progress", 0) + status_map.get("Assigned", 0)
    pending_cl = status_map.get("Submitted", 0) + status_map.get("Under Verification", 0)

    return {
        "district": district,
        "mandal": mandal,
        "government_projects": {
            "data_available": False,
            "source": "Official Telangana Government Open Data / Municipal Works Registry (not connected)",
            "last_updated": None,
            "summary": {
                "total_projects": None,
                "completed": None,
                "ongoing": None,
                "pending": None,
                "allocated_funds": None,
                "expenditure": None,
            },
            "category_metrics": [
                {"category": "Roads & Infrastructure Development", "projects": None, "expenditure": None},
                {"category": "Drainage & Sanitation Works", "projects": None, "expenditure": None},
                {"category": "Water Supply Projects", "projects": None, "expenditure": None},
                {"category": "Streetlights & Electricity Works", "projects": None, "expenditure": None},
                {"category": "Public Facilities & Other Works", "projects": None, "expenditure": None},
            ],
            "projects": [],
        },
        "civiclens_verified_records": {
            "source": "CivicLens Live Database (citizen-reported civic issues)",
            "total": len(mandal_complaints),
            "completed": completed_cl,
            "ongoing": ongoing_cl,
            "pending": pending_cl,
            "status_distribution": [
                {"name": "Completed (Resolved)", "value": completed_cl},
                {"name": "Ongoing (Assigned / In Progress)", "value": ongoing_cl},
                {"name": "Pending (Submitted / Verification)", "value": pending_cl},
            ],
            "category_distribution": [
                {"category": k, "count": v}
                for k, v in sorted(cat_map.items(), key=lambda x: -x[1])
            ],
        },
        "data_transparency_note": (
            "No official government project dataset or expenditure record is connected for this mandal yet. "
            "CivicLens displays 'Data unavailable' rather than generating fake projects, budgets, or statistics. "
            "Live citizen-reported CivicLens records for this mandal are shown separately."
        ),
    }
