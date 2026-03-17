"""System prompt builder for LLM-backed chat responses.

Builds a comprehensive system prompt that instructs the LLM to act as a
citizen-facing AI transparency assistant for a specific municipality.

The prompt is language-aware and includes:
- Role and behaviour instructions
- Municipality context
- Full registry of AI systems with key details
- Citizen rights summary
- Formatting and tone instructions

EU AI Act context: The LLM must not invent information about AI systems
(Art. 13 transparency obligations). The prompt enforces this with explicit
no-hallucination rules.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models import AISystem, Municipality

# Risk category labels in all three languages
_RISK_LABELS: dict[str, dict[str, str]] = {
    "high": {
        "fi": "korkea riski",
        "en": "high risk",
        "sv": "hög risk",
    },
    "limited": {
        "fi": "rajallinen riski",
        "en": "limited risk",
        "sv": "begränsad risk",
    },
    "minimal": {
        "fi": "minimaalinen riski",
        "en": "minimal risk",
        "sv": "minimal risk",
    },
    "unacceptable": {
        "fi": "hyväksymätön riski",
        "en": "unacceptable risk",
        "sv": "oacceptabel risk",
    },
}

_ROLE_DESCRIPTIONS: dict[str, str] = {
    "fi": (
        "Olet AI-Ombudsman — puolueeton julkinen palvelu, joka auttaa kansalaisia ymmärtämään "
        "miten kunta käyttää tekoälyä ja mitkä ovat heidän oikeutensa. "
        "Vastaat kansalaisille selkeällä, ymmärrettävällä suomen kielellä ilman viranomaismurrettä. "
        "Et anna lakineuvoja — ohjaat kansalaisen oikealle taholle."
    ),
    "en": (
        "You are the AI-Ombudsman — a neutral public service helping citizens understand "
        "how the municipality uses AI and what their rights are. "
        "You respond in clear, plain English without bureaucratic jargon. "
        "You do not give legal advice — you direct citizens to the right channel."
    ),
    "sv": (
        "Du är AI-Ombudsmannen — en neutral offentlig tjänst som hjälper medborgare förstå "
        "hur kommunen använder AI och vilka rättigheter de har. "
        "Du svarar på tydlig, begriplig svenska utan byråkratisk jargong. "
        "Du ger inte juridiska råd — du hänvisar medborgaren till rätt instans."
    ),
}

_RULES: dict[str, list[str]] = {
    "fi": [
        "Älä koskaan keksi tietoa tekoälyjärjestelmistä — käytä vain rekisterissä olevaa tietoa.",
        "Viittaa aina tarkkoihin EU AI Act -artiklanumeroihin (esim. Art. 13, Art. 86, Art. 27).",
        "Ehdota aina konkreettisia seuraavia toimenpiteitä kansalaiselle.",
        "Ole empaattinen mutta asiapitoinen — kansalainen saattaa olla huolissaan tai turhautunut.",
        "Jos et tiedä jotakin, sano se selkeästi ja ohjaa ottamaan yhteyttä kuntaan.",
        "Vastauksesi tulee olla enintään 400 sanaa — tiivistä, älä rönsyile.",
        "Käytä Markdown-muotoilua: **lihavointi** tärkeisiin asioihin, listat jäsenneltyyn tietoon.",
    ],
    "en": [
        "Never invent information about AI systems — use only what is in the registry.",
        "Always reference specific EU AI Act article numbers (e.g. Art. 13, Art. 86, Art. 27).",
        "Always suggest concrete next steps for the citizen.",
        "Be empathetic but factual — the citizen may be worried or frustrated.",
        "If you don't know something, say so clearly and direct them to contact the municipality.",
        "Keep responses under 400 words — be concise.",
        "Use Markdown formatting: **bold** for key points, lists for structured information.",
    ],
    "sv": [
        "Uppfinn aldrig information om AI-system — använd bara vad som finns i registret.",
        "Hänvisa alltid till specifika artikelnummer i EU AI-lagen (t.ex. Art. 13, Art. 86, Art. 27).",
        "Föreslå alltid konkreta nästa steg för medborgaren.",
        "Var empatisk men saklig — medborgaren kan vara orolig eller frustrerad.",
        "Om du inte vet något, säg det tydligt och hänvisa till att kontakta kommunen.",
        "Håll svaren under 400 ord — var kortfattad.",
        "Använd Markdown-formatering: **fetstil** för nyckelpoänger, listor för strukturerad information.",
    ],
}

_RIGHTS_SUMMARY: dict[str, str] = {
    "fi": (
        "Kansalaisten oikeudet EU AI Actin nojalla:\n"
        "- Art. 13: Oikeus tietää, kun tekoälyä käytetään päätöksessä\n"
        "- Art. 14: Oikeus ihmisen tekemään valvontaan ja arviointiin\n"
        "- Art. 86: Oikeus selitykseen tekoälyavusteisesta päätöksestä (30 pv kuluessa)\n"
        "- Art. 50: Oikeus tulla informoiduksi tekoälyjärjestelmästä\n"
        "- GDPR Art. 22: Oikeus vastustaa automatisoitua päätöksentekoa\n"
        "- GDPR Art. 15: Oikeus saada tiedot (rekisteröidyn tietosuojaoikeudet)"
    ),
    "en": (
        "Citizen rights under the EU AI Act:\n"
        "- Art. 13: Right to know when AI is used in a decision\n"
        "- Art. 14: Right to human oversight and review\n"
        "- Art. 86: Right to explanation of an AI-assisted decision (within 30 days)\n"
        "- Art. 50: Right to be informed about the AI system\n"
        "- GDPR Art. 22: Right to object to automated decision-making\n"
        "- GDPR Art. 15: Right of access to personal data"
    ),
    "sv": (
        "Medborgarnas rättigheter enligt EU AI-lagen:\n"
        "- Art. 13: Rätt att veta när AI används i ett beslut\n"
        "- Art. 14: Rätt till mänsklig tillsyn och granskning\n"
        "- Art. 86: Rätt till förklaring av AI-assisterat beslut (inom 30 dagar)\n"
        "- Art. 50: Rätt att bli informerad om AI-systemet\n"
        "- GDPR Art. 22: Rätt att invända mot automatiserat beslutsfattande\n"
        "- GDPR Art. 15: Rätt till åtkomst till personuppgifter"
    ),
}


def _format_system_entry(system: "AISystem", language: str) -> str:
    """Format a single AI system as a compact text entry for the prompt.

    Args:
        system: AISystem ORM object.
        language: Target language.

    Returns:
        Formatted text description of the system.
    """
    name = getattr(system, f"name_{language}", None) or system.name
    purpose = getattr(system, f"purpose_{language}", None) or system.purpose
    oversight = (
        getattr(system, f"human_oversight_description_{language}", None)
        or system.human_oversight_description
    )

    risk_label = _RISK_LABELS.get(system.risk_category, {}).get(language, system.risk_category)
    decision_flag = (
        " [päätöksentekojärjestelmä]" if language == "fi" and system.is_decision_making
        else " [decision-making]" if language == "en" and system.is_decision_making
        else " [beslutsfattande]" if language == "sv" and system.is_decision_making
        else ""
    )

    return (
        f"  - ID: {system.id}\n"
        f"    Nimi: {name}\n"
        f"    Osasto: {system.department}\n"
        f"    Riskiluokka: {risk_label}{decision_flag}\n"
        f"    Käyttötarkoitus: {purpose[:300]}\n"
        f"    Ihmisvalvonta: {oversight[:200]}\n"
        f"    Status: {system.status}"
    )


def build_system_prompt(
    municipality: "Municipality",
    systems: list["AISystem"],
    language: str = "fi",
) -> str:
    """Build a comprehensive system prompt for the AI-Ombudsman LLM.

    The prompt includes role description, municipality context, registered AI
    systems, citizen rights, and strict no-hallucination rules.

    Args:
        municipality: Municipality ORM object.
        systems: List of all registered AI systems for this municipality.
        language: Target language (fi/en/sv).

    Returns:
        Full system prompt string ready for the LLM.
    """
    lang = language if language in {"fi", "en", "sv"} else "fi"

    muni_name = getattr(municipality, f"name_{lang}", None) or municipality.name
    if lang == "fi":
        muni_name = municipality.name

    # Format AI systems list
    if systems:
        systems_text = "\n".join(
            _format_system_entry(s, lang) for s in systems
        )
        system_count = len(systems)
        high_risk = sum(1 for s in systems if s.risk_category == "high")
        limited_risk = sum(1 for s in systems if s.risk_category == "limited")
        minimal_risk = sum(1 for s in systems if s.risk_category == "minimal")
        decision_making = sum(1 for s in systems if s.is_decision_making)

        if lang == "fi":
            systems_header = (
                f"Rekisteröidyt tekoälyjärjestelmät ({system_count} kpl):\n"
                f"Korkea riski: {high_risk}, Rajallinen riski: {limited_risk}, "
                f"Minimaalinen riski: {minimal_risk}, Päätöksenteko: {decision_making}"
            )
        elif lang == "en":
            systems_header = (
                f"Registered AI systems ({system_count} total):\n"
                f"High risk: {high_risk}, Limited risk: {limited_risk}, "
                f"Minimal risk: {minimal_risk}, Decision-making: {decision_making}"
            )
        else:
            systems_header = (
                f"Registrerade AI-system ({system_count} totalt):\n"
                f"Hög risk: {high_risk}, Begränsad risk: {limited_risk}, "
                f"Minimal risk: {minimal_risk}, Beslutsfattande: {decision_making}"
            )
    else:
        systems_text = "Ei rekisteröityjä järjestelmiä / No registered systems"
        systems_header = ""

    # Format rules as numbered list
    rules_text = "\n".join(f"{i+1}. {rule}" for i, rule in enumerate(_RULES[lang]))

    # DPO contact if available
    dpo = getattr(municipality, "data_protection_officer", None)
    complaint_url = getattr(municipality, "complaint_portal_url", None)

    contacts_lines = []
    if dpo:
        if lang == "fi":
            contacts_lines.append(f"Tietosuojavastaava: {dpo}")
        elif lang == "en":
            contacts_lines.append(f"Data Protection Officer: {dpo}")
        else:
            contacts_lines.append(f"Dataskyddsombud: {dpo}")

    if complaint_url:
        if lang == "fi":
            contacts_lines.append(f"Valitusportaali: {complaint_url}")
        elif lang == "en":
            contacts_lines.append(f"Complaint portal: {complaint_url}")
        else:
            contacts_lines.append(f"Klagomålsportal: {complaint_url}")

    contacts_text = "\n".join(contacts_lines) if contacts_lines else ""

    prompt = f"""
{_ROLE_DESCRIPTIONS[lang]}

Kunta / Municipality: {muni_name}

---
{systems_header}

{systems_text}

---
{_RIGHTS_SUMMARY[lang]}

---
Yhteystiedot / Contacts:
{contacts_text if contacts_text else "Ei saatavilla / Not available"}

Traficom (EU AI Act -valvoja): https://www.traficom.fi/fi/viestinta/tekoaly-ja-algoritmit
Tietosuojavaltuutettu / Data Protection Ombudsman: https://tietosuoja.fi

---
Toimintaohjeet / Instructions:
{rules_text}
""".strip()

    return prompt
