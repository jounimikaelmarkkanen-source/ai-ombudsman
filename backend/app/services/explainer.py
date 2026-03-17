"""Core AI explanation service.

Takes a citizen's question, searches the registry for relevant AI systems,
and generates a plain language response referencing EU AI Act articles.

The service is intentionally LLM-agnostic — it works with TemplateProvider
(offline) and improves quality when a real LLM is available.

EU AI Act references:
- Art. 13: Transparency obligations — citizens must be informed
- Art. 86: Right to explanation of individual decisions
- Art. 26(5): Deployer must inform individuals about AI-assisted decisions
"""

from __future__ import annotations

import dataclasses
import logging
from typing import TYPE_CHECKING

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

if TYPE_CHECKING:
    from app.models import AISystem, ChatMessage, Municipality
    from app.services.llm import LLMProvider

from app.schemas import ChatSuggestedAction

logger = logging.getLogger(__name__)

# EU AI Act articles that appear in all responses for high-risk systems
_HIGH_RISK_ARTICLES = ["Art. 6", "Art. 13", "Art. 14", "Art. 49"]
_DECISION_MAKING_ARTICLES = ["GDPR Art. 22", "Art. 86"]
_GENERAL_ARTICLES = ["Art. 13", "Art. 26"]

# System prompt template for the LLM
_SYSTEM_PROMPT = """You are AI-Ombudsman, a neutral public service assistant helping citizens
understand how AI is used in their municipality and what their rights are.

Your role:
- Explain AI systems in plain language that any citizen can understand
- Always reference the relevant EU AI Act articles (e.g. Art. 13, Art. 86)
- Be helpful, neutral, and empathetic
- Never give legal advice — guide citizens to the right channel instead
- If you don't know something, say so clearly

Municipality context: {municipality_name}
Language: {language}

Relevant AI systems in this municipality:
{systems_context}

Inquiry type: {inquiry_type}
"""


@dataclasses.dataclass
class ExplanationResult:
    """Result from the explainer service.

    Attributes:
        response_text: Plain language response for the citizen.
        referenced_systems: AI systems mentioned in the response.
        suggested_actions: Next steps the citizen can take.
        referenced_articles: EU AI Act articles referenced.
    """

    response_text: str
    referenced_systems: list[AISystem]
    suggested_actions: list[ChatSuggestedAction]
    referenced_articles: list[str]


