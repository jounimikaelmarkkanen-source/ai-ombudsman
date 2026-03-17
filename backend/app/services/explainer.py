"""Core AI explanation service — orchestrates intent, response builder and LLM.

Pipeline:
1. IntentClassifier — keyword-based classification, no LLM needed
2. ResponseBuilder — builds rich template response based on intent + DB context
3. LLM enhancement — if LLM is available, personalise the response using
   the template response as grounding context
4. Session memory — last 10 messages included in LLM prompt

The service is intentionally LLM-agnostic: TemplateProvider produces
useful responses offline, real LLMs make them more conversational.

EU AI Act references:
- Art. 13: Transparency obligations — citizens must be informed
- Art. 86: Right to explanation of individual decisions
- Art. 26(5): Deployer must inform individuals about AI-assisted decisions
- Art. 27: FRIA — referenced in responses for high-risk systems
"""

from __future__ import annotations

import dataclasses
import logging
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

if TYPE_CHECKING:
    from app.models import AISystem, ChatMessage, Municipality
    from app.services.llm import LLMProvider

from app.schemas import ChatSuggestedAction
from app.services.intent import Intent, IntentClassifier
from app.services.response_builder import ResponseBuilder
from app.services.system_prompt import build_system_prompt

logger = logging.getLogger(__name__)


@dataclasses.dataclass
class ExplanationResult:
    """Result from the explainer service.

    Attributes:
        response_text: Plain language response for the citizen.
        referenced_systems: AI systems mentioned in the response.
        suggested_actions: Next steps the citizen can take.
        referenced_articles: EU AI Act articles referenced.
        intent: Classified intent of the citizen's message.
    """

    response_text: str
    referenced_systems: list["AISystem"]
    suggested_actions: list[ChatSuggestedAction]
    referenced_articles: list[str]
    intent: Intent = Intent.UNKNOWN


