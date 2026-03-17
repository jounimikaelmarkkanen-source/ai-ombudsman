"""Registry CRUD operations for municipalities, AI systems, and FRIAs.

This module is the data access layer for the public registry.
All mutating operations go through here for consistent validation
and to keep routers thin.

EU AI Act references:
- Art. 49: Public registry of high-risk AI systems
- Art. 6 + Annex III: High-risk system classification
"""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.i18n import t
from app.models import AISystem, FRIAAssessment, Municipality
from app.schemas import (
    AISystemCreate,
    AISystemList,
    AISystemPublic,
    AISystemUpdate,
    FRIAPublic,
    MunicipalityCreate,
    MunicipalityList,
    MunicipalityUpdate,
)

# -----------------------------------------------------------------------
# EU AI Act article references per risk level (Art. 6, Annex III)
# -----------------------------------------------------------------------

_RISK_ARTICLES: dict[str, list[str]] = {
    "unacceptable": ["Art. 5"],  # Prohibited practices
    "high": ["Art. 6", "Art. 9", "Art. 10", "Art. 13", "Art. 14", "Art. 15", "Art. 49"],
    "limited": ["Art. 50"],  # Transparency obligations only
    "minimal": [],
}

_RISK_LABELS: dict[str, dict[str, str]] = {
    "unacceptable": {
        "fi": "Kielletty",
        "en": "Prohibited",
        "sv": "Förbjuden",
    },
    "high": {
        "fi": "Korkea riski",
        "en": "High risk",
        "sv": "Hög risk",
    },
    "limited": {
        "fi": "Rajallinen riski",
        "en": "Limited risk",
        "sv": "Begränsad risk",
    },
    "minimal": {
        "fi": "Minimaalinen riski",
        "en": "Minimal risk",
        "sv": "Minimal risk",
    },
}

_RISK_LEVEL_LABELS: dict[str, dict[str, str]] = {
    "low": {"fi": "Matala riski", "en": "Low risk", "sv": "Låg risk"},
    "medium": {"fi": "Kohtalainen riski", "en": "Medium risk", "sv": "Medelhög risk"},
    "high": {"fi": "Korkea riski", "en": "High risk", "sv": "Hög risk"},
    "critical": {"fi": "Kriittinen riski", "en": "Critical risk", "sv": "Kritisk risk"},
}


# -----------------------------------------------------------------------
# Municipality operations
# -----------------------------------------------------------------------


async def list_municipalities(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 20,
    active_only: bool = True,
) -> tuple[list[MunicipalityList], int]:
    """List municipalities with pagination.

    Args:
        db: Database session.
        page: Page number (1-based).
        page_size: Items per page.
        active_only: If True, return only active municipalities.

    Returns:
        Tuple of (list of MunicipalityList items, total count).
    """
    query = select(Municipality)
    count_query = select(func.count(Municipality.id))

    if active_only:
        query = query.where(Municipality.is_active == True)  # noqa: E712
        count_query = count_query.where(Municipality.is_active == True)  # noqa: E712

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    offset = (page - 1) * page_size
    query = query.order_by(Municipality.name).offset(offset).limit(page_size)
    result = await db.execute(query)
    municipalities = result.scalars().all()

    items = [MunicipalityList.model_validate(m) for m in municipalities]
    return items, total


async def get_municipality(
    db: AsyncSession,
    municipality_id: str,
) -> Municipality | None:
    """Get a municipality by ID.

    Args:
        db: Database session.
        municipality_id: UUID string of the municipality.

    Returns:
        Municipality ORM object or None if not found.
    """
    result = await db.execute(
        select(Municipality).where(Municipality.id == municipality_id)
    )
    return result.scalar_one_or_none()


async def create_municipality(
    db: AsyncSession,
    data: MunicipalityCreate,
) -> Municipality:
    """Create a new municipality.

    Args:
        db: Database session.
        data: Municipality creation data.

    Returns:
        Created Municipality ORM object.
    """
    municipality = Municipality(**data.model_dump())
    db.add(municipality)
    await db.flush()
    return municipality


