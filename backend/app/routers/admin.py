"""Admin endpoints — JWT auth (with legacy X-Admin-Key fallback).

Provides full CRUD for AI systems, municipalities, FRIAs, complaints,
user management, audit log, analytics, and data exports.

EU AI Act references:
- Art. 49: Registration and updating of high-risk AI systems
- Art. 27: FRIA assessment obligations for public authorities
- Art. 26: Deployer obligations (maintaining documentation)
"""

import csv
import io
import json
import logging
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_admin, require_superadmin
from app.config import settings
from app.database import get_db
from app.models import AISystem, AuditLog, Complaint, FRIAAssessment, Municipality, User
from app.schemas import (
    AdminStats,
    AISystemCreate,
    AISystemResponse,
    AISystemUpdate,
    AnalyticsResponse,
    AuditLogList,
    AuditLogResponse,
    ComplaintResponse,
    ComplaintUpdate,
    DashboardStats,
    FRIACreate,
    FRIAResponse,
    FRIAWizardCreate,
    MunicipalityCreate,
    MunicipalityResponse,
    MunicipalityUpdate,
    PaginatedResponse,
)
from app.services import registry_service
from app.services.analytics import get_dashboard_stats, get_popular_questions
from app.services.audit import log_action
from app.services.fria_service import FRIAService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


def _get_ip(request: Request) -> str | None:
    """Extract client IP, respecting X-Forwarded-For."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


# ---------------------------------------------------------------------------
# Legacy API key dependency (kept for backward compatibility)
# ---------------------------------------------------------------------------


async def require_admin_key_or_jwt(
    current_user: dict = Depends(require_admin),
) -> dict:
    """Accept either JWT admin role or legacy X-Admin-Key.

    The get_current_user dependency (called inside require_admin) already
    handles both, so this is just a named alias for clarity.

    Args:
        current_user: Resolved by require_admin (JWT or API key).

    Returns:
        Current user payload.
    """
    return current_user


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
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_admin_key_or_jwt),
) -> MunicipalityResponse:
    """Create a new municipality.

    Args:
        body: Municipality creation data.
        request: FastAPI request for audit logging.
        db: Database session.
        current_user: Authenticated admin user.

    Returns:
        Created municipality.
    """
    municipality = await registry_service.create_municipality(db, body)
    await log_action(
        db,
        action="create",
        resource_type="municipality",
        user_id=current_user.get("sub"),
        resource_id=municipality.id,
        details={"name": municipality.name},
        ip_address=_get_ip(request),
    )
    return MunicipalityResponse.model_validate(municipality)


@router.put(
    "/municipalities/{municipality_id}",
    response_model=MunicipalityResponse,
    summary="Update a municipality",
)
async def update_municipality(
    municipality_id: str,
    body: MunicipalityUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_admin_key_or_jwt),
) -> MunicipalityResponse:
    """Update municipality details.

    Args:
        municipality_id: UUID of the municipality.
        body: Fields to update.
        request: FastAPI request for audit logging.
        db: Database session.
        current_user: Authenticated admin user.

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
    await log_action(
        db,
        action="update",
        resource_type="municipality",
        user_id=current_user.get("sub"),
        resource_id=municipality_id,
        details=body.model_dump(exclude_none=True),
        ip_address=_get_ip(request),
    )
    return MunicipalityResponse.model_validate(municipality)


@router.delete(
    "/municipalities/{municipality_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a municipality",
)
async def delete_municipality(
    municipality_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_superadmin),
) -> None:
    """Delete a municipality and all associated data (cascade).

    Only superadmins can delete municipalities.

    Args:
        municipality_id: UUID of the municipality.
        request: FastAPI request for audit logging.
        db: Database session.
        current_user: Must be superadmin.

    Raises:
        HTTPException: 404 if not found.
    """
    result = await db.execute(select(Municipality).where(Municipality.id == municipality_id))
    municipality = result.scalar_one_or_none()
    if not municipality:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Municipality not found")

    await log_action(
        db,
        action="delete",
        resource_type="municipality",
        user_id=current_user.get("sub"),
        resource_id=municipality_id,
        details={"name": municipality.name},
        ip_address=_get_ip(request),
    )
    await db.delete(municipality)
    await db.commit()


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
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_admin_key_or_jwt),
) -> AISystemResponse:
    """Register a new AI system.

    Args:
        body: AI system creation data.
        request: FastAPI request for audit logging.
        db: Database session.
        current_user: Authenticated admin user.

    Returns:
        Created AI system.

    Raises:
        HTTPException: 404 if municipality not found.
    """
    municipality = await registry_service.get_municipality(db, body.municipality_id)
    if not municipality:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Municipality not found",
        )

    system = await registry_service.create_ai_system(db, body)
    await log_action(
        db,
        action="create",
        resource_type="ai_system",
        user_id=current_user.get("sub"),
        resource_id=system.id,
        details={"name": system.name, "risk_category": system.risk_category},
        ip_address=_get_ip(request),
    )
    return AISystemResponse.model_validate(system)


