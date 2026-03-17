"""Context-aware response builder for AI-Ombudsman chat.

Builds rich, structured responses based on intent classification and
database context. Each intent type gets a tailored response that includes
relevant AI system details, EU AI Act article references, and concrete
next actions.

This is the template layer — when an LLM is available, the explainer
uses these responses as context to produce more natural output. When
no LLM is available, these responses are already comprehensive and useful.

EU AI Act references:
- Art. 13: Transparency and information obligation
- Art. 14: Human oversight
- Art. 27: Fundamental Rights Impact Assessment (FRIA)
- Art. 86: Right to explanation
- GDPR Art. 22: Right not to be subject to solely automated decisions
"""

from __future__ import annotations

import dataclasses
import logging
from typing import TYPE_CHECKING

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas import ChatSuggestedAction
from app.services.intent import Intent

if TYPE_CHECKING:
    from app.models import AISystem, ChatMessage, FRIAAssessment, Municipality

logger = logging.getLogger(__name__)

# Risk category labels in all three languages
_RISK_LABELS: dict[str, dict[str, str]] = {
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
    "unacceptable": {
        "fi": "Hyväksymätön riski",
        "en": "Unacceptable risk",
        "sv": "Oacceptabel risk",
    },
}

_RISK_EXPLANATIONS: dict[str, dict[str, str]] = {
    "high": {
        "fi": (
            "Korkean riskin järjestelmät ovat tiukimman sääntelyn piirissä (Art. 6 + Liite III). "
            "Näille vaaditaan perusoikeusarviointi (FRIA, Art. 27), dokumentaatio ja ihmisvalvonta (Art. 14). "
            "Kansalaisella on oikeus selitykseen korkean riskin järjestelmän tekemästä päätöksestä (Art. 86)."
        ),
        "en": (
            "High-risk systems are subject to the strictest regulation (Art. 6 + Annex III). "
            "They require a Fundamental Rights Impact Assessment (FRIA, Art. 27), "
            "documentation and human oversight (Art. 14). "
            "Citizens have the right to explanation for decisions made by high-risk systems (Art. 86)."
        ),
        "sv": (
            "Högrisk-system är föremål för de striktaste reglerna (Art. 6 + bilaga III). "
            "De kräver en konsekvensbedömning för grundläggande rättigheter (FRIA, Art. 27), "
            "dokumentation och mänsklig tillsyn (Art. 14). "
            "Medborgare har rätt till förklaring för beslut fattade av högrisk-system (Art. 86)."
        ),
    },
    "limited": {
        "fi": (
            "Rajallisen riskin järjestelmillä on läpinäkyvyysvelvoitteita (Art. 50). "
            "Kansalaisten on tiedettävä, kun he ovat vuorovaikutuksessa tekoälyjärjestelmän kanssa."
        ),
        "en": (
            "Limited-risk systems have transparency obligations (Art. 50). "
            "Citizens must be informed when interacting with an AI system."
        ),
        "sv": (
            "System med begränsad risk har transparensförpliktelser (Art. 50). "
            "Medborgarna måste informeras när de interagerar med ett AI-system."
        ),
    },
    "minimal": {
        "fi": (
            "Minimaalisen riskin järjestelmiin sovelletaan kevyimmät vaatimukset. "
            "Kunnalla on silti velvollisuus kirjata ne rekisteriin läpinäkyvyyden varmistamiseksi."
        ),
        "en": (
            "Minimal-risk systems have the lightest requirements. "
            "The municipality still has an obligation to register them to ensure transparency."
        ),
        "sv": (
            "System med minimal risk har de lättaste kraven. "
            "Kommunen har ändå skyldighet att registrera dem för att säkerställa transparens."
        ),
    },
}


@dataclasses.dataclass
class BuilderResult:
    """Result from the ResponseBuilder.

    Attributes:
        response_text: Plain language response for the citizen.
        referenced_systems: AI systems mentioned in the response.
        suggested_actions: Concrete next steps for the citizen.
        referenced_articles: EU AI Act articles referenced.
        intent: The classified intent.
    """

    response_text: str
    referenced_systems: list["AISystem"]
    suggested_actions: list[ChatSuggestedAction]
    referenced_articles: list[str]
    intent: Intent