async def update_municipality(
    db: AsyncSession,
    municipality_id: str,
    data: MunicipalityUpdate,
) -> Municipality | None:
    """Update municipality fields.

    Args:
        db: Database session.
        municipality_id: UUID of municipality to update.
        data: Fields to update (only non-None fields are changed).

    Returns:
        Updated Municipality or None if not found.
    """
    municipality = await get_municipality(db, municipality_id)
    if not municipality:
        return None

    for field, value in data.model_dump(exclude_none=True).items():
        setattr(municipality, field, value)

    db.add(municipality)
    return municipality


# -----------------------------------------------------------------------
# AI system operations
# -----------------------------------------------------------------------


async def list_ai_systems(
    db: AsyncSession,
    municipality_id: str,
    language: str = "fi",
    risk_category: str | None = None,
    department: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[AISystemPublic], int]:
    """List AI systems for a municipality with optional filtering.

    Args:
        db: Database session.
        municipality_id: Municipality UUID to filter by.
        language: Localisation language.
        risk_category: Optional risk category filter.
        department: Optional department filter.
        page: Page number.
        page_size: Items per page.

    Returns:
        Tuple of (list of AISystemPublic items, total count).
    """
    query = select(AISystem).where(AISystem.municipality_id == municipality_id)
    count_query = select(func.count(AISystem.id)).where(
        AISystem.municipality_id == municipality_id
    )

    if risk_category:
        query = query.where(AISystem.risk_category == risk_category)
        count_query = count_query.where(AISystem.risk_category == risk_category)
    if department:
        query = query.where(AISystem.department.ilike(f"%{department}%"))
        count_query = count_query.where(AISystem.department.ilike(f"%{department}%"))

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    offset = (page - 1) * page_size
    query = query.order_by(AISystem.name).offset(offset).limit(page_size)
    result = await db.execute(query)
    systems = result.scalars().all()

    items = [ai_system_to_public(s, language) for s in systems]
    return items, total


async def get_ai_system(
    db: AsyncSession,
    system_id: str,
    municipality_id: str | None = None,
) -> AISystem | None:
    """Get an AI system by ID, optionally scoped to a municipality.

    Args:
        db: Database session.
        system_id: UUID of the AI system.
        municipality_id: Optional municipality scope check.

    Returns:
        AISystem ORM object or None.
    """
    query = select(AISystem).where(AISystem.id == system_id)
    if municipality_id:
        query = query.where(AISystem.municipality_id == municipality_id)

    result = await db.execute(query)
    return result.scalar_one_or_none()


async def create_ai_system(
    db: AsyncSession,
    data: AISystemCreate,
) -> AISystem:
    """Create a new AI system registration.

    Args:
        db: Database session.
        data: AI system creation data.

    Returns:
        Created AISystem ORM object.
    """
    system = AISystem(**data.model_dump())
    db.add(system)
    await db.flush()
    return system


async def update_ai_system(
    db: AsyncSession,
    system_id: str,
    data: AISystemUpdate,
) -> AISystem | None:
    """Update an AI system registration.

    Args:
        db: Database session.
        system_id: UUID of the system to update.
        data: Fields to update.

    Returns:
        Updated AISystem or None if not found.
    """
    system = await get_ai_system(db, system_id)
    if not system:
        return None

    for field, value in data.model_dump(exclude_none=True).items():
        setattr(system, field, value)

    db.add(system)
    return system


async def search_ai_systems(
    db: AsyncSession,
    query: str,
    language: str = "fi",
    municipality_id: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[AISystemPublic], int]:
    """Search AI systems by keyword.

    Searches across name, description, department, provider, and purpose
    fields (both Finnish and English for broader coverage).

    Args:
        db: Database session.
        query: Search keyword.
        language: Localisation language.
        municipality_id: Optional filter to one municipality.
        page: Page number.
        page_size: Items per page.

    Returns:
        Tuple of (list of AISystemPublic items, total count).
    """
    like = f"%{query}%"
    conditions = or_(
        AISystem.name.ilike(like),
        AISystem.name_en.ilike(like),
        AISystem.description.ilike(like),
        AISystem.description_en.ilike(like),
        AISystem.department.ilike(like),
        AISystem.provider.ilike(like),
        AISystem.purpose.ilike(like),
        AISystem.purpose_en.ilike(like),
    )

    db_query = select(AISystem).where(conditions)
    count_query = select(func.count(AISystem.id)).where(conditions)

    if municipality_id:
        db_query = db_query.where(AISystem.municipality_id == municipality_id)
        count_query = count_query.where(AISystem.municipality_id == municipality_id)

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    offset = (page - 1) * page_size
    db_query = db_query.order_by(AISystem.name).offset(offset).limit(page_size)
    result = await db.execute(db_query)
    systems = result.scalars().all()

    items = [ai_system_to_public(s, language) for s in systems]
    return items, total


