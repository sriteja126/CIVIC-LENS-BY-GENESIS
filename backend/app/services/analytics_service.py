from collections import defaultdict
from datetime import datetime, timezone
from statistics import mean, median
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from ..models import AdministrationPeriod, Complaint, Department, Municipality, Ward


def _resolution_hours(c: Complaint) -> Optional[float]:
    if not c.resolved_at or not c.created_at:
        return None
    created = c.created_at if c.created_at.tzinfo else c.created_at.replace(tzinfo=timezone.utc)
    resolved = c.resolved_at if c.resolved_at.tzinfo else c.resolved_at.replace(tzinfo=timezone.utc)
    diff = (resolved - created).total_seconds() / 3600.0
    return max(0.1, round(diff, 2))


def get_governance_analytics(
    db: Session,
    municipality_id: Optional[str] = None,
    ward_id: Optional[str] = None,
    ward_name: Optional[str] = None,
    district: Optional[str] = None,
    mandal: Optional[str] = None,
    category: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    period_id: Optional[str] = None,
) -> Dict[str, Any]:
    q = db.query(Complaint).filter(Complaint.confirmed_duplicate_of.is_(None))
    if municipality_id:
        q = q.filter(Complaint.municipality_id == municipality_id)
    if ward_id:
        q = q.filter(Complaint.ward_id == ward_id)
    if ward_name:
        q = q.filter(Complaint.ward_name.ilike(f"%{ward_name.strip()}%"))
    if district:
        q = q.filter(Complaint.district.ilike(district.strip()))
    if mandal:
        q = q.filter(Complaint.mandal.ilike(mandal.strip()))
    if category:
        if category == "Other":
            q = q.filter(Complaint.category.ilike("Other%"))
        else:
            q = q.filter(Complaint.category == category)
    if period_id:
        q = q.filter(Complaint.administration_period_id == period_id)

    if date_from:
        try:
            dt_from = datetime.fromisoformat(date_from).replace(tzinfo=timezone.utc)
            q = q.filter(Complaint.created_at >= dt_from)
        except ValueError:
            pass
    if date_to:
        try:
            dt_to = datetime.fromisoformat(date_to).replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)
            q = q.filter(Complaint.created_at <= dt_to)
        except ValueError:
            pass

    complaints: List[Complaint] = q.order_by(Complaint.created_at.asc()).all()

    total_received = len(complaints)
    resolved_list = [c for c in complaints if c.status == "Resolved"]
    rejected_list = [c for c in complaints if c.status == "Rejected"]
    ongoing_list = [c for c in complaints if c.status in ("Assigned", "In Progress")]
    pending_only_list = [c for c in complaints if c.status in ("Submitted", "Under Verification")]
    pending_list = [c for c in complaints if c.status not in ("Resolved", "Rejected")]

    total_resolved = len(resolved_list)
    total_ongoing = len(ongoing_list)
    total_pending = len(pending_list)
    resolution_pct = round((total_resolved / total_received) * 100.0, 1) if total_received > 0 else 0.0

    res_hours = [h for h in (_resolution_hours(c) for c in resolved_list) if h is not None]
    avg_res_hours = round(mean(res_hours), 1) if res_hours else None
    median_res_hours = round(median(res_hours), 1) if res_hours else None

    sample_count = sum(1 for c in complaints if c.is_sample_data)
    live_count = total_received - sample_count

    # Category distribution
    cat_map = defaultdict(lambda: {"category": "", "total": 0, "resolved": 0, "pending": 0})
    for c in complaints:
        cat_map[c.category]["category"] = c.category
        cat_map[c.category]["total"] += 1
        if c.status == "Resolved":
            cat_map[c.category]["resolved"] += 1
        elif c.status != "Rejected":
            cat_map[c.category]["pending"] += 1
    category_distribution = sorted(cat_map.values(), key=lambda x: x["total"], reverse=True)

    # Ward-wise statistics
    wards_by_id = {w.id: w for w in db.query(Ward).all()}
    ward_map = defaultdict(lambda: {"ward_id": "", "ward_name": "Unassigned", "total": 0, "resolved": 0, "pending": 0, "res_hours": []})
    for c in complaints:
        wid = c.ward_id or "unassigned"
        wname = wards_by_id[c.ward_id].name if c.ward_id in wards_by_id else (c.ward_name or "Unassigned")
        ward_map[wid]["ward_id"] = wid
        ward_map[wid]["ward_name"] = wname
        ward_map[wid]["total"] += 1
        if c.status == "Resolved":
            ward_map[wid]["resolved"] += 1
            rh = _resolution_hours(c)
            if rh is not None:
                ward_map[wid]["res_hours"].append(rh)
        elif c.status != "Rejected":
            ward_map[wid]["pending"] += 1

    ward_stats = []
    for item in ward_map.values():
        t = item["total"]
        r = item["resolved"]
        ward_stats.append(
            {
                "ward_id": item["ward_id"],
                "ward_name": item["ward_name"],
                "total": t,
                "resolved": r,
                "pending": item["pending"],
                "resolution_rate": round((r / t) * 100.0, 1) if t > 0 else 0.0,
                "avg_resolution_hours": round(mean(item["res_hours"]), 1) if item["res_hours"] else None,
            }
        )
    ward_stats.sort(key=lambda x: x["total"], reverse=True)

    # Recurring civic issues (ward + category hotspots with >= 2 reports)
    hotspot_map = defaultdict(lambda: {"ward_name": "", "category": "", "count": 0, "pending": 0})
    for c in complaints:
        wname = wards_by_id[c.ward_id].name if c.ward_id in wards_by_id else (c.ward_name or "General")
        key = (wname, c.category)
        hotspot_map[key]["ward_name"] = wname
        hotspot_map[key]["category"] = c.category
        hotspot_map[key]["count"] += 1
        if c.status not in ("Resolved", "Rejected"):
            hotspot_map[key]["pending"] += 1
    recurring_issues = sorted(
        [v for v in hotspot_map.values() if v["count"] >= 2],
        key=lambda x: x["count"],
        reverse=True,
    )[:8]

    # Monthly trend: received vs resolved + cumulative pending backlog
    month_received = defaultdict(int)
    month_resolved = defaultdict(int)
    months_set = set()
    for c in complaints:
        if c.created_at:
            mk = c.created_at.strftime("%Y-%m")
            month_received[mk] += 1
            months_set.add(mk)
        if c.status == "Resolved" and c.resolved_at:
            rmk = c.resolved_at.strftime("%Y-%m")
            month_resolved[rmk] += 1
            months_set.add(rmk)

    monthly_trends = []
    running_backlog = 0
    for mk in sorted(months_set)[-18:]:
        rec = month_received[mk]
        res = month_resolved[mk]
        running_backlog = max(0, running_backlog + rec - res)
        rate = round((res / rec) * 100.0, 1) if rec > 0 else (100.0 if res > 0 else 0.0)
        monthly_trends.append(
            {
                "month": mk,
                "received": rec,
                "resolved": res,
                "pending_backlog": running_backlog,
                "resolution_rate": min(100.0, rate),
            }
        )

    # Department breakdown
    depts_by_id = {d.id: d for d in db.query(Department).all()}
    dept_map = defaultdict(lambda: {"department_name": "Unassigned", "total": 0, "resolved": 0, "pending": 0})
    for c in complaints:
        dname = depts_by_id[c.assigned_department_id].name if c.assigned_department_id in depts_by_id else "Unassigned"
        dept_map[dname]["department_name"] = dname
        dept_map[dname]["total"] += 1
        if c.status == "Resolved":
            dept_map[dname]["resolved"] += 1
        elif c.status != "Rejected":
            dept_map[dname]["pending"] += 1

    return {
        "summary": {
            "total_received": total_received,
            "total_resolved": total_resolved,
            "total_ongoing": total_ongoing,
            "total_awaiting": len(pending_only_list),
            "total_pending": total_pending,
            "total_rejected": len(rejected_list),
            "resolution_percentage": resolution_pct,
            "avg_resolution_hours": avg_res_hours,
            "median_resolution_hours": median_res_hours,
            "sample_records_count": sample_count,
            "live_records_count": live_count,
        },
        "status_distribution": [
            {"name": "Resolved", "value": total_resolved},
            {"name": "Ongoing", "value": total_ongoing},
            {"name": "Pending", "value": len(pending_only_list)},
        ],
        "category_distribution": category_distribution,
        "ward_statistics": ward_stats,
        "recurring_issues": recurring_issues,
        "monthly_trends": monthly_trends,
        "department_statistics": sorted(dept_map.values(), key=lambda x: x["total"], reverse=True),
    }


