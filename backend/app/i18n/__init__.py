"""Internationalisation (i18n) module.

Loads JSON translation files and provides a simple t() function
with string interpolation support.

Fallback chain: requested language → "en" → key itself

Usage:
    from app.i18n import t

    t("complaint.received", "fi")
    # → "Valitus vastaanotettu"

    t("complaint.reference_code", "fi", code="TRE-2026-ABC123")
    # → "Viitteesi on TRE-2026-ABC123"
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# Loaded translations cache: { language: { key: value } }
_translations: dict[str, dict[str, str]] = {}

_I18N_DIR = Path(__file__).parent


def _load_language(language: str) -> dict[str, str]:
    """Load a translation file for a language.

    Args:
        language: ISO 639-1 language code.

    Returns:
        Dict of translation keys to strings.
        Returns empty dict if file not found.
    """
    path = _I18N_DIR / f"{language}.json"
    if not path.exists():
        logger.warning("Translation file not found: %s", path)
        return {}
    try:
        with path.open(encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as exc:
        logger.error("Failed to parse translation file %s: %s", path, exc)
        return {}


def _get_translations(language: str) -> dict[str, str]:
    """Get translations for a language, loading from disk if needed.

    Args:
        language: ISO 639-1 language code.

    Returns:
        Translation dict for the language.
    """
    if language not in _translations:
        _translations[language] = _load_language(language)
    return _translations[language]


def t(key: str, language: str = "fi", **kwargs: str) -> str:
    """Translate a key to the requested language.

    Falls back through: requested language → English → key itself.

    Args:
        key: Translation key (dot-separated, e.g. "complaint.received").
        language: Target language code (fi/en/sv).
        **kwargs: Named placeholders for string interpolation.
                  e.g. t("greeting", "fi", name="Jouni") with
                  translation "Hei {name}" → "Hei Jouni"

    Returns:
        Translated string with interpolated values.

    Example:
        >>> t("risk.high", "fi")
        'Korkea riski'
        >>> t("complaint.reference_code", "fi", code="TRE-2026-X1")
        'Viitteesi on TRE-2026-X1'
    """
    # Try requested language
    translations = _get_translations(language)
    value = translations.get(key)

    # Fallback to English
    if value is None and language != "en":
        en_translations = _get_translations("en")
        value = en_translations.get(key)

    # Final fallback: return the key itself
    if value is None:
        logger.debug("Missing translation: key=%s lang=%s", key, language)
        return key

    # Apply string interpolation
    if kwargs:
        try:
            return value.format(**kwargs)
        except KeyError as exc:
            logger.warning("Translation interpolation error for key %s: %s", key, exc)
            return value

    return value


def reload_translations() -> None:
    """Clear the translation cache, forcing reload on next access.

    Useful in tests or when translation files are updated at runtime.
    """
    _translations.clear()
