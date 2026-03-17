"""Intent classification for citizen chat messages.

Classifies citizen messages into intents using keyword matching and pattern
analysis — no LLM required. Works fully offline and is deterministic.

The classifier supports Finnish (primary), English, and Swedish and returns
a confidence score (0.0–1.0) alongside the intent enum value.

EU AI Act context: Accurate intent classification ensures citizens reach
the correct information about their rights (Art. 13, Art. 86) without
unnecessary friction.
"""

from __future__ import annotations

import re
from enum import Enum


class Intent(Enum):
    """Citizen message intent types."""

    GENERAL_INFO = "general_info"         # "Mitä tekoälyjärjestelmiä käytetään?"
    SPECIFIC_SYSTEM = "specific_system"   # "Kerro päivähoitojärjestelmästä"
    EXPLANATION = "explanation"           # "Miksi hakemukseni hylättiin?"
    RIGHTS = "rights"                     # "Mitkä ovat oikeuteni?"
    COMPLAINT = "complaint"               # "Haluan valittaa"
    FRIA = "fria"                         # "Mikä on perusoikeusarviointi?"
    HOW_TO = "how_to"                     # "Miten teen ilmoituksen?"
    GREETING = "greeting"                 # "Hei"
    UNKNOWN = "unknown"


# Keyword patterns per intent and language.
# Each entry is a list of lowercase substrings to match against the message.
_PATTERNS: dict[str, dict[Intent, list[str]]] = {
    "fi": {
        Intent.GREETING: [
            "hei", "moi", "terve", "päivää", "hyvää päivää",
            "hyvää huomenta", "heippa", "moikka",
        ],
        Intent.GENERAL_INFO: [
            "mitä järjestelmiä", "tekoälyjärjestelmä", "mitä tekoälyä",
            "käytättekö", "rekisteri", "mitä ai", "käytössä tekoäly",
            "millaisia järjestelmiä", "lista järjestelmistä",
            "tekoälyrekisteri", "kaikki järjestelmät",
            "mitä tekoälyjärjestelmiä", "käyttää tekoälyä",
        ],
        Intent.SPECIFIC_SYSTEM: [
            "päivähoito", "varhaiskasvatus", "rakennuslupa",
            "toimeentulotuki", "sosiaalipalvelu", "chatbot",
            "liikenne", "palvelurobotti", "tekoälybotti",
            "järjestelmä nimeltä", "kerro järjestelmästä",
        ],
        Intent.EXPLANATION: [
            "miksi", "selitä", "miten päätös", "perustelu",
            "hylätty", "hylättiin", "hylkäävä", "miten se toimii",
            "miten tekoäly päättää", "millä perusteella",
            "päätöksen peruste", "ei hyväksytty", "kieltävä päätös",
        ],
        Intent.RIGHTS: [
            "oikeus", "oikeudet", "oikeuteni", "saanko", "voinko",
            "mitä oikeuksia", "kansalaisoikeus", "gdpr", "tietosuoja",
            "oikeus tietoon", "oikeus selitykseen",
        ],
        Intent.COMPLAINT: [
            "valitus", "valituksen", "valittaa", "valittamaan", "ilmoitus",
            "kannel", "reklamaatio", "tyytymätön", "virhe",
            "väärä päätös", "epäoikeudenmukainen",
            "halusin valittaa", "teen valituksen", "jätän valituksen",
        ],
        Intent.FRIA: [
            "perusoikeusarviointi", "riskiarvio", "fria",
            "vaikutusarviointi", "riskiluokitus", "perusoikeusarvio",
            "art. 27", "perusoikeusvaikutus",
        ],
        Intent.HOW_TO: [
            "miten voin", "kuinka", "mistä saan", "kenelle", "minne",
            "miten teen", "miten haen", "miten ilmoitan",
            "ohjeet", "opasta", "neuvoa",
        ],
    },
    "en": {
        Intent.GREETING: [
            "hello", "hi", "hey", "good morning", "good afternoon",
            "greetings", "howdy",
        ],
        Intent.GENERAL_INFO: [
            "what ai systems", "which systems", "ai register",
            "use ai", "ai systems", "what artificial intelligence",
            "registry", "list of systems", "all systems",
            "what technology", "do you use ai",
        ],
        Intent.SPECIFIC_SYSTEM: [
            "daycare", "early childhood", "building permit",
            "social benefits", "chatbot", "traffic",
            "service robot", "ai bot", "the system called",
            "tell me about the",
        ],
        Intent.EXPLANATION: [
            "why", "explain", "how was", "reason", "basis",
            "rejected", "denied", "how does it decide",
            "on what grounds", "decision was made",
            "not approved",
        ],
        Intent.RIGHTS: [
            "my rights", "right to", "rights", "gdpr",
            "data protection", "right to information",
            "right to explanation", "can i", "am i allowed",
        ],
        Intent.COMPLAINT: [
            "complaint", "complain", "report", "appeal",
            "wrong decision", "unfair", "incorrect",
            "challenge", "dissatisfied",
        ],
        Intent.FRIA: [
            "fundamental rights", "rights impact", "fria",
            "risk assessment", "impact assessment",
            "risk level", "art. 27", "rights assessment",
        ],
        Intent.HOW_TO: [
            "how do i", "how can i", "where do i", "who do i",
            "steps to", "guide", "instructions",
            "how to file", "how to report",
        ],
    },
    "sv": {
        Intent.GREETING: [
            "hej", "god morgon", "god dag", "hallå", "tjenare",
        ],
        Intent.GENERAL_INFO: [
            "vilka ai-system", "vilket ai", "ai-register",
            "använder ai", "ai-system", "register",
            "lista över system", "alla system",
        ],
        Intent.SPECIFIC_SYSTEM: [
            "dagvård", "barnomsorg", "bygglov",
            "socialbidrag", "chatbot", "trafik",
            "servicebot", "systemet som heter",
        ],
        Intent.EXPLANATION: [
            "varför", "förklara", "hur beslutades", "grund",
            "avslaget", "avvisades", "hur bestämmer",
            "på vilka grunder", "beslutet fattades",
        ],
        Intent.RIGHTS: [
            "rättigheter", "min rätt", "rätt till", "gdpr",
            "dataskydd", "rätt till information",
            "rätt till förklaring", "kan jag",
        ],
        Intent.COMPLAINT: [
            "klagomål", "klaga", "anmälan", "överklaga",
            "felaktigt beslut", "orättvist", "felaktig",
            "missnöjd",
        ],
        Intent.FRIA: [
            "grundläggande rättigheter", "rättighetsbedömning", "fria",
            "riskbedömning", "konsekvensbedömning",
            "risknivå", "art. 27",
        ],
        Intent.HOW_TO: [
            "hur gör jag", "hur kan jag", "var lämnar", "vem kontaktar",
            "anvisningar", "guide", "steg för steg",
            "hur anmäler",
        ],
    },
}