def compute_period_metrics(db: Session, period: AdministrationPeriod) -> Dict[str, Any]:
    """
    Computes politically neutral administration-period governance metrics:
    Clearly distinguishes:
    - Complaints received during this period
    - Complaints resolved during this period (separated into same-period vs carried over from prior periods)
    - Resolution rate of complaints received in this period
    - Pending backlog remaining from this period
    """
    all_complaints = db.query(Complaint).all()
    received_in_period = [c for c in all_complaints if c.administration_period_id == period.id]
    resolved_during_period = [
        c for c in all_complaints if c.status == "Resolved" and c.resolved_in_period_id == period.id
    ]
    resolved_own = [c for c in received_in_period if c.status == "Resolved" and c.resolved_in_period_id == period.id]
    resolved_carried_over = [
        c for c in resolved_during_period if c.administration_period_id != period.id
    ]
    pending_from_period = [c for c in received_in_period if c.status not in ("Resolved", "Rejected")]

    res_hours = [h for h in (_resolution_hours(c) for c in resolved_during_period) if h is not None]
    avg_res = round(mean(res_hours), 1) if res_hours else None
    med_res = round(median(res_hours), 1) if res_hours else None

    received_count = len(received_in_period)
    resolved_own_count = len(resolved_own)
    resolved_total_during = len(resolved_during_period)

    return {
        "period_id": period.id,
        "label": period.label,
        "term_name": period.term_name,
        "start_date": period.start_date.isoformat(),
        "end_date": period.end_date.isoformat() if period.end_date else "Present",
        "is_current": period.is_current,
        "is_sample_data": period.is_sample_data,
        "data_completeness_note": period.data_completeness_note,
        "complaints_received_in_period": received_count,
        "complaints_resolved_during_period": resolved_total_during,
        "resolved_from_same_period": resolved_own_count,
        "resolved_carried_over_from_prior": len(resolved_carried_over),
        "pending_backlog_from_period": len(pending_from_period),
        "period_resolution_rate_pct": round((resolved_own_count / received_count) * 100.0, 1) if received_count > 0 else 0.0,
        "avg_resolution_hours": avg_res,
        "median_resolution_hours": med_res,
    }


