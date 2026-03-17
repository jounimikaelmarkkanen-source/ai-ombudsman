"""Pluggable LLM service with three provider implementations.

Providers:
- OllamaProvider: calls local Ollama instance (qwen3:8b by default)
- OpenAIProvider: calls any OpenAI-compatible API (OpenAI, Mistral, Together...)
- TemplateProvider: Jinja2 templates, no network calls, works fully offline

All providers implement the same interface: generate(prompt, system, language) -> str.
The TemplateProvider is the default and produces good responses using pre-written
comprehensive templates for all inquiry types.

EU AI Act context: When LLM is unavailable, citizens still get accurate, useful
responses about their rights (Art. 13, Art. 86, GDPR Art. 15-22).
"""

import logging
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

import httpx
from jinja2 import Environment, PackageLoader, select_autoescape

if TYPE_CHECKING:
    from app.config import Settings

logger = logging.getLogger(__name__)

# Jinja2 environment for template rendering
# Templates live in app/templates/ directory
_jinja_env: Environment | None = None


def _get_jinja_env() -> Environment:
    """Get or create the Jinja2 template environment.

    Returns:
        Configured Jinja2 Environment with templates from app/templates/.
    """
    global _jinja_env
    if _jinja_env is None:
        from pathlib import Path
        templates_dir = Path(__file__).parent.parent / "templates"
        from jinja2 import FileSystemLoader
        _jinja_env = Environment(
            loader=FileSystemLoader(str(templates_dir)),
            autoescape=select_autoescape(["html"]),
        )
    return _jinja_env


class LLMProvider(ABC):
    """Abstract base class for LLM providers.

    All providers must implement generate() with the same signature
    so the calling code is provider-agnostic.
    """

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system: str = "",
        language: str = "fi",
        max_tokens: int = 800,
    ) -> str:
        """Generate a text response.

        Args:
            prompt: The user's prompt / question.
            system: System instruction for the LLM.
            language: Target language for the response (fi/en/sv).
            max_tokens: Maximum tokens in the response.

        Returns:
            Generated text response.
        """


class OllamaProvider(LLMProvider):
    """Calls a local Ollama instance.

    Connects to Ollama's /api/generate endpoint. Falls back to TemplateProvider
    if Ollama is unreachable.

    Attributes:
        base_url: Ollama server URL (default http://127.0.0.1:11434).
        model: Ollama model name (default qwen3:8b).
    """

    def __init__(self, base_url: str = "http://127.0.0.1:11434", model: str = "qwen3:8b") -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._fallback = TemplateProvider()

    async def generate(
        self,
        prompt: str,
        system: str = "",
        language: str = "fi",
        max_tokens: int = 800,
    ) -> str:
        """Generate using Ollama API with template fallback.

        Args:
            prompt: User's message.
            system: System instruction.
            language: Target language.
            max_tokens: Maximum tokens.

        Returns:
            Generated text or template fallback if Ollama unreachable.
        """
        lang_instruction = _language_instruction(language)
        full_system = f"{system}\n\n{lang_instruction}".strip()

        payload = {
            "model": self.model,
            "prompt": prompt,
            "system": full_system,
            "stream": False,
            "options": {
                "num_predict": max_tokens,
                "temperature": 0.3,
                "num_ctx": 4096,
            },
        }

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(f"{self.base_url}/api/generate", json=payload)
                resp.raise_for_status()
                data = resp.json()

                # qwen3 models may return text in "response" or "thinking" field
                text = data.get("response", "").strip()
                if not text:
                    text = data.get("thinking", "").strip()
                if not text:
                    logger.warning("Ollama returned empty response, using template fallback")
                    return await self._fallback.generate(prompt, system, language, max_tokens)
                return text

        except httpx.ConnectError:
            logger.warning("Ollama not reachable at %s, using template fallback", self.base_url)
            return await self._fallback.generate(prompt, system, language, max_tokens)
        except httpx.HTTPStatusError as exc:
            logger.warning("Ollama HTTP error: %s, using template fallback", exc)
            return await self._fallback.generate(prompt, system, language, max_tokens)


