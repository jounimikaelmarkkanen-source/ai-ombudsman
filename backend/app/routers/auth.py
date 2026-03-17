"""Authentication endpoints.

Provides JWT login, registration, profile management.
All passwords are hashed with PBKDF2-HMAC-SHA256 (stdlib only).

EU AI Act note: User accounts are used for admin operations on the
municipality AI register (Art. 49) and FRIA management (Art. 27).
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    require_admin,
    require_superadmin,
    verify_password,
)
from app.database import get_db
from app.models import User
from app.schemas import (
    LoginRequest,
    LoginResponse,
    UserCreate,
    UserList,
    UserResponse,
)
from app.services.audit import log_action

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _get_ip(request: Request) -> str | None:
    """Extract client IP from request, considering X-Forwarded-For."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------


@router.post(
    "/login",
    response_model=LoginResponse,
    summary="Login and get JWT token",
)
async def login(
    body: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> LoginResponse:
    """Authenticate with email and password.

    Args:
        body: LoginRequest with email and password.
        request: FastAPI request for IP logging.
        db: Database session.

    Returns:
        JWT access token and user info.

    Raises:
        HTTPException: 401 if credentials are invalid or account is inactive.
    """
    result = await db.execute(select(User).where(User.email == body.email.lower()))
    user = result.scalar_one_or_none()

    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is disabled.",
        )

    # Update last login
    from datetime import UTC, datetime
    user.last_login = datetime.now(tz=UTC)
    db.add(user)

    token = create_access_token(
        {
            "sub": user.id,
            "role": user.role,
            "municipality_id": user.municipality_id,
            "email": user.email,
            "name": user.name,
        }
    )

    await log_action(
        db,
        action="login",
        resource_type="user",
        user_id=user.id,
        resource_id=user.id,
        details={"email": user.email},
        ip_address=_get_ip(request),
    )
    await db.commit()

    return LoginResponse(
        access_token=token,
        token_type="bearer",
        user=UserResponse.model_validate(user),
    )


# ---------------------------------------------------------------------------
# Current user
# ---------------------------------------------------------------------------


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user profile",
)
async def get_me(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Return the currently authenticated user's profile.

    Args:
        current_user: Token payload from JWT dependency.
        db: Database session.

    Returns:
        UserResponse with profile data.

    Raises:
        HTTPException: 404 if user not found (token valid but user deleted).
    """
    user_id = current_user.get("sub")
    if user_id == "legacy-api-key":
        # Synthetic user for API-key auth
        return UserResponse(
            id="legacy-api-key",
            email="apikey@system",
            name="API Key User",
            role="admin",
            municipality_id=None,
            is_active=True,
            last_login=None,
            created_at=None,
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return UserResponse.model_validate(user)


@router.put(
    "/me",
    response_model=UserResponse,
    summary="Update own profile",
)
async def update_me(
    body: dict,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Update the current user's profile (name only).

    Args:
        body: Dict with optional 'name' field.
        current_user: Token payload.
        db: Database session.

    Returns:
        Updated UserResponse.
    """
    user_id = current_user.get("sub")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if "name" in body and body["name"]:
        user.name = str(body["name"])[:255]
    db.add(user)
    await db.commit()
    return UserResponse.model_validate(user)


@router.post(
    "/change-password",
    summary="Change own password",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def change_password(
    body: dict,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Change the current user's password.

    Args:
        body: Dict with 'current_password' and 'new_password'.
        current_user: Token payload.
        db: Database session.

    Raises:
        HTTPException: 400 if current password is wrong or fields missing.
    """
    user_id = current_user.get("sub")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    current_pw = body.get("current_password", "")
    new_pw = body.get("new_password", "")
    if not current_pw or not new_pw:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="current_password and new_password are required.",
        )
    if len(new_pw) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="new_password must be at least 8 characters.",
        )
    if not verify_password(current_pw, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    user.password_hash = hash_password(new_pw)
    db.add(user)
    await db.commit()


# ---------------------------------------------------------------------------
# User management (admin only)
# ---------------------------------------------------------------------------


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new user (admin only)",
)
async def register(
    body: UserCreate,
    request: Request,
    current_user: dict = Depends(require_superadmin),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Create a new admin or municipality user.

    Only superadmins (role="admin") can create users.

    Args:
        body: UserCreate with email, password, name, role, municipality_id.
        request: FastAPI request for IP logging.
        current_user: Must be superadmin.
        db: Database session.

    Returns:
        Created UserResponse.

    Raises:
        HTTPException: 409 if email already exists.
    """
    existing = await db.execute(select(User).where(User.email == body.email.lower()))
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        )

    user = User(
        email=body.email.lower(),
        password_hash=hash_password(body.password),
        name=body.name,
        role=body.role,
        municipality_id=body.municipality_id,
        is_active=True,
    )
    db.add(user)
    await db.flush()

    await log_action(
        db,
        action="create",
        resource_type="user",
        user_id=current_user.get("sub"),
        resource_id=user.id,
        details={"email": user.email, "role": user.role},
        ip_address=_get_ip(request),
    )
    await db.commit()
    return UserResponse.model_validate(user)


@router.get(
    "/users",
    response_model=list[UserList],
    summary="List all users (admin only)",
)
async def list_users(
    current_user: dict = Depends(require_superadmin),
    db: AsyncSession = Depends(get_db),
) -> list[UserList]:
    """Return all users.

    Args:
        current_user: Must be superadmin.
        db: Database session.

    Returns:
        List of UserList items.
    """
    result = await db.execute(select(User).order_by(User.created_at.desc()))
    users = result.scalars().all()
    return [UserList.model_validate(u) for u in users]


@router.put(
    "/users/{user_id}/deactivate",
    response_model=UserResponse,
    summary="Deactivate a user (admin only)",
)
async def deactivate_user(
    user_id: str,
    request: Request,
    current_user: dict = Depends(require_superadmin),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Deactivate (soft-delete) a user account.

    Args:
        user_id: UUID of the user to deactivate.
        request: FastAPI request for IP logging.
        current_user: Must be superadmin.
        db: Database session.

    Raises:
        HTTPException: 404 if not found. 400 if trying to deactivate own account.
    """
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user.id == current_user.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot deactivate your own account."
        )

    user.is_active = False
    db.add(user)
    await log_action(
        db,
        action="update",
        resource_type="user",
        user_id=current_user.get("sub"),
        resource_id=user.id,
        details={"action": "deactivate"},
        ip_address=_get_ip(request),
    )
    await db.commit()
    return UserResponse.model_validate(user)
