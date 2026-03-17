"""Complaint filing and status tracking endpoints.

Citizens can file complaints, information requests, explanation requests,
and correction requests. Each complaint gets an anonymous reference code
for tracking — no login required.

EU AI Act references:
- Art. 86: Right to explanation of individual AI-based decisions (30-day deadline)
- Art. 26(5): Deployer obligation to inform individuals subject to AI decisions
- Art. 85: Right to lodge a complaint with a market surveillance authority (Traficom)
- GDPR Art. 15-22: Data subject rights that may be exercised via complaints
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas import ComplaintCreate, ComplaintResponse, ComplaintStatus
from app.services import registry_service
from app.services.analytics import track_event
from app.services.complaint_router import ComplaintRouterService

router = APIRouter(prefix="/api/v1", tags=["complaints"])


@router.post(
    "/complaints/{municipality_id}",
    response_model=ComplaintStatus,
    status_code=status.HTTP_201_CREATED,
    summary="File a complaint or information request",
    description=(
        "Citizens can file four types of requests: "
        "information_request (what AI is used?), "
        "explanation_request (explain a decision), "
        "complaint (challenge a decision), "
        "correction_request (correct data). "
        "Returns an anonymous reference code for tracking."
    ),
)
async def file_complaint(
    municipality_id: str,
    body: ComplaintCreate,
    language: str = "fi",
    db: AsyncSession = Depends(get_db),
) -> ComplaintStatus:
    """File a new complaint or information request.

    Args:
        municipality_id: UUID of the municipality.
        body: Complaint details.
        language: Language for the response (fi/en/sv).
        db: Database session.

    Returns:
        Complaint status with anonymous reference code.

    Raises:
        HTTPException: 404 if municipality not found.
        HTTPException: 404 if ai_system_id provided but not found.
    """
    # Verify municipality
    municipality = await registry_service.get_municipality(db, municipality_id)
    if not municipality:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Municipality not found",
        )

    # Verify AI system if provided
    ai_system = None
    if body.ai_system_id:
        ai_system = await registry_service.get_ai_system(db, body.ai_system_id, municipality_id)
        if not ai_system:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="AI system not found in this municipality",
            )

    router_service = ComplaintRouterService(municipality=municipality, language=language)
    complaint, status_response = await router_service.create_complaint(
        db=db,
        municipality_id=municipality_id,
        body=body,
        ai_system=ai_system,
    )

    await track_event(
        db,
        event_type="complaint_filed",
        municipality_id=municipality_id,
        metadata={"type": body.type, "has_system": body.ai_system_id is not None},
        language=body.citizen_language,
    )

    return status_response


@router.get(
    "/complaints/status/{reference_code}",
    response_model=ComplaintStatus,
    summary="Check complaint status by reference code",
    description=(
        "Citizens can track their complaint anonymously using the reference code "
        "returned when filing. No login required."
    ),
)
async def get_complaint_status(
    reference_code: str,
    language: str = "fi",
    db: AsyncSession = Depends(get_db),
) -> ComplaintStatus:
    """Get complaint status by anonymous reference code.

    Args:
        reference_code: The anonymous tracking code (e.g. TRE-2026-A3K9).
        language: Language for status labels (fi/en/sv).
        db: Database session.

    Returns:
        Complaint status including any response from the municipality.

    Raises:
        HTTPException: 404 if reference code not found.
    """
    from sqlalchemy import select
    from app.models import Complaint

    result = await db.execute(
        select(Complaint).where(Complaint.citizen_reference == reference_code.upper())
    )
    complaint = result.scalar_one_or_none()

    if not complaint:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found. Please check your reference code.",
        )

    municipality = await registry_service.get_municipality(db, complaint.municipality_id)
    router_svc = ComplaintRouterService(
        municipality=municipality,  # type: ignore[arg-type]
        language=language,
    )
    return router_svc.to_status_response(complaint)
