"""Pydantic v2 schemas for request/response validation.

Schemas are separated into:
- *Create  — used in POST/PUT request bodies
- *Response — full object returned to authenticated callers
- *Public   — citizen-facing simplified view (no internal fields)
- *List     — lightweight list item

Generic PaginatedResponse[T] wraps any list response with total/page metadata.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

T = TypeVar("T")

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated list response.

    Attributes:
        items: The items on the current page.
        total: Total number of items across all pages.
        page: Current page number (1-based).
        page_size: Number of items per page.
        pages: Total number of pages.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    items: list[T]
    total: int
    page: int = 1
    page_size: int = 20
    pages: int = 1


# ---------------------------------------------------------------------------
# Municipality
# ---------------------------------------------------------------------------


class MunicipalityCreate(BaseModel):
    """Request body for creating a municipality."""

    name: str = Field(..., min_length=2, max_length=200)
    name_en: str = Field(..., min_length=2, max_length=200)
    name_sv: str = Field(..., min_length=2, max_length=200)
    country_code: str = Field(default="FI", min_length=2, max_length=2)
    population: int | None = Field(default=None, ge=0)
    contact_email: str | None = None
    website: str | None = None
    complaint_portal_url: str | None = None
    data_protection_officer: str | None = None
    ai_register_url: str | None = None


class MunicipalityUpdate(BaseModel):
    """Request body for updating a municipality (all fields optional)."""

    name: str | None = Field(default=None, min_length=2, max_length=200)
    name_en: str | None = None
    name_sv: str | None = None
    population: int | None = None
    contact_email: str | None = None
    website: str | None = None
    complaint_portal_url: str | None = None
    data_protection_officer: str | None = None
    ai_register_url: str | None = None
    is_active: bool | None = None


class MunicipalityResponse(BaseModel):
    """Full municipality object."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    name_en: str
    name_sv: str
    country_code: str
    population: int | None
    contact_email: str | None
    website: str | None
    complaint_portal_url: str | None
    data_protection_officer: str | None
    ai_register_url: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class MunicipalityList(BaseModel):
    """Lightweight municipality item for list views."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    name_en: str
    name_sv: str
    country_code: str
    population: int | None
    website: str | None
    ai_register_url: str | None
    is_active: bool


# ---------------------------------------------------------------------------
# AISystem
# ---------------------------------------------------------------------------


class AISystemCreate(BaseModel):
    """Request body for registering an AI system."""

    municipality_id: str
    name: str = Field(..., min_length=2, max_length=300)
    name_en: str = Field(..., min_length=2, max_length=300)
    name_sv: str = Field(..., min_length=2, max_length=300)
    description: str = Field(..., min_length=10)
    description_en: str = Field(..., min_length=10)
    description_sv: str = Field(..., min_length=10)
    provider: str = Field(..., min_length=2, max_length=200)
    purpose: str = Field(..., min_length=10)
    purpose_en: str = Field(..., min_length=10)
    purpose_sv: str = Field(..., min_length=10)
    department: str = Field(..., min_length=2, max_length=200)
    risk_category: str = Field(...)
    eu_ai_act_category: str | None = None
    is_decision_making: bool = False
    human_oversight_description: str = Field(..., min_length=10)
    human_oversight_description_en: str = Field(..., min_length=10)
    human_oversight_description_sv: str = Field(..., min_length=10)
    data_sources: str = Field(..., min_length=5)
    data_subjects: str = Field(..., min_length=5)
    transparency_measures: str = Field(..., min_length=10)
    deployment_date: date | None = None
    last_audit_date: date | None = None
    status: str = "active"
    vendor: str | None = None
    documentation_url: str | None = None
    source_code_url: str | None = None

    @field_validator("risk_category")
    @classmethod
    def validate_risk_category(cls, v: str) -> str:
        """Validate risk_category against EU AI Act classification."""
        allowed = {"unacceptable", "high", "limited", "minimal"}
        if v not in allowed:
            raise ValueError(f"risk_category must be one of {allowed}")
        return v

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        """Validate system lifecycle status."""
        allowed = {"active", "pilot", "retired", "planned"}
        if v not in allowed:
            raise ValueError(f"status must be one of {allowed}")
        return v


class AISystemUpdate(BaseModel):
    """Request body for updating an AI system (all fields optional)."""

    name: str | None = None
    name_en: str | None = None
    name_sv: str | None = None
    description: str | None = None
    description_en: str | None = None
    description_sv: str | None = None
    risk_category: str | None = None
    eu_ai_act_category: str | None = None
    is_decision_making: bool | None = None
    human_oversight_description: str | None = None
    human_oversight_description_en: str | None = None
    human_oversight_description_sv: str | None = None
    status: str | None = None
    last_audit_date: date | None = None
    documentation_url: str | None = None


class AISystemResponse(BaseModel):
    """Full AI system object for admin use."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    municipality_id: str
    name: str
    name_en: str
    name_sv: str
    description: str
    description_en: str
    description_sv: str
    provider: str
    purpose: str
    purpose_en: str
    purpose_sv: str
    department: str
    risk_category: str
    eu_ai_act_category: str | None
    is_decision_making: bool
    human_oversight_description: str
    human_oversight_description_en: str
    human_oversight_description_sv: str
    data_sources: str
    data_subjects: str
    transparency_measures: str
    deployment_date: date | None
    last_audit_date: date | None
    status: str
    vendor: str | None
    documentation_url: str | None
    source_code_url: str | None
    created_at: datetime
    updated_at: datetime


