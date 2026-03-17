"""SQLAlchemy ORM models for AI-Ombudsman.

All models carry a municipality_id for multi-tenancy. UUIDs are stored
as strings in SQLite (VARCHAR) and as native UUID in PostgreSQL — SQLAlchemy
handles the conversion transparently.

EU AI Act references:
- Art. 49: AI system registration obligations
- Art. 13: Transparency and provision of information
- Art. 14: Human oversight
- Art. 27: Fundamental Rights Impact Assessment (FRIA)
- Art. 6 + Annex III: High-risk AI system classification
"""

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _uuid() -> str:
    """Generate a new UUID4 string."""
    return str(uuid.uuid4())


def _now() -> datetime:
    """Return current UTC datetime."""
    return datetime.now(tz=UTC)


class Municipality(Base):
    """A municipality (kunta) registered in the system.

    Acts as the top-level tenant. All AI systems, FRIAs and complaints
    belong to a municipality.
    """

    __tablename__ = "municipalities"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(200), nullable=False)  # Finnish
    name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    name_sv: Mapped[str] = mapped_column(String(200), nullable=False)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False, default="FI")
    population: Mapped[int | None] = mapped_column(Integer, nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(200), nullable=True)
    website: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # URL to the municipality's own complaint portal (Art. 13 transparency)
    complaint_portal_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # GDPR Art. 37 — Data Protection Officer contact
    data_protection_officer: Mapped[str | None] = mapped_column(String(300), nullable=True)

    # Link to public AI register (Art. 49 EU AI Act)
    ai_register_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_now, onupdate=_now
    )

    # Relationships
    ai_systems: Mapped[list["AISystem"]] = relationship(
        "AISystem", back_populates="municipality", cascade="all, delete-orphan"
    )
    complaints: Mapped[list["Complaint"]] = relationship(
        "Complaint", back_populates="municipality", cascade="all, delete-orphan"
    )
    chat_sessions: Mapped[list["ChatSession"]] = relationship(
        "ChatSession", back_populates="municipality", cascade="all, delete-orphan"
    )


class AISystem(Base):
    """An AI system registered by a municipality.

    High-risk systems (Annex III EU AI Act) must be registered in the
    EU database per Art. 49. This model mirrors the required information
    and adds citizen-facing plain language fields.
    """

    __tablename__ = "ai_systems"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    municipality_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("municipalities.id", ondelete="CASCADE"), nullable=False
    )

    # Name in three languages (Art. 13 — information obligation)
    name: Mapped[str] = mapped_column(String(300), nullable=False)  # Finnish
    name_en: Mapped[str] = mapped_column(String(300), nullable=False)
    name_sv: Mapped[str] = mapped_column(String(300), nullable=False)

    # Plain language description for citizens (Art. 13(1)(b))
    description: Mapped[str] = mapped_column(Text, nullable=False)
    description_en: Mapped[str] = mapped_column(Text, nullable=False)
    description_sv: Mapped[str] = mapped_column(Text, nullable=False)

    provider: Mapped[str] = mapped_column(String(200), nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    purpose_en: Mapped[str] = mapped_column(Text, nullable=False)
    purpose_sv: Mapped[str] = mapped_column(Text, nullable=False)
    department: Mapped[str] = mapped_column(String(200), nullable=False)

    # Risk classification (Art. 6 + Annex III EU AI Act)
    # Values: "unacceptable" | "high" | "limited" | "minimal"
    risk_category: Mapped[str] = mapped_column(String(50), nullable=False)

    # Annex III category number if high-risk (e.g. "annex_iii_8" for public services)
    eu_ai_act_category: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Does this system make or assist in making decisions that affect individuals?
    # Relevant for Art. 22 GDPR (automated decision-making) rights
    is_decision_making: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Art. 14 — Human oversight measures
    human_oversight_description: Mapped[str] = mapped_column(Text, nullable=False)
    human_oversight_description_en: Mapped[str] = mapped_column(Text, nullable=False)
    human_oversight_description_sv: Mapped[str] = mapped_column(Text, nullable=False)

    # Art. 10 — Data governance
    data_sources: Mapped[str] = mapped_column(Text, nullable=False)
    data_subjects: Mapped[str] = mapped_column(Text, nullable=False)

    # Art. 13 — Transparency measures in place
    transparency_measures: Mapped[str] = mapped_column(Text, nullable=False)

    deployment_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_audit_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    # System lifecycle status
    # Values: "active" | "pilot" | "retired" | "planned"
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="active")

    vendor: Mapped[str | None] = mapped_column(String(200), nullable=True)
    documentation_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_code_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_now, onupdate=_now
    )

    # Relationships
    municipality: Mapped["Municipality"] = relationship(
        "Municipality", back_populates="ai_systems"
    )
    fria_assessments: Mapped[list["FRIAAssessment"]] = relationship(
        "FRIAAssessment", back_populates="ai_system", cascade="all, delete-orphan"
    )
    complaints: Mapped[list["Complaint"]] = relationship(
        "Complaint", back_populates="ai_system"
    )


