"""Audit logging service.

Records all admin write operations to the audit_logs table.
Non-blocking: errors are swallowed and logged — audit failures
must not break the primary operation.
"""

import json
import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog

logger = logging.getLogger(__name__)


async def log_action(
    db: AsyncSession,
    action: str,
    resource_type: str,
    user_id: str | None = None,
    resource_id: str | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> None:
    """Write an audit log entry.

    Args:
        db: Database session.
        action: Action performed ("create", "update", "delete", "login", "export", "publish").
        resource_type: Type of resource ("ai_system", "municipality", "fria", "complaint", "user").
        user_id: UUID of the user performing the action (None for anonymous/system).
        resource_id: UUID of the affected resource.
        details: Additional details as a dict (will be JSON-serialised).
        ip_address: Client IP address.
    """
    try:
        entry = AuditLog(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=json.dumps(details, ensure_ascii=False, default=str) if details else None,
            ip_address=ip_address,
        )
        db.add(entry)
        # No explicit flush — will be committed with the parent transaction
    except Exception as exc:
        # Audit failures must not break the request
        logger.warning("Audit log write failed: %s", exc)
