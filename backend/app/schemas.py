from datetime import date, datetime
import re
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def normalize_phone_number(raw: str) -> str:
    """Validates and normalizes an Indian 10-digit mobile number (starting with 6-9, optional +91 or 91)."""
    if not raw or not raw.strip():
        raise ValueError("Please enter a valid 10-digit Indian mobile number.")
    stripped = raw.strip()
    if re.search(r"[^\d+\s\-().]", stripped):
        raise ValueError("Phone number contains invalid characters. Enter digits only (optional +91 prefix).")
    cleaned = re.sub(r"[\s\-().]", "", stripped)
    if cleaned.startswith("+91"):
        digits = cleaned[3:]
    elif cleaned.startswith("91") and len(cleaned) == 12:
        digits = cleaned[2:]
    else:
        digits = cleaned
    if not re.fullmatch(r"[6-9]\d{9}", digits):
        raise ValueError(
            "Invalid Indian mobile number. Must be exactly 10 digits starting with 6, 7, 8, or 9 (optional +91 or 91 prefix)."
        )
    return f"+91{digits}"


class RegisterRequest(BaseModel):
    phone: str = Field(min_length=7, max_length=30)
    email: Optional[EmailStr] = None
    password: str = Field(min_length=6)
    full_name: str = Field(min_length=2, max_length=150)
    ward_id: Optional[str] = None
    ward_name: Optional[str] = None
    address: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    @field_validator("email", mode="before")
    @classmethod
    def empty_email_to_none(cls, v):
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        return v.strip().lower()

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        return normalize_phone_number(v)


class LoginRequest(BaseModel):
    identifier: Optional[str] = None
    email: Optional[str] = None
    password: str


class UserOut(BaseModel):
    id: str
    email: Optional[str] = None
    full_name: str
    role: str
    phone: str
    address: Optional[str] = None
    designation: Optional[str] = None
    employee_id: Optional[str] = None
    email_verified: bool = False
    email_verified_at: Optional[datetime] = None
    municipality_id: Optional[str] = None
    ward_id: Optional[str] = None
    department_id: Optional[str] = None
    assigned_district: Optional[str] = None
    assigned_mandal: Optional[str] = None
    phone_verified: bool = False
    phone_verified_at: Optional[datetime] = None
    account_status: str = "active"
    deactivation_reason: Optional[str] = None
    deactivated_at: Optional[datetime] = None
    last_login_at: Optional[datetime] = None
    is_active: bool = True
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    email: Optional[EmailStr] = None
    address: Optional[str] = None

    @field_validator("email", mode="before")
    @classmethod
    def empty_email_to_none(cls, v):
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        return v.strip().lower()


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=6)


class SendOTPRequest(BaseModel):
    phone: Optional[str] = None
    purpose: str = "authority_verify"


class VerifyOTPRequest(BaseModel):
    otp_code: str = Field(min_length=6, max_length=6)
    purpose: str = "authority_verify"


class AuthoritySelfRegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=30)
    employee_id: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=6)
    municipality_id: str
    department_id: Optional[str] = None
    designation: Optional[str] = None

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        return normalize_phone_number(v)


class EscalateComplaintRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=500)


class AdminRegisterAuthorityRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    phone: str = Field(min_length=7, max_length=30)
    email: Optional[EmailStr] = None
    password: str = Field(min_length=6)
    municipality_id: Optional[str] = None
    ward_ids: List[str] = Field(default_factory=list)
    assigned_district: Optional[str] = None
    assigned_mandal: Optional[str] = None
    department_id: Optional[str] = None
    designation: Optional[str] = None
    employee_id: Optional[str] = None
    allow_shared_wards: bool = False
    approve_immediately: bool = False

    @field_validator("email", mode="before")
    @classmethod
    def empty_email_to_none(cls, v):
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        return v.strip().lower()

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        return normalize_phone_number(v)


