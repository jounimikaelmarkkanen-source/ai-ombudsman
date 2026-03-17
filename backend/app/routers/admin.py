"""Admin endpoints — require API key authentication.

These endpoints allow municipalities to manage their AI system registry,
review complaints, and view dashboard statistics.

If ADMIN_API_KEY is not configured, all admin endpoints return 503.
The API key should be sent in the X-Admin-Key header.

EU AI Act references:
- Art. 49: Registration and updating of high-risk AI systems
- Art. 27: FRIA assessment obligations for public authorities
- Art. 26: Deployer obligations (maintaining documentation)
"""

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models import AISystem, Complaint, FRIAAssessment, Municipality
from app.schemas import (
    AdminStats,
    AISystemCreate,
    AISystemResponse,
    AISystemUpdate,
    ComplaintResponse,
    ComplaintUpdate,
    FRIACreate,
    FRIAResponse,
    MunicipalityCreate,
    MunicipalityResponse,
    MunicipalityUpdate,
    PaginatedResponse,
)
from app.services import registry_service
from app.services.fria_service import FRIAService

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


async def require_admin_key(x_admin_key: str = Header(alias="X-Admin-Key")) -> str:
    """FastAPI dependency that validates the admin API key.

    Args:
        x_admin_key: Value from X-Admin-Key request header.

    Returns:
        The validated API key string.

    Raises:
        HTTPException: 503 if admin key not configured.
        HTTPException: 401 if key is invalid.
    """
    if not settings.ADMIN_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Admin endpoints are not enabled on this instance.",
        )
    if x_admin_key != settings.ADMIN_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid admin API key.",
        )
    return x_admin_key


# ---------------------------------------------------------------------------
# Municipality management
# ---------------------------------------------------------------------------


@router.post(
    "/municipalities",
    response_model=MunicipalityResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a municipality",
)
async def create_municipality(
    body: MunicipalityCreate,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(require_admin_key),
) -> MunicipalityResponse:
    """Create a new municipality.

    Args:
        body: Municipality creation data.
        db: Database session.
        _: Admin key dependency (validates auth).

    Returns:
        Created municipality.
    """
    municipality = await registry_service.create_municipality(db, body)
    return MunicipalityResponse.model_validate(municipality)


@router.put(
    "/municipalities/{municipality_id}",
    response_model=MunicipalityResponse,
    summary="Update a municipality",
)
async def update_municipality(
    municipality_id: str,
    body: MunicipalityUpdate,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(require_admin_key),
) -> MunicipalityResponse:
    """Update municipality details.

    Args:
        municipality_id: UUID of the municipality.
        body: Fields to update.
        db: Database session.
        _: Admin key dependency.

    Returns:
        Updated municipality.

    Raises:
        HTTPException: 404 if not found.
    """
    municipality = await registry_service.update_municipality(db, municipality_id, body)
    if not municipality:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Municipality not found",
        )
    return MunicipalityResponse.model_validate(municipality)


# ---------------------------------------------------------------------------
# AI system management
# ---------------------------------------------------------------------------


@router.post(
    "/systems",
    response_model=AISystemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register an AI system",
    description=(
        "Register an AI system in the public registry. "
        "High-risk systems (Art. 6 + Annex III EU AI Act) should also be "
        "registered in the EU database at https://database.euaiact.eu/"
    ),
)
async def create_ai_system(
    body: AISystemCreate,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(require_admin_key),
) -> AISystemResponse:
    """Register a new AI system.

    Args:
        body: AI system creation data.
        db: Database session.
        _: Admin key dependency.

    Returns:
        Created AI system.

    Raises:
        HTTPException: 404 if municipality not found.
    """
    # Verify municipality
    municipality = await registry_service.get_municipality(db, body.municipality_id)
    if not municipality:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Municipality not found",
        )

    system = await registry_service.create_ai_system(db, body)
    return AISystemResponse.model_validate(system)


@router.put(
    "/systems/{system_id}",
    response_model=AISystemResponse,
    summary="Update an AI system",
)
async def update_ai_system(
    system_id: str,
    body: AISystemUpdate,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(require_admin_key),
) -> AISystemResponse:
    """Update an existing AI system registration.

    Args:
        system_id: UUID of the AI system.
        body: Fields to update.
        db: Database session.
        _: Admin key dependency.

    Returns:
        Updated AI system.

    Raises:
        HTTPException: 404 if not found.
    """
    system = await registry_service.update_ai_system(db, system_id, body)
    if not system:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="AI system not found",
        )
    return AISystemResponse.model_validate(system)


# ---------------------------------------------------------------------------
# FRIA management
# ---------------------------------------------------------------------------


@router.post(
    "/fria",
    response_model=FRIAResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create FRIA assessment",
    description=(
        "Create a Fundamental Rights Impact Assessment as required by "
        "Art. 27 EU AI Act for high-risk AI systems used by public authorities."
    ),
)
async def create_fria(
    body: FRIACreate,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(require_admin_key),
) -> FRIAResponse:
    """Create a FRIA assessment for an AI system.

    Args:
        body: FRIA assessment data with scores for all 8 rights categories.
        db: Database session.
        _: Admin key dependency.

    Returns:
        Created FRIA with calculated overall risk level.

    Raises:
        HTTPException: 404 if AI system not found.
    """
    # Verify AI system exists
    system = await registry_service.get_ai_system(db, body.ai_system_id, body.municipality_id)
    if not system:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="AI system not found",
        )

    fria_service = FRIAService()
    fria = await fria_service.create_assessment(db, body)
    return FRIAResponse.model_validate(fria)


