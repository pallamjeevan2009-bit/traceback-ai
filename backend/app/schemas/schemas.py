from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, EmailStr, Field, field_validator


ALLOWED_ROLES = ("user", "admin", "org_manager", "recovery_agent")


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    phone: Optional[str] = Field(default=None, max_length=30)
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)
    role: Literal["user", "admin", "org_manager", "recovery_agent"] = "user"
    organization_id: Optional[str] = None
    organization_name: Optional[str] = None

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info):
        if "password" in info.data and v != info.data["password"]:
            raise ValueError("Passwords do not match")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8, max_length=128)


class VerifyEmailRequest(BaseModel):
    token: str


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    phone: Optional[str] = Field(default=None, max_length=30)
    organization_id: Optional[str] = None


class UserResponse(BaseModel):
    id: str
    full_name: str
    email: str
    phone: Optional[str] = None
    role: str
    organization_id: Optional[str] = None
    email_verified: bool
    is_active: bool
    deletion_requested: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class OrganizationCreate(BaseModel):
    organization_name: str = Field(..., min_length=2, max_length=200)
    organization_type: str = Field(default="university", max_length=80)
    address: str = Field(..., min_length=3, max_length=300)
    city: str = Field(..., min_length=2, max_length=120)
    contact_email: EmailStr


class OrganizationResponse(BaseModel):
    id: str
    organization_name: str
    organization_type: str
    address: str
    city: str
    contact_email: str
    created_at: datetime

    model_config = {"from_attributes": True}


class LostItemCreate(BaseModel):
    item_name: str = Field(..., min_length=2, max_length=200)
    category: str = Field(..., min_length=2, max_length=100)
    description: str = Field(..., min_length=5)
    colour: str = Field(..., min_length=2, max_length=80)
    brand: Optional[str] = Field(default=None, max_length=100)
    distinctive_features: Optional[str] = None
    lost_location: str = Field(..., min_length=2, max_length=255)
    city: str = Field(..., min_length=2, max_length=120)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    lost_at: datetime
    contact_preference: str = Field(default="in_app", max_length=40)
    organization_id: Optional[str] = None


class LostItemUpdate(BaseModel):
    item_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    category: Optional[str] = None
    description: Optional[str] = None
    colour: Optional[str] = None
    brand: Optional[str] = None
    distinctive_features: Optional[str] = None
    lost_location: Optional[str] = None
    city: Optional[str] = None
    status: Optional[str] = None


class FoundItemCreate(BaseModel):
    item_name: str = Field(..., min_length=2, max_length=200)
    category: str = Field(..., min_length=2, max_length=100)
    description: str = Field(..., min_length=5)
    colour: str = Field(..., min_length=2, max_length=80)
    brand: Optional[str] = Field(default=None, max_length=100)
    private_features: str = Field(..., min_length=3)
    public_features: Optional[str] = None
    item_condition: str = Field(default="good", max_length=80)
    found_location: str = Field(..., min_length=2, max_length=255)
    city: str = Field(..., min_length=2, max_length=120)
    storage_location: str = Field(..., min_length=2, max_length=255)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    found_at: datetime
    organization_id: Optional[str] = None


class FoundItemUpdate(BaseModel):
    item_name: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    colour: Optional[str] = None
    brand: Optional[str] = None
    public_features: Optional[str] = None
    item_condition: Optional[str] = None
    storage_location: Optional[str] = None
    status: Optional[str] = None


class VerificationAnswerItem(BaseModel):
    id: str
    answer: str = Field(..., min_length=1)


class VerificationSubmitRequest(BaseModel):
    answers: list[VerificationAnswerItem]


class VerificationReviewRequest(BaseModel):
    decision: Literal["approve", "reject"]
    notes: Optional[str] = None


class RecoveryCreateRequest(BaseModel):
    match_id: str
    handover_location: Optional[str] = None
    scheduled_at: Optional[datetime] = None


class RecoveryStatusUpdateRequest(BaseModel):
    recovery_status: str
    handover_location: Optional[str] = None
    scheduled_at: Optional[datetime] = None
    assigned_agent_id: Optional[str] = None
    note: Optional[str] = None


class RecoveryMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)


class AnalyzeMatchRequest(BaseModel):
    report_type: Literal["lost", "found"]
    report_id: str


class CategoryCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    description: Optional[str] = None
