from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from ..models import Complaint, Ward
from .duplicate_service import haversine_meters

BASE_CATEGORY_SEVERITY = {
    "Drainage Problem": 62.0,
    "Pothole": 55.0,
    "Damaged Streetlight": 50.0,
    "Garbage Overflow": 45.0,
}

SAFETY_RISK_KEYWORDS = {
    "hospital": 16,
    "school": 16,
    "accident": 15,
    "exposed wire": 18,
    "electrocution": 20,
    "flooding": 16,
    "waterlogging": 12,
    "highway": 14,
    "main road": 10,
    "ambulance": 15,
    "deep": 10,
    "collapse": 16,
    "dark": 8,
    "children": 12,
    "overflowing": 8,
    "foul": 6,
    "blocked": 8,
}


class BasePriorityModel(ABC):
    """Extensible interface so rule-based scoring can later be swapped or blended with an ML model."""

    @abstractmethod
    def score(
        self,
        db: Session,
        category: str,
        description: str,
        latitude: float,
        longitude: float,
        ward_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        raise NotImplementedError


class RuleBasedPriorityRecommender(BasePriorityModel):
    def score(
        self,
        db: Session,
        category: str,
        description: str,
        latitude: float,
        longitude: float,
        ward_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        base = BASE_CATEGORY_SEVERITY.get(category, 50.0)
        desc_lower = (description or "").lower()

        matched_keywords = []
        risk_boost = 0.0
        for kw, weight in SAFETY_RISK_KEYWORDS.items():
            if kw in desc_lower:
                matched_keywords.append(kw)
                risk_boost += weight
        risk_boost = min(28.0, risk_boost)

        # Nearby active complaint density boost (within 250m)
        open_complaints = db.query(Complaint).filter(Complaint.status.notin_(["Resolved", "Rejected"])).all()
        nearby_open_count = 0
        for c in open_complaints:
            if haversine_meters(latitude, longitude, c.latitude, c.longitude) <= 250.0:
                nearby_open_count += 1
        cluster_boost = min(12.0, nearby_open_count * 3.0)

        # Ward population density sensitivity
        ward_boost = 0.0
        ward_name = None
        if ward_id:
            w = db.query(Ward).filter(Ward.id == ward_id).first()
            if w:
                ward_name = w.name
                if (w.population or 0) >= 60000:
                    ward_boost = 5.0

        total_score = round(min(100.0, base + risk_boost + cluster_boost + ward_boost), 1)

        if total_score >= 82:
            priority = "Critical"
        elif total_score >= 66:
            priority = "High"
        elif total_score >= 48:
            priority = "Medium"
        else:
            priority = "Low"

        return {
            "priority": priority,
            "priority_score": total_score,
            "factors": {
                "scoring_engine": "RuleBasedPriorityRecommender (v1 - extensible ML interface)",
                "category_base_score": base,
                "safety_risk_boost": risk_boost,
                "matched_risk_keywords": matched_keywords,
                "nearby_open_cluster_count": nearby_open_count,
                "cluster_density_boost": cluster_boost,
                "ward_density_boost": ward_boost,
                "ward_name": ward_name,
            },
        }


priority_recommender = RuleBasedPriorityRecommender()