class OpenAIProvider(LLMProvider):
    """Calls any OpenAI-compatible chat completions API.

    Works with OpenAI, Azure OpenAI, Together AI, Mistral, etc.

    Attributes:
        base_url: API base URL.
        model: Model name.
        api_key: API authentication key.
    """

    def __init__(
        self,
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-4o-mini",
        api_key: str = "",
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self._fallback = TemplateProvider()

    async def generate(
        self,
        prompt: str,
        system: str = "",
        language: str = "fi",
        max_tokens: int = 800,
    ) -> str:
        """Generate using OpenAI chat completions API.

        Args:
            prompt: User's message.
            system: System instruction.
            language: Target language.
            max_tokens: Maximum tokens.

        Returns:
            Generated text or template fallback on error.
        """
        lang_instruction = _language_instruction(language)
        full_system = f"{system}\n\n{lang_instruction}".strip()

        messages = []
        if full_system:
            messages.append({"role": "system", "content": full_system})
        messages.append({"role": "user", "content": prompt})

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": 0.3,
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    f"{self.base_url}/chat/completions",
                    json=payload,
                    headers=headers,
                )
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()

        except (httpx.HTTPError, KeyError) as exc:
            logger.warning("OpenAI provider error: %s, using template fallback", exc)
            return await self._fallback.generate(prompt, system, language, max_tokens)


