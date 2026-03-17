"""FRIA (Fundamental Rights Impact Assessment) service.

Handles creation, risk calculation, and summary generation for FRIAs
mandated by Art. 27 EU AI Act for public authorities deploying
high-risk AI systems listed in Annex III.

Risk level calculation is based on the weighted average of 8 category
scores (1 = no impact, 5 = severe impact):
- low:      avg < 2.0
- medium:   avg 2.0 – 3.0
- high:     avg 3.0 – 4.0
- critical: avg >= 4.0

EU AI Act references:
- Art. 27: FRIA obligations for deployers of high-risk AI
- EU Charter of Fundamental Rights: basis for the 8 categories
"""

from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas import FRIACreate

logger = logging.getLogger(__name__)

# Category weights — some rights categories are weighted higher for
# public authority AI systems (e.g. equality, digital rights)
_CATEGORY_WEIGHTS: dict[str, float] = {
    "dignity_score": 1.2,
    "freedoms_score": 1.0,
    "equality_score": 1.3,  # Discrimination risk is high for public AI
    "solidarity_score": 1.0,
    "citizens_rights_score": 1.1,
    "justice_score": 1.1,
    "digital_rights_score": 1.2,  # GDPR + AI Act specific
    "child_rights_score": 1.3,  # Children require extra protection
}

# Risk level thresholds (weighted average)
_THRESHOLDS = [
    (4.0, "critical"),
    (3.0, "high"),
    (2.0, "medium"),
    (0.0, "low"),
]


class FRIAService:
    """Service for creating and analysing FRIA assessments."""

    async def create_assessment(
        self,
        db: AsyncSession,
        data: FRIACreate,
    ) -> "FRIAAssessment":  # type: ignore[name-defined]
        """Create a FRIA assessment with calculated risk level.

        The overall_risk_level is calculated automatically from the
        8 category scores — it cannot be set manually.

        Args:
            db: Database session.
            data: FRIA creation data from admin request.

        Returns:
            Created FRIAAssessment ORM object.
        """
        from app.models import FRIAAssessment

        overall_risk = self.calculate_risk_level(data)

        fria = FRIAAssessment(
            ai_system_id=data.ai_system_id,
            municipality_id=data.municipality_id,
            assessor_name=data.assessor_name,
            assessment_date=data.assessment_date,
            dignity_score=data.dignity_score,
            freedoms_score=data.freedoms_score,
            equality_score=data.equality_score,
            solidarity_score=data.solidarity_score,
            citizens_rights_score=data.citizens_rights_score,
            justice_score=data.justice_score,
            digital_rights_score=data.digital_rights_score,
            child_rights_score=data.child_rights_score,
            overall_risk_level=overall_risk,
            summary=data.summary,
            summary_en=data.summary_en,
            summary_sv=data.summary_sv,
            mitigation_measures=data.mitigation_measures,
            review_date=data.review_date,
            is_published=data.is_published,
        )

        db.add(fria)
        await db.flush()
        return fria

    def calculate_risk_level(self, data: FRIACreate) -> str:
        """Calculate overall risk level from category scores.

        Uses weighted average across all 8 rights categories.
        Higher weights are applied to equality and child rights
        as these are most critical for public authority AI.

        Args:
            data: FRIA data with scores for all 8 categories.

        Returns:
            Risk level: "low" | "medium" | "high" | "critical".
        """
        scores = {
            "dignity_score": data.dignity_score,
            "freedoms_score": data.freedoms_score,
            "equality_score": data.equality_score,
            "solidarity_score": data.solidarity_score,
            "citizens_rights_score": data.citizens_rights_score,
            "justice_score": data.justice_score,
            "digital_rights_score": data.digital_rights_score,
            "child_rights_score": data.child_rights_score,
        }

        total_weight = sum(_CATEGORY_WEIGHTS.values())
        weighted_sum = sum(
            score * _CATEGORY_WEIGHTS[key] for key, score in scores.items()
        )
        weighted_avg = weighted_sum / total_weight

        for threshold, level in _THRESHOLDS:
            if weighted_avg >= threshold:
                return level

        return "low"

    def get_category_summary(self, data: FRIACreate) -> dict[str, dict[str, str]]:
        """Generate plain language summaries for each rights category score.

        Useful for generating human-readable audit reports.

        Args:
            data: FRIA data.

        Returns:
            Dict mapping category name to score interpretation per language.
        """
        def _interpret(score: int) -> dict[str, str]:
            """Interpret a 1-5 score for a rights category."""
            interpretations = {
                1: {
                    "fi": "Ei merkittävää vaikutusta",
                    "en": "No significant impact",
                    "sv": "Ingen betydande påverkan",
                },
                2: {
                    "fi": "Vähäinen vaikutus, hallittu riski",
                    "en": "Minor impact, managed risk",
                    "sv": "Liten påverkan, hanterad risk",
                },
                3: {
                    "fi": "Kohtalainen vaikutus, lieventämistoimia tarvitaan",
                    "en": "Moderate impact, mitigation measures needed",
                    "sv": "Måttlig påverkan, avhjälpande åtgärder behövs",
                },
                4: {
                    "fi": "Merkittävä vaikutus, lisätoimenpiteet pakollisia",
                    "en": "Significant impact, additional measures mandatory",
                    "sv": "Betydande påverkan, ytterligare åtgärder obligatoriska",
                },
                5: {
                    "fi": "Vakava vaikutus, käyttöönottoa harkittava uudelleen",
                    "en": "Severe impact, deployment should be reconsidered",
                    "sv": "Allvarlig påverkan, driftsättningen bör omprövas",
                },
            }
            return interpretations.get(score, interpretations[3])

        return {
            "dignity": _interpret(data.dignity_score),
            "freedoms": _interpret(data.freedoms_score),
            "equality": _interpret(data.equality_score),
            "solidarity": _interpret(data.solidarity_score),
            "citizens_rights": _interpret(data.citizens_rights_score),
            "justice": _interpret(data.justice_score),
            "digital_rights": _interpret(data.digital_rights_score),
            "child_rights": _interpret(data.child_rights_score),
        }
