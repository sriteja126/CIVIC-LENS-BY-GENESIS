import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


def gen_uuid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Municipality(Base):
    __tablename__ = "municipalities"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    name = Column(String(200), unique=True, nullable=False)
    district = Column(String(120), nullable=True)
    state = Column(String(120), nullable=False)
    country = Column(String(120), nullable=False, default="India")
    center_lat = Column(Float, nullable=False)
    center_lng = Column(Float, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Ward(Base):
    __tablename__ = "wards"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    municipality_id = Column(String(36), ForeignKey("municipalities.id", ondelete="CASCADE"), nullable=False)
    ward_number = Column(String(32), nullable=False)
    name = Column(String(160), nullable=False)
    center_lat = Column(Float, nullable=False)
    center_lng = Column(Float, nullable=False)
    boundary_geojson = Column(JSON, nullable=True)
    population = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Department(Base):
    __tablename__ = "departments"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    municipality_id = Column(String(36), ForeignKey("municipalities.id", ondelete="SET NULL"), nullable=True)
    name = Column(String(180), unique=True, nullable=False)
    code = Column(String(40), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    contact_email = Column(String(200), nullable=True)
    sla_hours = Column(Integer, nullable=False, default=72)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class AdministrationPeriod(Base):
    __tablename__ = "administration_periods"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    municipality_id = Column(String(36), ForeignKey("municipalities.id", ondelete="CASCADE"), nullable=False)
    label = Column(String(120), nullable=False)
    term_name = Column(String(220), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=True)
    is_current = Column(Boolean, nullable=False, default=False)
    data_completeness_note = Column(Text, default="Verified municipal record")
    is_sample_data = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class IssueCategory(Base):
    __tablename__ = "issue_categories"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    name = Column(String(120), unique=True, nullable=False)
    slug = Column(String(120), unique=True, nullable=False)
    default_department_code = Column(String(40), nullable=True)
    base_severity_score = Column(Integer, nullable=False, default=50)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Profile(Base):
    __tablename__ = "profiles"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    email = Column(String(255), unique=True, nullable=True, index=True)
    password_hash = Column(String(255), nullable=True)
    full_name = Column(String(180), nullable=False)
    role = Column(String(32), nullable=False, default="citizen")  # citizen | authority | admin
    phone = Column(String(40), unique=True, nullable=False, index=True)
    address = Column(Text, nullable=True)
    municipality_id = Column(String(36), ForeignKey("municipalities.id", ondelete="SET NULL"), nullable=True)
    ward_id = Column(String(36), ForeignKey("wards.id", ondelete="SET NULL"), nullable=True)
    department_id = Column(String(36), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    assigned_district = Column(String(120), nullable=True, index=True)
    assigned_mandal = Column(String(120), nullable=True, index=True)
    designation = Column(String(120), nullable=True)
    employee_id = Column(String(64), unique=True, nullable=True, index=True)
    email_verified = Column(Boolean, nullable=False, default=False)
    email_verified_at = Column(DateTime(timezone=True), nullable=True)
    phone_verified = Column(Boolean, nullable=False, default=False)
    phone_verified_at = Column(DateTime(timezone=True), nullable=True)
    account_status = Column(String(32), nullable=False, default="active")  # pending_approval | active | deactivated
    deactivation_reason = Column(Text, nullable=True)
    deactivated_at = Column(DateTime(timezone=True), nullable=True)
    deactivated_by = Column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    token_version = Column(Integer, nullable=False, default=1)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AuthorityWardAssignment(Base):
    __tablename__ = "authority_ward_assignments"
    __table_args__ = (UniqueConstraint("authority_id", "ward_id", name="uq_authority_ward"),)

    id = Column(String(36), primary_key=True, default=gen_uuid)
    authority_id = Column(String(36), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    municipality_id = Column(String(36), ForeignKey("municipalities.id", ondelete="CASCADE"), nullable=False, index=True)
    ward_id = Column(String(36), ForeignKey("wards.id", ondelete="CASCADE"), nullable=False, index=True)
    is_shared = Column(Boolean, nullable=False, default=False)
    assigned_by = Column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Complaint(Base):
    __tablename__ = "complaints"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    tracking_id = Column(String(40), unique=True, nullable=False, index=True)
    citizen_id = Column(String(36), ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False)
    municipality_id = Column(String(36), ForeignKey("municipalities.id", ondelete="RESTRICT"), nullable=False)
    ward_id = Column(String(36), ForeignKey("wards.id", ondelete="SET NULL"), nullable=True)
    ward_name = Column(String(160), nullable=True)
    district = Column(String(120), nullable=True, index=True)
    mandal = Column(String(120), nullable=True, index=True)
    category = Column(String(80), nullable=False)
    ai_predicted_category = Column(String(80), nullable=True)
    ai_confidence = Column(Float, nullable=True)
    ai_model_mode = Column(String(120), nullable=True)
    user_corrected_category = Column(Boolean, nullable=False, default=False)
    description = Column(Text, nullable=False)
    before_image_url = Column(Text, nullable=True)
    after_image_url = Column(Text, nullable=True)
    image_embedding = Column(JSON, nullable=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    address_label = Column(String(255), nullable=True)
    priority = Column(String(32), nullable=False, default="Medium")
    priority_score = Column(Float, nullable=False, default=50.0)
    priority_factors = Column(JSON, nullable=True)
    status = Column(String(40), nullable=False, default="Submitted")
    assigned_department_id = Column(String(36), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    assigned_officer_id = Column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    administration_period_id = Column(String(36), ForeignKey("administration_periods.id", ondelete="SET NULL"), nullable=True)
    resolved_in_period_id = Column(String(36), ForeignKey("administration_periods.id", ondelete="SET NULL"), nullable=True)
    potential_duplicate_of = Column(String(36), ForeignKey("complaints.id", ondelete="SET NULL"), nullable=True)
    confirmed_duplicate_of = Column(String(36), ForeignKey("complaints.id", ondelete="SET NULL"), nullable=True)
    duplicate_similarity_score = Column(Float, nullable=True)
    sla_deadline_at = Column(DateTime(timezone=True), nullable=True)
    is_escalated = Column(Boolean, nullable=False, default=False)
    escalated_at = Column(DateTime(timezone=True), nullable=True)
    escalated_by = Column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    escalation_reason = Column(Text, nullable=True)
    escalation_count = Column(Integer, nullable=False, default=0)
    is_sample_data = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    status_history = relationship("ComplaintStatusHistory", back_populates="complaint", order_by="ComplaintStatusHistory.created_at")
    verifications = relationship("ResolutionVerification", back_populates="complaint", order_by="ResolutionVerification.created_at.desc()")
    feedback = relationship("ComplaintFeedback", back_populates="complaint", uselist=False)


class ComplaintAssignment(Base):
    __tablename__ = "complaint_assignments"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    complaint_id = Column(String(36), ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False)
    department_id = Column(String(36), ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False)
    assigned_by = Column(String(36), ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False)
    assigned_to = Column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class ComplaintStatusHistory(Base):
    __tablename__ = "complaint_status_history"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    complaint_id = Column(String(36), ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False)
    previous_status = Column(String(40), nullable=True)
    new_status = Column(String(40), nullable=False)
    changed_by = Column(String(36), ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False)
    changed_by_name = Column(String(180), nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    complaint = relationship("Complaint", back_populates="status_history")


class ResolutionVerification(Base):
    __tablename__ = "resolution_verifications"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    complaint_id = Column(String(36), ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False)
    before_image_url = Column(Text, nullable=True)
    after_image_url = Column(Text, nullable=False)
    ai_verdict = Column(String(60), nullable=False)
    ai_confidence = Column(Float, nullable=True)
    visual_change_score = Column(Float, nullable=True)
    ssim_score = Column(Float, nullable=True)
    ai_notes = Column(Text, nullable=True)
    human_confirmed = Column(Boolean, nullable=False, default=False)
    confirmed_by = Column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    confirmed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    complaint = relationship("Complaint", back_populates="verifications")


class ComplaintFeedback(Base):
    __tablename__ = "complaint_feedback"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    complaint_id = Column(String(36), ForeignKey("complaints.id", ondelete="CASCADE"), unique=True, nullable=False)
    citizen_id = Column(String(36), ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False)
    rating = Column(Integer, nullable=False)
    comment = Column(Text, nullable=True)
    issue_resolved_satisfactorily = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    complaint = relationship("Complaint", back_populates="feedback")


class SystemActivityLog(Base):
    __tablename__ = "system_activity_logs"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    actor_id = Column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    actor_email = Column(String(255), nullable=True)
    action = Column(String(120), nullable=False)
    entity_type = Column(String(80), nullable=False)
    entity_id = Column(String(80), nullable=True)
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    user_id = Column(String(36), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(180), nullable=False)
    message = Column(Text, nullable=False)
    type = Column(String(48), nullable=False, default="info")
    entity_type = Column(String(60), nullable=True)
    entity_id = Column(String(80), nullable=True)
    is_read = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class OTPVerification(Base):
    __tablename__ = "otp_verifications"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    user_id = Column(String(36), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    phone = Column(String(40), nullable=False, index=True)
    otp_hash = Column(String(128), nullable=False)
    salt = Column(String(64), nullable=False)
    purpose = Column(String(40), nullable=False, default="authority_verify")
    expires_at = Column(DateTime(timezone=True), nullable=False)
    attempts = Column(Integer, nullable=False, default=0)
    max_attempts = Column(Integer, nullable=False, default=5)
    resend_count = Column(Integer, nullable=False, default=0)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    consumed = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
