"""Intelligent complaint routing service.

Determines where a complaint should be sent based on type, severity,
and municipality configuration. Generates anonymous reference codes.

Routing rules:
- information_request → municipality AI team
- explanation_request → municipality AI team + relevant department
- complaint (high-risk system) → DPO + Traficom notification + AI team
- complaint (other) → municipality AI team
- correction_request → DPO + relevant department

EU AI Act references:
- Art. 85: Right to lodge complaint with market surveillance authority (Traficom)
- Art. 86: Right to explanation — 30-day response deadline
- GDPR Art. 15-22: Data subject rights (correction, access, etc.)
"""

from __future__ import annotations

import random
import string
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas import ComplaintCreate, ComplaintStatus

if TYPE_CHECKING:
    from app.models import AISystem, Complaint, Municipality

# Expected response deadlines by complaint type (days)
_RESPONSE_DEADLINES: dict[str, int] = {
    "information_request": 14,
    "explanation_request": 30,  # Art. 86 EU AI Act: 30 days
    "complaint": 30,
    "correction_request": 30,  # GDPR Art. 12(3): 30 days
}

# Routing decisions by complaint type and risk level
_ROUTING: dict[str, dict[str, str]] = {
    "information_request": {
        "default": "municipality",
    },
    "explanation_request": {
        "default": "municipality",
        "high": "municipality",  # + notify DPO
        "unacceptable": "traficom",
    },
    "complaint": {
        "default": "municipality",
        "high": "dpo",
        "unacceptable": "traficom",
    },
    "correction_request": {
        "default": "dpo",
        "high": "dpo",
    },
}

_STATUS_LABELS: dict[str, dict[str, str]] = {
    "received": {
        "fi": "Vastaanotettu",
        "en": "Received",
        "sv": "Mottagen",
    },
    "acknowledged": {
        "fi": "Käsittelyssä",
        "en": "Acknowledged",
        "sv": "Bekräftad",
    },
    "investigating": {
        "fi": "Tutkittavana",
        "en": "Under investigation",
        "sv": "Under utredning",
    },
    "resolved": {
        "fi": "Ratkaistu",
        "en": "Resolved",
        "sv": "Löst",
    },
    "escalated": {
        "fi": "Eskalloitu",
        "en": "Escalated",
        "sv": "Eskalerad",
    },
}


class ComplaintRouterService:
    """Routes complaints to the appropriate handler.

    Attributes:
        municipality: The municipality receiving the complaint.
        language: Response language for citizen-facing messages.
    """

    def __init__(self, municipality: "Municipality", language: str = "fi") -> None:
        self.municipality = municipality
        self.language = language if language in {"fi", "en", "sv"} else "fi"

    async def create_complaint(
        self,
        db: AsyncSession,
        municipality_id: str,
        body: ComplaintCreate,
        ai_system: "AISystem | None" = None,
    ) -> tuple["Complaint", ComplaintStatus]:
        """Create a complaint and determine its routing.

        Args:
            db: Database session.
            municipality_id: UUID of the municipality.
            body: Complaint creation data.
            ai_system: The AI system the complaint is about (optional).

        Returns:
            Tuple of (Complaint ORM object, ComplaintStatus for citizen).
        """
        from app.models import Complaint

        reference_code = self._generate_reference(municipality_id)
        routed_to = self._determine_routing(body.type, ai_system)

        complaint = Complaint(
            municipality_id=municipality_id,
            ai_system_id=body.ai_system_id,
            citizen_reference=reference_code,
            citizen_email=body.citizen_email,
            citizen_language=body.citizen_language,
            type=body.type,
            subject=body.subject,
            description=body.description,
            status="received",
            routed_to=routed_to,
        )

        db.add(complaint)
        await db.flush()

        status_response = self.to_status_response(complaint)
        return complaint, status_response

    def to_status_response(self, complaint: "Complaint") -> ComplaintStatus:
        """Convert a Complaint ORM object to citizen-facing status.

        Args:
            complaint: Complaint ORM object.

        Returns:
            ComplaintStatus schema with localised labels and expected deadline.
        """
        lang = self.language
        status_label = _STATUS_LABELS.get(complaint.status, {}).get(lang, complaint.status)
        deadline_days = _RESPONSE_DEADLINES.get(complaint.type, 30)
        expected_by = complaint.created_at + timedelta(days=deadline_days)

        return ComplaintStatus(
            citizen_reference=complaint.citizen_reference,
            type=complaint.type,
            subject=complaint.subject,
            status=complaint.status,
            status_label=status_label,
            routed_to=complaint.routed_to,
            response=complaint.response,
            created_at=complaint.created_at,
            resolved_at=complaint.resolved_at,
            expected_response_by=expected_by.strftime("%Y-%m-%d"),
        )

    def _determine_routing(
        self,
        complaint_type: str,
        ai_system: "AISystem | None",
    ) -> str:
        """Determine where a complaint should be routed.

        Args:
            complaint_type: One of the four complaint types.
            ai_system: The AI system involved (may be None).

        Returns:
            Routing target: "municipality" | "dpo" | "traficom" | "administrative_court".
        """
        routing_map = _ROUTING.get(complaint_type, {"default": "municipality"})

        if ai_system:
            risk = ai_system.risk_category
            return routing_map.get(risk, routing_map.get("default", "municipality"))

        return routing_map.get("default", "municipality")

    def _generate_reference(self, municipality_id: str) -> str:
        """Generate an anonymous, human-readable reference code.

        Format: {PREFIX}-{YEAR}-{6CHARS}
        Example: TRE-2026-A3K9X1

        The prefix is derived from the municipality name (first 3 chars).
        Codes are uppercase and easy to read/communicate by phone.

        Args:
            municipality_id: Municipality UUID (unused, kept for future).

        Returns:
            Reference code string.
        """
        prefix = (self.municipality.name[:3] if self.municipality.name else "MUN").upper()
        year = datetime.now(tz=UTC).year
        chars = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
        return f"{prefix}-{year}-{chars}"