class TemplateProvider(LLMProvider):
    """Template-based response provider — works completely offline.

    Uses keyword classification to pick the right response template.
    Templates are comprehensive enough to give citizens accurate, useful
    information about their rights without any LLM.

    This is the default provider and also the fallback for Ollama/OpenAI failures.
    """

    # Templates keyed by (inquiry_type, language)
    _TEMPLATES: dict[str, dict[str, str]] = {
        "information": {
            "fi": (
                "Tämä on hyvä kysymys tekoälyjärjestelmien läpinäkyvyydestä.\n\n"
                "EU:n tekoälylaki (AI Act) velvoittaa kuntia rekisteröimään korkean riskin tekoälyjärjestelmät "
                "julkiseen rekisteriin (Art. 49). Kunnalla on myös velvollisuus kertoa kansalaisille, "
                "milloin ja miten tekoälyä käytetään heihin liittyvässä päätöksenteossa (Art. 13).\n\n"
                "Voit tarkastella rekisteriä tällä sivulla tai pyytää lisätietoja kunnan AI-tiimiltä. "
                "Jos haluat tietää, käytetäänkö tekoälyä omaan asiaasi liittyvässä päätöksessä, "
                "sinulla on oikeus saada tämä tieto (Art. 26(5))."
            ),
            "en": (
                "This is a great question about AI transparency.\n\n"
                "The EU AI Act requires municipalities to register high-risk AI systems in a public registry "
                "(Art. 49) and to inform citizens when AI is used in decisions affecting them (Art. 13).\n\n"
                "You can browse the registry on this page or request more information from the "
                "municipality's AI team. If you want to know whether AI is used in a decision "
                "affecting you personally, you have the right to this information (Art. 26(5))."
            ),
            "sv": (
                "Det är en bra fråga om AI-transparens.\n\n"
                "EU:s AI-lag kräver att kommuner registrerar högrisk-AI-system i ett offentligt register "
                "(Art. 49) och informerar invånarna när AI används i beslut som berör dem (Art. 13).\n\n"
                "Du kan bläddra i registret på den här sidan eller begära mer information från "
                "kommunens AI-team. Om du vill veta om AI används i ett beslut som påverkar dig "
                "personligen har du rätt till denna information (Art. 26(5))."
            ),
        },
        "explanation": {
            "fi": (
                "Sinulla on oikeus saada selitys tekoälyjärjestelmän tekemästä tai avustamasta päätöksestä.\n\n"
                "**Oikeutesi (Art. 86 EU AI Act + GDPR Art. 22):**\n"
                "- Oikeus saada selkeä selvitys siitä, miten tekoäly vaikutti päätökseen\n"
                "- Oikeus pyytää ihmisen tekemä uudelleenarviointi\n"
                "- Oikeus vastustaa automaattista päätöksentekoa\n\n"
                "**Mitä voit tehdä:**\n"
                "1. Jätä selityspyyntö tämän palvelun kautta — kunnan on vastattava 30 päivän kuluessa\n"
                "2. Pyydä päätöksestä vastaavaa virkamiestä selittämään tekoälyn rooli\n"
                "3. Jos selitys ei tyydytä, voit tehdä virallisen valituksen\n\n"
                "Kunta on vastuussa siitä, että tekoälyjärjestelmä toimii oikein ja läpinäkyvästi (Art. 26)."
            ),
            "en": (
                "You have the right to receive an explanation of an AI-assisted decision.\n\n"
                "**Your rights (Art. 86 EU AI Act + GDPR Art. 22):**\n"
                "- Right to a clear explanation of how AI influenced the decision\n"
                "- Right to request human review of the decision\n"
                "- Right to object to automated decision-making\n\n"
                "**What you can do:**\n"
                "1. File an explanation request through this service — the municipality must respond within 30 days\n"
                "2. Contact the official responsible for the decision\n"
                "3. If the explanation is unsatisfactory, you can file a formal complaint\n\n"
                "The municipality is responsible for ensuring the AI system operates correctly and "
                "transparently (Art. 26)."
            ),
            "sv": (
                "Du har rätt att få en förklaring till ett AI-assisterat beslut.\n\n"
                "**Dina rättigheter (Art. 86 EU AI Act + GDPR Art. 22):**\n"
                "- Rätt till en tydlig förklaring av hur AI påverkade beslutet\n"
                "- Rätt att begära mänsklig granskning av beslutet\n"
                "- Rätt att invända mot automatiserat beslutsfattande\n\n"
                "**Vad du kan göra:**\n"
                "1. Lämna in en förklaringsbegäran via denna tjänst — kommunen måste svara inom 30 dagar\n"
                "2. Kontakta den tjänsteman som ansvarar för beslutet\n"
                "3. Om förklaringen inte är tillfredsställande kan du lämna in ett formellt klagomål\n\n"
                "Kommunen ansvarar för att AI-systemet fungerar korrekt och transparent (Art. 26)."
            ),
        },
        "complaint": {
            "fi": (
                "Ymmärrän, että sinulla on huoli tekoälyjärjestelmän toiminnasta tai sen vaikutuksesta sinuun.\n\n"
                "**Valitusprosessi:**\n"
                "1. Jätä valitus tämän palvelun kautta — saat seurantakoodin\n"
                "2. Kunta käsittelee valituksen ja vastaa 30 päivän kuluessa\n"
                "3. Jos kyse on korkean riskin järjestelmästä (esim. sosiaalietuudet, päivähoito), "
                "   valitus ohjataan automaattisesti myös tietosuojavastaavalle\n\n"
                "**Muut kanavat:**\n"
                "- Tietosuojavaltuutettu (GDPR-rikkomukset): tietosuoja.fi\n"
                "- Traficom (EU AI Act -rikkomukset, Art. 85): traficom.fi\n"
                "- Hallinto-oikeus (virallinen oikeussuoja)\n\n"
                "Suosittelen kirjaamaan valitukseen: mitä päätöstä asia koskee, milloin päätös tehtiin, "
                "miksi epäilet tekoälyn käytön olleen virheellistä."
            ),
            "en": (
                "I understand you have a concern about an AI system's operation or its impact on you.\n\n"
                "**Complaint process:**\n"
                "1. File a complaint through this service — you'll receive a tracking code\n"
                "2. The municipality must respond within 30 days\n"
                "3. For high-risk systems (social benefits, daycare, etc.), the complaint is "
                "   automatically forwarded to the Data Protection Officer\n\n"
                "**Other channels:**\n"
                "- Data Protection Ombudsman (GDPR violations): tietosuoja.fi\n"
                "- Traficom (EU AI Act violations, Art. 85): traficom.fi\n"
                "- Administrative Court (formal legal remedy)\n\n"
                "When filing, please include: which decision is involved, when it was made, "
                "and why you believe the AI use was problematic."
            ),
            "sv": (
                "Jag förstår att du har en oro om ett AI-systems funktion eller dess påverkan på dig.\n\n"
                "**Klagomålsprocess:**\n"
                "1. Lämna ett klagomål via denna tjänst — du får en spårningskod\n"
                "2. Kommunen måste svara inom 30 dagar\n"
                "3. För högrisk-system (socialbidrag, dagvård etc.) vidarebefordras klagomålet "
                "   automatiskt till dataskyddsombudet\n\n"
                "**Andra kanaler:**\n"
                "- Dataskyddsombudsmannen (GDPR-brott): tietosuoja.fi\n"
                "- Traficom (EU AI Act-brott, Art. 85): traficom.fi\n"
                "- Förvaltningsdomstolen (formellt rättsmedel)\n\n"
                "Vid inlämnande, ange: vilket beslut det gäller, när det fattades, "
                "och varför du anser att AI-användningen var felaktig."
            ),
        },
        "general": {
            "fi": (
                "Olen AI-Ombudsman — palvelu, joka auttaa sinua ymmärtämään, miten kunta käyttää "
                "tekoälyä ja mitkä ovat oikeutesi.\n\n"
                "**Voin auttaa sinua:**\n"
                "- Selittämään, mitä tekoälyjärjestelmiä kunnassa käytetään\n"
                "- Kertomaan oikeuksistasi tekoälypohjaisiin päätöksiin liittyen\n"
                "- Opastamaan selityspyynnön tai valituksen tekemisessä\n"
                "- Selittämään EU:n tekoälylain (AI Act) merkityksen sinulle kansalaisena\n\n"
                "**EU AI Act lyhyesti:** Euroopan unionin asetus tekoälystä (voimaan 1.8.2024) "
                "velvoittaa kuntia läpinäkyvyyteen, dokumentointiin ja kansalaisten oikeuksien "
                "kunnioittamiseen tekoälyä käytettäessä. Korkean riskin järjestelmät (esim. "
                "sosiaalietuudet, päivähoito) ovat tiukimman sääntelyn piirissä.\n\n"
                "Kysy rohkeasti — mistä haluaisit tietää lisää?"
            ),
            "en": (
                "I'm the AI-Ombudsman — a service to help you understand how the municipality uses AI "
                "and what your rights are.\n\n"
                "**I can help you:**\n"
                "- Explain which AI systems are used by the municipality\n"
                "- Inform you of your rights regarding AI-based decisions\n"
                "- Guide you through filing an explanation request or complaint\n"
                "- Explain what the EU AI Act means for you as a citizen\n\n"
                "**EU AI Act in brief:** The EU Artificial Intelligence Act (in force 1 August 2024) "
                "requires municipalities to be transparent, document their AI use, and respect "
                "citizens' rights. High-risk systems (social benefits, daycare etc.) are subject "
                "to the strictest rules.\n\n"
                "Feel free to ask — what would you like to know more about?"
            ),
            "sv": (
                "Jag är AI-Ombudsmannen — en tjänst som hjälper dig förstå hur kommunen använder AI "
                "och vilka rättigheter du har.\n\n"
                "**Jag kan hjälpa dig:**\n"
                "- Förklara vilka AI-system kommunen använder\n"
                "- Informera om dina rättigheter när det gäller AI-baserade beslut\n"
                "- Vägleda dig i att lämna in en förklaringsbegäran eller ett klagomål\n"
                "- Förklara vad EU:s AI-lag betyder för dig som medborgare\n\n"
                "**EU AI Act kortfattat:** EU:s förordning om artificiell intelligens (i kraft 1 aug 2024) "
                "kräver att kommuner är transparenta, dokumenterar sin AI-användning och respekterar "
                "medborgarnas rättigheter. Högrisk-system (socialbidrag, dagvård etc.) är föremål "
                "för de striktaste reglerna.\n\n"
                "Fråga gärna — vad skulle du vilja veta mer om?"
            ),
        },
    }

    async def generate(
        self,
        prompt: str,
        system: str = "",
        language: str = "fi",
        max_tokens: int = 800,
    ) -> str:
        """Generate a template-based response.

        Classifies the prompt into an inquiry type and returns the
        corresponding template in the requested language.

        Args:
            prompt: User's message.
            system: System instruction (used to extract inquiry_type hint).
            language: Target language (fi/en/sv).
            max_tokens: Ignored for templates.

        Returns:
            Template response string.
        """
        inquiry_type = _classify_prompt(prompt, system, language)
        lang = language if language in {"fi", "en", "sv"} else "fi"
        templates = self._TEMPLATES.get(inquiry_type, self._TEMPLATES["general"])
        return templates.get(lang, templates["fi"])