# -----------------------------------------------------------------------
# FRIA operations
# -----------------------------------------------------------------------


async def get_latest_fria(
    db: AsyncSession,
    ai_system_id: str,
) -> FRIAAssessment | None:
    """Get the latest published FRIA assessment for an AI system.

    Args:
        db: Database session.
        ai_system_id: UUID of the AI system.

    Returns:
        Latest FRIAAssessment or None.
    """
    result = await db.execute(
        select(FRIAAssessment)
        .where(
            FRIAAssessment.ai_system_id == ai_system_id,
            FRIAAssessment.is_published == True,  # noqa: E712
        )
        .order_by(FRIAAssessment.assessment_date.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


# -----------------------------------------------------------------------
# Serialisation helpers
# -----------------------------------------------------------------------


def ai_system_to_public(system: AISystem, language: str = "fi") -> AISystemPublic:
    """Convert an AISystem ORM object to citizen-facing public schema.

    Applies localisation based on requested language and adds
    EU AI Act article references.

    Args:
        system: AISystem ORM object.
        language: Target language (fi/en/sv).

    Returns:
        AISystemPublic schema with localised text.
    """
    lang = language if language in {"fi", "en", "sv"} else "fi"

    name = _localise(system.name, system.name_en, system.name_sv, lang)
    description = _localise(
        system.description, system.description_en, system.description_sv, lang
    )
    purpose = _localise(system.purpose, system.purpose_en, system.purpose_sv, lang)
    oversight = _localise(
        system.human_oversight_description,
        system.human_oversight_description_en,
        system.human_oversight_description_sv,
        lang,
    )

    risk_label = _RISK_LABELS.get(system.risk_category, {}).get(lang, system.risk_category)
    articles = _RISK_ARTICLES.get(system.risk_category, [])

    # Decision-making systems additionally trigger GDPR Art. 22 references
    if system.is_decision_making:
        articles = list(dict.fromkeys(articles + ["GDPR Art. 22", "Art. 86"]))

    return AISystemPublic(
        id=system.id,
        municipality_id=system.municipality_id,
        name=name,
        description=description,
        purpose=purpose,
        department=system.department,
        risk_category=system.risk_category,
        risk_category_label=risk_label,
        eu_ai_act_category=system.eu_ai_act_category,
        is_decision_making=system.is_decision_making,
        human_oversight_description=oversight,
        data_subjects=system.data_subjects,
        transparency_measures=system.transparency_measures,
        deployment_date=system.deployment_date,
        last_audit_date=system.last_audit_date,
        status=system.status,
        documentation_url=system.documentation_url,
        relevant_articles=articles,
    )


def fria_to_public(fria: FRIAAssessment, language: str = "fi") -> FRIAPublic:
    """Convert a FRIAAssessment ORM object to citizen-facing public schema.

    Args:
        fria: FRIAAssessment ORM object.
        language: Target language.

    Returns:
        FRIAPublic schema.
    """
    lang = language if language in {"fi", "en", "sv"} else "fi"
    summary = _localise(fria.summary, fria.summary_en, fria.summary_sv, lang)
    risk_label = _RISK_LEVEL_LABELS.get(fria.overall_risk_level, {}).get(
        lang, fria.overall_risk_level
    )

    return FRIAPublic(
        id=fria.id,
        ai_system_id=fria.ai_system_id,
        assessment_date=fria.assessment_date,
        overall_risk_level=fria.overall_risk_level,
        overall_risk_label=risk_label,
        summary=summary,
        mitigation_measures=fria.mitigation_measures,
        review_date=fria.review_date,
    )


def _localise(fi: str, en: str, sv: str, language: str) -> str:
    """Pick the right language variant of a multi-language field.

    Falls back through fi → en → any non-empty.

    Args:
        fi: Finnish text.
        en: English text.
        sv: Swedish text.
        language: Target language code.

    Returns:
        Localised text string.
    """
    mapping = {"fi": fi, "en": en, "sv": sv}
    value = mapping.get(language, fi)
    if value:
        return value
    # Fallback chain
    return fi or en or sv or ""