def compare_administration_periods(
    db: Session, period_a_id: Optional[str] = None, period_b_id: Optional[str] = None
) -> Dict[str, Any]:
    periods = db.query(AdministrationPeriod).order_by(AdministrationPeriod.start_date.asc()).all()
    if not periods:
        return {"periods": [], "comparison": [], "methodology_note": "No administration periods configured."}

    selected = []
    if period_a_id and period_b_id:
        p_map = {p.id: p for p in periods}
        if period_a_id in p_map:
            selected.append(p_map[period_a_id])
        if period_b_id in p_map and period_b_id != period_a_id:
            selected.append(p_map[period_b_id])
    else:
        selected = periods[:2]

    comparison = [compute_period_metrics(db, p) for p in selected]

    return {
        "periods": [
            {
                "id": p.id,
                "label": p.label,
                "term_name": p.term_name,
                "start_date": p.start_date.isoformat(),
                "end_date": p.end_date.isoformat() if p.end_date else "Present",
                "is_current": p.is_current,
                "is_sample_data": p.is_sample_data,
            }
            for p in periods
        ],
        "comparison": comparison,
        "methodology_note": (
            "Metrics distinguish complaints received during each period from complaints resolved during that period, "
            "separately accounting for carried-over complaints resolved after term transitions. "
            "Statistics are presented neutrally without party attribution or ranking."
        ),
    }
