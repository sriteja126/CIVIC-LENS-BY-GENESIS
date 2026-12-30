import json
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from ..config import settings
from .analytics_service import compare_administration_periods, get_governance_analytics


def answer_governance_question(
    db: Session,
    question: str,
    ward_id: Optional[str] = None,
    category: Optional[str] = None,
    period_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Retrieves actual statistics from the database first, then uses an LLM (if configured)
    strictly grounded on those retrieved facts—or returns a deterministic data summary
    without inventing any numbers.
    """
    analytics = get_governance_analytics(db, ward_id=ward_id, category=category, period_id=period_id)
    period_cmp = compare_administration_periods(db)

    facts_context = {
        "summary": analytics["summary"],
        "category_distribution": analytics["category_distribution"],
        "ward_statistics": analytics["ward_statistics"],
        "recurring_issues": analytics["recurring_issues"],
        "recent_monthly_trends": analytics["monthly_trends"][-6:],
        "administration_comparison": period_cmp["comparison"],
    }

    system_prompt = (
        "You are the CivicLens Governance Analytics Assistant. "
        "Answer the citizen's question strictly using ONLY the JSON database statistics provided below. "
        "NEVER invent, extrapolate, or guess any numbers. If the data is missing or zero, say so clearly. "
        "Maintain strict political neutrality and clarify when records include sample demonstration data.\n\n"
        f"VERIFIED DATABASE FACTS:\n{json.dumps(facts_context, indent=2)}"
    )

    if settings.GEMINI_API_KEY:
        try:
            import google.generativeai as genai

            genai.configure(api_key=settings.GEMINI_API_KEY)
            model = genai.GenerativeModel(settings.GEMINI_MODEL)
            resp = model.generate_content(f"{system_prompt}\n\nQuestion: {question}")
            return {
                "answer": resp.text.strip(),
                "llm_mode": f"gemini ({settings.GEMINI_MODEL})",
                "grounded_on_live_db": True,
                "supporting_data": facts_context,
            }
        except Exception as exc:
            fallback_note = f"Gemini API unavailable ({exc}); returning direct database summary.\n\n"
    elif settings.OPENAI_API_KEY:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=settings.OPENAI_API_KEY)
            resp = client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": question},
                ],
                max_tokens=450,
                temperature=0.1,
            )
            return {
                "answer": resp.choices[0].message.content.strip(),
                "llm_mode": f"openai ({settings.OPENAI_MODEL})",
                "grounded_on_live_db": True,
                "supporting_data": facts_context,
            }
        except Exception as exc:
            fallback_note = f"OpenAI API unavailable ({exc}); returning direct database summary.\n\n"
    else:
        fallback_note = ""

    # Deterministic, non-hallucinated summary directly from retrieved database stats
    q_low = question.lower()
    s = analytics["summary"]
    wards = analytics["ward_statistics"]
    cats = analytics["category_distribution"]
    rec = analytics["recurring_issues"]
    trends = analytics["monthly_trends"]

    lines = []
    if fallback_note:
        lines.append(fallback_note.strip())

    if "ward" in q_low and ("pending" in q_low or "highest" in q_low or "most" in q_low):
        if wards:
            top_pending = max(wards, key=lambda w: w["pending"])
            top_total = wards[0]
            lines.append(
                f"Based on {s['total_received']} database records, **{top_pending['ward_name']}** currently has the highest pending complaints "
                f"({top_pending['pending']} pending out of {top_pending['total']} total; {top_pending['resolution_rate']}% resolved). "
                f"Overall highest volume ward is **{top_total['ward_name']}** ({top_total['total']} complaints)."
            )
        else:
            lines.append("No ward complaint records are available for the selected filters.")

    elif "most reported" in q_low or "category" in q_low or "issues" in q_low:
        if cats:
            top = cats[0]
            breakdown = ", ".join(f"{c['category']}: {c['total']} ({c['resolved']} resolved)" for c in cats)
            lines.append(
                f"The most reported civic issue is **{top['category']}** with {top['total']} complaints. "
                f"Full breakdown: {breakdown}."
            )
        else:
            lines.append("No issue category records match the current filters.")

    elif "average" in q_low or "time" in q_low or "median" in q_low:
        avg_h = s["avg_resolution_hours"]
        med_h = s["median_resolution_hours"]
        if avg_h is not None:
            lines.append(
                f"Across {s['total_resolved']} resolved complaints, the average resolution time is **{avg_h} hours** "
                f"({avg_h / 24:.1f} days) and the median resolution time is **{med_h} hours** ({med_h / 24:.1f} days)."
            )
        else:
            lines.append("There are currently no resolved complaints with completion timestamps in the filtered dataset.")

    elif "drainage" in q_low or "recurring" in q_low or "hotspot" in q_low:
        drainage_rec = [r for r in rec if "drainage" in r["category"].lower()] if "drainage" in q_low else rec
        if drainage_rec:
            items = "; ".join(f"{r['ward_name']} ({r['category']}: {r['count']} reports, {r['pending']} pending)" for r in drainage_rec[:4])
            lines.append(f"Recurring hotspot areas identified from the database: {items}.")
        else:
            lines.append("No recurring hotspots (>= 2 complaints in the same ward & category) match this filter.")

    elif "project" in q_low or "development" in q_low or "budget" in q_low or "expenditure" in q_low:
        lines.append(
            "Official government development project records and expenditure datasets are **not connected** in this environment yet. "
            "CivicLens does **not** fabricate government projects, budgets, or completion claims. "
            "Please check the **CivicLens Live Verified Records** metrics separately from official government works."
        )

    elif "over time" in q_low or "changed" in q_low or "trend" in q_low or "period" in q_low or "administration" in q_low:
        cmp_list = period_cmp["comparison"]
        if len(cmp_list) >= 2:
            p1, p2 = cmp_list[0], cmp_list[1]
            lines.append(
                f"Across administration periods: **{p1['label']}** received {p1['complaints_received_in_period']} complaints "
                f"(period resolution rate {p1['period_resolution_rate_pct']}%, avg {p1['avg_resolution_hours']}h), while "
                f"**{p2['label']}** received {p2['complaints_received_in_period']} complaints and resolved {p2['complaints_resolved_during_period']} "
                f"(including {p2['resolved_carried_over_from_prior']} carried over from the prior term; period resolution rate {p2['period_resolution_rate_pct']}%, avg {p2['avg_resolution_hours']}h)."
            )
        elif trends:
            latest = trends[-1]
            lines.append(
                f"In the most recent recorded month ({latest['month']}), {latest['received']} complaints were received and {latest['resolved']} were resolved "
                f"(resolution rate {latest['resolution_rate']}%)."
            )
    else:
        lines.append(
            f"Database summary for the active filter: **{s['total_received']}** total complaints received, "
            f"**{s['total_resolved']}** resolved ({s['resolution_percentage']}%), **{s['total_pending']}** pending. "
            f"Average resolution time: {s['avg_resolution_hours'] or 'N/A'} hours."
        )

    if s["sample_records_count"] > 0:
        lines.append(
            f"\n_Data transparency note: This query includes {s['live_records_count']} live user submission(s) and {s['sample_records_count']} clearly labeled sample baseline record(s)._"
        )

    return {
        "answer": "\n".join(lines),
        "llm_mode": "deterministic_data_summary (set GEMINI_API_KEY or OPENAI_API_KEY in backend/.env for LLM prose)",
        "grounded_on_live_db": True,
        "supporting_data": facts_context,
    }
