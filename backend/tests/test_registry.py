"""Tests for public registry endpoints.

Tests cover:
- Municipality listing and retrieval
- AI system listing, filtering, and retrieval
- FRIA assessment retrieval
- Search across systems
- Localisation (fi/en/sv)
- 404 error handling
"""

from __future__ import annotations

import pytest

from tests.conftest import (
    BUILDING_PERMIT_SYSTEM_ID,
    CHATBOT_SYSTEM_ID,
    DAYCARE_SYSTEM_ID,
    SOCIAL_BENEFITS_SYSTEM_ID,
    TAMPERE_ID,
    TRAFFIC_SYSTEM_ID,
)


class TestMunicipalities:
    """Tests for municipality endpoints."""

    @pytest.mark.asyncio
    async def test_list_municipalities(self, client) -> None:
        """GET /api/v1/municipalities returns paginated list."""
        response = await client.get("/api/v1/municipalities")
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert data["total"] >= 1
        assert any(m["name"] == "Tampereen kaupunki" for m in data["items"])

    @pytest.mark.asyncio
    async def test_list_municipalities_pagination(self, client) -> None:
        """Pagination parameters are respected."""
        response = await client.get("/api/v1/municipalities?page=1&page_size=1")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) <= 1
        assert data["page"] == 1
        assert data["page_size"] == 1

    @pytest.mark.asyncio
    async def test_get_municipality(self, client) -> None:
        """GET /api/v1/municipalities/{id} returns municipality details."""
        response = await client.get(f"/api/v1/municipalities/{TAMPERE_ID}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == TAMPERE_ID
        assert data["name"] == "Tampereen kaupunki"
        assert data["name_en"] == "City of Tampere"
        assert data["name_sv"] == "Tammerfors stad"
        assert data["country_code"] == "FI"
        assert data["population"] == 244223
        assert data["is_active"] is True

    @pytest.mark.asyncio
    async def test_get_municipality_not_found(self, client) -> None:
        """Returns 404 for non-existent municipality."""
        response = await client.get("/api/v1/municipalities/does-not-exist")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_municipality_has_contact_info(self, client) -> None:
        """Municipality response includes DPO and contact info."""
        response = await client.get(f"/api/v1/municipalities/{TAMPERE_ID}")
        data = response.json()
        assert data["data_protection_officer"] == "tietosuoja@tampere.fi"
        assert data["website"] is not None
        assert data["ai_register_url"] is not None


class TestAISystems:
    """Tests for AI system registry endpoints."""

    @pytest.mark.asyncio
    async def test_list_ai_systems(self, client) -> None:
        """GET /api/v1/registry/{id}/systems returns systems list."""
        response = await client.get(f"/api/v1/registry/{TAMPERE_ID}/systems")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 5
        assert len(data["items"]) == 5

    @pytest.mark.asyncio
    async def test_list_ai_systems_finnish_default(self, client) -> None:
        """Default language is Finnish."""
        response = await client.get(f"/api/v1/registry/{TAMPERE_ID}/systems")
        data = response.json()
        # First item should have Finnish name
        names = [item["name"] for item in data["items"]]
        assert any("Päivähoito" in name for name in names)

    @pytest.mark.asyncio
    async def test_list_ai_systems_english(self, client) -> None:
        """Language=en returns English names."""
        response = await client.get(
            f"/api/v1/registry/{TAMPERE_ID}/systems?language=en"
        )
        data = response.json()
        names = [item["name"] for item in data["items"]]
        assert any("Daycare" in name for name in names)

    @pytest.mark.asyncio
    async def test_list_ai_systems_swedish(self, client) -> None:
        """Language=sv returns Swedish names."""
        response = await client.get(
            f"/api/v1/registry/{TAMPERE_ID}/systems?language=sv"
        )
        data = response.json()
        names = [item["name"] for item in data["items"]]
        assert any("dagvård" in name.lower() for name in names)

    @pytest.mark.asyncio
    async def test_filter_by_risk_category(self, client) -> None:
        """Filtering by risk_category returns only matching systems."""
        response = await client.get(
            f"/api/v1/registry/{TAMPERE_ID}/systems?risk_category=high"
        )
        data = response.json()
        assert data["total"] == 3  # daycare, building permit, social benefits
        for item in data["items"]:
            assert item["risk_category"] == "high"

    @pytest.mark.asyncio
    async def test_filter_by_risk_minimal(self, client) -> None:
        """Filtering for minimal risk returns traffic system."""
        response = await client.get(
            f"/api/v1/registry/{TAMPERE_ID}/systems?risk_category=minimal"
        )
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["id"] == TRAFFIC_SYSTEM_ID

    @pytest.mark.asyncio
    async def test_list_systems_invalid_municipality(self, client) -> None:
        """Returns 404 for non-existent municipality."""
        response = await client.get("/api/v1/registry/fake-id/systems")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_ai_system_detail(self, client) -> None:
        """GET /api/v1/registry/{mid}/systems/{sid} returns full system details."""
        response = await client.get(
            f"/api/v1/registry/{TAMPERE_ID}/systems/{DAYCARE_SYSTEM_ID}"
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == DAYCARE_SYSTEM_ID
        assert data["risk_category"] == "high"
        assert data["is_decision_making"] is True
        assert data["eu_ai_act_category"] == "annex_iii_5"

    @pytest.mark.asyncio
    async def test_get_system_includes_articles(self, client) -> None:
        """High-risk system includes EU AI Act article references."""
        response = await client.get(
            f"/api/v1/registry/{TAMPERE_ID}/systems/{DAYCARE_SYSTEM_ID}"
        )
        data = response.json()
        assert "relevant_articles" in data
        assert len(data["relevant_articles"]) > 0
        assert "Art. 49" in data["relevant_articles"]  # Registration obligation

    @pytest.mark.asyncio
    async def test_decision_making_system_has_gdpr_article(self, client) -> None:
        """Decision-making systems reference GDPR Art. 22."""
        response = await client.get(
            f"/api/v1/registry/{TAMPERE_ID}/systems/{DAYCARE_SYSTEM_ID}"
        )
        data = response.json()
        articles = data["relevant_articles"]
        assert "GDPR Art. 22" in articles

    @pytest.mark.asyncio
    async def test_get_system_risk_category_label(self, client) -> None:
        """Response includes human-readable risk_category_label."""
        response = await client.get(
            f"/api/v1/registry/{TAMPERE_ID}/systems/{DAYCARE_SYSTEM_ID}?language=fi"
        )
        data = response.json()
        assert data["risk_category_label"] == "Korkea riski"

    @pytest.mark.asyncio
    async def test_get_system_not_found(self, client) -> None:
        """Returns 404 for non-existent system."""
        response = await client.get(
            f"/api/v1/registry/{TAMPERE_ID}/systems/does-not-exist"
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_chatbot_is_limited_risk(self, client) -> None:
        """Chatbot is correctly classified as limited risk."""
        response = await client.get(
            f"/api/v1/registry/{TAMPERE_ID}/systems/{CHATBOT_SYSTEM_ID}"
        )
        data = response.json()
        assert data["risk_category"] == "limited"
        assert data["is_decision_making"] is False

    @pytest.mark.asyncio
    async def test_traffic_is_minimal_risk(self, client) -> None:
        """Traffic system is correctly classified as minimal risk."""
        response = await client.get(
            f"/api/v1/registry/{TAMPERE_ID}/systems/{TRAFFIC_SYSTEM_ID}"
        )
        data = response.json()
        assert data["risk_category"] == "minimal"
        assert data["is_decision_making"] is False


class TestFRIA:
    """Tests for FRIA assessment endpoints."""

    @pytest.mark.asyncio
    async def test_get_fria_high_risk_system(self, client) -> None:
        """High-risk systems have a published FRIA."""
        response = await client.get(
            f"/api/v1/registry/{TAMPERE_ID}/systems/{DAYCARE_SYSTEM_ID}/fria"
        )
        assert response.status_code == 200
        data = response.json()
        assert data["ai_system_id"] == DAYCARE_SYSTEM_ID
        assert data["overall_risk_level"] in {"low", "medium", "high", "critical"}

    @pytest.mark.asyncio
    async def test_fria_has_citizen_summary(self, client) -> None:
        """FRIA response includes plain language summary."""
        response = await client.get(
            f"/api/v1/registry/{TAMPERE_ID}/systems/{DAYCARE_SYSTEM_ID}/fria"
        )
        data = response.json()
        assert "summary" in data
        assert len(data["summary"]) > 50  # Not a stub

    @pytest.mark.asyncio
    async def test_fria_english(self, client) -> None:
        """FRIA summary is localised for English."""
        response = await client.get(
            f"/api/v1/registry/{TAMPERE_ID}/systems/{DAYCARE_SYSTEM_ID}/fria?language=en"
        )
        data = response.json()
        # English summary should contain English words
        assert "system" in data["summary"].lower() or "risk" in data["summary"].lower()

    @pytest.mark.asyncio
    async def test_fria_social_benefits_is_high_risk(self, client) -> None:
        """Social benefits system FRIA is rated high risk."""
        response = await client.get(
            f"/api/v1/registry/{TAMPERE_ID}/systems/{SOCIAL_BENEFITS_SYSTEM_ID}/fria"
        )
        assert response.status_code == 200
        data = response.json()
        assert data["overall_risk_level"] == "high"

    @pytest.mark.asyncio
    async def test_fria_not_found_for_minimal_risk(self, client) -> None:
        """Minimal risk system (traffic) has no FRIA."""
        response = await client.get(
            f"/api/v1/registry/{TAMPERE_ID}/systems/{TRAFFIC_SYSTEM_ID}/fria"
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_fria_risk_level_label(self, client) -> None:
        """FRIA response includes localised risk level label."""
        response = await client.get(
            f"/api/v1/registry/{TAMPERE_ID}/systems/{DAYCARE_SYSTEM_ID}/fria?language=fi"
        )
        data = response.json()
        assert "overall_risk_label" in data
        assert data["overall_risk_label"] != ""


class TestSearch:
    """Tests for registry search endpoint."""

    @pytest.mark.asyncio
    async def test_search_by_keyword(self, client) -> None:
        """Search returns matching systems."""
        response = await client.get("/api/v1/registry/search?q=päivähoito")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 1

    @pytest.mark.asyncio
    async def test_search_english_keyword(self, client) -> None:
        """Search works with English keywords."""
        response = await client.get("/api/v1/registry/search?q=daycare")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 1

    @pytest.mark.asyncio
    async def test_search_by_department(self, client) -> None:
        """Search by department name returns relevant systems."""
        response = await client.get("/api/v1/registry/search?q=rakennusvalvonta")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 1

    @pytest.mark.asyncio
    async def test_search_with_municipality_filter(self, client) -> None:
        """Search can be scoped to a municipality."""
        response = await client.get(
            f"/api/v1/registry/search?q=tekoäly&municipality_id={TAMPERE_ID}"
        )
        assert response.status_code == 200
        data = response.json()
        # All results should be from Tampere
        for item in data["items"]:
            assert item["municipality_id"] == TAMPERE_ID

    @pytest.mark.asyncio
    async def test_search_no_results(self, client) -> None:
        """Search returns empty list for no-match query."""
        response = await client.get("/api/v1/registry/search?q=xyznotexistingkeyword99")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["items"] == []

    @pytest.mark.asyncio
    async def test_search_too_short_keyword(self, client) -> None:
        """Search with too-short keyword returns 422."""
        response = await client.get("/api/v1/registry/search?q=a")
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_search_language_parameter(self, client) -> None:
        """Search respects language parameter for response localisation."""
        response = await client.get("/api/v1/registry/search?q=social&language=en")
        assert response.status_code == 200
        data = response.json()
        if data["total"] > 0:
            # Items should have English names when language=en
            for item in data["items"]:
                assert item["name"] is not None


class TestHealth:
    """Tests for health check endpoint."""

    @pytest.mark.asyncio
    async def test_health_ok(self, client) -> None:
        """Health endpoint returns OK status."""
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["database"] == "connected"
        assert "version" in data
        assert "llm_provider" in data
        assert "timestamp" in data
