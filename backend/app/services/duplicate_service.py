import math
from typing import Any, Dict, List, Optional

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.orm import Session

from ..models import Complaint


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _cosine_vec(v1: Optional[List[float]], v2: Optional[List[float]]) -> float:
    if not v1 or not v2 or len(v1) != len(v2):
        return 0.0
    a = np.array(v1, dtype=np.float32)
    b = np.array(v2, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom <= 1e-8:
        return 0.0
    return max(0.0, min(1.0, float(np.dot(a, b) / denom)))


def find_potential_duplicates(
    db: Session,
    category: str,
    description: str,
    latitude: float,
    longitude: float,
    image_embedding: Optional[List[float]] = None,
    max_distance_meters: float = 500.0,
    exclude_complaint_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Finds active/open complaints near the submitted GPS coordinates and ranks them using:
    - GPS proximity (Haversine distance)
    - Category match
    - TF-IDF cosine similarity of descriptions
    - Cosine similarity of OpenCV image embeddings
    """
    candidates_q = db.query(Complaint).filter(Complaint.status.notin_(["Resolved", "Rejected"]))
    if exclude_complaint_id:
        candidates_q = candidates_q.filter(Complaint.id != exclude_complaint_id)

    active_complaints = candidates_q.all()
    nearby = []
    for c in active_complaints:
        dist = haversine_meters(latitude, longitude, c.latitude, c.longitude)
        if dist <= max_distance_meters:
            nearby.append((c, dist))

    if not nearby:
        return []

    corpus = [description or ""] + [c.description or "" for c, _ in nearby]
    try:
        vectorizer = TfidfVectorizer(stop_words="english")
        tfidf = vectorizer.fit_transform(corpus)
        text_sims = cosine_similarity(tfidf[0:1], tfidf[1:]).flatten()
    except Exception:
        text_sims = np.zeros(len(nearby), dtype=np.float32)

    results = []
    for idx, (c, dist) in enumerate(nearby):
        gps_score = max(0.0, 1.0 - (dist / max_distance_meters))
        cat_score = 1.0 if c.category == category else 0.0
        text_sim = float(text_sims[idx])
        img_sim = _cosine_vec(image_embedding, c.image_embedding)

        # Weighted fusion
        if image_embedding and c.image_embedding:
            combined = 0.35 * gps_score + 0.25 * cat_score + 0.20 * text_sim + 0.20 * img_sim
        else:
            combined = 0.45 * gps_score + 0.30 * cat_score + 0.25 * text_sim

        if combined >= 0.42 or (cat_score == 1.0 and dist <= 150.0):
            results.append(
                {
                    "complaint_id": c.id,
                    "tracking_id": c.tracking_id,
                    "category": c.category,
                    "description": c.description,
                    "status": c.status,
                    "ward_name": c.ward_name,
                    "distance_meters": round(dist, 1),
                    "text_similarity": round(text_sim, 3),
                    "image_similarity": round(img_sim, 3),
                    "combined_score": round(min(1.0, combined), 3),
                    "created_at": c.created_at,
                }
            )

    results.sort(key=lambda x: x["combined_score"], reverse=True)
    return results[:5]
