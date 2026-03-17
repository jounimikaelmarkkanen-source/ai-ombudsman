"""AI-Ombudsman FastAPI application.

Entry point for the application. Configures:
- CORS middleware
- All API routers
- Startup: table creation + seed data
- OpenAPI metadata

EU AI Act context: This service itself is a transparency tool helping
municipalities fulfil their Art. 13 and Art. 49 obligations.
"""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import create_all_tables
from app.routers import admin, auth, chat, complaints, health, registry
from app.seed.data import seed_if_empty

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan handler.

    Runs on startup: creates database tables, seeds demo data.
    Runs on shutdown: nothing needed for SQLite/aiosqlite.

    Args:
        app: The FastAPI application instance.

    Yields:
        None — control returns to FastAPI for request handling.
    """
    logger.info("Starting AI-Ombudsman v%s", settings.APP_VERSION)

    # Create all tables (no-op if they already exist)
    await create_all_tables()
    logger.info("Database tables ready")

    # Seed demo data if database is empty
    if settings.SEED_ON_STARTUP:
        from app.database import AsyncSessionLocal
        async with AsyncSessionLocal() as db:
            seeded = await seed_if_empty(db)
            if seeded:
                logger.info("Demo data seeded successfully")

    logger.info("AI-Ombudsman is ready — LLM provider: %s", settings.LLM_PROVIDER)
    yield

    logger.info("AI-Ombudsman shutting down")


# ---------------------------------------------------------------------------
# Application instance
# ---------------------------------------------------------------------------

app = FastAPI(
    title=settings.APP_TITLE,
    description=(
        "**AI-Ombudsman** is a citizen-facing AI transparency tool for municipalities, "
        "built for EU AI Act compliance.\n\n"
        "It helps citizens:\n"
        "- Understand which AI systems the municipality uses (Art. 13, Art. 49 EU AI Act)\n"
        "- Get plain language explanations of AI-assisted decisions (Art. 86)\n"
        "- File complaints and information requests (Art. 85, GDPR Art. 15-22)\n"
        "- Access Fundamental Rights Impact Assessments (Art. 27)\n\n"
        "**Supported languages:** Finnish (fi), English (en), Swedish (sv)\n\n"
        "**EU AI Act in force:** 1 August 2024 | General obligations: 2 August 2026\n\n"
        "**National supervisory authority:** Traficom (Finland)"
    ),
    version=settings.APP_VERSION,
    license_info={
        "name": "EUPL-1.2",
        "url": "https://joinup.ec.europa.eu/collection/eupl/eupl-text-eupl-12",
    },
    contact={
        "name": "AI-Ombudsman",
        "url": "https://github.com/openclaw/ai-ombudsman",
    },
    openapi_tags=[
        {
            "name": "health",
            "description": "Health check endpoint",
        },
        {
            "name": "registry",
            "description": (
                "Public AI system registry — no authentication required. "
                "Fulfils Art. 49 EU AI Act transparency obligations."
            ),
        },
        {
            "name": "chat",
            "description": (
                "Citizen chat with AI-Ombudsman. "
                "Plain language explanations of AI use and citizen rights."
            ),
        },
        {
            "name": "complaints",
            "description": (
                "File complaints and information requests. "
                "Anonymous tracking by reference code."
            ),
        },
        {
            "name": "admin",
            "description": (
                "Municipality administration endpoints — require JWT Bearer token or X-Admin-Key header. "
                "Register AI systems, manage FRIAs, respond to complaints."
            ),
        },
        {
            "name": "auth",
            "description": (
                "Authentication endpoints. Login with email/password to get a JWT token. "
                "Use 'Authorization: Bearer <token>' header for admin endpoints."
            ),
        },
    ],
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# CORS middleware
# ---------------------------------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count"],
)

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(registry.router)
app.include_router(chat.router)
app.include_router(complaints.router)
app.include_router(admin.router)


# ---------------------------------------------------------------------------
# Root redirect
# ---------------------------------------------------------------------------


@app.get("/", include_in_schema=False)
async def root() -> dict:
    """Root endpoint — redirect hint to API docs."""
    return {
        "service": "AI-Ombudsman",
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/health",
    }