def _language_instruction(language: str) -> str:
    """Build a system language instruction for LLMs.

    Args:
        language: ISO 639-1 language code.

    Returns:
        Instruction string telling the LLM which language to use.
    """
    instructions = {
        "fi": "Vastaa aina suomeksi. Käytä selkeää yleiskieltä, ei viranomaisterminologiaa.",
        "en": "Always respond in English. Use clear plain language, not bureaucratic jargon.",
        "sv": "Svara alltid på svenska. Använd klart och tydligt språk.",
    }
    return instructions.get(language, instructions["fi"])


def _classify_prompt(prompt: str, system: str, language: str) -> str:
    """Classify a prompt into one of four inquiry types.

    Uses simple keyword matching. Good enough for the template provider,
    the LLM providers will produce contextual responses anyway.

    Args:
        prompt: User's message.
        system: System context (may contain inquiry_type hint).
        language: Language (used to pick keyword set).

    Returns:
        Inquiry type: "information" | "explanation" | "complaint" | "general".
    """
    combined = (prompt + " " + system).lower()

    # Check for explicit type hint in system prompt
    if "inquiry_type:explanation" in combined:
        return "explanation"
    if "inquiry_type:complaint" in combined:
        return "complaint"
    if "inquiry_type:information" in combined:
        return "information"

    # Keyword classification
    explanation_keywords = [
        "selitys", "selittää", "miksi", "miten pääätös", "päätöstä",
        "explain", "why", "how was decided", "decision",
        "förklara", "varför", "beslut",
    ]
    complaint_keywords = [
        "valitus", "virhe", "väärä", "epäoikeudenmukainen", "valittaa",
        "complaint", "wrong", "unfair", "appeal", "challenge",
        "klagomål", "fel", "orättvis",
    ]
    information_keywords = [
        "mitä tekoäly", "käytetäänkö", "rekisteri", "järjestelmä",
        "what ai", "which systems", "register", "use ai",
        "vilket ai", "register",
    ]

    for kw in explanation_keywords:
        if kw in combined:
            return "explanation"
    for kw in complaint_keywords:
        if kw in combined:
            return "complaint"
    for kw in information_keywords:
        if kw in combined:
            return "information"

    return "general"


def get_llm_provider(config: "Settings") -> LLMProvider:
    """Factory function that returns the configured LLM provider.

    Args:
        config: Application settings.

    Returns:
        Configured LLMProvider instance.

    Raises:
        ValueError: If LLM_PROVIDER is not a recognised value.
    """
    if config.LLM_PROVIDER == "ollama":
        return OllamaProvider(base_url=config.LLM_BASE_URL, model=config.LLM_MODEL)
    if config.LLM_PROVIDER == "openai":
        return OpenAIProvider(
            base_url=config.LLM_BASE_URL,
            model=config.LLM_MODEL,
            api_key=config.LLM_API_KEY or "",
        )
    if config.LLM_PROVIDER == "template":
        return TemplateProvider()
    raise ValueError(f"Unknown LLM_PROVIDER: {config.LLM_PROVIDER}")
