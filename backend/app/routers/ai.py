from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Complaint, ComplaintStatusHistory, Profile, ResolutionVerification, SystemActivityLog
from ..schemas import (
    ClassifyImageResponse,
    DuplicateCheckRequest,
    PriorityRecommendRequest,
    PriorityRecommendResponse,
)
from ..services.ai_vision import (
    classify_civic_image,
    compare_before_after_images,
    get_ai_model_status,
)
from ..services.auth_service import assert_complaint_in_authority_jurisdiction, get_current_user, require_roles
from ..services.duplicate_service import find_potential_duplicates
from ..services.priority_engine import priority_recommender
from ..services.storage_service import load_image_bytes_from_url, store_image

router = APIRouter(prefix="/api/ai", tags=["AI Services"])


@router.get("/model-status")
def model_status():
    return get_ai_model_status()


@router.post("/classify", response_model=ClassifyImageResponse)
async def classify_image_endpoint(
    file: UploadFile = File(...),
    current_user: Profile = Depends(get_current_user),
):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Uploaded file must be an image (JPEG, PNG, or WebP).")

    file_bytes = await file.read()
    if len(file_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image size exceeds 10 MB limit.")

    try:
        classification = classify_civic_image(file_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    uploaded_url, storage_provider = await store_image(file_bytes, file.filename or "issue.jpg", folder="before")
    classification["uploaded_image_url"] = uploaded_url
    classification["storage_provider"] = storage_provider
    return ClassifyImageResponse(**classification)


@router.post("/check-duplicates")
def check_duplicates_endpoint(
    payload: DuplicateCheckRequest,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(get_current_user),
):
    matches = find_potential_duplicates(
        db=db,
        category=payload.category,
        description=payload.description,
        latitude=payload.latitude,
        longitude=payload.longitude,
        image_embedding=payload.image_embedding,
    )
    return {"matches": matches, "count": len(matches)}


@router.post("/recommend-priority", response_model=PriorityRecommendResponse)
def recommend_priority_endpoint(
    payload: PriorityRecommendRequest,
    db: Session = Depends(get_db),
    current_user: Profile = Depends(get_current_user),
):
    result = priority_recommender.score(
        db=db,
        category=payload.category,
        description=payload.description,
        latitude=payload.latitude,
        longitude=payload.longitude,
        ward_id=payload.ward_id,
    )
    return PriorityRecommendResponse(**result)


@router.post("/verify-resolution/{complaint_id}")
async def verify_resolution_endpoint(
    complaint_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: Profile = Depends(require_roles("authority", "admin")),
):
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    assert_complaint_in_authority_jurisdiction(db, current_user, complaint)

    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Uploaded file must be an image.")

    after_bytes = await file.read()
    after_url, storage_provider = await store_image(after_bytes, file.filename or "after.jpg", folder="after")
    before_bytes = load_image_bytes_from_url(complaint.before_image_url) if complaint.before_image_url else None

    comparison = compare_before_after_images(before_bytes, after_bytes)

    verification = ResolutionVerification(
        complaint_id=complaint.id,
        before_image_url=complaint.before_image_url,
        after_image_url=after_url,
        ai_verdict=comparison["ai_verdict"],
        ai_confidence=comparison["ai_confidence"],
        visual_change_score=comparison["visual_change_score"],
        ssim_score=comparison["ssim_score"],
        ai_notes=comparison["ai_notes"],
        human_confirmed=False,
    )
    complaint.after_image_url = after_url
    db.add(verification)
    db.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            previous_status=complaint.status,
            new_status=complaint.status,
            changed_by=current_user.id,
            changed_by_name=current_user.full_name,
            note=f"After-resolution photograph uploaded by {current_user.full_name}. AI verdict: {comparison['ai_verdict']} (SSIM {comparison['ssim_score']}).",
        )
    )
    db.add(
        SystemActivityLog(
            actor_id=current_user.id,
            actor_email=current_user.email,
            action="AI_RESOLUTION_VERIFICATION_RUN",
            entity_type="complaint",
            entity_id=complaint.id,
            details={"ai_verdict": comparison["ai_verdict"], "ssim_score": comparison["ssim_score"]},
        )
    )
    db.commit()
    db.refresh(verification)

    return {
        "verification_id": verification.id,
        "after_image_url": after_url,
        "storage_provider": storage_provider,
        "human_confirmed": verification.human_confirmed,
        **comparison,
    }
