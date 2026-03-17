"""Health check endpoint.

Returns application status, version, and database connectivity.
Used by load balancers, monitoring systems, and uptime checks.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(db: AsyncSession = Depends(get_db)) -> HealthResponse:
    """Return application health status.

    Checks database connectivity by executing a trivial query.

    Returns:
        HealthResponse with status "ok", "degraded", or "error".
    """
    db_status = "connected"
    overall_status = "ok"

    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"
        overall_status = "degraded"

    return HealthResponse(
        status=overall_status,
        version=settings.APP_VERSION,
        database=db_status,
        llm_provider=settings.LLM_PROVIDER,
        timestamp=datetime.now(tz=UTC),
    )
