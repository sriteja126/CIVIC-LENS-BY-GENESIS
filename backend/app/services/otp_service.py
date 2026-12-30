import hashlib
import hmac
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any, Dict

import httpx
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from ..config import settings
from ..models import OTPVerification, Profile


def _hash_otp(otp_code: str, salt: str) -> str:
    payload = f"{salt}:{otp_code}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _send_via_twilio(phone: str, otp_code: str) -> bool:
    if not (settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN and settings.TWILIO_FROM_NUMBER):
        raise HTTPException(
            status_code=503,
            detail="Twilio OTP provider is selected but credentials are not configured in backend/.env.",
        )
    # Ensure E.164 format for Twilio SMS delivery to registered phone number
    to_number = phone.strip()
    if not to_number.startswith("+"):
        digits = "".join(ch for ch in to_number if ch.isdigit())
        to_number = f"+91{digits}" if len(digits) == 10 else f"+{digits}"

    url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json"
    body = f"Your CivicLens verification OTP is {otp_code}. It expires in {settings.OTP_EXPIRE_MINUTES} minutes."
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(
                url,
                data={"From": settings.TWILIO_FROM_NUMBER, "To": to_number, "Body": body},
                auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
            )
            if resp.status_code >= 400:
                raise HTTPException(status_code=502, detail=f"SMS provider rejected OTP dispatch ({resp.status_code}).")
        return True
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Unable to send OTP via SMS provider: {exc}") from exc


def issue_phone_otp(db: Session, user: Profile, phone: str, purpose: str = "authority_verify") -> Dict[str, Any]:
    """
    Generates a cryptographically random 6-digit OTP, stores ONLY its salted SHA-256 hash,
    and enforces resend cooldown + max resend limits.
    """
    now = datetime.now(timezone.utc)
    recent_window = now - timedelta(hours=1)

    recent_otps = (
        db.query(OTPVerification)
        .filter(
            OTPVerification.user_id == user.id,
            OTPVerification.purpose == purpose,
            OTPVerification.created_at >= recent_window,
        )
        .order_by(OTPVerification.created_at.desc())
        .all()
    )

    if recent_otps:
        latest = recent_otps[0]
        latest_ts = latest.created_at if latest.created_at.tzinfo else latest.created_at.replace(tzinfo=timezone.utc)
        elapsed = (now - latest_ts).total_seconds()
        if elapsed < settings.OTP_RESEND_COOLDOWN_SECONDS:
            wait = int(settings.OTP_RESEND_COOLDOWN_SECONDS - elapsed)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Please wait {wait} seconds before requesting another OTP.",
            )
        if len(recent_otps) >= settings.OTP_MAX_RESENDS + 1:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Maximum OTP resend limit reached for this hour. Please try again later.",
            )

    # Invalidate any prior unconsumed OTPs for same user & purpose
    for old in recent_otps:
        if not old.consumed:
            old.consumed = True

    otp_code = f"{secrets.randbelow(900000) + 100000}"
    salt = secrets.token_hex(16)
    otp_hash = _hash_otp(otp_code, salt)
    expires_at = now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES)

    provider_used = "dev_only_console"
    if settings.OTP_PROVIDER == "twilio":
        _send_via_twilio(phone, otp_code)
        provider_used = "twilio_sms"
    else:
        print(f"[CivicLens DEV-ONLY OTP] phone={phone} purpose={purpose} otp={otp_code} expires={expires_at.isoformat()}")

    record = OTPVerification(
        user_id=user.id,
        phone=phone,
        otp_hash=otp_hash,
        salt=salt,
        purpose=purpose,
        expires_at=expires_at,
        attempts=0,
        max_attempts=settings.OTP_MAX_ATTEMPTS,
        resend_count=len(recent_otps),
        consumed=False,
    )
    db.add(record)
    db.commit()

    response: Dict[str, Any] = {
        "message": (
            f"OTP sent via SMS to your registered phone number {phone}."
            if provider_used == "twilio_sms"
            else f"Development-only OTP generated for {phone}. To receive real SMS on your phone, set OTP_PROVIDER=twilio and Twilio credentials in backend/.env."
        ),
        "phone": phone,
        "provider": provider_used,
        "expires_in_seconds": settings.OTP_EXPIRE_MINUTES * 60,
        "cooldown_seconds": settings.OTP_RESEND_COOLDOWN_SECONDS,
        "is_development_mode": provider_used != "twilio_sms",
    }
    if settings.is_dev_otp_exposure_allowed:
        response["dev_otp_preview"] = otp_code
    return response


def verify_phone_otp(db: Session, user: Profile, otp_code: str, purpose: str = "authority_verify") -> OTPVerification:
    now = datetime.now(timezone.utc)
    record = (
        db.query(OTPVerification)
        .filter(
            OTPVerification.user_id == user.id,
            OTPVerification.purpose == purpose,
            OTPVerification.consumed.is_(False),
        )
        .order_by(OTPVerification.created_at.desc())
        .first()
    )
    if not record:
        raise HTTPException(status_code=400, detail="No active OTP found. Please request a new verification code.")

    exp = record.expires_at if record.expires_at.tzinfo else record.expires_at.replace(tzinfo=timezone.utc)
    if now > exp:
        record.consumed = True
        db.commit()
        raise HTTPException(status_code=400, detail="OTP has expired. Please request a new code.")

    if record.attempts >= record.max_attempts:
        record.consumed = True
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Maximum OTP verification attempts exceeded. Please request a new code.",
        )

    record.attempts += 1
    expected_hash = _hash_otp(otp_code.strip(), record.salt)
    if not hmac.compare_digest(expected_hash, record.otp_hash):
        remaining = max(0, record.max_attempts - record.attempts)
        if remaining == 0:
            record.consumed = True
        db.commit()
        raise HTTPException(
            status_code=400,
            detail=f"Invalid OTP code. {remaining} attempt(s) remaining.",
        )

    record.verified_at = now
    record.consumed = True
    user.phone = record.phone
    user.phone_verified = True
    user.phone_verified_at = now
    db.commit()
    return record