# System-specific keywords that help identify a SPECIFIC_SYSTEM query
_SYSTEM_KEYWORDS: dict[str, list[str]] = {
    "fi": [
        "päivähoito", "varhaiskasvatus", "päiväkoti",
        "toimeentulotuki", "sosiaali", "rakennuslupa",
        "liikenne", "chatbot", "botti", "järjestelmä",
    ],
    "en": [
        "daycare", "childcare", "kindergarten",
        "social benefits", "social welfare", "building permit",
        "traffic", "chatbot", "bot", "system",
    ],
    "sv": [
        "dagvård", "barnomsorg", "dagis",
        "socialbidrag", "socialhjälp", "bygglov",
        "trafik", "chatbot", "bot", "system",
    ],
}


class IntentClassifier:
    """Classifies citizen messages into intent categories.

    Uses keyword matching with language-specific patterns.
    Priority order: GREETING > FRIA > RIGHTS > COMPLAINT >
    EXPLANATION > HOW_TO > SPECIFIC_SYSTEM > GENERAL_INFO > UNKNOWN.
    """

    def classify(
        self,
        message: str,
        language: str = "fi",
    ) -> tuple[Intent, float]:
        """Classify a citizen message into an intent with confidence score.

        Args:
            message: The citizen's message text.
            language: ISO 639-1 language code (fi/en/sv).

        Returns:
            Tuple of (Intent, confidence) where confidence is 0.0–1.0.
        """
        lang = language if language in _PATTERNS else "fi"
        patterns = _PATTERNS[lang]
        msg_lower = message.lower()

        # Track how many keywords match per intent
        scores: dict[Intent, int] = {intent: 0 for intent in Intent}

        for intent, keywords in patterns.items():
            for kw in keywords:
                if kw in msg_lower:
                    scores[intent] += 1

        # Find the best-matching intent
        best_intent = max(scores, key=lambda i: scores[i])
        best_score = scores[best_intent]

        if best_score == 0:
            return Intent.UNKNOWN, 0.2

        # Confidence based on how many keywords matched
        # 1 keyword → 0.5, 2 → 0.7, 3+ → 0.9
        confidence = min(0.5 + (best_score - 1) * 0.2, 0.95)

        # Short messages that match only greeting keywords get high confidence
        if best_intent == Intent.GREETING and len(message.split()) <= 3:
            confidence = 0.95

        return best_intent, confidence

    def extract_system_reference(
        self,
        message: str,
        systems: list,
    ) -> str | None:
        """Try to match the message text to a specific AI system.

        Checks system names and department names against the message.

        Args:
            message: The citizen's message.
            systems: List of AISystem ORM objects.

        Returns:
            System ID if a match is found, None otherwise.
        """
        if not systems:
            return None

        msg_lower = message.lower()

        for system in systems:
            # Check all localised name variants
            names_to_check = [
                getattr(system, "name", ""),
                getattr(system, "name_en", ""),
                getattr(system, "name_sv", ""),
                getattr(system, "department", ""),
            ]

            # Also check purpose fields for keywords
            purposes = [
                getattr(system, "purpose", ""),
                getattr(system, "purpose_en", ""),
            ]

            for name in names_to_check:
                if not name:
                    continue
                # Check word-by-word for multi-word names
                name_words = [w for w in name.lower().split() if len(w) > 3]
                for word in name_words:
                    if word in msg_lower:
                        return system.id

            # Check purpose keywords
            for purpose in purposes:
                if not purpose:
                    continue
                purpose_words = [
                    w for w in purpose.lower().split()
                    if len(w) > 4 and w.isalpha()
                ][:5]  # Only first 5 significant words
                matches = sum(1 for w in purpose_words if w in msg_lower)
                if matches >= 2:
                    return system.id

        return None

    def is_followup(self, message: str, language: str = "fi") -> bool:
        """Detect if the message is a follow-up question.

        Follow-up questions reference "it", "that system", "more", etc.
        Used to maintain context from the previous message.

        Args:
            message: The citizen's message.
            language: Language code.

        Returns:
            True if this looks like a follow-up question.
        """
        followup_patterns = {
            "fi": [
                "kerro lisää", "lisätietoa", "lisätietoja",
                "entä", "mutta mitä", "ja mitä",
                "siitä", "siitä lisää", "selitä tarkemmin",
                "mitä se tarkoittaa",
            ],
            "en": [
                "tell me more", "more about", "what about",
                "and what", "but what", "about that",
                "explain more", "what does that mean",
            ],
            "sv": [
                "berätta mer", "mer om", "vad menar du",
                "och vad", "men vad", "om det",
                "förklara mer",
            ],
        }
        lang = language if language in followup_patterns else "fi"
        msg_lower = message.lower()
        return any(p in msg_lower for p in followup_patterns[lang])


def classify_message(
    message: str,
    language: str = "fi",
) -> tuple[Intent, float]:
    """Convenience function for single-shot intent classification.

    Args:
        message: Citizen's message.
        language: Language code (fi/en/sv).

    Returns:
        Tuple of (Intent, confidence).
    """
    return IntentClassifier().classify(message, language)
