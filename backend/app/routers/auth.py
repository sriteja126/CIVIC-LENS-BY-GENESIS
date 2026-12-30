import re
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db, hash_password, verify_password
from ..models import (
    AuthorityWardAssignment,
    Complaint,
    Department,
    Municipality,
    Profile,
    SystemActivityLog,
    Ward,
)
from ..schemas import (
    AuthResponse,
    AuthoritySelfRegisterRequest,
    ChangePasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    SendOTPRequest,
    UserOut,
    VerifyOTPRequest,
    normalize_phone_number,
)
from ..services.auth_service import create_access_token, get_current_user
from ..services.location_service import ensure_manual_ward
from ..services.notification_service import create_notification
from ..services.otp_service import (
    issue_email_otp,
    issue_phone_otp,
    verify_email_otp,
    verify_phone_otp,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _find_user_by_phone(db: Session, normalized_phone: str) -> Profile | None:
    user = db.query(Profile).filter(Profile.phone == normalized_phone).first()
    if user:
        return user
    digits_only = re.sub(r"\D", "", normalized_phone)
    if len(digits_only) >= 7:
        tail = digits_only[-10:] if len(digits_only) >= 10 else digits_only
        for candidate in db.query(Profile).all():
            cand_digits = re.sub(r"\D", "", candidate.phone or "")
            if cand_digits and (cand_digits == digits_only or cand_digits.endswith(tail)):
                return candidate
    return None


def serialize_profile_details(user: Profile, db: Session) -> dict:
    base = UserOut.model_validate(user).model_dump()
    muni = db.query(Municipality).filter(Municipality.id == user.municipality_id).first() if user.municipality_id else None
    ward = db.query(Ward).filter(Ward.id == user.ward_id).first() if user.ward_id else None
    dept = db.query(Department).filter(Department.id == user.department_id).first() if user.department_id else None

    base["municipality_name"] = muni.name if muni else None
    base["municipality_district"] = muni.district if muni else None
    base["municipality_state"] = muni.state if muni else None
    base["ward_name"] = ward.name if ward else None
    base["ward_number"] = ward.ward_number if ward else None
    base["department_name"] = dept.name if dept else None

    # Assigned wards for authority role
    assigned_wards = []
    if user.role == "authority":
        rows = (
            db.query(AuthorityWardAssignment, Ward)
            .join(Ward, AuthorityWardAssignment.ward_id == Ward.id)
            .filter(AuthorityWardAssignment.authority_id == user.id)
            .all()
        )
        for awa, w in rows:
            assigned_wards.append(
                {
                    "id": w.id,
                    "ward_number": w.ward_number,
                    "name": w.name,
                    "municipality_id": w.municipality_id,
                    "is_shared": awa.is_shared,
                }
            )
    base["assigned_wards"] = assigned_wards

    # Citizen summary counts
    if user.role == "citizen":
        total_submitted = db.query(Complaint).filter(Complaint.citizen_id == user.id).count()
        total_resolved = (
            db.query(Complaint)
            .filter(Complaint.citizen_id == user.id, Complaint.status == "Resolved")
            .count()
        )
        base["stats"] = {
            "total_submitted": total_submitted,
            "total_resolved": total_resolved,
        }
    return base


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if _find_user_by_phone(db, payload.phone):
        raise HTTPException(status_code=400, detail="An account with this phone number already exists.")

    if payload.email:
        existing_email = db.query(Profile).filter(Profile.email == payload.email.lower()).first()
        if existing_email:
            raise HTTPException(status_code=400, detail="An account with this email already exists.")

    ward_id = payload.ward_id
    municipality_id = None
    if ward_id:
        ward = db.query(Ward).filter(Ward.id == ward_id).first()
        if ward:
            municipality_id = ward.municipality_id
        else:
            ward_id = None

    if not ward_id and payload.ward_name:
        ward = ensure_manual_ward(db, payload.ward_name, payload.latitude, payload.longitude)
        if ward:
            ward_id = ward.id
            municipality_id = ward.municipality_id

    if not municipality_id:
        muni = db.query(Municipality).first()
        municipality_id = muni.id if muni else None

    # Strictly enforce citizen role regardless of any client manipulation
    user = Profile(
        email=payload.email.lower() if payload.email else None,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role="citizen",
        phone=payload.phone,
        phone_verified=False,
        account_status="active",
        address=payload.address.strip() if payload.address else None,
        municipality_id=municipality_id,
        ward_id=ward_id,
        is_active=True,
        token_version=1,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()
    db.add(
        SystemActivityLog(
            actor_id=user.id,
            actor_email=user.email or user.phone,
            action="USER_REGISTERED",
            entity_type="profile",
            entity_id=user.id,
            details={"role": "citizen", "phone": user.phone, "ward_id": ward_id},
        )
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(user)
    return AuthResponse(access_token=token, auth_provider="civiclens_jwt", user=UserOut.model_validate(user))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    raw_identifier = (payload.identifier or payload.email or "").strip()
    if not raw_identifier:
        raise HTTPException(status_code=400, detail="Please enter your phone number or email address.")

    user = None
    if "@" in raw_identifier:
        user = db.query(Profile).filter(Profile.email == raw_identifier.lower()).first()
    else:
        try:
            norm_phone = normalize_phone_number(raw_identifier)
            user = _find_user_by_phone(db, norm_phone)
        except ValueError:
            user = None

    if not user or not verify_password(payload.password, user.password_hash or ""):
        raise HTTPException(status_code=401, detail="Invalid phone/email or password.")
    if not user.is_active or user.account_status == "deactivated":
        reason_suffix = f" Reason: {user.deactivation_reason}" if user.deactivation_reason else ""
        raise HTTPException(
            status_code=403,
            detail=f"This account has been deactivated by an administrator.{reason_suffix}",
        )

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)

    token = create_access_token(user)
    return AuthResponse(access_token=token, auth_provider="civiclens_jwt", user=UserOut.model_validate(user))


@router.get("/me")
def get_me(current_user: Profile = Depends(get_current_user), db: Session = Depends(get_db)):
    return serialize_profile_details(current_user, db)


@router.patch("/profile")
def update_own_profile(
    payload: ProfileUpdateRequest,
    current_user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Allows editing ONLY permitted personal fields. Protected fields (role, wards, municipality, status, phone) are ignored/blocked."""
    if payload.email is not None and payload.email != current_user.email:
        existing = (
            db.query(Profile)
            .filter(Profile.email == payload.email.lower(), Profile.id != current_user.id)
            .first()
        )
        if existing:
            raise HTTPException(status_code=400, detail="Email address is already linked to another account.")
        current_user.email = payload.email.lower()
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.address is not None:
        current_user.address = payload.address.strip() or None

    db.add(
        SystemActivityLog(
            actor_id=current_user.id,
            actor_email=current_user.email or current_user.phone,
            action="PROFILE_SELF_UPDATED",
            entity_type="profile",
            entity_id=current_user.id,
            details={"fields": [k for k in ("full_name", "email", "address") if getattr(payload, k) is not None]},
        )
    )
    db.commit()
    db.refresh(current_user)
    return serialize_profile_details(current_user, db)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash or ""):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")

    current_user.password_hash = hash_password(payload.new_password)
    current_user.token_version = (current_user.token_version or 1) + 1
    db.add(
        SystemActivityLog(
            actor_id=current_user.id,
            actor_email=current_user.email or current_user.phone,
            action="PASSWORD_CHANGED",
            entity_type="profile",
            entity_id=current_user.id,
            details={"session_rotated": True},
        )
    )
    db.commit()
    db.refresh(current_user)

    new_token = create_access_token(current_user)
    return {"message": "Password changed successfully.", "access_token": new_token}


@router.post("/otp/send")
def send_otp_endpoint(
    payload: SendOTPRequest,
    current_user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_phone = current_user.phone
    if payload.purpose == "phone_change" and payload.phone:
        target_phone = normalize_phone_number(payload.phone)
        existing = (
            db.query(Profile)
            .filter(Profile.phone == target_phone, Profile.id != current_user.id)
            .first()
        )
        if existing:
            raise HTTPException(status_code=400, detail="Phone number is already registered to another account.")
    return issue_phone_otp(db, current_user, target_phone, purpose=payload.purpose)


@router.post("/otp/verify")
def verify_otp_endpoint(
    payload: VerifyOTPRequest,
    current_user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_phone_otp(db, current_user, payload.otp_code, purpose=payload.purpose)
    db.add(
        SystemActivityLog(
            actor_id=current_user.id,
            actor_email=current_user.email or current_user.phone,
            action="PHONE_OTP_VERIFIED",
            entity_type="profile",
            entity_id=current_user.id,
            details={"phone": current_user.phone, "purpose": payload.purpose},
        )
    )
    create_notification(
        db,
        current_user.id,
        "Phone Number Verified",
        f"Your mobile number {current_user.phone} has been verified via OTP.",
        notif_type="success",
        entity_type="profile",
        entity_id=current_user.id,
    )
    db.commit()
    db.refresh(current_user)
    return {
        "message": "Phone number verified successfully.",
        "user": serialize_profile_details(current_user, db),
    }


@router.post("/register-authority", status_code=status.HTTP_201_CREATED)
def register_authority_self(payload: AuthoritySelfRegisterRequest, db: Session = Depends(get_db)):
    if _find_user_by_phone(db, payload.phone):
        raise HTTPException(status_code=400, detail="An account with this phone number already exists.")
    if db.query(Profile).filter(Profile.email == payload.email.lower()).first():
        raise HTTPException(status_code=400, detail="An account with this email address already exists.")
    if db.query(Profile).filter(Profile.employee_id == payload.employee_id.strip()).first():
        raise HTTPException(status_code=400, detail="An account with this Employee ID already exists.")

    muni = db.query(Municipality).filter(Municipality.id == payload.municipality_id).first()
    if not muni:
        raise HTTPException(status_code=404, detail="Selected municipality not found.")

    user = Profile(
        full_name=payload.full_name.strip(),
        email=payload.email.lower(),
        phone=payload.phone,
        employee_id=payload.employee_id.strip(),
        password_hash=hash_password(payload.password),
        role="authority",
        designation=(payload.designation or "Municipal Officer").strip(),
        municipality_id=muni.id,
        department_id=payload.department_id or None,
        email_verified=False,
        phone_verified=False,
        account_status="pending_approval",
        is_active=True,
        token_version=1,
    )
    db.add(user)
    db.flush()

    db.add(
        SystemActivityLog(
            actor_id=user.id,
            actor_email=user.email,
            action="AUTHORITY_SELF_REGISTERED",
            entity_type="profile",
            entity_id=user.id,
            details={"employee_id": user.employee_id, "municipality_id": muni.id},
        )
    )
    db.commit()
    db.refresh(user)

    otp_info = issue_email_otp(db, user, user.email, purpose="email_verify")
    token = create_access_token(user)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": serialize_profile_details(user, db),
        "email_otp": otp_info,
    }


@router.post("/email-otp/send")
def send_email_otp_endpoint(
    current_user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not current_user.email:
        raise HTTPException(status_code=400, detail="No email address is registered on this account.")
    return issue_email_otp(db, current_user, current_user.email, purpose="email_verify")


@router.post("/email-otp/verify")
def verify_email_otp_endpoint(
    payload: VerifyOTPRequest,
    current_user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_email_otp(db, current_user, payload.otp_code, purpose="email_verify")
    db.add(
        SystemActivityLog(
            actor_id=current_user.id,
            actor_email=current_user.email or current_user.phone,
            action="EMAIL_OTP_VERIFIED",
            entity_type="profile",
            entity_id=current_user.id,
            details={"email": current_user.email},
        )
    )
    create_notification(
        db,
        current_user.id,
        "Email Verified — Pending Super Admin Approval",
        f"Your email {current_user.email} is verified. A Super Admin will review and approve your municipal dashboard access.",
        notif_type="info",
        entity_type="profile",
        entity_id=current_user.id,
    )
    db.commit()
    db.refresh(current_user)
    return {
        "message": "Email verified successfully. Awaiting Super Admin approval for dashboard access.",
        "user": serialize_profile_details(current_user, db),
    }


@router.get("/demo-accounts")
def get_demo_accounts():
    """Returns built-in demonstration accounts for hackathon testing across all 3 RBAC roles."""
    return {
        "accounts": [
            {"role": "citizen", "email": "citizen@civiclens.org", "phone": "+91-98450-11223", "password": "Citizen@123", "label": "Citizen Demo (Aarav Nair)"},
            {"role": "authority", "email": "authority@civiclens.org", "phone": "+91-98450-44556", "password": "Authority@123", "label": "Municipal Authority Demo (Meera Deshmukh)"},
            {"role": "admin", "email": "admin@civiclens.org", "phone": "+91-98450-77889", "password": "Admin@123", "label": "Administrator Demo (Dr. Vikram Rao)"},
        ]
    }
