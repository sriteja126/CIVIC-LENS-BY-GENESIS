from datetime import datetime, timedelta, timezone
from typing import List, Optional, Set

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import AuthorityWardAssignment, Complaint, Profile

security = HTTPBearer(auto_error=False)


def create_access_token(user: Profile) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": user.id,
        "email": user.email,
        "phone": user.phone,
        "role": user.role,
        "tv": user.token_version or 1,
        "exp": expire,
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    secrets = [settings.JWT_SECRET]
    if settings.SUPABASE_JWT_SECRET:
        secrets.append(settings.SUPABASE_JWT_SECRET)

    last_err = None
    for secret in secrets:
        try:
            options = {"verify_aud": False}
            return jwt.decode(token, secret, algorithms=[settings.JWT_ALGORITHM], options=options)
        except JWTError as exc:
            last_err = exc
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=f"Invalid or expired authentication token: {last_err}",
    )


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db),
) -> Profile:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials required.",
        )

    payload = decode_token(credentials.credentials)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject.")

    user = db.query(Profile).filter(Profile.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User profile not found.")

    # Session revocation check (immediately invalidates old JWTs on deactivation or password change)
    token_tv = payload.get("tv", 1)
    if token_tv != (user.token_version or 1):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked. Please sign in again.",
        )

    if not user.is_active or user.account_status == "deactivated":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact an administrator.",
        )

    return user


def get_current_active_user(current_user: Profile = Depends(get_current_user)) -> Profile:
    """Requires account_status == 'active' (blocks pending_approval authorities from protected features)."""
    if current_user.account_status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Account status is '{current_user.account_status}'. Admin approval and activation required.",
        )
    return current_user


def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db),
) -> Optional[Profile]:
    if not credentials or not credentials.credentials:
        return None
    try:
        return get_current_user(credentials=credentials, db=db)
    except HTTPException:
        return None


def require_roles(*allowed_roles: str):
    def role_checker(current_user: Profile = Depends(get_current_user)) -> Profile:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access restricted to roles: {', '.join(allowed_roles)}.",
            )
        if current_user.account_status != "active":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is pending administrator approval or deactivated.",
            )
        if current_user.role == "authority" and not current_user.phone_verified:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Municipal authority phone verification (OTP) is required before accessing this resource.",
            )
        return current_user

    return role_checker


def get_authority_assigned_ward_ids(db: Session, user: Profile) -> Set[str]:
    """Returns exact ward IDs assigned to a municipal authority via authority_ward_assignments."""
    if user.role != "authority":
        return set()
    rows = (
        db.query(AuthorityWardAssignment.ward_id)
        .filter(AuthorityWardAssignment.authority_id == user.id)
        .all()
    )
    ward_ids = {r[0] for r in rows}
    if not ward_ids and user.ward_id:
        ward_ids.add(user.ward_id)
    return ward_ids


def assert_complaint_in_authority_jurisdiction(db: Session, user: Profile, complaint: Complaint) -> None:
    """Strictly denies (403) any authority attempting to access or mutate a complaint outside their assigned district/mandal or wards."""
    if user.role == "admin":
        return
    if user.role != "authority":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Authority role required.")

    # District & Mandal jurisdiction check (when assigned to a Telangana mandal)
    if user.assigned_mandal:
        officer_mandal = user.assigned_mandal.strip().lower().removesuffix(" mandal").strip()
        comp_mandal = (complaint.mandal or "").strip().lower().removesuffix(" mandal").strip()
        if not comp_mandal or comp_mandal != officer_mandal:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: This complaint is outside your assigned mandal.",
            )
        if user.assigned_district and complaint.district:
            if complaint.district.strip().lower() != user.assigned_district.strip().lower():
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: This complaint is outside your assigned district.",
                )
        return

    assigned_wards = get_authority_assigned_ward_ids(db, user)
    if not assigned_wards:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No wards or mandal are assigned to your municipal authority jurisdiction.",
        )

    if not complaint.ward_id or complaint.ward_id not in assigned_wards:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: This complaint is outside your assigned municipal jurisdiction.",
        )

    if user.municipality_id and complaint.municipality_id != user.municipality_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Cross-municipality complaint access is strictly prohibited.",
        )
