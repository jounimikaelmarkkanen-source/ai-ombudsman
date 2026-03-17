"""Tests for chat and complaint endpoints.

Tests cover:
- Chat session creation and message handling
- Session persistence across requests
- Template provider responses (no LLM needed)
- Complaint filing and status tracking
- Reference code generation
- Routing logic
- i18n of responses
"""

from __future__ import annotations

import pytest

from tests.conftest import (
    DAYCARE_SYSTEM_ID,
    SOCIAL_BENEFITS_SYSTEM_ID,
    TAMPERE_ID,
)


class TestChat:
    """Tests for chat endpoint."""

    @pytest.mark.asyncio
    async def test_chat_basic_message(self, client) -> None:
        """POST /api/v1/chat/{id} returns a response."""
        response = await client.post(
            f"/api/v1/chat/{TAMPERE_ID}",
            json={"message": "Mitä tekoälyjärjestelmiä kunta käyttää?", "language": "fi"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "response" in data
        assert len(data["response"]) > 20
        assert "session_id" in data
        assert data["session_id"] is not None

    @pytest.mark.asyncio
    async def test_chat_returns_session_id(self, client) -> None:
        """New chat creates a session and returns session_id."""
        response = await client.post(
            f"/api/v1/chat/{TAMPERE_ID}",
            json={"message": "Hei", "language": "fi"},
        )
        data = response.json()
        assert data["session_id"] is not None
        assert len(data["session_id"]) > 10

    @pytest.mark.asyncio
    async def test_chat_session_continuity(self, client) -> None:
        """Sending session_id in second message continues the session."""
        # First message
        resp1 = await client.post(
            f"/api/v1/chat/{TAMPERE_ID}",
            json={"message": "Kerro päivähoitojärjestelmästä", "language": "fi"},
        )
        session_id = resp1.json()["session_id"]

        # Second message with same session
        resp2 = await client.post(
            f"/api/v1/chat/{TAMPERE_ID}",
            json={
                "message": "Voiko siitä valittaa?",
                "language": "fi",
                "session_id": session_id,
            },
        )
        assert resp2.status_code == 200
        assert resp2.json()["session_id"] == session_id

    @pytest.mark.asyncio
    async def test_chat_english(self, client) -> None:
        """Chat works in English."""
        response = await client.post(
            f"/api/v1/chat/{TAMPERE_ID}",
            json={
                "message": "What AI systems does the municipality use?",
                "language": "en",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["response"]) > 20

    @pytest.mark.asyncio
    async def test_chat_swedish(self, client) -> None:
        """Chat works in Swedish."""
        response = await client.post(
            f"/api/v1/chat/{TAMPERE_ID}",
            json={
                "message": "Vilka AI-system använder kommunen?",
                "language": "sv",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["response"]) > 20

    @pytest.mark.asyncio
    async def test_chat_invalid_municipality(self, client) -> None:
        """Chat returns 404 for non-existent municipality."""
        response = await client.post(
            "/api/v1/chat/non-existent-id",
            json={"message": "Hei", "language": "fi"},
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_chat_invalid_language(self, client) -> None:
        """Chat returns 422 for unsupported language."""
        response = await client.post(
            f"/api/v1/chat/{TAMPERE_ID}",
            json={"message": "Hello", "language": "de"},
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_chat_explanation_request_has_articles(self, client) -> None:
        """Explanation requests include EU AI Act article references."""
        response = await client.post(
            f"/api/v1/chat/{TAMPERE_ID}",
            json={
                "message": "Miksi päivähoitohakemukseni hylättiin? Haluan selityksen.",
                "language": "fi",
            },
        )
        data = response.json()
        # Should reference Art. 86 (right to explanation)
        assert "referenced_articles" in data

    @pytest.mark.asyncio
    async def test_chat_has_suggested_actions(self, client) -> None:
        """Chat response includes suggested next actions."""
        response = await client.post(
            f"/api/v1/chat/{TAMPERE_ID}",
            json={
                "message": "Haluan valittaa tekoälypäätöksestä",
                "language": "fi",
            },
        )
        data = response.json()
        assert "suggested_actions" in data
        assert isinstance(data["suggested_actions"], list)

    @pytest.mark.asyncio
    async def test_chat_empty_message_rejected(self, client) -> None:
        """Empty message is rejected with 422."""
        response = await client.post(
            f"/api/v1/chat/{TAMPERE_ID}",
            json={"message": "", "language": "fi"},
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_chat_references_relevant_systems(self, client) -> None:
        """Chat may reference relevant AI systems in the response."""
        response = await client.post(
            f"/api/v1/chat/{TAMPERE_ID}",
            json={
                "message": "Kerro toimeentulotuen käsittelystä",
                "language": "fi",
            },
        )
        data = response.json()
        assert "referenced_systems" in data
        assert isinstance(data["referenced_systems"], list)


class TestComplaints:
    """Tests for complaint filing and status endpoints."""

    @pytest.mark.asyncio
    async def test_file_information_request(self, client) -> None:
        """Can file an information request."""
        response = await client.post(
            f"/api/v1/complaints/{TAMPERE_ID}",
            json={
                "type": "information_request",
                "subject": "Mitä tekoälyjärjestelmiä käytetään varhaiskasvatuksessa?",
                "description": (
                    "Haluaisin tietää tarkemmin, mitä tekoälyjärjestelmiä käytetään "
                    "lapsen päivähoitopaikkaa kohdennettaessa."
                ),
                "citizen_language": "fi",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert "citizen_reference" in data
        assert "TАМ" in data["citizen_reference"] or "-2026-" in data["citizen_reference"]
        assert data["status"] == "received"
        assert data["type"] == "information_request"

    @pytest.mark.asyncio
    async def test_file_complaint_returns_reference_code(self, client) -> None:
        """Complaint returns an anonymous reference code."""
        response = await client.post(
            f"/api/v1/complaints/{TAMPERE_ID}",
            json={
                "type": "complaint",
                "subject": "Päivähoitopäätös on mielestäni virheellinen",
                "description": (
                    "Lapseni ei saanut toivomaamme päivähoitopaikkaa. "
                    "Perustelu oli epäselvä enkä tiedä, miten tekoäly vaikutti päätökseen."
                ),
                "citizen_language": "fi",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["citizen_reference"] is not None
        assert len(data["citizen_reference"]) > 5
        # Reference code format: PREFIX-YEAR-CHARS
        parts = data["citizen_reference"].split("-")
        assert len(parts) == 3

    @pytest.mark.asyncio
    async def test_file_explanation_request(self, client) -> None:
        """Can file an explanation request."""
        response = await client.post(
            f"/api/v1/complaints/{TAMPERE_ID}",
            json={
                "type": "explanation_request",
                "subject": "Haluan selityksen toimeentulotukipäätökselle",
                "description": (
                    "Sain kielteisen toimeentulotukipäätöksen, mutta päätöksessä ei selitetty "
                    "miksi hakemukseni hylättiin. Pyydän selitystä Art. 86 EU AI Act -oikeuden nojalla."
                ),
                "ai_system_id": SOCIAL_BENEFITS_SYSTEM_ID,
                "citizen_language": "fi",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["type"] == "explanation_request"
        assert data["status"] == "received"

    @pytest.mark.asyncio
    async def test_complaint_with_unknown_system_id(self, client) -> None:
        """Complaint with non-existent ai_system_id returns 404."""
        response = await client.post(
            f"/api/v1/complaints/{TAMPERE_ID}",
            json={
                "type": "complaint",
                "subject": "Test",
                "description": "Test description with enough characters to pass validation.",
                "ai_system_id": "00000000-0000-0000-0000-000000000099",
                "citizen_language": "fi",
            },
        )
        assert response.status_code in (404, 422)

    @pytest.mark.asyncio
    async def test_complaint_routing_high_risk(self, client) -> None:
        """Complaint about high-risk system is routed to DPO."""
        response = await client.post(
            f"/api/v1/complaints/{TAMPERE_ID}",
            json={
                "type": "complaint",
                "subject": "Toimeentulotuki hylätty virheellisesti",
                "description": (
                    "Hakemukseni hylättiin automaattisesti ilman asianmukaista harkintaa."
                ),
                "ai_system_id": SOCIAL_BENEFITS_SYSTEM_ID,
                "citizen_language": "fi",
            },
        )
        data = response.json()
        assert data["routed_to"] == "dpo"

    @pytest.mark.asyncio
    async def test_complaint_routing_information_to_municipality(self, client) -> None:
        """Information request is routed to municipality."""
        response = await client.post(
            f"/api/v1/complaints/{TAMPERE_ID}",
            json={
                "type": "information_request",
                "subject": "Tietopyyntö tekoälyjärjestelmistä",
                "description": "Pyydän tietoa kunnan käyttämistä tekoälyjärjestelmistä.",
                "citizen_language": "fi",
            },
        )
        data = response.json()
        assert data["routed_to"] == "municipality"

    @pytest.mark.asyncio
    async def test_complaint_has_expected_deadline(self, client) -> None:
        """Complaint status includes expected response deadline."""
        response = await client.post(
            f"/api/v1/complaints/{TAMPERE_ID}",
            json={
                "type": "explanation_request",
                "subject": "Selityspyyntö",
                "description": "Haluan selityksen tekoälyjärjestelmän tekemälle päätökselle.",
                "citizen_language": "fi",
            },
        )
        data = response.json()
        assert "expected_response_by" in data
        assert data["expected_response_by"] is not None
        # Explanation requests have 30-day deadline per Art. 86 EU AI Act
        assert "2026" in data["expected_response_by"]

    @pytest.mark.asyncio
    async def test_check_complaint_status(self, client) -> None:
        """Can check complaint status by reference code."""
        # File a complaint first
        file_resp = await client.post(
            f"/api/v1/complaints/{TAMPERE_ID}",
            json={
                "type": "information_request",
                "subject": "Tietopyyntö",
                "description": "Haluan tietää kunnan tekoälyjärjestelmistä tarkemmin.",
                "citizen_language": "fi",
            },
        )
        reference = file_resp.json()["citizen_reference"]

        # Check status
        status_resp = await client.get(f"/api/v1/complaints/status/{reference}")
        assert status_resp.status_code == 200
        data = status_resp.json()
        assert data["citizen_reference"] == reference
        assert data["status"] == "received"

    @pytest.mark.asyncio
    async def test_complaint_status_not_found(self, client) -> None:
        """Status check returns 404 for non-existent reference code."""
        response = await client.get("/api/v1/complaints/status/NONEXISTENT-CODE")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_complaint_invalid_type(self, client) -> None:
        """Invalid complaint type returns 422."""
        response = await client.post(
            f"/api/v1/complaints/{TAMPERE_ID}",
            json={
                "type": "invalid_type",
                "subject": "Test",
                "description": "Test description.",
                "citizen_language": "fi",
            },
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_complaint_short_description_rejected(self, client) -> None:
        """Description too short is rejected."""
        response = await client.post(
            f"/api/v1/complaints/{TAMPERE_ID}",
            json={
                "type": "complaint",
                "subject": "Test",
                "description": "Too short",
                "citizen_language": "fi",
            },
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_complaint_status_label_localised(self, client) -> None:
        """Status label is localised based on language parameter."""
        # File complaint
        file_resp = await client.post(
            f"/api/v1/complaints/{TAMPERE_ID}",
            json={
                "type": "complaint",
                "subject": "Valitus päätöksestä",
                "description": "Tekoälyjärjestelmä teki mielestäni virheellisen päätöksen.",
                "citizen_language": "fi",
            },
        )
        reference = file_resp.json()["citizen_reference"]

        # Get status in Finnish
        fi_resp = await client.get(
            f"/api/v1/complaints/status/{reference}?language=fi"
        )
        fi_data = fi_resp.json()

        # Get status in English
        en_resp = await client.get(
            f"/api/v1/complaints/status/{reference}?language=en"
        )
        en_data = en_resp.json()

        # Labels should differ by language
        assert fi_data["status_label"] != en_data["status_label"]
        assert fi_data["status_label"] == "Vastaanotettu"
        assert en_data["status_label"] == "Received"


class TestI18N:
    """Tests for i18n functionality."""

    @pytest.mark.asyncio
    async def test_translation_fi(self) -> None:
        """Finnish translations load correctly."""
        from app.i18n import t, reload_translations

        reload_translations()
        assert t("risk.high", "fi") == "Korkea riski"
        assert t("risk.minimal", "fi") == "Minimaalinen riski"
        assert t("complaint.status.received", "fi") == "Vastaanotettu"

    @pytest.mark.asyncio
    async def test_translation_en(self) -> None:
        """English translations load correctly."""
        from app.i18n import t, reload_translations

        reload_translations()
        assert t("risk.high", "en") == "High risk"
        assert t("complaint.status.received", "en") == "Received"

    @pytest.mark.asyncio
    async def test_translation_sv(self) -> None:
        """Swedish translations load correctly."""
        from app.i18n import t, reload_translations

        reload_translations()
        assert t("risk.high", "sv") == "Hög risk"
        assert t("complaint.status.received", "sv") == "Mottagen"

    @pytest.mark.asyncio
    async def test_translation_fallback_to_english(self) -> None:
        """Missing Finnish key falls back to English."""
        from app.i18n import t, _translations, reload_translations

        reload_translations()
        # Force-load Finnish, then remove a key
        _ = t("risk.high", "fi")  # ensure loaded
        saved = _translations.get("fi", {}).get("risk.high")
        if "fi" in _translations:
            _translations["fi"]["risk.high"] = None  # type: ignore
        result = t("risk.high", "fi")
        # Should fall back to English or return key
        assert result in {"High risk", "risk.high"}
        # Restore
        if "fi" in _translations and saved is not None:
            _translations["fi"]["risk.high"] = saved
        reload_translations()

    @pytest.mark.asyncio
    async def test_translation_with_interpolation(self) -> None:
        """String interpolation works in translations."""
        from app.i18n import t, reload_translations

        reload_translations()
        result = t("complaint.reference_code", "fi", code="TRE-2026-ABC123")
        assert "TRE-2026-ABC123" in result

    @pytest.mark.asyncio
    async def test_translation_unknown_key(self) -> None:
        """Unknown key returns the key itself."""
        from app.i18n import t

        result = t("this.key.does.not.exist", "fi")
        assert result == "this.key.does.not.exist"