class ExplainerService:
    """Generates plain language explanations about AI system use.

    Orchestrates: IntentClassifier → ResponseBuilder → LLM (optional).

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
        self._classifier = IntentClassifier()

    async def explain(
        self,
        message: str,
        language: str,
        municipality: "Municipality",
        history: list["ChatMessage"] | None = None,
    ) -> ExplanationResult:
        """Generate a plain language explanation for a citizen's question.

        Pipeline:
        1. Classify intent (keyword-based, instant)
        2. Build context-aware template response from DB data
        3. If LLM is non-template, enhance with natural language generation
        4. Return result with metadata

        Args:
            message: Citizen's message.
            language: Response language (fi/en/sv).
            municipality: Municipality ORM object for context.
            history: Previous messages in the session (up to 10 used).

        Returns:
            ExplanationResult with response and metadata.
        """
        history = history or []
        lang = language if language in {"fi", "en", "sv"} else "fi"

        # Step 1: Intent classification
        intent, confidence = self._classifier.classify(message, lang)
        logger.info(
            "Intent classified: %s (confidence=%.2f) for message: %r",
            intent.value,
            confidence,
            message[:80],
        )

        # Step 2: Check for follow-up context
        if self._classifier.is_followup(message, lang) and history:
            # Enrich message with last discussed system
            last_context = _extract_last_system_context(history)
            if last_context and intent == Intent.UNKNOWN:
                intent = Intent.SPECIFIC_SYSTEM
                message = f"{message} {last_context}"

        # Step 3: Build rich template response
        builder = ResponseBuilder(db=self.db, municipality_id=self.municipality_id)
        builder_result = await builder.build(
            message=message,
            intent=intent,
            language=lang,
            municipality=municipality,
            session_messages=history[-10:],
        )

        # Step 4: LLM enhancement (when non-template provider is configured)
        response_text = builder_result.response_text
        if self._should_use_llm():
            response_text = await self._enhance_with_llm(
                message=message,
                template_response=builder_result.response_text,
                intent=intent,
                language=lang,
                municipality=municipality,
                relevant_systems=builder_result.referenced_systems,
                history=history[-10:],
            )

        return ExplanationResult(
            response_text=response_text,
            referenced_systems=builder_result.referenced_systems,
            suggested_actions=builder_result.suggested_actions,
            referenced_articles=builder_result.referenced_articles,
            intent=intent,
        )

    def _should_use_llm(self) -> bool:
        """Check if a real LLM (not template) is configured.

        Returns:
            True if the provider is Ollama or OpenAI.
        """
        from app.services.llm import TemplateProvider
        return not isinstance(self.llm, TemplateProvider)

    async def _enhance_with_llm(
        self,
        message: str,
        template_response: str,
        intent: Intent,
        language: str,
        municipality: "Municipality",
        relevant_systems: list["AISystem"],
        history: list["ChatMessage"],
    ) -> str:
        """Enhance the template response using an LLM.

        Passes the template response as grounding context to the LLM.
        The LLM makes the response more conversational and personalised
        without hallucinating new information.

        Args:
            message: Citizen's original message.
            template_response: The structured template response.
            intent: Classified intent.
            language: Response language.
            municipality: Municipality context.
            relevant_systems: Systems referenced in the template response.
            history: Conversation history.

        Returns:
            Enhanced response text, or template_response on failure.
        """
        try:
            # Fetch all systems for system prompt
            from app.models import AISystem
            from sqlalchemy import select

            all_systems_result = await self.db.execute(
                select(AISystem)
                .where(
                    AISystem.municipality_id == self.municipality_id,
                    AISystem.status != "retired",
                )
                .limit(10)
            )
            all_systems = list(all_systems_result.scalars().all())

            system_prompt = build_system_prompt(
                municipality=municipality,
                systems=all_systems,
                language=language,
            )

            # Build conversation history text
            history_text = ""
            if history:
                lines = []
                for msg in history[-6:]:
                    role_label = {
                        "fi": "Kansalainen" if msg.role == "user" else "AI-Ombudsman",
                        "en": "Citizen" if msg.role == "user" else "AI-Ombudsman",
                        "sv": "Medborgare" if msg.role == "user" else "AI-Ombudsmannen",
                    }[language]
                    lines.append(f"{role_label}: {msg.content[:400]}")
                history_text = "Aiempi keskustelu / Previous conversation:\n" + "\n".join(lines) + "\n\n"

            # The prompt instructs the LLM to refine the template response
            llm_instructions = {
                "fi": (
                    "Kansalaisen kysymys: {message}\n\n"
                    "Rekisteripohjainen vastaus (käytä tätä pohjana, älä keksi lisää tietoa):\n"
                    "{template}\n\n"
                    "Paranna vastaus: tee siitä luontevampi ja henkilökohtaisempi. "
                    "Säilytä kaikki faktat ja artiklaviitteet. Pidä vastauksesi alle 400 sanaa."
                ),
                "en": (
                    "Citizen's question: {message}\n\n"
                    "Registry-based response (use this as base, do not add new information):\n"
                    "{template}\n\n"
                    "Improve the response: make it more natural and personalised. "
                    "Keep all facts and article references. Keep under 400 words."
                ),
                "sv": (
                    "Medborgarens fråga: {message}\n\n"
                    "Registerbaserat svar (använd detta som bas, lägg inte till ny information):\n"
                    "{template}\n\n"
                    "Förbättra svaret: gör det mer naturligt och personligt. "
                    "Behåll alla fakta och artikelhänvisningar. Håll under 400 ord."
                ),
            }

            lang_instruction = llm_instructions.get(language, llm_instructions["fi"])
            prompt = (
                history_text
                + lang_instruction.format(
                    message=message,
                    template=template_response[:1500],
                )
            )

            enhanced = await self.llm.generate(
                prompt=prompt,
                system=system_prompt,
                language=language,
                max_tokens=800,
            )

            # Sanity check — if LLM returns something too short, use template
            if len(enhanced.strip()) < 50:
                logger.warning("LLM returned very short response, using template")
                return template_response

            return enhanced

        except Exception as exc:
            logger.warning("LLM enhancement failed: %s, using template response", exc)
            return template_response


# -----------------------------------------------------------------------
# Helper functions
# -----------------------------------------------------------------------


def _extract_last_system_context(history: list["ChatMessage"]) -> str | None:
    """Extract the name of the last discussed AI system from history.

    Looks for system names in the last assistant message's metadata
    or content.

    Args:
        history: List of ChatMessage objects.

    Returns:
        System name or None.
    """
    import json

    for msg in reversed(history):
        if msg.role != "assistant":
            continue
        if msg.metadata_json:
            try:
                meta = json.loads(msg.metadata_json)
                systems = meta.get("referenced_systems", [])
                if systems:
                    # Return the first system id as a search hint
                    return str(systems[0])
            except (json.JSONDecodeError, IndexError):
                pass

    return None