class FRIAAssessment(Base):
    """Fundamental Rights Impact Assessment per Art. 27 EU AI Act.

    Required for deployers of high-risk AI systems listed in Annex III
    when used by public authorities. Scoring uses 1-5 scale per category:
    1 = no impact, 5 = severe negative impact.
    """

    __tablename__ = "fria_assessments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    ai_system_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ai_systems.id", ondelete="CASCADE"), nullable=False
    )
    municipality_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("municipalities.id", ondelete="CASCADE"), nullable=False
    )

    assessor_name: Mapped[str] = mapped_column(String(200), nullable=False)
    assessment_date: Mapped[date] = mapped_column(Date, nullable=False)

    # Eight fundamental rights categories — score 1 (no impact) to 5 (severe)
    # Based on EU Charter of Fundamental Rights
    dignity_score: Mapped[int] = mapped_column(Integer, nullable=False)  # Art. 1-5 Charter
    freedoms_score: Mapped[int] = mapped_column(Integer, nullable=False)  # Art. 6-19 Charter
    equality_score: Mapped[int] = mapped_column(Integer, nullable=False)  # Art. 20-26 Charter
    solidarity_score: Mapped[int] = mapped_column(Integer, nullable=False)  # Art. 27-38 Charter
    citizens_rights_score: Mapped[int] = mapped_column(
        Integer, nullable=False
    )  # Art. 39-46 Charter
    justice_score: Mapped[int] = mapped_column(Integer, nullable=False)  # Art. 47-50 Charter
    digital_rights_score: Mapped[int] = mapped_column(
        Integer, nullable=False
    )  # GDPR + AI Act specific
    child_rights_score: Mapped[int] = mapped_column(
        Integer, nullable=False
    )  # UN CRC + Charter Art. 24

    # Calculated from scores: "low" | "medium" | "high" | "critical"
    overall_risk_level: Mapped[str] = mapped_column(String(50), nullable=False)

    # Plain language summary for citizens
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    summary_en: Mapped[str] = mapped_column(Text, nullable=False)
    summary_sv: Mapped[str] = mapped_column(Text, nullable=False)

    mitigation_measures: Mapped[str] = mapped_column(Text, nullable=False)
    review_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now)

    # Relationships
    ai_system: Mapped["AISystem"] = relationship(
        "AISystem", back_populates="fria_assessments"
    )


class Complaint(Base):
    """A citizen complaint or inquiry about an AI system.

    Complaint types follow the EU AI Act right to explanation (Art. 86)
    and GDPR rights framework. Reference codes are anonymous — citizens
    can track their complaint without providing identity.
    """

    __tablename__ = "complaints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    municipality_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("municipalities.id", ondelete="CASCADE"), nullable=False
    )
    ai_system_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("ai_systems.id", ondelete="SET NULL"), nullable=True
    )

    # Anonymous reference code for tracking — e.g. "TRE-2026-A3K9"
    citizen_reference: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)

    # GDPR minimal: email is optional and should be encrypted in production
    citizen_email: Mapped[str | None] = mapped_column(String(200), nullable=True)
    citizen_language: Mapped[str] = mapped_column(String(5), nullable=False, default="fi")

    # Complaint classification
    # Values: "information_request" | "explanation_request" | "complaint"
    #         | "correction_request"
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    subject: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)

    # Processing
    # Values: "received" | "acknowledged" | "investigating" | "resolved" | "escalated"
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="received")

    # Where the complaint has been routed
    # Values: "municipality" | "dpo" | "traficom" | "administrative_court"
    routed_to: Mapped[str | None] = mapped_column(String(100), nullable=True)
    response: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    escalation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_now, onupdate=_now
    )

    # Relationships
    municipality: Mapped["Municipality"] = relationship(
        "Municipality", back_populates="complaints"
    )
    ai_system: Mapped["AISystem | None"] = relationship(
        "AISystem", back_populates="complaints"
    )


class ChatSession(Base):
    """A chat session between a citizen and AI-Ombudsman.

    Sessions are ephemeral and municipality-scoped. They do not require
    login — citizens can start a session anonymously.
    """

    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    municipality_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("municipalities.id", ondelete="CASCADE"), nullable=False
    )
    language: Mapped[str] = mapped_column(String(5), nullable=False, default="fi")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_now, onupdate=_now
    )

    # Relationships
    municipality: Mapped["Municipality"] = relationship(
        "Municipality", back_populates="chat_sessions"
    )
    messages: Mapped[list["ChatMessage"]] = relationship(
        "ChatMessage", back_populates="session", cascade="all, delete-orphan",
        order_by="ChatMessage.created_at",
    )


class ChatMessage(Base):
    """A single message in a chat session.

    Metadata (JSON string) can carry references to AI systems,
    EU AI Act articles, suggested actions, etc.
    """

    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False
    )
    # Values: "user" | "assistant" | "system"
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)

    # JSON string: { "referenced_systems": [...], "articles": [...], "suggested_actions": [...] }
    metadata_json: Mapped[str | None] = mapped_column("metadata", Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_now, server_default=func.now()
    )

    # Relationships
    session: Mapped["ChatSession"] = relationship("ChatSession", back_populates="messages")


# ---------------------------------------------------------------------------
# Auth models
# ---------------------------------------------------------------------------


class User(Base):
    """Admin or municipality user for the admin panel."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    # Values: "admin" | "municipality_admin" | "user"
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="user")
    municipality_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("municipalities.id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_login: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now)


# ---------------------------------------------------------------------------
# Audit log
# ---------------------------------------------------------------------------


class AuditLog(Base):
    """Audit trail for all admin actions.

    Records who did what, when, and to which resource.
    Used for accountability and GDPR compliance.
    """

    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    # Values: "create" | "update" | "delete" | "login" | "export" | "publish"
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    # Values: "ai_system" | "municipality" | "fria" | "complaint" | "user"
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now)


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------


class AnalyticsEvent(Base):
    """Usage analytics event for dashboard and reporting.

    Non-personal: no user identifiers stored, only session_id (ephemeral).
    """

    __tablename__ = "analytics_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    municipality_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("municipalities.id", ondelete="SET NULL"), nullable=True
    )
    # Values: "chat_message" | "registry_view" | "system_view" | "complaint_filed"
    #         | "fria_view" | "search"
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    metadata_json: Mapped[str | None] = mapped_column("metadata", Text, nullable=True)  # JSON
    session_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    language: Mapped[str] = mapped_column(String(5), nullable=False, default="fi")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now)