class AISystemPublic(BaseModel):
    """Citizen-facing simplified AI system view.

    Omits internal fields, uses localised text based on request language.
    Always includes EU AI Act article references for transparency.
    """

    model_config = ConfigDict(from_attributes=True)

    id: str
    municipality_id: str
    name: str  # localised by endpoint
    description: str  # localised
    purpose: str  # localised
    department: str
    risk_category: str
    risk_category_label: str = ""  # human-readable label set by service
    eu_ai_act_category: str | None
    is_decision_making: bool
    human_oversight_description: str  # localised
    data_subjects: str
    transparency_measures: str
    deployment_date: date | None
    last_audit_date: date | None
    status: str
    documentation_url: str | None

    # EU AI Act article references (populated by service layer)
    relevant_articles: list[str] = Field(default_factory=list)


class AISystemList(BaseModel):
    """Lightweight AI system item for list views."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    municipality_id: str
    name: str
    department: str
    risk_category: str
    is_decision_making: bool
    status: str


# ---------------------------------------------------------------------------
# FRIA Assessment
# ---------------------------------------------------------------------------


class FRIACreate(BaseModel):
    """Request body for creating a FRIA assessment (Art. 27 EU AI Act)."""

    ai_system_id: str
    municipality_id: str
    assessor_name: str = Field(..., min_length=2, max_length=200)
    assessment_date: date
    dignity_score: int = Field(..., ge=1, le=5)
    freedoms_score: int = Field(..., ge=1, le=5)
    equality_score: int = Field(..., ge=1, le=5)
    solidarity_score: int = Field(..., ge=1, le=5)
    citizens_rights_score: int = Field(..., ge=1, le=5)
    justice_score: int = Field(..., ge=1, le=5)
    digital_rights_score: int = Field(..., ge=1, le=5)
    child_rights_score: int = Field(..., ge=1, le=5)
    summary: str = Field(..., min_length=20)
    summary_en: str = Field(..., min_length=20)
    summary_sv: str = Field(..., min_length=20)
    mitigation_measures: str = Field(..., min_length=20)
    review_date: date | None = None
    is_published: bool = True


class FRIAResponse(BaseModel):
    """Full FRIA assessment for admin use."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    ai_system_id: str
    municipality_id: str
    assessor_name: str
    assessment_date: date
    dignity_score: int
    freedoms_score: int
    equality_score: int
    solidarity_score: int
    citizens_rights_score: int
    justice_score: int
    digital_rights_score: int
    child_rights_score: int
    overall_risk_level: str
    summary: str
    summary_en: str
    summary_sv: str
    mitigation_measures: str
    review_date: date | None
    is_published: bool
    created_at: datetime


class FRIAPublic(BaseModel):
    """Citizen-facing FRIA summary.

    Shows overall risk level and plain language summary.
    Score details are not exposed to prevent gaming.
    """

    model_config = ConfigDict(from_attributes=True)

    id: str
    ai_system_id: str
    assessment_date: date
    overall_risk_level: str
    overall_risk_label: str = ""  # set by service
    summary: str  # localised
    mitigation_measures: str
    review_date: date | None