@router.put(
    "/systems/{system_id}",
    response_model=AISystemResponse,
    summary="Update an AI system",
)
async def update_ai_system(
    system_id: str,
    body: AISystemUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_admin_key_or_jwt),
) -> AISystemResponse:
    """Update an existing AI system registration.

    Args:
        system_id: UUID of the AI system.
        body: Fields to update.
        request: FastAPI request for audit logging.
        db: Database session.
        current_user: Authenticated admin user.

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
    await log_action(
        db,
        action="update",
        resource_type="ai_system",
        user_id=current_user.get("sub"),
        resource_id=system_id,
        details=body.model_dump(exclude_none=True),
        ip_address=_get_ip(request),
    )
    return AISystemResponse.model_validate(system)


@router.delete(
    "/systems/{system_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an AI system",
)
async def delete_ai_system(
    system_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_admin_key_or_jwt),
) -> None:
    """Delete an AI system and all related FRIAs and complaints.

    Args:
        system_id: UUID of the AI system.
        request: FastAPI request for audit logging.
        db: Database session.
        current_user: Authenticated admin user.

    Raises:
        HTTPException: 404 if not found.
    """
    result = await db.execute(select(AISystem).where(AISystem.id == system_id))
    system = result.scalar_one_or_none()
    if not system:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI system not found")

    await log_action(
        db,
        action="delete",
        resource_type="ai_system",
        user_id=current_user.get("sub"),
        resource_id=system_id,
        details={"name": system.name},
        ip_address=_get_ip(request),
    )
    await db.delete(system)
    await db.commit()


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
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_admin_key_or_jwt),
) -> FRIAResponse:
    """Create a FRIA assessment for an AI system.

    Args:
        body: FRIA assessment data with scores for all 8 rights categories.
        request: FastAPI request for audit logging.
        db: Database session.
        current_user: Authenticated admin user.

    Returns:
        Created FRIA with calculated overall risk level.

    Raises:
        HTTPException: 404 if AI system not found.
    """
    system = await registry_service.get_ai_system(db, body.ai_system_id, body.municipality_id)
    if not system:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="AI system not found",
        )

    fria_service = FRIAService()
    fria = await fria_service.create_assessment(db, body)
    await log_action(
        db,
        action="create",
        resource_type="fria",
        user_id=current_user.get("sub"),
        resource_id=fria.id,
        details={"ai_system_id": body.ai_system_id, "risk_level": fria.overall_risk_level},
        ip_address=_get_ip(request),
    )
    return FRIAResponse.model_validate(fria)


@router.post(
    "/fria/wizard",
    response_model=FRIAResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create FRIA via wizard (auto-calculates risk level)",
)
async def create_fria_wizard(
    body: FRIAWizardCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_admin_key_or_jwt),
) -> FRIAResponse:
    """Create a FRIA via the wizard with auto-calculated overall risk.

    Args:
        body: FRIAWizardCreate — category scores, overall_risk_level auto-calculated.
        request: FastAPI request for audit logging.
        db: Database session.
        current_user: Authenticated admin user.

    Returns:
        Created FRIA with auto-calculated risk level.
    """
    system = await registry_service.get_ai_system(db, body.ai_system_id, body.municipality_id)
    if not system:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI system not found")

    overall_risk = body.calculate_risk_level()

    fria = FRIAAssessment(
        ai_system_id=body.ai_system_id,
        municipality_id=body.municipality_id,
        assessor_name=body.assessor_name,
        assessment_date=body.assessment_date,
        dignity_score=body.dignity_score,
        freedoms_score=body.freedoms_score,
        equality_score=body.equality_score,
        solidarity_score=body.solidarity_score,
        citizens_rights_score=body.citizens_rights_score,
        justice_score=body.justice_score,
        digital_rights_score=body.digital_rights_score,
        child_rights_score=body.child_rights_score,
        overall_risk_level=overall_risk,
        summary=body.summary,
        summary_en=body.summary_en,
        summary_sv=body.summary_sv,
        mitigation_measures=body.mitigation_measures,
        review_date=body.review_date,
        is_published=body.is_published,
    )
    db.add(fria)
    await db.flush()

    await log_action(
        db,
        action="create",
        resource_type="fria",
        user_id=current_user.get("sub"),
        resource_id=fria.id,
        details={"ai_system_id": body.ai_system_id, "risk_level": overall_risk, "wizard": True},
        ip_address=_get_ip(request),
    )
    await db.commit()
    await db.refresh(fria)
    return FRIAResponse.model_validate(fria)


@router.put(
    "/fria/{fria_id}",
    response_model=FRIAResponse,
    summary="Update a FRIA assessment",
)
async def update_fria(
    fria_id: str,
    body: dict,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_admin_key_or_jwt),
) -> FRIAResponse:
    """Update fields of an existing FRIA assessment.

    Args:
        fria_id: UUID of the FRIA.
        body: Dict of fields to update (partial update).
        request: FastAPI request for audit logging.
        db: Database session.
        current_user: Authenticated admin user.

    Returns:
        Updated FRIA.

    Raises:
        HTTPException: 404 if not found.
    """
    result = await db.execute(select(FRIAAssessment).where(FRIAAssessment.id == fria_id))
    fria = result.scalar_one_or_none()
    if not fria:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FRIA not found")

    allowed_fields = {
        "assessor_name", "assessment_date", "dignity_score", "freedoms_score",
        "equality_score", "solidarity_score", "citizens_rights_score", "justice_score",
        "digital_rights_score", "child_rights_score", "overall_risk_level",
        "summary", "summary_en", "summary_sv", "mitigation_measures",
        "review_date", "is_published",
    }
    for field, value in body.items():
        if field in allowed_fields:
            setattr(fria, field, value)

    db.add(fria)
    await log_action(
        db,
        action="update",
        resource_type="fria",
        user_id=current_user.get("sub"),
        resource_id=fria_id,
        details={k: v for k, v in body.items() if k in allowed_fields},
        ip_address=_get_ip(request),
    )
    await db.commit()
    await db.refresh(fria)
    return FRIAResponse.model_validate(fria)


@router.delete(
    "/fria/{fria_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a FRIA assessment",
)
async def delete_fria(
    fria_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_admin_key_or_jwt),
) -> None:
    """Delete a FRIA assessment.

    Args:
        fria_id: UUID of the FRIA.
        request: FastAPI request for audit logging.
        db: Database session.
        current_user: Authenticated admin user.

    Raises:
        HTTPException: 404 if not found.
    """
    result = await db.execute(select(FRIAAssessment).where(FRIAAssessment.id == fria_id))
    fria = result.scalar_one_or_none()
    if not fria:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FRIA not found")

    await log_action(
        db,
        action="delete",
        resource_type="fria",
        user_id=current_user.get("sub"),
        resource_id=fria_id,
        details={"ai_system_id": fria.ai_system_id},
        ip_address=_get_ip(request),
    )
    await db.delete(fria)
    await db.commit()


@router.post(
    "/fria/{fria_id}/publish",
    response_model=FRIAResponse,
    summary="Publish or unpublish a FRIA",
)
async def publish_fria(
    fria_id: str,
    request: Request,
    published: bool = Query(default=True),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_admin_key_or_jwt),
) -> FRIAResponse:
    """Toggle the published status of a FRIA assessment.

    Args:
        fria_id: UUID of the FRIA.
        request: FastAPI request for audit logging.
        published: True to publish, False to unpublish.
        db: Database session.
        current_user: Authenticated admin user.

    Returns:
        Updated FRIA.
    """
    result = await db.execute(select(FRIAAssessment).where(FRIAAssessment.id == fria_id))
    fria = result.scalar_one_or_none()
    if not fria:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FRIA not found")

    fria.is_published = published
    db.add(fria)
    await log_action(
        db,
        action="publish",
        resource_type="fria",
        user_id=current_user.get("sub"),
        resource_id=fria_id,
        details={"published": published},
        ip_address=_get_ip(request),
    )
    await db.commit()
    await db.refresh(fria)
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
    current_user: dict = Depends(require_admin_key_or_jwt),
) -> PaginatedResponse[ComplaintResponse]:
    """List complaints with optional filtering.

    Args:
        municipality_id: Filter by municipality.
        complaint_status: Filter by status.
        complaint_type: Filter by type.
        page: Page number.
        page_size: Items per page.
        db: Database session.
        current_user: Authenticated admin user.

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
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_admin_key_or_jwt),
) -> ComplaintResponse:
    """Update complaint status, route, or response.

    Args:
        complaint_id: UUID of the complaint.
        body: Fields to update.
        request: FastAPI request for audit logging.
        db: Database session.
        current_user: Authenticated admin user.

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

    updates = body.model_dump(exclude_none=True)
    for field, value in updates.items():
        setattr(complaint, field, value)

    db.add(complaint)
    await log_action(
        db,
        action="update",
        resource_type="complaint",
        user_id=current_user.get("sub"),
        resource_id=complaint_id,
        details=updates,
        ip_address=_get_ip(request),
    )
    await db.commit()
    await db.refresh(complaint)
    return ComplaintResponse.model_validate(complaint)


# ---------------------------------------------------------------------------
# Statistics (backward-compatible legacy endpoint)
# ---------------------------------------------------------------------------


@router.get(
    "/stats",
    response_model=AdminStats,
    summary="Dashboard statistics (legacy)",
)
async def get_stats(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_admin_key_or_jwt),
) -> AdminStats:
    """Get dashboard statistics across all municipalities.

    Args:
        db: Database session.
        current_user: Authenticated admin user.

    Returns:
        Aggregated statistics.
    """
    from app.models import ChatSession

    total_municipalities = (await db.execute(select(func.count(Municipality.id)))).scalar() or 0
    total_ai_systems = (await db.execute(select(func.count(AISystem.id)))).scalar() or 0
    total_complaints = (await db.execute(select(func.count(Complaint.id)))).scalar() or 0
    total_fria = (await db.execute(select(func.count(FRIAAssessment.id)))).scalar() or 0
    total_sessions = (await db.execute(select(func.count(ChatSession.id)))).scalar() or 0

    risk_rows = (
        await db.execute(
            select(AISystem.risk_category, func.count(AISystem.id)).group_by(
                AISystem.risk_category
            )
        )
    ).all()
    systems_by_risk = {row[0]: row[1] for row in risk_rows}

    status_rows = (
        await db.execute(
            select(AISystem.status, func.count(AISystem.id)).group_by(AISystem.status)
        )
    ).all()
    systems_by_status = {row[0]: row[1] for row in status_rows}

    type_rows = (
        await db.execute(
            select(Complaint.type, func.count(Complaint.id)).group_by(Complaint.type)
        )
    ).all()
    complaints_by_type = {row[0]: row[1] for row in type_rows}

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


# ---------------------------------------------------------------------------
# Audit log
# ---------------------------------------------------------------------------


@router.get(
    "/audit-log",
    response_model=AuditLogList,
    summary="Paginated audit trail",
)
async def get_audit_log(
    action: str | None = Query(default=None),
    resource_type: str | None = Query(default=None),
    user_id: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_admin_key_or_jwt),
) -> AuditLogList:
    """Return paginated audit log entries.

    Args:
        action: Filter by action type.
        resource_type: Filter by resource type.
        user_id: Filter by user who performed the action.
        page: Page number.
        page_size: Items per page.
        db: Database session.
        current_user: Authenticated admin user.

    Returns:
        Paginated audit log.
    """
    q = select(AuditLog)
    count_q = select(func.count(AuditLog.id))

    if action:
        q = q.where(AuditLog.action == action)
        count_q = count_q.where(AuditLog.action == action)
    if resource_type:
        q = q.where(AuditLog.resource_type == resource_type)
        count_q = count_q.where(AuditLog.resource_type == resource_type)
    if user_id:
        q = q.where(AuditLog.user_id == user_id)
        count_q = count_q.where(AuditLog.user_id == user_id)

    total = (await db.execute(count_q)).scalar() or 0
    offset = (page - 1) * page_size
    q = q.order_by(AuditLog.created_at.desc()).offset(offset).limit(page_size)
    rows = (await db.execute(q)).scalars().all()

    pages = max(1, (total + page_size - 1) // page_size)
    items = [AuditLogResponse.model_validate(r) for r in rows]
    return AuditLogList(items=items, total=total, page=page, page_size=page_size, pages=pages)


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------


@router.get(
    "/analytics",
    response_model=AnalyticsResponse,
    summary="Usage analytics with time range",
)
async def get_analytics(
    municipality_id: str | None = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_admin_key_or_jwt),
) -> AnalyticsResponse:
    """Return usage analytics dashboard data.

    Args:
        municipality_id: Filter to a specific municipality.
        days: Number of past days to include.
        db: Database session.
        current_user: Authenticated admin user.

    Returns:
        AnalyticsResponse with stats and popular questions.
    """
    stats_dict = await get_dashboard_stats(db, municipality_id=municipality_id, days=days)
    popular = await get_popular_questions(db, municipality_id=municipality_id)

    stats = DashboardStats(**stats_dict)
    return AnalyticsResponse(
        stats=stats,
        popular_questions=popular,
        generated_at=datetime.now(tz=UTC),
    )


# ---------------------------------------------------------------------------
# Export endpoints
# ---------------------------------------------------------------------------


@router.get(
    "/export/systems",
    summary="Export AI systems as CSV",
    responses={200: {"content": {"text/csv": {}}}},
)
async def export_systems_csv(
    municipality_id: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_admin_key_or_jwt),
    request: Request = None,  # type: ignore[assignment]
) -> StreamingResponse:
    """Export all AI systems as a CSV file.

    Args:
        municipality_id: Optional filter by municipality.
        db: Database session.
        current_user: Authenticated admin user.
        request: FastAPI request for audit logging.

    Returns:
        StreamingResponse with CSV content.
    """
    q = select(AISystem)
    if municipality_id:
        q = q.where(AISystem.municipality_id == municipality_id)
    q = q.order_by(AISystem.created_at.asc())
    systems = (await db.execute(q)).scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "id", "municipality_id", "name", "name_en", "provider", "department",
        "risk_category", "eu_ai_act_category", "is_decision_making", "status",
        "deployment_date", "last_audit_date", "vendor", "documentation_url",
        "created_at", "updated_at",
    ])
    for s in systems:
        writer.writerow([
            s.id, s.municipality_id, s.name, s.name_en, s.provider, s.department,
            s.risk_category, s.eu_ai_act_category or "", s.is_decision_making, s.status,
            s.deployment_date or "", s.last_audit_date or "",
            s.vendor or "", s.documentation_url or "",
            s.created_at.isoformat() if s.created_at else "",
            s.updated_at.isoformat() if s.updated_at else "",
        ])

    if request:
        await log_action(
            db,
            action="export",
            resource_type="ai_system",
            user_id=current_user.get("sub"),
            details={"format": "csv", "count": len(systems), "municipality_id": municipality_id},
            ip_address=_get_ip(request),
        )
        await db.commit()

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=ai_systems.csv"},
    )


@router.get(
    "/export/complaints",
    summary="Export complaints as CSV",
    responses={200: {"content": {"text/csv": {}}}},
)
async def export_complaints_csv(
    municipality_id: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_admin_key_or_jwt),
    request: Request = None,  # type: ignore[assignment]
) -> StreamingResponse:
    """Export complaints as a CSV file (anonymised — no personal data).

    Args:
        municipality_id: Optional filter by municipality.
        db: Database session.
        current_user: Authenticated admin user.
        request: FastAPI request for audit logging.

    Returns:
        StreamingResponse with CSV content.
    """
    q = select(Complaint)
    if municipality_id:
        q = q.where(Complaint.municipality_id == municipality_id)
    q = q.order_by(Complaint.created_at.asc())
    complaints = (await db.execute(q)).scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "citizen_reference", "municipality_id", "ai_system_id", "type",
        "subject", "status", "routed_to", "citizen_language",
        "created_at", "updated_at", "resolved_at",
    ])
    for c in complaints:
        writer.writerow([
            c.citizen_reference, c.municipality_id, c.ai_system_id or "",
            c.type, c.subject, c.status, c.routed_to or "", c.citizen_language,
            c.created_at.isoformat() if c.created_at else "",
            c.updated_at.isoformat() if c.updated_at else "",
            c.resolved_at.isoformat() if c.resolved_at else "",
        ])

    if request:
        await log_action(
            db,
            action="export",
            resource_type="complaint",
            user_id=current_user.get("sub"),
            details={"format": "csv", "count": len(complaints), "municipality_id": municipality_id},
            ip_address=_get_ip(request),
        )
        await db.commit()

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=complaints.csv"},
    )


@router.get(
    "/export/fria/{system_id}",
    summary="Export FRIA as JSON (EU database format)",
    responses={200: {"content": {"application/json": {}}}},
)
async def export_fria_json(
    system_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_admin_key_or_jwt),
    request: Request = None,  # type: ignore[assignment]
) -> Response:
    """Export the latest FRIA assessment as structured JSON for EU database submission.

    The JSON structure follows Art. 27 EU AI Act reporting obligations and
    the EU AI Act database schema at https://database.euaiact.eu/

    Args:
        system_id: UUID of the AI system.
        db: Database session.
        current_user: Authenticated admin user.
        request: FastAPI request for audit logging.

    Returns:
        JSON response with FRIA data.

    Raises:
        HTTPException: 404 if AI system or FRIA not found.
    """
    # Fetch system
    sys_result = await db.execute(select(AISystem).where(AISystem.id == system_id))
    system = sys_result.scalar_one_or_none()
    if not system:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI system not found")

    # Fetch latest FRIA
    fria_result = await db.execute(
        select(FRIAAssessment)
        .where(FRIAAssessment.ai_system_id == system_id)
        .order_by(FRIAAssessment.created_at.desc())
        .limit(1)
    )
    fria = fria_result.scalar_one_or_none()
    if not fria:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No FRIA found for this system")

    export_data: dict[str, Any] = {
        "schema_version": "1.0",
        "export_date": datetime.now(tz=UTC).isoformat(),
        "eu_ai_act_article": "Art. 27",
        "ai_system": {
            "id": system.id,
            "name": system.name,
            "name_en": system.name_en,
            "provider": system.provider,
            "risk_category": system.risk_category,
            "eu_ai_act_category": system.eu_ai_act_category,
            "municipality_id": system.municipality_id,
            "deployment_date": str(system.deployment_date) if system.deployment_date else None,
        },
        "fria": {
            "id": fria.id,
            "assessor_name": fria.assessor_name,
            "assessment_date": str(fria.assessment_date),
            "overall_risk_level": fria.overall_risk_level,
            "is_published": fria.is_published,
            "scores": {
                "dignity": fria.dignity_score,
                "freedoms": fria.freedoms_score,
                "equality": fria.equality_score,
                "solidarity": fria.solidarity_score,
                "citizens_rights": fria.citizens_rights_score,
                "justice": fria.justice_score,
                "digital_rights": fria.digital_rights_score,
                "child_rights": fria.child_rights_score,
            },
            "summary_fi": fria.summary,
            "summary_en": fria.summary_en,
            "summary_sv": fria.summary_sv,
            "mitigation_measures": fria.mitigation_measures,
            "review_date": str(fria.review_date) if fria.review_date else None,
            "created_at": fria.created_at.isoformat() if fria.created_at else None,
        },
    }

    if request:
        await log_action(
            db,
            action="export",
            resource_type="fria",
            user_id=current_user.get("sub"),
            resource_id=fria.id,
            details={"format": "json", "system_id": system_id},
            ip_address=_get_ip(request),
        )
        await db.commit()

    return Response(
        content=json.dumps(export_data, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={
            "Content-Disposition": f"attachment; filename=fria_{system_id[:8]}.json"
        },
    )