class AdminUpdateAuthorityJurisdictionRequest(BaseModel):
    municipality_id: Optional[str] = None
    ward_ids: List[str] = Field(default_factory=list)
    assigned_district: Optional[str] = None
    assigned_mandal: Optional[str] = None
    department_id: Optional[str] = None
    designation: Optional[str] = None
    allow_shared_wards: bool = False


class AdminUserStatusRequest(BaseModel):
    action: str  # activate | deactivate | approve
    reason: Optional[str] = None
    confirm_self: bool = False


class AdminMunicipalityCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    district: Optional[str] = None
    state: str = Field(min_length=2, max_length=120)
    country: str = "India"
    center_lat: float = 12.9716
    center_lng: float = 77.5946


class AdminWardCreateRequest(BaseModel):
    municipality_id: str
    ward_number: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=2, max_length=160)
    center_lat: float
    center_lng: float
    population: Optional[int] = None


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    auth_provider: str
    user: UserOut


class ClassifyImageResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    predicted_category: str
    confidence: float
    all_scores: Dict[str, float]
    model_mode: str
    is_production_model: bool
    model_notice: str
    image_embedding: List[float]
    uploaded_image_url: Optional[str] = None
    storage_provider: Optional[str] = None


class DuplicateCheckRequest(BaseModel):
    category: str
    description: str
    latitude: float
    longitude: float
    image_embedding: Optional[List[float]] = None


class DuplicateCandidate(BaseModel):
    complaint_id: str
    tracking_id: str
    category: str
    description: str
    status: str
    ward_name: Optional[str] = None
    distance_meters: float
    text_similarity: float
    image_similarity: float
    combined_score: float
    created_at: datetime


class PriorityRecommendRequest(BaseModel):
    category: str
    description: str
    latitude: float
    longitude: float
    ward_id: Optional[str] = None


class PriorityRecommendResponse(BaseModel):
    priority: str
    priority_score: float
    factors: Dict[str, Any]


class ComplaintCreateRequest(BaseModel):
    category: str
    ai_predicted_category: Optional[str] = None
    ai_confidence: Optional[float] = None
    ai_model_mode: Optional[str] = None
    user_corrected_category: bool = False
    description: str = Field(min_length=10)
    before_image_url: Optional[str] = None
    image_embedding: Optional[List[float]] = None
    latitude: float
    longitude: float
    address_label: Optional[str] = None
    ward_id: Optional[str] = None
    district: Optional[str] = None
    mandal: Optional[str] = None
    potential_duplicate_of: Optional[str] = None
    duplicate_similarity_score: Optional[float] = None


class StatusUpdateRequest(BaseModel):
    status: str
    note: Optional[str] = None


class AssignDepartmentRequest(BaseModel):
    department_id: str
    assigned_to: Optional[str] = None
    notes: Optional[str] = None


class ConfirmDuplicateRequest(BaseModel):
    duplicate_of_id: Optional[str] = None
    note: Optional[str] = None


class ResolveComplaintRequest(BaseModel):
    after_image_url: str
    human_confirmed: bool
    note: Optional[str] = None


class FeedbackCreateRequest(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: Optional[str] = None
    issue_resolved_satisfactorily: bool = True


class AssistantQueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=600)
    ward_id: Optional[str] = None
    category: Optional[str] = None
    period_id: Optional[str] = None


class AdminUserUpdateRequest(BaseModel):
    role: Optional[str] = None
    department_id: Optional[str] = None
    ward_id: Optional[str] = None
    designation: Optional[str] = None
    is_active: Optional[bool] = None
    reason: Optional[str] = None


class DepartmentCreateRequest(BaseModel):
    name: str
    code: str
    description: Optional[str] = None
    contact_email: Optional[str] = None
    sla_hours: int = 72


class CategoryCreateRequest(BaseModel):
    name: str
    slug: str
    default_department_code: Optional[str] = None
    base_severity_score: int = 50
    description: Optional[str] = None


class PeriodCreateRequest(BaseModel):
    label: str
    term_name: str
    start_date: date
    end_date: Optional[date] = None
    is_current: bool = False
    data_completeness_note: Optional[str] = "Municipal record"
    is_sample_data: bool = False
