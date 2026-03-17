"""Analytics service for usage tracking and dashboard statistics.

Events are written non-blocking (best-effort). Stats queries aggregate
data from both analytics_events and the core tables.
"""

import asyncio
import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import AISystem, AnalyticsEvent, ChatMessage, ChatSession, Complaint, FRIAAssessment

logger = logging.getLogger(__name__)


async def track_event(
    db: AsyncSession,
    event_type: str,
    municipality_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    session_id: str | None = None,
    language: str = "fi",
) -> None:
    """Record an analytics event.

    Non-blocking — errors are swallowed so tracking never slows responses.

    Args:
        db: Database session.
        event_type: Event type string.
        municipality_id: Associated municipality UUID.
        metadata: Additional event metadata (JSON-serialisable dict).
        session_id: Chat session UUID for correlation.
        language: Language of the request (fi/en/sv).
    """
    if not settings.ANALYTICS_ENABLED:
        return
    try:
        event = AnalyticsEvent(
            municipality_id=municipality_id,
            event_type=event_type,
            metadata_json=json.dumps(metadata, ensure_ascii=False, default=str) if metadata else None,
            session_id=session_id,
            language=language,
        )
        db.add(event)
    except Exception as exc:
        logger.debug("Analytics tracking failed (non-fatal): %s", exc)