# ---------------------------------------------------------------------------
# Complaint
# ---------------------------------------------------------------------------


class ComplaintCreate(BaseModel):
    """Request body for filing a complaint or information request.

    Citizen email is optional. Reference code is returned in the
    response for anonymous tracking.
    """

    ai_system_id: str | None = None
    citizen_email: str | None = None
    citizen_language: str = "fi"
    type: str
    subject: str = Field(..., min_length=5, max_length=500)
    description: str = Field(..., min_length=20)

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        """Validate complaint type."""
        allowed = {
            "information_request",
            "explanation_request",
            "complaint",
            "correction_request",
        }
        if v not in allowed:
            raise ValueError(f"type must be one of {allowed}")
        return v

    @field_validator("citizen_language")
    @classmethod
    def validate_language(cls, v: str) -> str:
        """Validate language code."""
        if v not in {"fi", "en", "sv"}:
            raise ValueError("citizen_language must be fi, en or sv")
        return v


class ComplaintUpdate(BaseModel):
    """Request body for updating a complaint (admin only)."""

    status: str | None = None
    routed_to: str | None = None
    response: str | None = None
    escalation_reason: str | None = None
    resolved_at: datetime | None = None


class ComplaintResponse(BaseModel):
    """Full complaint object for admin use."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    municipality_id: str
    ai_system_id: str | None
    citizen_reference: str
    citizen_language: str
    type: str
    subject: str
    description: str
    status: str
    routed_to: str | None
    response: str | None
    resolved_at: datetime | None
    escalation_reason: str | None
    created_at: datetime
    updated_at: datetime


class ComplaintStatus(BaseModel):
    """Citizen-facing complaint status (no internal details)."""

    citizen_reference: str
    type: str
    subject: str
    status: str
    status_label: str = ""  # localised label set by service
    routed_to: str | None
    response: str | None
    created_at: datetime
    resolved_at: datetime | None
    # Estimated response deadline (Art. 86 EU AI Act: within 30 days)
    expected_response_by: str | None = None


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------


class ChatRequest(BaseModel):
    """Request body for a chat message."""

    message: str = Field(..., min_length=1, max_length=2000)
    session_id: str | None = None
    language: str = "fi"

    @field_validator("language")
    @classmethod
    def validate_language(cls, v: str) -> str:
        """Validate language code."""
        if v not in {"fi", "en", "sv"}:
            raise ValueError("language must be fi, en or sv")
        return v


class ChatSuggestedAction(BaseModel):
    """A suggested next action for the citizen."""

    label: str
    action_type: str  # "file_complaint" | "contact_dpo" | "view_system" | "external_link"
    url: str | None = None
    system_id: str | None = None


class ChatResponse(BaseModel):
    """Response from the AI-Ombudsman chat."""

    response: str
    session_id: str
    referenced_systems: list[AISystemList] = Field(default_factory=list)
    suggested_actions: list[ChatSuggestedAction] = Field(default_factory=list)
    # EU AI Act articles referenced in this response
    referenced_articles: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


class HealthResponse(BaseModel):
    """Health check response."""

    status: str  # "ok" | "degraded" | "error"
    version: str
    database: str  # "connected" | "error"
    llm_provider: str
    timestamp: datetime


# ---------------------------------------------------------------------------
# Admin stats
# ---------------------------------------------------------------------------


class AdminStats(BaseModel):
    """Dashboard statistics for admin view."""

    total_municipalities: int
    total_ai_systems: int
    systems_by_risk: dict[str, int]
    systems_by_status: dict[str, int]
    total_complaints: int
    complaints_by_type: dict[str, int]
    complaints_by_status: dict[str, int]
    total_fria_assessments: int
    total_chat_sessions: int


# ---------------------------------------------------------------------------
# Auth / User schemas
# ---------------------------------------------------------------------------


class LoginRequest(BaseModel):
    """Request body for login."""

    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1)


class UserResponse(BaseModel):
    """Full user object (admin use)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    name: str
    role: str
    municipality_id: str | None
    is_active: bool
    last_login: datetime | None
    created_at: datetime | None


