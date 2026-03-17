"""Public registry endpoints — no authentication required.

These endpoints expose the public AI transparency register mandated by
Art. 49 EU AI Act (registration of high-risk AI systems). All endpoints
support language query parameter for localised responses.

EU AI Act references:
- Art. 49: Registration obligations for high-risk AI systems
- Art. 13: Transparency and provision of information to users
- Art. 86: Right to explanation of individual decision-making
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas import (
    AISystemPublic,
    FRIAPublic,
    MunicipalityList,
    MunicipalityResponse,
    PaginatedResponse,
)
from app.services import registry_service
from app.services.analytics import track_event

router = APIRouter(prefix="/api/v1", tags=["registry"])


@router.get(
    "/municipalities",
    response_model=PaginatedResponse[MunicipalityList],
    summary="List municipalities",
    description="Returns all active municipalities registered in AI-Ombudsman.",
)
async def list_municipalities(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[MunicipalityList]:
    """List all active municipalities.

    Args:
        page: Page number (1-based).
        page_size: Items per page (max 100).
        db: Database session.

    Returns:
        Paginated list of municipalities.
    """
    items, total = await registry_service.list_municipalities(
        db, page=page, page_size=page_size
    )
    pages = max(1, (total + page_size - 1) // page_size)
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size, pages=pages)


@router.get(
    "/municipalities/{municipality_id}",
    response_model=MunicipalityResponse,
    summary="Get municipality details",
)
async def get_municipality(
    municipality_id: str,
    db: AsyncSession = Depends(get_db),
) -> MunicipalityResponse:
    """Get details for a specific municipality.

    Args:
        municipality_id: UUID of the municipality.
        db: Database session.

    Returns:
        Municipality details.

    Raises:
        HTTPException: 404 if municipality not found.
    """
    municipality = await registry_service.get_municipality(db, municipality_id)
    if not municipality:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Municipality not found",
        )
    return MunicipalityResponse.model_validate(municipality)


@router.get(
    "/registry/{municipality_id}/systems",
    response_model=PaginatedResponse[AISystemPublic],
    summary="List AI systems for a municipality",
    description=(
        "Returns all active AI systems registered by a municipality. "
        "Fulfils Art. 49 EU AI Act transparency requirements."
    ),
)
async def list_ai_systems(
    municipality_id: str,
    language: str = Query(default="fi", pattern="^(fi|en|sv)$"),
    risk_category: str | None = Query(default=None),
    department: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[AISystemPublic]:
    """List AI systems for a municipality.

    Args:
        municipality_id: UUID of the municipality.
        language: Response language (fi/en/sv).
        risk_category: Filter by risk category.
        department: Filter by department name.
        page: Page number.
        page_size: Items per page.
        db: Database session.

    Returns:
        Paginated list of AI systems in the requested language.
    """
    # Verify municipality exists
    municipality = await registry_service.get_municipality(db, municipality_id)
    if not municipality:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Municipality not found",
        )

    items, total = await registry_service.list_ai_systems(
        db,
        municipality_id=municipality_id,
        language=language,
        risk_category=risk_category,
        department=department,
        page=page,
        page_size=page_size,
    )
    pages = max(1, (total + page_size - 1) // page_size)
    await track_event(
        db,
        event_type="registry_view",
        municipality_id=municipality_id,
        metadata={"page": page, "risk_category": risk_category, "department": department},
        language=language,
    )
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size, pages=pages)


@router.get(
    "/registry/{municipality_id}/systems/{system_id}",
    response_model=AISystemPublic,
    summary="Get AI system details",
    description=(
        "Returns detailed information about an AI system including "
        "its risk classification (Art. 6), oversight measures (Art. 14), "
        "and transparency information (Art. 13)."
    ),
)
async def get_ai_system(
    municipality_id: str,
    system_id: str,
    language: str = Query(default="fi", pattern="^(fi|en|sv)$"),
    db: AsyncSession = Depends(get_db),
) -> AISystemPublic:
    """Get details for a specific AI system.

    Args:
        municipality_id: UUID of the municipality.
        system_id: UUID of the AI system.
        language: Response language (fi/en/sv).
        db: Database session.

    Returns:
        AI system details in the requested language.

    Raises:
        HTTPException: 404 if system not found.
    """
    system = await registry_service.get_ai_system(db, system_id, municipality_id)
    if not system:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="AI system not found",
        )
    await track_event(
        db,
        event_type="system_view",
        municipality_id=municipality_id,
        metadata={"system_id": system_id, "system_name": system.name},
        language=language,
    )
    return registry_service.ai_system_to_public(system, language)


@router.get(
    "/registry/{municipality_id}/systems/{system_id}/fria",
    response_model=FRIAPublic,
    summary="Get FRIA assessment for an AI system",
    description=(
        "Returns the latest published Fundamental Rights Impact Assessment "
        "for an AI system, as required by Art. 27 EU AI Act."
    ),
)
async def get_fria_assessment(
    municipality_id: str,
    system_id: str,
    language: str = Query(default="fi", pattern="^(fi|en|sv)$"),
    db: AsyncSession = Depends(get_db),
) -> FRIAPublic:
    """Get the latest FRIA assessment for an AI system.

    Args:
        municipality_id: UUID of the municipality.
        system_id: UUID of the AI system.
        language: Response language (fi/en/sv).
        db: Database session.

    Returns:
        FRIA assessment summary in the requested language.

    Raises:
        HTTPException: 404 if no published FRIA found.
    """
    # Verify system belongs to municipality
    system = await registry_service.get_ai_system(db, system_id, municipality_id)
    if not system:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="AI system not found",
        )

    fria = await registry_service.get_latest_fria(db, system_id)
    if not fria or not fria.is_published:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No published FRIA assessment found for this system",
        )
    await track_event(
        db,
        event_type="fria_view",
        municipality_id=municipality_id,
        metadata={"system_id": system_id},
        language=language,
    )
    return registry_service.fria_to_public(fria, language)


@router.get(
    "/registry/search",
    response_model=PaginatedResponse[AISystemPublic],
    summary="Search AI systems across municipalities",
    description=(
        "Full-text search across AI system names, descriptions, and departments. "
        "Returns results from all municipalities unless filtered."
    ),
)
async def search_ai_systems(
    q: str = Query(..., min_length=2, description="Search keyword"),
    language: str = Query(default="fi", pattern="^(fi|en|sv)$"),
    municipality_id: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[AISystemPublic]:
    """Search AI systems by keyword.

    Args:
        q: Search keyword (minimum 2 characters).
        language: Response language (fi/en/sv).
        municipality_id: Optional filter to a specific municipality.
        page: Page number.
        page_size: Items per page.
        db: Database session.

    Returns:
        Paginated search results.
    """
    items, total = await registry_service.search_ai_systems(
        db,
        query=q,
        language=language,
        municipality_id=municipality_id,
        page=page,
        page_size=page_size,
    )
    pages = max(1, (total + page_size - 1) // page_size)
    await track_event(
        db,
        event_type="search",
        municipality_id=municipality_id,
        metadata={"q": q, "results": total},
        language=language,
    )
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size, pages=pages)