def _send_email_via_smtp(to_email: str, otp_code: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = "CivicLens Municipal Account Verification OTP"
    msg["From"] = settings.SMTP_FROM_EMAIL
    msg["To"] = to_email
    msg.set_content(
        f"Your CivicLens 6-digit email verification OTP is: {otp_code}\n\n"
        f"This code expires in {settings.OTP_EXPIRE_MINUTES} minutes.\n"
        "If you did not request this code, please ignore this email."
    )
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.send_message(msg)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Unable to send OTP email via SMTP: {exc}") from exc


def issue_email_otp(db: Session, user: Profile, email_addr: str, purpose: str = "email_verify") -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    recent_window = now - timedelta(hours=1)
    recent_otps = (
        db.query(OTPVerification)
        .filter(
            OTPVerification.user_id == user.id,
            OTPVerification.purpose == purpose,
            OTPVerification.created_at >= recent_window,
        )
        .order_by(OTPVerification.created_at.desc())
        .all()
    )

    if recent_otps:
        latest = recent_otps[0]
        latest_ts = latest.created_at if latest.created_at.tzinfo else latest.created_at.replace(tzinfo=timezone.utc)
        elapsed = (now - latest_ts).total_seconds()
        if elapsed < settings.OTP_RESEND_COOLDOWN_SECONDS:
            wait = int(settings.OTP_RESEND_COOLDOWN_SECONDS - elapsed)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Please wait {wait} seconds before resending the email OTP.",
            )
        if len(recent_otps) >= settings.OTP_MAX_RESENDS + 1:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Maximum email OTP resend limit reached for this hour.",
            )

    for old in recent_otps:
        if not old.consumed:
            old.consumed = True

    otp_code = f"{secrets.randbelow(900000) + 100000}"
    salt = secrets.token_hex(16)
    otp_hash = _hash_otp(otp_code, salt)
    expires_at = now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES)

    provider_used = "dev_only_console"
    if settings.smtp_enabled:
        _send_email_via_smtp(email_addr, otp_code)
        provider_used = "smtp_email"
    else:
        print(f"[CivicLens DEV-ONLY EMAIL OTP] email={email_addr} otp={otp_code} expires={expires_at.isoformat()}")

    record = OTPVerification(
        user_id=user.id,
        phone=email_addr,
        otp_hash=otp_hash,
        salt=salt,
        purpose=purpose,
        expires_at=expires_at,
        attempts=0,
        max_attempts=settings.OTP_MAX_ATTEMPTS,
        resend_count=len(recent_otps),
        consumed=False,
    )
    db.add(record)
    db.commit()

    response: Dict[str, Any] = {
        "message": (
            f"6-digit OTP sent to {email_addr}. Valid for {settings.OTP_EXPIRE_MINUTES} minutes."
            if provider_used == "smtp_email"
            else f"Development-only Email OTP generated for {email_addr} (configure SMTP_HOST & SMTP_FROM_EMAIL in backend/.env for live email delivery)."
        ),
        "email": email_addr,
        "provider": provider_used,
        "expires_in_seconds": settings.OTP_EXPIRE_MINUTES * 60,
        "cooldown_seconds": settings.OTP_RESEND_COOLDOWN_SECONDS,
        "is_development_mode": provider_used != "smtp_email",
    }
    if settings.ENVIRONMENT.lower() == "development" and settings.DEV_EXPOSE_OTP and provider_used != "smtp_email":
        response["dev_otp_preview"] = otp_code
    return response


def verify_email_otp(db: Session, user: Profile, otp_code: str, purpose: str = "email_verify") -> OTPVerification:
    now = datetime.now(timezone.utc)
    record = (
        db.query(OTPVerification)
        .filter(
            OTPVerification.user_id == user.id,
            OTPVerification.purpose == purpose,
            OTPVerification.consumed.is_(False),
        )
        .order_by(OTPVerification.created_at.desc())
        .first()
    )
    if not record:
        raise HTTPException(status_code=400, detail="No active email OTP found. Please request a new code.")

    exp = record.expires_at if record.expires_at.tzinfo else record.expires_at.replace(tzinfo=timezone.utc)
    if now > exp:
        record.consumed = True
        db.commit()
        raise HTTPException(status_code=400, detail="Email OTP has expired (5-minute limit). Please resend.")

    if record.attempts >= record.max_attempts:
        record.consumed = True
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Maximum OTP verification attempts exceeded. Please request a new code.",
        )

    record.attempts += 1
    expected_hash = _hash_otp(otp_code.strip(), record.salt)
    if not hmac.compare_digest(expected_hash, record.otp_hash):
        remaining = max(0, record.max_attempts - record.attempts)
        if remaining == 0:
            record.consumed = True
        db.commit()
        raise HTTPException(status_code=400, detail=f"Invalid email OTP code. {remaining} attempt(s) remaining.")

    record.verified_at = now
    record.consumed = True
    user.email_verified = True
    user.email_verified_at = now
    db.commit()
    return record