class LoginResponse(BaseModel):
    """Successful login response."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class TokenPayload(BaseModel):
    """Decoded JWT token payload."""

    sub: str
    role: str
    municipality_id: str | None = None
    exp: int


class UserCreate(BaseModel):
    """Request body for creating a user (admin only)."""

    email: EmailStr
    password: str = Field(..., min_length=8)
    name: str = Field(..., min_length=1, max_length=255)
    role: str = Field(default="user")
    municipality_id: str | None = None

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        """Validate user role."""
        allowed = {"admin", "municipality_admin", "user"}
        if v not in allowed:
            raise ValueError(f"role must be one of {allowed}")
        return v


class UserList(BaseModel):
    """Lightweight user item for list views."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    name: str
    role: str
    municipality_id: str | None
    is_active: bool
    last_login: datetime | None


# ---------------------------------------------------------------------------
# Audit log schemas
# ---------------------------------------------------------------------------


class AuditLogResponse(BaseModel):
    """Single audit log entry."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str | None
    action: str
    resource_type: str
    resource_id: str | None
    details: str | None  # raw JSON string
    ip_address: str | None
    created_at: datetime


class AuditLogList(BaseModel):
    """Paginated audit log response."""

    items: list[AuditLogResponse]
    total: int
    page: int = 1
    page_size: int = 50
    pages: int = 1


# ---------------------------------------------------------------------------
# Analytics schemas
# ---------------------------------------------------------------------------


class TopViewedSystem(BaseModel):
    """Summary of a frequently viewed AI system."""

    id: str | None
    name: str
    views: int


class DailyCount(BaseModel):
    """Message or event count for a single day."""

    date: str
    count: int


class DashboardStats(BaseModel):
    """Full dashboard analytics response."""

    total_chat_sessions: int
    total_messages: int
    total_complaints: int
    total_system_views: int
    total_fria_assessments: int
    complaints_by_status: dict[str, int]
    complaints_by_type: dict[str, int]
    systems_by_risk: dict[str, int]
    top_viewed_systems: list[TopViewedSystem]
    messages_by_day: list[DailyCount]
    language_distribution: dict[str, int]
    avg_response_time_hours: float | None


class AnalyticsResponse(BaseModel):
    """Wrapper for analytics dashboard endpoint."""

    stats: DashboardStats
    popular_questions: list[dict]
    generated_at: datetime


# ---------------------------------------------------------------------------
# FRIA Wizard schema
# ---------------------------------------------------------------------------


class FRIAWizardCreate(BaseModel):
    """FRIA creation via the step-by-step wizard.

    Same fields as FRIACreate but overall_risk_level is auto-calculated
    from the eight category scores if not provided.
    """

    ai_system_id: str
    municipality_id: str
    assessor_name: str = Field(..., min_length=2, max_length=200)
    assessment_date: date
    dignity_score: int = Field(..., ge=1, le=5)
    freedoms_score: int = Field(..., ge=1, le=5)
    equality_score: int = Field(..., ge=1, le=5)
    solidarity_score: int = Field(..., ge=1, le=5)
    citizens_rights_score: int = Field(..., ge=1, le=5)
    justice_score: int = Field(..., ge=1, le=5)
    digital_rights_score: int = Field(..., ge=1, le=5)
    child_rights_score: int = Field(..., ge=1, le=5)
    summary: str = Field(..., min_length=20)
    summary_en: str = Field(..., min_length=20)
    summary_sv: str = Field(..., min_length=20)
    mitigation_measures: str = Field(..., min_length=20)
    review_date: date | None = None
    is_published: bool = True

    def calculate_risk_level(self) -> str:
        """Auto-calculate overall risk level from category scores.

        Returns:
            Risk level string: "low" | "medium" | "high" | "critical".
        """
        scores = [
            self.dignity_score,
            self.freedoms_score,
            self.equality_score,
            self.solidarity_score,
            self.citizens_rights_score,
            self.justice_score,
            self.digital_rights_score,
            self.child_rights_score,
        ]
        avg = sum(scores) / len(scores)
        max_score = max(scores)

        # Critical if any score is 5 or average >= 4.0
        if max_score == 5 or avg >= 4.0:
            return "critical"
        # High if average >= 3.0 or two+ scores are 4+
        if avg >= 3.0 or sum(1 for s in scores if s >= 4) >= 2:
            return "high"
        # Medium if average >= 2.0
        if avg >= 2.0:
            return "medium"
        return "low"


# ---------------------------------------------------------------------------
# Export format
# ---------------------------------------------------------------------------


class ExportFormat(str):
    """Supported export format values."""

    CSV = "csv"
    JSON = "json"