class ResponseBuilder:
    """Builds comprehensive, context-aware responses for each intent type.

    Fetches relevant data from the database and builds a rich response
    that is useful even without an LLM.
    """

    def __init__(self, db: AsyncSession, municipality_id: str) -> None:
        self.db = db
        self.municipality_id = municipality_id

    async def build(
        self,
        message: str,
        intent: Intent,
        language: str,
        municipality: "Municipality",
        session_messages: list["ChatMessage"] | None = None,
    ) -> BuilderResult:
        """Build a context-aware response for the given intent.

        Args:
            message: The citizen's message text.
            intent: Classified intent.
            language: Response language (fi/en/sv).
            municipality: Municipality ORM object.
            session_messages: Previous messages in this session for context.

        Returns:
            BuilderResult with response text, systems, actions, articles.
        """
        lang = language if language in {"fi", "en", "sv"} else "fi"
        muni_name = _pick_name(municipality, lang)
        session_messages = session_messages or []

        # Dispatch to intent-specific builder
        dispatch = {
            Intent.GREETING: self._build_greeting,
            Intent.GENERAL_INFO: self._build_general_info,
            Intent.SPECIFIC_SYSTEM: self._build_specific_system,
            Intent.EXPLANATION: self._build_explanation,
            Intent.RIGHTS: self._build_rights,
            Intent.COMPLAINT: self._build_complaint,
            Intent.FRIA: self._build_fria,
            Intent.HOW_TO: self._build_how_to,
            Intent.UNKNOWN: self._build_unknown,
        }

        handler = dispatch.get(intent, self._build_unknown)
        return await handler(
            message=message,
            lang=lang,
            municipality=municipality,
            muni_name=muni_name,
            session_messages=session_messages,
        )

    # -----------------------------------------------------------------------
    # Intent-specific builders
    # -----------------------------------------------------------------------

    async def _build_greeting(
        self,
        message: str,
        lang: str,
        municipality: "Municipality",
        muni_name: str,
        session_messages: list["ChatMessage"],
    ) -> BuilderResult:
        """Welcome message explaining the ombudsman's capabilities."""
        systems = await self._get_all_systems()
        system_count = len(systems)
        high_risk = sum(1 for s in systems if s.risk_category == "high")

        texts = {
            "fi": (
                f"Hei! Olen {muni_name}n tekoälyombudsman.\n\n"
                "Autan sinua ymmärtämään, miten kunta käyttää tekoälyä palveluissaan. "
                "EU:n tekoälylain (AI Act) mukaan sinulla on oikeus tietää, milloin ja miten "
                "tekoäly vaikuttaa sinua koskeviin päätöksiin.\n\n"
                f"**{muni_name}n tekoälyrekisterissä on {system_count} järjestelmää**, "
                f"joista {high_risk} on luokiteltu korkean riskin järjestelmiksi.\n\n"
                "**Voin auttaa sinua:**\n"
                "- Kertomaan, mitä tekoälyjärjestelmiä kunta käyttää\n"
                "- Selittämään, miten tekoäly vaikutti sinua koskevaan päätökseen\n"
                "- Kertomaan oikeuksistasi (Art. 13, Art. 86 EU AI Act)\n"
                "- Opastamaan valituksen tai selityspyynnön tekemisessä\n"
                "- Esittelemään perusoikeusarviointeja (FRIA, Art. 27)\n\n"
                "Miten voin auttaa?"
            ),
            "en": (
                f"Hello! I'm the AI-Ombudsman for {muni_name}.\n\n"
                "I help you understand how the municipality uses AI in its services. "
                "Under the EU AI Act, you have the right to know when and how AI "
                "influences decisions that affect you.\n\n"
                f"**{muni_name}'s AI register contains {system_count} systems**, "
                f"of which {high_risk} are classified as high-risk.\n\n"
                "**I can help you:**\n"
                "- Explain which AI systems the municipality uses\n"
                "- Explain how AI influenced a decision affecting you\n"
                "- Inform you of your rights (Art. 13, Art. 86 EU AI Act)\n"
                "- Guide you through filing a complaint or explanation request\n"
                "- Present Fundamental Rights Impact Assessments (FRIA, Art. 27)\n\n"
                "How can I help you?"
            ),
            "sv": (
                f"Hej! Jag är AI-Ombudsmannen för {muni_name}.\n\n"
                "Jag hjälper dig förstå hur kommunen använder AI i sina tjänster. "
                "Enligt EU:s AI-lag har du rätt att veta när och hur AI påverkar "
                "beslut som berör dig.\n\n"
                f"**{muni_name}s AI-register innehåller {system_count} system**, "
                f"varav {high_risk} klassificeras som högrisk.\n\n"
                "**Jag kan hjälpa dig:**\n"
                "- Förklara vilka AI-system kommunen använder\n"
                "- Förklara hur AI påverkade ett beslut som rör dig\n"
                "- Informera om dina rättigheter (Art. 13, Art. 86 EU AI Act)\n"
                "- Vägleda dig i att lämna in ett klagomål eller en förklaringsbegäran\n"
                "- Presentera konsekvensbedömningar för grundläggande rättigheter (FRIA, Art. 27)\n\n"
                "Hur kan jag hjälpa dig?"
            ),
        }

        actions = _build_standard_actions(lang, municipality, systems[:2])
        return BuilderResult(
            response_text=texts[lang],
            referenced_systems=[],
            suggested_actions=actions,
            referenced_articles=["Art. 13", "Art. 86", "Art. 27"],
            intent=Intent.GREETING,
        )

    async def _build_general_info(
        self,
        message: str,
        lang: str,
        municipality: "Municipality",
        muni_name: str,
        session_messages: list["ChatMessage"],
    ) -> BuilderResult:
        """List all registered AI systems with risk level grouping."""
        systems = await self._get_all_systems()

        if not systems:
            texts = {
                "fi": (
                    f"{muni_name}n tekoälyrekisterissä ei ole tällä hetkellä rekisteröityjä järjestelmiä.\n\n"
                    "Kunnalla on velvollisuus rekisteröidä korkean riskin tekoälyjärjestelmät "
                    "EU:n tekoälylain mukaisesti (Art. 49)."
                ),
                "en": (
                    f"{muni_name}'s AI register currently has no registered systems.\n\n"
                    "The municipality has an obligation to register high-risk AI systems "
                    "under the EU AI Act (Art. 49)."
                ),
                "sv": (
                    f"{muni_name}s AI-register har för närvarande inga registrerade system.\n\n"
                    "Kommunen är skyldig att registrera högrisk-AI-system "
                    "enligt EU:s AI-lag (Art. 49)."
                ),
            }
            return BuilderResult(
                response_text=texts[lang],
                referenced_systems=[],
                suggested_actions=_build_standard_actions(lang, municipality, []),
                referenced_articles=["Art. 49", "Art. 13"],
                intent=Intent.GENERAL_INFO,
            )

        high_risk = [s for s in systems if s.risk_category == "high"]
        limited_risk = [s for s in systems if s.risk_category == "limited"]
        minimal_risk = [s for s in systems if s.risk_category == "minimal"]
        decision_making = [s for s in systems if s.is_decision_making]

        def _format_system_list(sys_list: list["AISystem"]) -> str:
            lines = []
            for s in sys_list:
                name = getattr(s, f"name_{lang}", None) or s.name
                lines.append(f"  - **{name}** ({s.department})")
            return "\n".join(lines) if lines else ""

        if lang == "fi":
            sections = [
                f"**{muni_name}lla on {len(systems)} tekoälyjärjestelmää rekisterissä:**\n"
            ]
            if high_risk:
                sections.append(
                    f"**Korkean riskin järjestelmät ({len(high_risk)} kpl)** — "
                    "tiukimman sääntelyn piirissä (Art. 6 + Liite III):\n"
                    + _format_system_list(high_risk)
                )
            if limited_risk:
                sections.append(
                    f"\n**Rajallisen riskin järjestelmät ({len(limited_risk)} kpl)** — "
                    "läpinäkyvyysvelvoitteet (Art. 50):\n"
                    + _format_system_list(limited_risk)
                )
            if minimal_risk:
                sections.append(
                    f"\n**Minimaalisen riskin järjestelmät ({len(minimal_risk)} kpl)**:\n"
                    + _format_system_list(minimal_risk)
                )
            if decision_making:
                sections.append(
                    f"\n**{len(decision_making)} järjestelmää osallistuu päätöksentekoon** "
                    "— sinulla on oikeus selitykseen näiden tekemistä päätöksistä (Art. 86, GDPR Art. 22)."
                )
            sections.append(
                "\nKunta on velvoitettu pitämään rekisteriä ajan tasalla (Art. 49). "
                "Haluatko tietää lisää jostakin järjestelmästä?"
            )
            text = "\n".join(sections)

        elif lang == "en":
            sections = [
                f"**{muni_name} has {len(systems)} AI systems in the register:**\n"
            ]
            if high_risk:
                sections.append(
                    f"**High-risk systems ({len(high_risk)})** — "
                    "strictest regulation (Art. 6 + Annex III):\n"
                    + _format_system_list(high_risk)
                )
            if limited_risk:
                sections.append(
                    f"\n**Limited-risk systems ({len(limited_risk)})** — "
                    "transparency obligations (Art. 50):\n"
                    + _format_system_list(limited_risk)
                )
            if minimal_risk:
                sections.append(
                    f"\n**Minimal-risk systems ({len(minimal_risk)})**:\n"
                    + _format_system_list(minimal_risk)
                )
            if decision_making:
                sections.append(
                    f"\n**{len(decision_making)} system(s) participate in decision-making** "
                    "— you have the right to explanation for decisions made by these (Art. 86, GDPR Art. 22)."
                )
            sections.append(
                "\nThe municipality is required to keep the register up to date (Art. 49). "
                "Would you like to know more about a specific system?"
            )
            text = "\n".join(sections)

        else:  # sv
            sections = [
                f"**{muni_name} har {len(systems)} AI-system i registret:**\n"
            ]
            if high_risk:
                sections.append(
                    f"**Högrisk-system ({len(high_risk)})** — "
                    "striktaste regler (Art. 6 + bilaga III):\n"
                    + _format_system_list(high_risk)
                )
            if limited_risk:
                sections.append(
                    f"\n**System med begränsad risk ({len(limited_risk)})** — "
                    "transparensförpliktelser (Art. 50):\n"
                    + _format_system_list(limited_risk)
                )
            if minimal_risk:
                sections.append(
                    f"\n**System med minimal risk ({len(minimal_risk)})**:\n"
                    + _format_system_list(minimal_risk)
                )
            if decision_making:
                sections.append(
                    f"\n**{len(decision_making)} system deltar i beslutsfattande** "
                    "— du har rätt till förklaring för beslut fattade av dessa (Art. 86, GDPR Art. 22)."
                )
            sections.append(
                "\nKommunen är skyldig att hålla registret uppdaterat (Art. 49). "
                "Vill du veta mer om ett specifikt system?"
            )
            text = "\n".join(sections)

        articles = ["Art. 49", "Art. 13", "Art. 6"]
        if high_risk:
            articles += ["Art. 14", "Art. 27"]
        if decision_making:
            articles += ["Art. 86", "GDPR Art. 22"]

        actions = _build_standard_actions(lang, municipality, systems[:3])
        return BuilderResult(
            response_text=text,
            referenced_systems=systems,
            suggested_actions=actions,
            referenced_articles=list(dict.fromkeys(articles)),
            intent=Intent.GENERAL_INFO,
        )

    async def _build_specific_system(
        self,
        message: str,
        lang: str,
        municipality: "Municipality",
        muni_name: str,
        session_messages: list["ChatMessage"],
    ) -> BuilderResult:
        """Detailed information about a specific AI system."""
        systems = await self._search_systems(message)
        if not systems:
            return await self._build_general_info(
                message=message,
                lang=lang,
                municipality=municipality,
                muni_name=muni_name,
                session_messages=session_messages,
            )

        system = systems[0]
        name = getattr(system, f"name_{lang}", None) or system.name
        description = getattr(system, f"description_{lang}", None) or system.description
        purpose = getattr(system, f"purpose_{lang}", None) or system.purpose
        oversight = (
            getattr(system, f"human_oversight_description_{lang}", None)
            or system.human_oversight_description
        )
        risk_label = _RISK_LABELS.get(system.risk_category, {}).get(lang, system.risk_category)
        risk_explanation = _RISK_EXPLANATIONS.get(system.risk_category, {}).get(lang, "")

        # Try to fetch FRIA assessment
        fria = await self._get_fria(system.id)
        fria_text = ""
        if fria:
            fria_summary = getattr(fria, f"summary_{lang}", None) or fria.summary
            fria_risk = fria.overall_risk_level
            if lang == "fi":
                fria_text = (
                    f"\n**Perusoikeusarviointi (FRIA, Art. 27):**\n"
                    f"Riskiluokitus: {fria_risk} | {fria_summary[:300]}"
                )
            elif lang == "en":
                fria_text = (
                    f"\n**Fundamental Rights Impact Assessment (FRIA, Art. 27):**\n"
                    f"Risk level: {fria_risk} | {fria_summary[:300]}"
                )
            else:
                fria_text = (
                    f"\n**Konsekvensbedömning för grundläggande rättigheter (FRIA, Art. 27):**\n"
                    f"Risknivå: {fria_risk} | {fria_summary[:300]}"
                )

        if lang == "fi":
            text = (
                f"**{name}**\n\n"
                f"**Osasto:** {system.department}\n"
                f"**Riskiluokka:** {risk_label}\n"
                f"**Päätöksenteko:** {'Kyllä — osallistuu päätöksiin' if system.is_decision_making else 'Ei — avustava rooli'}\n"
                f"**Status:** {system.status}\n\n"
                f"**Kuvaus:**\n{description[:500]}\n\n"
                f"**Käyttötarkoitus:**\n{purpose[:400]}\n\n"
                f"**Ihmisvalvonta (Art. 14):**\n{oversight[:400]}\n\n"
                f"**Riskiluokan merkitys:**\n{risk_explanation}"
                f"{fria_text}"
            )
            if system.is_decision_making:
                text += (
                    "\n\n**Tärkeää:** Tämä järjestelmä osallistuu päätöksentekoon. "
                    "Sinulla on oikeus pyytää selitys järjestelmän vaikutuksesta sinua koskevaan "
                    "päätökseen (Art. 86 EU AI Act). Lopullinen päätös tehdään aina ihmisen toimesta."
                )

        elif lang == "en":
            text = (
                f"**{name}**\n\n"
                f"**Department:** {system.department}\n"
                f"**Risk category:** {risk_label}\n"
                f"**Decision-making:** {'Yes — participates in decisions' if system.is_decision_making else 'No — advisory role'}\n"
                f"**Status:** {system.status}\n\n"
                f"**Description:**\n{description[:500]}\n\n"
                f"**Purpose:**\n{purpose[:400]}\n\n"
                f"**Human oversight (Art. 14):**\n{oversight[:400]}\n\n"
                f"**Risk level meaning:**\n{risk_explanation}"
                f"{fria_text}"
            )
            if system.is_decision_making:
                text += (
                    "\n\n**Important:** This system participates in decision-making. "
                    "You have the right to request an explanation of the system's influence "
                    "on a decision affecting you (Art. 86 EU AI Act). "
                    "Final decisions are always made by a human."
                )

        else:  # sv
            text = (
                f"**{name}**\n\n"
                f"**Avdelning:** {system.department}\n"
                f"**Riskkategori:** {risk_label}\n"
                f"**Beslutsfattande:** {'Ja — deltar i beslut' if system.is_decision_making else 'Nej — rådgivande roll'}\n"
                f"**Status:** {system.status}\n\n"
                f"**Beskrivning:**\n{description[:500]}\n\n"
                f"**Syfte:**\n{purpose[:400]}\n\n"
                f"**Mänsklig tillsyn (Art. 14):**\n{oversight[:400]}\n\n"
                f"**Risknivåns betydelse:**\n{risk_explanation}"
                f"{fria_text}"
            )
            if system.is_decision_making:
                text += (
                    "\n\n**Viktigt:** Det här systemet deltar i beslutsfattande. "
                    "Du har rätt att begära en förklaring av systemets påverkan på "
                    "ett beslut som rör dig (Art. 86 EU AI-lagen). "
                    "Slutliga beslut fattas alltid av en människa."
                )

        articles = ["Art. 13", "Art. 14"]
        if system.risk_category == "high":
            articles += ["Art. 6", "Art. 27", "Art. 49"]
        if system.is_decision_making:
            articles += ["Art. 86", "GDPR Art. 22"]
        if fria:
            articles.append("Art. 27")

        actions = _build_system_actions(lang, municipality, system)
        return BuilderResult(
            response_text=text,
            referenced_systems=systems,
            suggested_actions=actions,
            referenced_articles=list(dict.fromkeys(articles)),
            intent=Intent.SPECIFIC_SYSTEM,
        )

    async def _build_explanation(
        self,
        message: str,
        lang: str,
        municipality: "Municipality",
        muni_name: str,
        session_messages: list["ChatMessage"],
    ) -> BuilderResult:
        """Explanation rights and process."""
        systems = await self._search_systems(message)

        if lang == "fi":
            system_context = ""
            if systems:
                s = systems[0]
                name = getattr(s, f"name_{lang}", None) or s.name
                system_context = (
                    f"\n\nTunnistin, että kysymyksesi saattaa liittyä järjestelmään "
                    f"**{name}** ({s.department}). "
                )
                if s.is_decision_making:
                    system_context += (
                        "Tämä järjestelmä **osallistuu päätöksentekoon**, joten sinulla on "
                        "vahva oikeus saada selitys (Art. 86 EU AI Act)."
                    )
                else:
                    system_context += (
                        "Tämä järjestelmä toimii **avustavassa roolissa** — "
                        "lopullinen päätös on aina ihmisen tekemä."
                    )

            text = (
                f"Sinulla on oikeus saada selitys tekoälyjärjestelmän tekemästä tai avustamasta päätöksestä.{system_context}\n\n"
                "**Oikeutesi (Art. 86 EU AI Act + GDPR Art. 22):**\n"
                "- Oikeus saada selkeä selvitys siitä, miten tekoäly vaikutti päätökseen\n"
                "- Oikeus pyytää ihmisen tekemä uudelleenarviointi\n"
                "- Oikeus vastustaa automaattista päätöksentekoa\n"
                "- Oikeus tietää, mitä tietoja järjestelmä käytti (GDPR Art. 15)\n\n"
                "**Miten pyydät selitystä:**\n"
                "1. Jätä selityspyyntö tämän palvelun kautta — saat seurantakoodin\n"
                "2. Kunta on velvollinen vastaamaan **30 päivän kuluessa** (Art. 86)\n"
                "3. Jos selitys ei tyydytä, voit tehdä virallisen valituksen\n"
                "4. Vakavissa tapauksissa voit kääntyä Traficomin puoleen (Art. 85)\n\n"
                f"Kunta on vastuussa siitä, että tekoälyjärjestelmä toimii oikein ja läpinäkyvästi (Art. 26)."
            )

        elif lang == "en":
            system_context = ""
            if systems:
                s = systems[0]
                name = getattr(s, f"name_{lang}", None) or s.name
                system_context = (
                    f"\n\nI identified that your question may relate to the system "
                    f"**{name}** ({s.department}). "
                )
                if s.is_decision_making:
                    system_context += (
                        "This system **participates in decision-making**, so you have "
                        "a strong right to explanation (Art. 86 EU AI Act)."
                    )
                else:
                    system_context += (
                        "This system works in an **advisory role** — "
                        "final decisions are always made by a human."
                    )

            text = (
                f"You have the right to receive an explanation of an AI-assisted decision.{system_context}\n\n"
                "**Your rights (Art. 86 EU AI Act + GDPR Art. 22):**\n"
                "- Right to a clear explanation of how AI influenced the decision\n"
                "- Right to request human review of the decision\n"
                "- Right to object to automated decision-making\n"
                "- Right to know what data the system used (GDPR Art. 15)\n\n"
                "**How to request an explanation:**\n"
                "1. File an explanation request through this service — you'll receive a tracking code\n"
                "2. The municipality must respond **within 30 days** (Art. 86)\n"
                "3. If the explanation is unsatisfactory, you can file a formal complaint\n"
                "4. In serious cases, you can contact Traficom (Art. 85)\n\n"
                "The municipality is responsible for ensuring the AI system operates correctly "
                "and transparently (Art. 26)."
            )

        else:  # sv
            system_context = ""
            if systems:
                s = systems[0]
                name = getattr(s, f"name_{lang}", None) or s.name
                system_context = (
                    f"\n\nJag identifierade att din fråga kan handla om systemet "
                    f"**{name}** ({s.department}). "
                )
                if s.is_decision_making:
                    system_context += (
                        "Det här systemet **deltar i beslutsfattande**, så du har "
                        "stark rätt till förklaring (Art. 86 EU AI-lagen)."
                    )
                else:
                    system_context += (
                        "Det här systemet fungerar i en **rådgivande roll** — "
                        "slutliga beslut fattas alltid av en människa."
                    )

            text = (
                f"Du har rätt att få en förklaring till ett AI-assisterat beslut.{system_context}\n\n"
                "**Dina rättigheter (Art. 86 EU AI-lagen + GDPR Art. 22):**\n"
                "- Rätt till en tydlig förklaring av hur AI påverkade beslutet\n"
                "- Rätt att begära mänsklig granskning av beslutet\n"
                "- Rätt att invända mot automatiserat beslutsfattande\n"
                "- Rätt att veta vilka data systemet använde (GDPR Art. 15)\n\n"
                "**Hur du begär en förklaring:**\n"
                "1. Lämna in en förklaringsbegäran via den här tjänsten — du får en spårningskod\n"
                "2. Kommunen måste svara **inom 30 dagar** (Art. 86)\n"
                "3. Om förklaringen inte är tillfredsställande kan du lämna in ett formellt klagomål\n"
                "4. I allvarliga fall kan du kontakta Traficom (Art. 85)\n\n"
                "Kommunen ansvarar för att AI-systemet fungerar korrekt och transparent (Art. 26)."
            )

        articles = ["Art. 86", "GDPR Art. 22", "GDPR Art. 15", "Art. 26", "Art. 13"]
        if systems and systems[0].risk_category == "high":
            articles += ["Art. 6", "Art. 14"]

        actions: list[ChatSuggestedAction] = [
            ChatSuggestedAction(
                label={
                    "fi": "Jätä selityspyyntö",
                    "en": "File explanation request",
                    "sv": "Lämna in förklaringsbegäran",
                }[lang],
                action_type="file_complaint",
            ),
        ]
        actions += _build_standard_actions(lang, municipality, systems)

        return BuilderResult(
            response_text=text,
            referenced_systems=systems,
            suggested_actions=actions[:4],
            referenced_articles=list(dict.fromkeys(articles)),
            intent=Intent.EXPLANATION,
        )

    async def _build_rights(
        self,
        message: str,
        lang: str,
        municipality: "Municipality",
        muni_name: str,
        session_messages: list["ChatMessage"],
    ) -> BuilderResult:
        """Comprehensive summary of citizen rights under EU AI Act."""
        if lang == "fi":
            text = (
                "**Oikeutesi tekoälypäätöksiin liittyen — EU AI Act & GDPR**\n\n"
                "EU:n tekoälylaki (voimaan 1.8.2024) antaa sinulle useita tärkeitä oikeuksia:\n\n"
                "**Art. 13 — Oikeus tietoon:**\n"
                "Kunnalla on velvollisuus kertoa, kun tekoälyä käytetään päätöksissä, jotka koskevat sinua.\n\n"
                "**Art. 14 — Ihmisvalvonta:**\n"
                "Korkean riskin tekoälyjärjestelmillä täytyy olla ihmisvalvoja, joka voi ohittaa "
                "järjestelmän päätöksen. Et siis jää yksin tekoälyn armoille.\n\n"
                "**Art. 50 — Oikeus tulla informoiduksi:**\n"
                "Sinulle on kerrottava, kun olet vuorovaikutuksessa tekoälyjärjestelmän kanssa.\n\n"
                "**Art. 86 — Oikeus selitykseen:**\n"
                "Sinulla on oikeus saada selkeä selitys, miten tekoäly vaikutti sinua koskevaan "
                "päätökseen. Kunta on velvollinen vastaamaan 30 päivän kuluessa.\n\n"
                "**GDPR Art. 22 — Automatisoitu päätöksenteko:**\n"
                "Sinulla on oikeus vastustaa, jos päätös tehdään **kokonaan automaattisesti** "
                "ilman ihmisen harkintaa.\n\n"
                "**GDPR Art. 15 — Tiedonsaantioikeus:**\n"
                "Voit pyytää tiedot siitä, mitä tietoja sinusta on käytetty päätöksessä.\n\n"
                "**Miten käytät oikeuksiasi:**\n"
                "1. Tee selityspyyntö tai tietopyyntö tämän palvelun kautta\n"
                "2. Ota yhteyttä tietosuojavastaavaan GDPR-asioissa\n"
                "3. Tee ilmoitus Traficomille vakavista rikkomuksista (Art. 85)\n"
                "4. Hallinto-oikeus — virallisin oikeussuojakeino"
            )

        elif lang == "en":
            text = (
                "**Your rights regarding AI-based decisions — EU AI Act & GDPR**\n\n"
                "The EU AI Act (in force 1 August 2024) gives you several important rights:\n\n"
                "**Art. 13 — Right to information:**\n"
                "The municipality must inform you when AI is used in decisions that affect you.\n\n"
                "**Art. 14 — Human oversight:**\n"
                "High-risk AI systems must have a human supervisor who can override the system's "
                "decision. You are not left at the mercy of AI alone.\n\n"
                "**Art. 50 — Right to be informed:**\n"
                "You must be told when you are interacting with an AI system.\n\n"
                "**Art. 86 — Right to explanation:**\n"
                "You have the right to a clear explanation of how AI influenced a decision "
                "affecting you. The municipality must respond within 30 days.\n\n"
                "**GDPR Art. 22 — Automated decision-making:**\n"
                "You have the right to object if a decision is made **entirely automatically** "
                "without human deliberation.\n\n"
                "**GDPR Art. 15 — Right of access:**\n"
                "You can request the data that was used about you in a decision.\n\n"
                "**How to exercise your rights:**\n"
                "1. File an explanation request or information request through this service\n"
                "2. Contact the Data Protection Officer for GDPR matters\n"
                "3. Report to Traficom for serious violations (Art. 85)\n"
                "4. Administrative court — the most formal legal remedy"
            )

        else:  # sv
            text = (
                "**Dina rättigheter gällande AI-baserade beslut — EU AI-lagen & GDPR**\n\n"
                "EU:s AI-lag (i kraft 1 aug 2024) ger dig flera viktiga rättigheter:\n\n"
                "**Art. 13 — Rätt till information:**\n"
                "Kommunen är skyldig att informera dig när AI används i beslut som berör dig.\n\n"
                "**Art. 14 — Mänsklig tillsyn:**\n"
                "Högrisk-AI-system måste ha en mänsklig övervakare som kan åsidosätta "
                "systemets beslut. Du lämnas inte ensam åt AI:ns nåd.\n\n"
                "**Art. 50 — Rätt att bli informerad:**\n"
                "Du måste informeras när du interagerar med ett AI-system.\n\n"
                "**Art. 86 — Rätt till förklaring:**\n"
                "Du har rätt till en tydlig förklaring av hur AI påverkade ett beslut "
                "som rör dig. Kommunen måste svara inom 30 dagar.\n\n"
                "**GDPR Art. 22 — Automatiserat beslutsfattande:**\n"
                "Du har rätt att invända om ett beslut fattas **helt automatiskt** "
                "utan mänsklig deliberation.\n\n"
                "**GDPR Art. 15 — Rätt till åtkomst:**\n"
                "Du kan begära de uppgifter som användes om dig i ett beslut.\n\n"
                "**Hur du utövar dina rättigheter:**\n"
                "1. Lämna in en förklaringsbegäran eller informationsbegäran via den här tjänsten\n"
                "2. Kontakta dataskyddsombudet för GDPR-frågor\n"
                "3. Anmäl till Traficom vid allvarliga överträdelser (Art. 85)\n"
                "4. Förvaltningsdomstolen — det mest formella rättsmedlet"
            )

        dpo = getattr(municipality, "data_protection_officer", None)
        actions: list[ChatSuggestedAction] = []

        if lang == "fi":
            actions.append(ChatSuggestedAction(
                label="Tee selityspyyntö",
                action_type="file_complaint",
            ))
        elif lang == "en":
            actions.append(ChatSuggestedAction(
                label="File an explanation request",
                action_type="file_complaint",
            ))
        else:
            actions.append(ChatSuggestedAction(
                label="Lämna in förklaringsbegäran",
                action_type="file_complaint",
            ))

        if dpo:
            actions.append(ChatSuggestedAction(
                label={
                    "fi": "Ota yhteyttä tietosuojavastaavaan",
                    "en": "Contact the Data Protection Officer",
                    "sv": "Kontakta dataskyddsombudet",
                }[lang],
                action_type="external_link",
                url=f"mailto:{dpo}",
            ))

        actions.append(ChatSuggestedAction(
            label={
                "fi": "Traficom — EU AI Act -valvoja",
                "en": "Traficom — EU AI Act supervisor",
                "sv": "Traficom — EU AI-lagens tillsynsmyndighet",
            }[lang],
            action_type="external_link",
            url="https://www.traficom.fi/fi/viestinta/tekoaly-ja-algoritmit",
        ))

        return BuilderResult(
            response_text=text,
            referenced_systems=[],
            suggested_actions=actions[:4],
            referenced_articles=[
                "Art. 13", "Art. 14", "Art. 50", "Art. 86",
                "GDPR Art. 22", "GDPR Art. 15", "Art. 85",
            ],
            intent=Intent.RIGHTS,
        )

    async def _build_complaint(
        self,
        message: str,
        lang: str,
        municipality: "Municipality",
        muni_name: str,
        session_messages: list["ChatMessage"],
    ) -> BuilderResult:
        """Complaint process guidance."""
        systems = await self._search_systems(message)

        if lang == "fi":
            text = (
                "Ymmärrän, että sinulla on huoli tekoälyjärjestelmän toiminnasta "
                "tai sen vaikutuksesta sinuun.\n\n"
                "**Valitusprosessi:**\n"
                "1. **Jätä valitus tämän palvelun kautta** — saat seurantakoodin\n"
                "2. Kunta käsittelee valituksen ja vastaa **30 päivän kuluessa**\n"
                "3. Jos kyse on korkean riskin järjestelmästä, valitus ohjataan myös "
                "tietosuojavastaavalle\n\n"
                "**Valituksen tyypit:**\n"
                "- **Tietopyyntö** — haluaa tietää, mitä tietoja on käytetty (GDPR Art. 15)\n"
                "- **Selityspyyntö** — haluaa selityksen päätökselle (Art. 86 EU AI Act)\n"
                "- **Valitus** — epäilee järjestelmän toimineen virheellisesti\n"
                "- **Korjauspyyntö** — haluaa virheellisen tiedon korjattavaksi (GDPR Art. 16)\n\n"
                "**Mitä kirjaa valitukseen:**\n"
                "- Mitä päätöstä asia koskee ja milloin se tehtiin\n"
                "- Mikä järjestelmä oli kyseessä (jos tiedät)\n"
                "- Miksi epäilet tekoälyn käytön olleen virheellistä\n\n"
                "**Muut kanavat:**\n"
                "- Tietosuojavaltuutettu (GDPR-rikkomukset): tietosuoja.fi\n"
                "- Traficom (EU AI Act -rikkomukset, Art. 85): traficom.fi\n"
                "- Hallinto-oikeus (virallinen oikeussuoja)"
            )

        elif lang == "en":
            text = (
                "I understand you have a concern about an AI system's operation "
                "or its impact on you.\n\n"
                "**Complaint process:**\n"
                "1. **File a complaint through this service** — you'll receive a tracking code\n"
                "2. The municipality must respond **within 30 days**\n"
                "3. For high-risk systems, the complaint is also forwarded to the DPO\n\n"
                "**Types of complaints:**\n"
                "- **Information request** — want to know what data was used (GDPR Art. 15)\n"
                "- **Explanation request** — want an explanation of a decision (Art. 86 EU AI Act)\n"
                "- **Complaint** — suspect the system acted incorrectly\n"
                "- **Correction request** — want incorrect data corrected (GDPR Art. 16)\n\n"
                "**What to include in your complaint:**\n"
                "- Which decision is involved and when it was made\n"
                "- Which system was involved (if known)\n"
                "- Why you believe the AI use was problematic\n\n"
                "**Other channels:**\n"
                "- Data Protection Ombudsman (GDPR violations): tietosuoja.fi\n"
                "- Traficom (EU AI Act violations, Art. 85): traficom.fi\n"
                "- Administrative court (formal legal remedy)"
            )

        else:  # sv
            text = (
                "Jag förstår att du har en oro om ett AI-systems funktion "
                "eller dess påverkan på dig.\n\n"
                "**Klagomålsprocess:**\n"
                "1. **Lämna in ett klagomål via den här tjänsten** — du får en spårningskod\n"
                "2. Kommunen måste svara **inom 30 dagar**\n"
                "3. För högrisk-system vidarebefordras klagomålet även till dataskyddsombudet\n\n"
                "**Typer av klagomål:**\n"
                "- **Informationsbegäran** — vill veta vilka data som användes (GDPR Art. 15)\n"
                "- **Förklaringsbegäran** — vill ha förklaring till beslut (Art. 86 EU AI-lagen)\n"
                "- **Klagomål** — misstänker att systemet agerade felaktigt\n"
                "- **Rättelsebegäran** — vill rätta felaktiga uppgifter (GDPR Art. 16)\n\n"
                "**Vad du ska inkludera i klagomålet:**\n"
                "- Vilket beslut det gäller och när det fattades\n"
                "- Vilket system som var involverat (om känt)\n"
                "- Varför du anser att AI-användningen var felaktig\n\n"
                "**Andra kanaler:**\n"
                "- Dataskyddsombudsmannen (GDPR-brott): tietosuoja.fi\n"
                "- Traficom (EU AI Act-brott, Art. 85): traficom.fi\n"
                "- Förvaltningsdomstolen (formellt rättsmedel)"
            )

        dpo = getattr(municipality, "data_protection_officer", None)
        actions: list[ChatSuggestedAction] = [
            ChatSuggestedAction(
                label={
                    "fi": "Jätä valitus",
                    "en": "File a complaint",
                    "sv": "Lämna in ett klagomål",
                }[lang],
                action_type="file_complaint",
            ),
        ]
        if dpo:
            actions.append(ChatSuggestedAction(
                label={
                    "fi": "Ota yhteyttä tietosuojavastaavaan",
                    "en": "Contact the Data Protection Officer",
                    "sv": "Kontakta dataskyddsombudet",
                }[lang],
                action_type="external_link",
                url=f"mailto:{dpo}",
            ))
        actions.append(ChatSuggestedAction(
            label={
                "fi": "Traficom — EU AI Act Art. 85",
                "en": "Traficom — EU AI Act Art. 85",
                "sv": "Traficom — EU AI-lagen Art. 85",
            }[lang],
            action_type="external_link",
            url="https://www.traficom.fi/fi/viestinta/tekoaly-ja-algoritmit",
        ))

        articles = ["Art. 86", "Art. 85", "GDPR Art. 15", "GDPR Art. 16", "Art. 13"]
        if systems and any(s.risk_category == "high" for s in systems):
            articles.append("Art. 6")

        return BuilderResult(
            response_text=text,
            referenced_systems=systems,
            suggested_actions=actions[:4],
            referenced_articles=list(dict.fromkeys(articles)),
            intent=Intent.COMPLAINT,
        )

    async def _build_fria(
        self,
        message: str,
        lang: str,
        municipality: "Municipality",
        muni_name: str,
        session_messages: list["ChatMessage"],
    ) -> BuilderResult:
        """FRIA assessment information."""
        systems = await self._search_systems(message)
        if not systems:
            systems = await self._get_high_risk_systems()

        fria_data = []
        for system in systems[:2]:
            fria = await self._get_fria(system.id)
            if fria:
                fria_data.append((system, fria))

        if fria_data:
            system, fria = fria_data[0]
            name = getattr(system, f"name_{lang}", None) or system.name
            summary = getattr(fria, f"summary_{lang}", None) or fria.summary

            if lang == "fi":
                text = (
                    f"**Perusoikeusarviointi (FRIA) — {name}**\n\n"
                    f"EU AI Actin Art. 27 velvoittaa julkisviranomaisia tekemään "
                    "perusoikeusarvioinnin ennen korkean riskin tekoälyjärjestelmän käyttöönottoa.\n\n"
                    f"**Arvioitu järjestelmä:** {name}\n"
                    f"**Riskiluokitus:** {fria.overall_risk_level}\n"
                    f"**Arviointipäivä:** {fria.assessment_date}\n\n"
                    f"**Yhteenveto:**\n{summary[:600]}\n\n"
                    f"**Lieventämistoimet:**\n{fria.mitigation_measures[:400]}\n\n"
                    "**FRIA:n arviointikategoriat (EU:n perusoikeuskirja):**\n"
                    "- Ihmisarvo (Art. 1–5)\n"
                    "- Vapaudet (Art. 6–19)\n"
                    "- Tasa-arvo (Art. 20–26) — erityisen tärkeä julkiselle tekoälylle\n"
                    "- Solidaarisuus (Art. 27–38)\n"
                    "- Kansalaisoikeudet (Art. 39–46)\n"
                    "- Lainkäyttö (Art. 47–50)\n"
                    "- Digitaaliset oikeudet (GDPR + AI Act)\n"
                    "- Lapsen oikeudet (YK:n lapsen oikeuksien sopimus + Art. 24)"
                )
            elif lang == "en":
                text = (
                    f"**Fundamental Rights Impact Assessment (FRIA) — {name}**\n\n"
                    f"Art. 27 of the EU AI Act requires public authorities to conduct "
                    "a Fundamental Rights Impact Assessment before deploying high-risk AI systems.\n\n"
                    f"**Assessed system:** {name}\n"
                    f"**Risk classification:** {fria.overall_risk_level}\n"
                    f"**Assessment date:** {fria.assessment_date}\n\n"
                    f"**Summary:**\n{summary[:600]}\n\n"
                    f"**Mitigation measures:**\n{fria.mitigation_measures[:400]}\n\n"
                    "**FRIA assessment categories (EU Charter of Fundamental Rights):**\n"
                    "- Human dignity (Art. 1–5)\n"
                    "- Freedoms (Art. 6–19)\n"
                    "- Equality (Art. 20–26) — especially important for public AI\n"
                    "- Solidarity (Art. 27–38)\n"
                    "- Citizens' rights (Art. 39–46)\n"
                    "- Justice (Art. 47–50)\n"
                    "- Digital rights (GDPR + AI Act)\n"
                    "- Children's rights (UN CRC + Art. 24)"
                )
            else:  # sv
                text = (
                    f"**Konsekvensbedömning för grundläggande rättigheter (FRIA) — {name}**\n\n"
                    f"Art. 27 i EU:s AI-lag kräver att offentliga myndigheter genomför "
                    "en konsekvensbedömning för grundläggande rättigheter innan högrisk-AI-system driftsätts.\n\n"
                    f"**Bedömt system:** {name}\n"
                    f"**Riskklassificering:** {fria.overall_risk_level}\n"
                    f"**Bedömningsdatum:** {fria.assessment_date}\n\n"
                    f"**Sammanfattning:**\n{summary[:600]}\n\n"
                    f"**Avhjälpande åtgärder:**\n{fria.mitigation_measures[:400]}\n\n"
                    "**FRIA-bedömningskategorier (EU:s stadga om grundläggande rättigheter):**\n"
                    "- Mänsklig värdighet (Art. 1–5)\n"
                    "- Friheter (Art. 6–19)\n"
                    "- Jämlikhet (Art. 20–26) — särskilt viktig för offentlig AI\n"
                    "- Solidaritet (Art. 27–38)\n"
                    "- Medborgarrättigheter (Art. 39–46)\n"
                    "- Rättvisa (Art. 47–50)\n"
                    "- Digitala rättigheter (GDPR + AI-lagen)\n"
                    "- Barns rättigheter (FN:s barnkonvention + Art. 24)"
                )
        else:
            # No FRIA found — explain what it is
            if lang == "fi":
                text = (
                    "**Perusoikeusarviointi (FRIA) — Art. 27 EU AI Act**\n\n"
                    "Perusoikeusarviointi (Fundamental Rights Impact Assessment, FRIA) on "
                    "dokumentti, jossa kunta arvioi, miten tekoälyjärjestelmä vaikuttaa "
                    "kansalaisten perusoikeuksiin ennen järjestelmän käyttöönottoa.\n\n"
                    "**Milloin FRIA vaaditaan:**\n"
                    "- Korkean riskin tekoälyjärjestelmille (Liite III EU AI Act)\n"
                    "- Julkisille viranomaisille (Art. 27(1))\n"
                    "- Ennen käyttöönottoa — ei jälkikäteen\n\n"
                    "**FRIA arvioi:**\n"
                    "- Ihmisarvon suoja\n"
                    "- Yksityisyyden suoja ja vapaudet\n"
                    "- Tasa-arvo ja syrjimättömyys\n"
                    "- Lasten oikeudet\n"
                    "- Oikeudenmukainen oikeudenkäynti\n\n"
                    f"Tällä hetkellä {muni_name}n korkean riskin järjestelmille ei löydy julkaistuja FRIA-arvioita. "
                    "Voit pyytää tietoa tietosuojavastaavalta."
                )
            elif lang == "en":
                text = (
                    "**Fundamental Rights Impact Assessment (FRIA) — Art. 27 EU AI Act**\n\n"
                    "A FRIA is a document in which the municipality assesses how an AI system "
                    "affects citizens' fundamental rights before the system is deployed.\n\n"
                    "**When FRIA is required:**\n"
                    "- For high-risk AI systems (Annex III EU AI Act)\n"
                    "- For public authorities (Art. 27(1))\n"
                    "- Before deployment — not retroactively\n\n"
                    "**FRIA assesses:**\n"
                    "- Protection of human dignity\n"
                    "- Privacy and freedoms\n"
                    "- Equality and non-discrimination\n"
                    "- Children's rights\n"
                    "- Fair trial and justice\n\n"
                    f"Currently, no published FRIA assessments were found for {muni_name}'s "
                    "high-risk systems. You can request information from the DPO."
                )
            else:  # sv
                text = (
                    "**Konsekvensbedömning för grundläggande rättigheter (FRIA) — Art. 27 EU AI-lagen**\n\n"
                    "En FRIA är ett dokument där kommunen bedömer hur ett AI-system påverkar "
                    "medborgarnas grundläggande rättigheter innan systemet driftsätts.\n\n"
                    "**När FRIA krävs:**\n"
                    "- För högrisk-AI-system (bilaga III EU AI-lagen)\n"
                    "- För offentliga myndigheter (Art. 27(1))\n"
                    "- Innan driftsättning — inte i efterhand\n\n"
                    "**FRIA bedömer:**\n"
                    "- Skydd av mänsklig värdighet\n"
                    "- Integritet och friheter\n"
                    "- Jämlikhet och icke-diskriminering\n"
                    "- Barns rättigheter\n"
                    "- Rättvis rättegång och rättvisa\n\n"
                    f"För närvarande hittades inga publicerade FRIA-bedömningar för {muni_name}s "
                    "högrisk-system. Du kan begära information från dataskyddsombudet."
                )

        dpo = getattr(municipality, "data_protection_officer", None)
        actions: list[ChatSuggestedAction] = []
        if fria_data:
            actions.append(ChatSuggestedAction(
                label={
                    "fi": "Katso järjestelmän tiedot",
                    "en": "View system details",
                    "sv": "Visa systeminformation",
                }[lang],
                action_type="view_system",
                system_id=fria_data[0][0].id,
            ))
        if dpo:
            actions.append(ChatSuggestedAction(
                label={
                    "fi": "Kysy FRIA:sta tietosuojavastaavalta",
                    "en": "Ask DPO about FRIA",
                    "sv": "Fråga dataskyddsombudet om FRIA",
                }[lang],
                action_type="external_link",
                url=f"mailto:{dpo}",
            ))
        actions.append(ChatSuggestedAction(
            label={
                "fi": "Katso tekoälyrekisteri",
                "en": "View AI register",
                "sv": "Se AI-registret",
            }[lang],
            action_type="view_register",
        ))

        return BuilderResult(
            response_text=text,
            referenced_systems=systems,
            suggested_actions=actions[:4],
            referenced_articles=["Art. 27", "Art. 6", "Art. 13", "Art. 14"],
            intent=Intent.FRIA,
        )

    async def _build_how_to(
        self,
        message: str,
        lang: str,
        municipality: "Municipality",
        muni_name: str,
        session_messages: list["ChatMessage"],
    ) -> BuilderResult:
        """Step-by-step guidance for common tasks."""
        if lang == "fi":
            text = (
                "**Ohje: Miten toimit tekoälypäätösten kanssa**\n\n"
                "**Haluat tietää, mitä tekoälyä käytetään:**\n"
                "1. Selaa tämän sivun tekoälyrekisteriä\n"
                "2. Lähetä tietopyyntö rekisterin kautta\n"
                "3. Kunta vastaa 30 päivän kuluessa (Art. 13)\n\n"
                "**Haluat selityksen päätökselle:**\n"
                "1. Valitse 'Jätä selityspyyntö' tällä sivulla\n"
                "2. Kuvaa, mitä päätöstä asia koskee\n"
                "3. Saat seurantakoodin — vastausta voi odottaa 30 päivää (Art. 86)\n\n"
                "**Haluat valittaa:**\n"
                "1. Kokeile ensin selityspyyntöä kunnalta\n"
                "2. Jos tulos ei tyydytä, jätä virallinen valitus\n"
                "3. GDPR-rikkomuksissa: Tietosuojavaltuutettu (tietosuoja.fi)\n"
                "4. EU AI Act -rikkomuksissa: Traficom (traficom.fi)\n"
                "5. Hallinto-oikeus — virallinen muutoksenhaku\n\n"
                "**Haluat tarkistaa, onko FRIA tehty:**\n"
                "1. Katso järjestelmän tiedot rekisteristä\n"
                "2. FRIA-osio näyttää, onko arviointi julkaistu\n"
                "3. Jos ei, voit pyytää tietosuojavastaavalta (Art. 27)"
            )

        elif lang == "en":
            text = (
                "**Guide: How to act regarding AI-based decisions**\n\n"
                "**Want to know what AI is used:**\n"
                "1. Browse the AI register on this page\n"
                "2. File an information request through the register\n"
                "3. The municipality responds within 30 days (Art. 13)\n\n"
                "**Want an explanation for a decision:**\n"
                "1. Select 'File explanation request' on this page\n"
                "2. Describe which decision it concerns\n"
                "3. You'll receive a tracking code — expect a response within 30 days (Art. 86)\n\n"
                "**Want to file a complaint:**\n"
                "1. First try requesting an explanation from the municipality\n"
                "2. If unsatisfied, file a formal complaint\n"
                "3. For GDPR violations: Data Protection Ombudsman (tietosuoja.fi)\n"
                "4. For EU AI Act violations: Traficom (traficom.fi)\n"
                "5. Administrative court — formal appeal\n\n"
                "**Want to check if a FRIA was conducted:**\n"
                "1. View the system details in the register\n"
                "2. The FRIA section shows whether an assessment was published\n"
                "3. If not, you can request it from the DPO (Art. 27)"
            )

        else:  # sv
            text = (
                "**Guide: Hur du agerar vid AI-baserade beslut**\n\n"
                "**Vill veta vilket AI som används:**\n"
                "1. Bläddra i AI-registret på den här sidan\n"
                "2. Lämna in en informationsbegäran via registret\n"
                "3. Kommunen svarar inom 30 dagar (Art. 13)\n\n"
                "**Vill ha en förklaring till ett beslut:**\n"
                "1. Välj 'Lämna in förklaringsbegäran' på den här sidan\n"
                "2. Beskriv vilket beslut det gäller\n"
                "3. Du får en spårningskod — förvänta dig svar inom 30 dagar (Art. 86)\n\n"
                "**Vill lämna in ett klagomål:**\n"
                "1. Försök först begära förklaring från kommunen\n"
                "2. Om du inte är nöjd, lämna in ett formellt klagomål\n"
                "3. Vid GDPR-brott: Dataskyddsombudsmannen (tietosuoja.fi)\n"
                "4. Vid EU AI-lagens brott: Traficom (traficom.fi)\n"
                "5. Förvaltningsdomstolen — formellt överklagande\n\n"
                "**Vill kontrollera om FRIA genomfördes:**\n"
                "1. Se systemdetaljerna i registret\n"
                "2. FRIA-avsnittet visar om en bedömning publicerats\n"
                "3. Om inte kan du begära det från dataskyddsombudet (Art. 27)"
            )

        actions = _build_standard_actions(lang, municipality, [])
        return BuilderResult(
            response_text=text,
            referenced_systems=[],
            suggested_actions=actions,
            referenced_articles=["Art. 13", "Art. 86", "Art. 27", "Art. 85"],
            intent=Intent.HOW_TO,
        )

    async def _build_unknown(
        self,
        message: str,
        lang: str,
        municipality: "Municipality",
        muni_name: str,
        session_messages: list["ChatMessage"],
    ) -> BuilderResult:
        """Fallback for unrecognised queries."""
        if lang == "fi":
            text = (
                "En osannut tunnistaa kysymystäsi tarkasti, mutta voin auttaa seuraavissa asioissa:\n\n"
                "- **Tekoälyjärjestelmät** — mitä kunta käyttää ja miten\n"
                "- **Selityspyyntö** — miksi tekoäly vaikutti päätökseen\n"
                "- **Oikeutesi** — mitä oikeuksia EU AI Act antaa sinulle\n"
                "- **Valitus** — miten teet ilmoituksen tai valituksen\n"
                "- **FRIA** — perusoikeusarvioinnit\n\n"
                "Kirjoita kysymyksesi uudelleen tai valitse alla olevista toimenppiteistä."
            )
        elif lang == "en":
            text = (
                "I couldn't precisely identify your question, but I can help with:\n\n"
                "- **AI systems** — what the municipality uses and how\n"
                "- **Explanation request** — why AI influenced a decision\n"
                "- **Your rights** — what rights the EU AI Act gives you\n"
                "- **Complaint** — how to file a report or complaint\n"
                "- **FRIA** — fundamental rights impact assessments\n\n"
                "Please rephrase your question or choose from the actions below."
            )
        else:  # sv
            text = (
                "Jag kunde inte identifiera din fråga exakt, men jag kan hjälpa med:\n\n"
                "- **AI-system** — vad kommunen använder och hur\n"
                "- **Förklaringsbegäran** — varför AI påverkade ett beslut\n"
                "- **Dina rättigheter** — vilka rättigheter EU AI-lagen ger dig\n"
                "- **Klagomål** — hur du lämnar in en anmälan eller ett klagomål\n"
                "- **FRIA** — konsekvensbedömningar för grundläggande rättigheter\n\n"
                "Omformulera din fråga eller välj bland åtgärderna nedan."
            )

        actions = _build_standard_actions(lang, municipality, [])
        return BuilderResult(
            response_text=text,
            referenced_systems=[],
            suggested_actions=actions,
            referenced_articles=["Art. 13", "Art. 86"],
            intent=Intent.UNKNOWN,
        )

    # -----------------------------------------------------------------------
    # Database helpers
    # -----------------------------------------------------------------------

    async def _get_all_systems(self) -> list["AISystem"]:
        """Fetch all active AI systems for the municipality."""
        from app.models import AISystem

        result = await self.db.execute(
            select(AISystem)
            .where(
                AISystem.municipality_id == self.municipality_id,
                AISystem.status != "retired",
            )
            .order_by(AISystem.risk_category, AISystem.name)
        )
        return list(result.scalars().all())

    async def _get_high_risk_systems(self) -> list["AISystem"]:
        """Fetch high-risk AI systems for the municipality."""
        from app.models import AISystem

        result = await self.db.execute(
            select(AISystem)
            .where(
                AISystem.municipality_id == self.municipality_id,
                AISystem.risk_category == "high",
                AISystem.status != "retired",
            )
        )
        return list(result.scalars().all())

    async def _search_systems(self, message: str) -> list["AISystem"]:
        """Search for AI systems matching keywords in the message."""
        from sqlalchemy import or_
        from app.models import AISystem

        keywords = [w for w in message.split() if len(w) > 3][:6]
        if not keywords:
            return []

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

        if not conditions:
            return []

        result = await self.db.execute(
            select(AISystem)
            .where(
                AISystem.municipality_id == self.municipality_id,
                or_(*conditions),
            )
            .limit(3)
        )
        return list(result.scalars().all())

    async def _get_fria(self, system_id: str) -> "FRIAAssessment | None":
        """Fetch the most recent published FRIA assessment for a system."""
        from app.models import FRIAAssessment

        result = await self.db.execute(
            select(FRIAAssessment)
            .where(
                FRIAAssessment.ai_system_id == system_id,
                FRIAAssessment.is_published.is_(True),
            )
            .order_by(FRIAAssessment.assessment_date.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()


# -----------------------------------------------------------------------
# Action helpers
# -----------------------------------------------------------------------


def _build_standard_actions(
    lang: str,
    municipality: "Municipality",
    systems: list["AISystem"],
) -> list[ChatSuggestedAction]:
    """Build a standard set of suggested actions.

    Args:
        lang: Language code.
        municipality: Municipality context.
        systems: Relevant systems (first one gets a 'view system' action).

    Returns:
        List of up to 4 suggested actions.
    """
    actions: list[ChatSuggestedAction] = []

    actions.append(ChatSuggestedAction(
        label={
            "fi": "Katso tekoälyrekisteri",
            "en": "View AI register",
            "sv": "Se AI-registret",
        }[lang],
        action_type="view_register",
    ))

    actions.append(ChatSuggestedAction(
        label={
            "fi": "Jätä valitus tai pyyntö",
            "en": "File complaint or request",
            "sv": "Lämna in klagomål eller begäran",
        }[lang],
        action_type="file_complaint",
    ))

    dpo = getattr(municipality, "data_protection_officer", None)
    if dpo:
        actions.append(ChatSuggestedAction(
            label={
                "fi": "Ota yhteyttä tietosuojavastaavaan",
                "en": "Contact the Data Protection Officer",
                "sv": "Kontakta dataskyddsombudet",
            }[lang],
            action_type="external_link",
            url=f"mailto:{dpo}",
        ))

    if systems:
        actions.append(ChatSuggestedAction(
            label={
                "fi": "Katso järjestelmän tiedot",
                "en": "View system details",
                "sv": "Visa systeminformation",
            }[lang],
            action_type="view_system",
            system_id=systems[0].id,
        ))

    return actions[:4]


def _build_system_actions(
    lang: str,
    municipality: "Municipality",
    system: "AISystem",
) -> list[ChatSuggestedAction]:
    """Build actions focused on a specific AI system.

    Args:
        lang: Language code.
        municipality: Municipality context.
        system: The specific system.

    Returns:
        List of up to 4 suggested actions.
    """
    actions: list[ChatSuggestedAction] = [
        ChatSuggestedAction(
            label={
                "fi": "Katso järjestelmän tiedot",
                "en": "View system details",
                "sv": "Visa systeminformation",
            }[lang],
            action_type="view_system",
            system_id=system.id,
        ),
    ]

    if system.is_decision_making:
        actions.append(ChatSuggestedAction(
            label={
                "fi": "Pyydä selitystä päätöksestä",
                "en": "Request explanation of decision",
                "sv": "Begär förklaring av beslut",
            }[lang],
            action_type="file_complaint",
        ))

    actions.append(ChatSuggestedAction(
        label={
            "fi": "Jätä valitus tai ilmoitus",
            "en": "File complaint or report",
            "sv": "Lämna in klagomål eller anmälan",
        }[lang],
        action_type="file_complaint",
    ))

    dpo = getattr(municipality, "data_protection_officer", None)
    if dpo:
        actions.append(ChatSuggestedAction(
            label={
                "fi": "Ota yhteyttä tietosuojavastaavaan",
                "en": "Contact the Data Protection Officer",
                "sv": "Kontakta dataskyddsombudet",
            }[lang],
            action_type="external_link",
            url=f"mailto:{dpo}",
        ))

    return actions[:4]


def _pick_name(municipality: "Municipality", language: str) -> str:
    """Pick the localised name of a municipality."""
    mapping = {
        "fi": municipality.name,
        "en": municipality.name_en,
        "sv": municipality.name_sv,
    }
    return mapping.get(language, municipality.name)