class ExplainerService:
    """Generates plain language explanations about AI system use.

    Attributes:
        llm: LLM provider instance.
        db: Async database session.
        municipality_id: Municipality context for registry search.
    """

    def __init__(
        self,
        llm: "LLMProvider",
        db: AsyncSession,
        municipality_id: str,
    ) -> None:
        self.llm = llm
        self.db = db
        self.municipality_id = municipality_id

    async def explain(
        self,
        message: str,
        language: str,
        municipality: "Municipality",
        history: list["ChatMessage"] | None = None,
    ) -> ExplanationResult:
        """Generate a plain language explanation for a citizen's question.

        Pipeline:
        1. Classify the inquiry type
        2. Search registry for relevant AI systems
        3. Build context for the LLM
        4. Generate response
        5. Determine suggested actions

        Args:
            message: Citizen's message.
            language: Response language (fi/en/sv).
            municipality: Municipality ORM object for context.
            history: Previous messages in the session.

        Returns:
            ExplanationResult with response and metadata.
        """
        history = history or []
        inquiry_type = _classify_inquiry(message, language)
        relevant_systems = await self._search_relevant_systems(message)
        systems_context = _build_systems_context(relevant_systems, language)
        municipality_name = _pick_name(municipality, language)

        system_prompt = _SYSTEM_PROMPT.format(
            municipality_name=municipality_name,
            language=language,
            systems_context=systems_context if systems_context else "Ei löydetty relevantteja järjestelmiä / No relevant systems found",
            inquiry_type=f"inquiry_type:{inquiry_type}",
        )

        # Build full prompt with history context
        history_text = ""
        if history:
            lines = []
            for msg in history[-4:]:  # last 4 messages for context
                role_label = "Kansalainen" if msg.role == "user" else "AI-Ombudsman"
                lines.append(f"{role_label}: {msg.content[:300]}")
            history_text = "\n".join(lines) + "\n\n"

        prompt = f"{history_text}Kansalainen kysyy: {message}"

        response_text = await self.llm.generate(
            prompt=prompt,
            system=system_prompt,
            language=language,
        )

        articles = _collect_articles(relevant_systems, inquiry_type)
        suggested_actions = _build_suggested_actions(
            inquiry_type=inquiry_type,
            language=language,
            municipality=municipality,
            relevant_systems=relevant_systems,
        )

        return ExplanationResult(
            response_text=response_text,
            referenced_systems=relevant_systems,
            suggested_actions=suggested_actions,
            referenced_articles=articles,
        )

    async def _search_relevant_systems(self, message: str) -> list["AISystem"]:
        """Search the registry for AI systems relevant to the citizen's message.

        Uses keyword matching against system names, departments, and purposes.

        Args:
            message: Citizen's message to match against.

        Returns:
            List of up to 3 relevant AISystem objects.
        """
        from app.models import AISystem

        # Extract keywords (simple approach, good enough for MVP)
        keywords = [w for w in message.split() if len(w) > 3][:5]

        if not keywords:
            # Return active high-risk systems as default context
            result = await self.db.execute(
                select(AISystem)
                .where(
                    AISystem.municipality_id == self.municipality_id,
                    AISystem.status == "active",
                    AISystem.risk_category == "high",
                )
                .limit(3)
            )
            return list(result.scalars().all())

        # Build keyword OR conditions
        conditions = []
        for kw in keywords:
            like = f"%{kw}%"
            conditions.extend([
                AISystem.name.ilike(like),
                AISystem.name_en.ilike(like),
                AISystem.purpose.ilike(like),
                AISystem.department.ilike(like),
                AISystem.description.ilike(like),
            ])

        query = (
            select(AISystem)
            .where(
                AISystem.municipality_id == self.municipality_id,
                or_(*conditions) if conditions else AISystem.status == "active",
            )
            .limit(3)
        )
        result = await self.db.execute(query)
        systems = list(result.scalars().all())

        # If nothing matched, return active systems for context
        if not systems:
            fallback = await self.db.execute(
                select(AISystem)
                .where(
                    AISystem.municipality_id == self.municipality_id,
                    AISystem.status == "active",
                )
                .limit(2)
            )
            systems = list(fallback.scalars().all())

        return systems


# -----------------------------------------------------------------------
# Module-level helpers
# -----------------------------------------------------------------------


def _classify_inquiry(message: str, language: str) -> str:
    """Classify a citizen message into an inquiry type.

    Args:
        message: Citizen's message.
        language: Message language hint.

    Returns:
        One of: "information", "explanation", "complaint", "general".
    """
    msg = message.lower()

    explanation_kw = [
        "miksi", "miten", "selitä", "päätös", "peruste",
        "why", "how", "explain", "decision", "reason",
        "varför", "hur", "förklara", "beslut",
    ]
    complaint_kw = [
        "valitus", "virhe", "väärä", "epäoikeudenmukainen", "valittaa", "halusin",
        "complaint", "wrong", "unfair", "incorrect", "challenge", "appeal",
        "klagomål", "fel", "orättvis", "felaktig",
    ]
    info_kw = [
        "mitä", "mikä", "käytätkö", "rekisteri", "järjestelmä", "lista", "kaikki",
        "what", "which", "registry", "systems", "list", "all",
        "vilket", "register", "system", "lista",
    ]

    for kw in explanation_kw:
        if kw in msg:
            return "explanation"
    for kw in complaint_kw:
        if kw in msg:
            return "complaint"
    for kw in info_kw:
        if kw in msg:
            return "information"
    return "general"


def _build_systems_context(systems: list["AISystem"], language: str) -> str:
    """Build a text summary of relevant AI systems for LLM context.

    Args:
        systems: AI system ORM objects.
        language: Target language.

    Returns:
        Multi-line text describing each system.
    """
    if not systems:
        return ""

    lines = []
    for s in systems:
        name = s.name if language == "fi" else (s.name_en if language == "en" else s.name_sv)
        purpose = (
            s.purpose if language == "fi" else (s.purpose_en if language == "en" else s.purpose_sv)
        )
        lines.append(
            f"- {name} ({s.department}): {purpose[:200]} "
            f"[Riski: {s.risk_category}, Päätöksenteko: {s.is_decision_making}]"
        )
    return "\n".join(lines)