async def get_dashboard_stats(
    db: AsyncSession,
    municipality_id: str | None = None,
    days: int = 30,
) -> dict[str, Any]:
    """Compute dashboard statistics.

    Args:
        db: Database session.
        municipality_id: Filter to a specific municipality (None = all).
        days: Number of past days to include in time-series stats.

    Returns:
        Dict with aggregated statistics.
    """
    since = datetime.now(tz=UTC) - timedelta(days=days)

    # Helper: add municipality filter
    def _mf(col: Any) -> Any:
        return col == municipality_id if municipality_id else col.isnot(None) | col.is_(None)

    # -- Totals from core tables --
    sys_q = select(func.count(AISystem.id))
    complaint_q = select(func.count(Complaint.id))
    fria_q = select(func.count(FRIAAssessment.id))
    session_q = select(func.count(ChatSession.id))

    if municipality_id:
        sys_q = sys_q.where(AISystem.municipality_id == municipality_id)
        complaint_q = complaint_q.where(Complaint.municipality_id == municipality_id)
        fria_q = fria_q.where(FRIAAssessment.municipality_id == municipality_id)
        session_q = session_q.where(ChatSession.municipality_id == municipality_id)

    total_systems = (await db.execute(sys_q)).scalar() or 0
    total_complaints = (await db.execute(complaint_q)).scalar() or 0
    total_fria = (await db.execute(fria_q)).scalar() or 0
    total_sessions = (await db.execute(session_q)).scalar() or 0

    # Total messages
    msg_q = select(func.count(ChatMessage.id))
    if municipality_id:
        msg_q = msg_q.join(ChatSession, ChatMessage.session_id == ChatSession.id).where(
            ChatSession.municipality_id == municipality_id
        )
    total_messages = (await db.execute(msg_q)).scalar() or 0

    # -- Systems by risk --
    sys_risk_q = select(AISystem.risk_category, func.count(AISystem.id)).group_by(
        AISystem.risk_category
    )
    if municipality_id:
        sys_risk_q = sys_risk_q.where(AISystem.municipality_id == municipality_id)
    systems_by_risk = dict((await db.execute(sys_risk_q)).all())

    # -- Complaints by status --
    cstatus_q = select(Complaint.status, func.count(Complaint.id)).group_by(Complaint.status)
    if municipality_id:
        cstatus_q = cstatus_q.where(Complaint.municipality_id == municipality_id)
    complaints_by_status = dict((await db.execute(cstatus_q)).all())

    # -- Complaints by type --
    ctype_q = select(Complaint.type, func.count(Complaint.id)).group_by(Complaint.type)
    if municipality_id:
        ctype_q = ctype_q.where(Complaint.municipality_id == municipality_id)
    complaints_by_type = dict((await db.execute(ctype_q)).all())

    # -- Top viewed systems (from analytics_events) --
    top_sys_q = (
        select(AnalyticsEvent.metadata_json, func.count(AnalyticsEvent.id).label("views"))
        .where(AnalyticsEvent.event_type == "system_view")
        .group_by(AnalyticsEvent.metadata_json)
        .order_by(func.count(AnalyticsEvent.id).desc())
        .limit(5)
    )
    if municipality_id:
        top_sys_q = top_sys_q.where(AnalyticsEvent.municipality_id == municipality_id)
    top_rows = (await db.execute(top_sys_q)).all()
    top_viewed_systems: list[dict[str, Any]] = []
    for row in top_rows:
        try:
            meta = json.loads(row[0]) if row[0] else {}
            top_viewed_systems.append(
                {"id": meta.get("system_id"), "name": meta.get("system_name", ""), "views": row[1]}
            )
        except Exception:
            pass

    # -- Messages per day (last N days) --
    # SQLite-compatible date truncation
    messages_by_day: list[dict[str, Any]] = []
    try:
        day_q_result = await db.execute(
            text(
                "SELECT DATE(created_at) as day, COUNT(*) as cnt "
                "FROM chat_messages "
                "GROUP BY DATE(created_at) "
                "ORDER BY day ASC "
                f"LIMIT {days}"
            )
        )
        messages_by_day = [{"date": str(row[0]), "count": row[1]} for row in day_q_result.all()]
    except Exception as exc:
        logger.debug("messages_by_day query failed: %s", exc)

    # -- Language distribution --
    lang_q = select(AnalyticsEvent.language, func.count(AnalyticsEvent.id)).group_by(
        AnalyticsEvent.language
    )
    if municipality_id:
        lang_q = lang_q.where(AnalyticsEvent.municipality_id == municipality_id)
    language_distribution = dict((await db.execute(lang_q)).all())

    # -- Average complaint response time --
    avg_hours: float | None = None
    try:
        resolved_q = select(Complaint.created_at, Complaint.resolved_at).where(
            Complaint.resolved_at.isnot(None)
        )
        if municipality_id:
            resolved_q = resolved_q.where(Complaint.municipality_id == municipality_id)
        resolved_rows = (await db.execute(resolved_q)).all()
        if resolved_rows:
            deltas = []
            for created, resolved in resolved_rows:
                if resolved and created:
                    # Ensure tz-aware comparison
                    if hasattr(resolved, "replace"):
                        diff = (resolved - created).total_seconds() / 3600
                        deltas.append(diff)
            avg_hours = round(sum(deltas) / len(deltas), 1) if deltas else None
    except Exception as exc:
        logger.debug("avg_response_time query failed: %s", exc)

    return {
        "total_chat_sessions": total_sessions,
        "total_messages": total_messages,
        "total_complaints": total_complaints,
        "total_system_views": total_systems,
        "total_fria_assessments": total_fria,
        "complaints_by_status": complaints_by_status,
        "complaints_by_type": complaints_by_type,
        "systems_by_risk": systems_by_risk,
        "top_viewed_systems": top_viewed_systems,
        "messages_by_day": messages_by_day,
        "language_distribution": language_distribution,
        "avg_response_time_hours": avg_hours,
    }


async def get_popular_questions(
    db: AsyncSession,
    municipality_id: str | None = None,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Return the most common search/chat topics.

    Args:
        db: Database session.
        municipality_id: Optional municipality filter.
        limit: Maximum number of results.

    Returns:
        List of dicts with 'query' and 'count'.
    """
    q = (
        select(AnalyticsEvent.metadata_json, func.count(AnalyticsEvent.id).label("cnt"))
        .where(AnalyticsEvent.event_type == "search")
        .group_by(AnalyticsEvent.metadata_json)
        .order_by(func.count(AnalyticsEvent.id).desc())
        .limit(limit)
    )
    if municipality_id:
        q = q.where(AnalyticsEvent.municipality_id == municipality_id)

    rows = (await db.execute(q)).all()
    results: list[dict[str, Any]] = []
    for row in rows:
        try:
            meta = json.loads(row[0]) if row[0] else {}
            results.append({"query": meta.get("q", ""), "count": row[1]})
        except Exception:
            pass
    return results