# ---------------------------------------------------------------------------
# Complaint management
# ---------------------------------------------------------------------------


@router.get(
    "/complaints",
    response_model=PaginatedResponse[ComplaintResponse],
    summary="List all complaints",
)
async def list_complaints(
    municipality_id: str | None = Query(default=None),
    complaint_status: str | None = Query(default=None, alias="status"),
    complaint_type: str | None = Query(default=None, alias="type"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _: str = Depends(require_admin_key),
) -> PaginatedResponse[ComplaintResponse]:
    """List complaints with optional filtering.

    Args:
        municipality_id: Filter by municipality.
        complaint_status: Filter by status.
        complaint_type: Filter by type.
        page: Page number.
        page_size: Items per page.
        db: Database session.
        _: Admin key dependency.

    Returns:
        Paginated list of complaints.
    """
    query = select(Complaint)
    count_query = select(func.count(Complaint.id))

    if municipality_id:
        query = query.where(Complaint.municipality_id == municipality_id)
        count_query = count_query.where(Complaint.municipality_id == municipality_id)
    if complaint_status:
        query = query.where(Complaint.status == complaint_status)
        count_query = count_query.where(Complaint.status == complaint_status)
    if complaint_type:
        query = query.where(Complaint.type == complaint_type)
        count_query = count_query.where(Complaint.type == complaint_type)

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    offset = (page - 1) * page_size
    query = query.order_by(Complaint.created_at.desc()).offset(offset).limit(page_size)
    result = await db.execute(query)
    complaints = result.scalars().all()

    pages = max(1, (total + page_size - 1) // page_size)
    items = [ComplaintResponse.model_validate(c) for c in complaints]
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size, pages=pages)


@router.put(
    "/complaints/{complaint_id}",
    response_model=ComplaintResponse,
    summary="Update complaint status/response",
)
async def update_complaint(
    complaint_id: str,
    body: ComplaintUpdate,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(require_admin_key),
) -> ComplaintResponse:
    """Update complaint status, route, or response.

    Args:
        complaint_id: UUID of the complaint.
        body: Fields to update.
        db: Database session.
        _: Admin key dependency.

    Returns:
        Updated complaint.

    Raises:
        HTTPException: 404 if not found.
    """
    result = await db.execute(select(Complaint).where(Complaint.id == complaint_id))
    complaint = result.scalar_one_or_none()
    if not complaint:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found",
        )

    for field, value in body.model_dump(exclude_none=True).items():
        setattr(complaint, field, value)

    db.add(complaint)
    return ComplaintResponse.model_validate(complaint)


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------


@router.get(
    "/stats",
    response_model=AdminStats,
    summary="Dashboard statistics",
)
async def get_stats(
    db: AsyncSession = Depends(get_db),
    _: str = Depends(require_admin_key),
) -> AdminStats:
    """Get dashboard statistics across all municipalities.

    Args:
        db: Database session.
        _: Admin key dependency.

    Returns:
        Aggregated statistics.
    """
    from app.models import ChatSession

    # Total counts
    total_municipalities = (await db.execute(select(func.count(Municipality.id)))).scalar() or 0
    total_ai_systems = (await db.execute(select(func.count(AISystem.id)))).scalar() or 0
    total_complaints = (await db.execute(select(func.count(Complaint.id)))).scalar() or 0
    total_fria = (await db.execute(select(func.count(FRIAAssessment.id)))).scalar() or 0
    total_sessions = (await db.execute(select(func.count(ChatSession.id)))).scalar() or 0

    # Systems by risk
    risk_rows = (
        await db.execute(
            select(AISystem.risk_category, func.count(AISystem.id)).group_by(
                AISystem.risk_category
            )
        )
    ).all()
    systems_by_risk = {row[0]: row[1] for row in risk_rows}

    # Systems by status
    status_rows = (
        await db.execute(
            select(AISystem.status, func.count(AISystem.id)).group_by(AISystem.status)
        )
    ).all()
    systems_by_status = {row[0]: row[1] for row in status_rows}

    # Complaints by type
    type_rows = (
        await db.execute(
            select(Complaint.type, func.count(Complaint.id)).group_by(Complaint.type)
        )
    ).all()
    complaints_by_type = {row[0]: row[1] for row in type_rows}

    # Complaints by status
    cstatus_rows = (
        await db.execute(
            select(Complaint.status, func.count(Complaint.id)).group_by(Complaint.status)
        )
    ).all()
    complaints_by_status = {row[0]: row[1] for row in cstatus_rows}

    return AdminStats(
        total_municipalities=total_municipalities,
        total_ai_systems=total_ai_systems,
        systems_by_risk=systems_by_risk,
        systems_by_status=systems_by_status,
        total_complaints=total_complaints,
        complaints_by_type=complaints_by_type,
        complaints_by_status=complaints_by_status,
        total_fria_assessments=total_fria,
        total_chat_sessions=total_sessions,
    )