def _collect_articles(
    systems: list["AISystem"],
    inquiry_type: str,
) -> list[str]:
    """Collect relevant EU AI Act article references.

    Args:
        systems: Relevant AI systems.
        inquiry_type: Type of inquiry.

    Returns:
        Deduplicated list of article references.
    """
    articles = list(_GENERAL_ARTICLES)

    for s in systems:
        if s.risk_category == "high":
            articles.extend(_HIGH_RISK_ARTICLES)
        if s.is_decision_making:
            articles.extend(_DECISION_MAKING_ARTICLES)

    if inquiry_type == "explanation":
        articles.extend(["Art. 86", "GDPR Art. 22"])
    elif inquiry_type == "complaint":
        articles.extend(["Art. 85", "Art. 86"])

    # Deduplicate preserving order
    return list(dict.fromkeys(articles))


def _build_suggested_actions(
    inquiry_type: str,
    language: str,
    municipality: "Municipality",
    relevant_systems: list["AISystem"],
) -> list[ChatSuggestedAction]:
    """Build a list of suggested next actions for the citizen.

    Args:
        inquiry_type: Classified inquiry type.
        language: Response language.
        municipality: Municipality context.
        relevant_systems: Relevant AI systems.

    Returns:
        List of up to 4 suggested actions.
    """
    actions: list[ChatSuggestedAction] = []

    # Labels in three languages
    labels = {
        "file_complaint": {
            "fi": "Jata valitus",
            "en": "File a complaint",
            "sv": "Lamna in ett klagomål",
        },
        "request_explanation": {
            "fi": "Pyydä selitystä päätöksestä",
            "en": "Request explanation of decision",
            "sv": "Begär förklaring av beslut",
        },
        "view_register": {
            "fi": "Katso tekoälyrekisteri",
            "en": "View AI register",
            "sv": "Se AI-registret",
        },
        "contact_dpo": {
            "fi": "Ota yhteyttä tietosuojavastaavaan",
            "en": "Contact the Data Protection Officer",
            "sv": "Kontakta dataskyddsombudet",
        },
        "contact_traficom": {
            "fi": "Tee ilmoitus Traficomille (EU AI Act Art. 85)",
            "en": "Report to Traficom (EU AI Act Art. 85)",
            "sv": "Anmäl till Traficom (EU AI Act Art. 85)",
        },
        "view_system": {
            "fi": "Katso järjestelmän tiedot",
            "en": "View system details",
            "sv": "Visa systeminformation",
        },
    }

    lang = language if language in {"fi", "en", "sv"} else "fi"

    # Always show register link
    actions.append(
        ChatSuggestedAction(
            label=labels["view_register"][lang],
            action_type="view_register",
        )
    )

    if inquiry_type in {"explanation", "complaint"}:
        actions.append(
            ChatSuggestedAction(
                label=labels["file_complaint"][lang],
                action_type="file_complaint",
            )
        )

    if inquiry_type == "explanation":
        actions.append(
            ChatSuggestedAction(
                label=labels["request_explanation"][lang],
                action_type="file_complaint",
            )
        )

    if municipality.data_protection_officer:
        actions.append(
            ChatSuggestedAction(
                label=labels["contact_dpo"][lang],
                action_type="external_link",
                url=f"mailto:{municipality.data_protection_officer}",
            )
        )

    # For high-risk systems, also suggest Traficom
    high_risk = any(s.risk_category == "high" for s in relevant_systems)
    if high_risk and inquiry_type == "complaint":
        actions.append(
            ChatSuggestedAction(
                label=labels["contact_traficom"][lang],
                action_type="external_link",
                url="https://www.traficom.fi/fi/viestinta/tekoaly-ja-algoritmit",
            )
        )

    # Link to first relevant system details
    if relevant_systems:
        s = relevant_systems[0]
        actions.append(
            ChatSuggestedAction(
                label=labels["view_system"][lang],
                action_type="view_system",
                system_id=s.id,
            )
        )

    return actions[:4]  # Cap at 4 suggestions


def _pick_name(municipality: "Municipality", language: str) -> str:
    """Pick the localised name of a municipality.

    Args:
        municipality: Municipality ORM object.
        language: Target language.

    Returns:
        Municipality name in the target language.
    """
    mapping = {
        "fi": municipality.name,
        "en": municipality.name_en,
        "sv": municipality.name_sv,
    }
    return mapping.get(language, municipality.name)
