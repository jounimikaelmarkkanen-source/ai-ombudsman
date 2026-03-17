import { useTranslation } from "react-i18next";
import type { FRIAAssessment } from "../api/client";
import RiskBadge from "./RiskBadge";

interface FRIADisplayProps {
  assessment: FRIAAssessment;
}

function ScoreBar({ score }: { score: number }) {
  const color =
    score < 34
      ? "bg-green-500"
      : score < 67
        ? "bg-amber-500"
        : "bg-red-500";

  return (
    <div className="flex items-center gap-3">
      <div
        className="flex-1 h-2.5 bg-gray-200 rounded-full overflow-hidden"
        role="progressbar"
        aria-valuenow={score}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div
          className={["fria-bar h-full rounded-full", color].join(" ")}
          style={{ width: `${score}%` }}
        />
      </div>
      <span className="text-sm font-medium text-gray-700 w-8 text-right">
        {score}
      </span>
    </div>
  );
}

function formatDate(dateStr: string, lang: string): string {
  try {
    return new Date(dateStr).toLocaleDateString(lang, {
      year: "numeric",
      month: "long",
      day: "numeric",
    });
  } catch {
    return dateStr;
  }
}

export default function FRIADisplay({ assessment }: FRIADisplayProps) {
  const { t, i18n } = useTranslation();

  return (
    <section aria-labelledby="fria-heading">
      <div className="bg-white border border-gray-200 rounded-xl overflow-hidden">
        {/* Header */}
        <div className="bg-primary px-6 py-4">
          <h2
            id="fria-heading"
            className="text-white font-semibold text-lg"
          >
            {t("fria.title")}
          </h2>
          <p className="text-white/70 text-sm mt-0.5">{t("fria.subtitle")}</p>
        </div>

        <div className="p-6 space-y-6">
          {/* Meta info */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 p-4 bg-gray-50 rounded-lg">
            <div>
              <dt className="text-xs text-gray-500 font-medium">
                {t("fria.overallRisk")}
              </dt>
              <dd className="mt-1">
                <RiskBadge level={assessment.overallRisk} size="sm" />
              </dd>
            </div>
            <div>
              <dt className="text-xs text-gray-500 font-medium">
                {t("fria.overallScore")}
              </dt>
              <dd className="mt-1 text-lg font-bold text-gray-800">
                {assessment.overallScore}
                <span className="text-sm font-normal text-gray-500">/100</span>
              </dd>
            </div>
            <div>
              <dt className="text-xs text-gray-500 font-medium">
                {t("fria.assessedAt")}
              </dt>
              <dd className="mt-1 text-sm text-gray-700">
                {formatDate(assessment.assessedAt, i18n.language)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-gray-500 font-medium">
                {t("fria.nextReview")}
              </dt>
              <dd className="mt-1 text-sm text-gray-700">
                {formatDate(assessment.nextReviewAt, i18n.language)}
              </dd>
            </div>
          </div>

          {/* Summary */}
          <div>
            <h3 className="font-semibold text-gray-800 mb-2">
              {t("fria.summary")}
            </h3>
            <p className="text-sm text-gray-700 leading-relaxed">
              {assessment.summary}
            </p>
          </div>

          {/* Rights categories */}
          <div>
            <h3 className="font-semibold text-gray-800 mb-4">
              {t("fria.categories")}
            </h3>
            <div className="space-y-4">
              {assessment.categories.map((cat) => (
                <details
                  key={cat.id}
                  className="border border-gray-200 rounded-lg overflow-hidden group"
                >
                  <summary
                    className="flex items-center justify-between px-4 py-3 cursor-pointer
                               hover:bg-gray-50 list-none"
                  >
                    <span className="font-medium text-gray-800 text-sm">
                      {t(`fria.cat_${cat.id}`, { defaultValue: cat.name })}
                    </span>
                    <div className="flex items-center gap-3 ml-4">
                      <div className="w-24 hidden sm:block">
                        <ScoreBar score={cat.score} />
                      </div>
                      <svg
                        className="w-4 h-4 text-gray-400 transition-transform group-open:rotate-180"
                        fill="none"
                        stroke="currentColor"
                        viewBox="0 0 24 24"
                        aria-hidden
                      >
                        <path
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          strokeWidth={2}
                          d="M19 9l-7 7-7-7"
                        />
                      </svg>
                    </div>
                  </summary>

                  <div className="px-4 pb-4 pt-2 bg-gray-50 border-t border-gray-200 space-y-3">
                    <div className="sm:hidden">
                      <p className="text-xs text-gray-500 mb-1">
                        {t("fria.score")}
                      </p>
                      <ScoreBar score={cat.score} />
                    </div>

                    <p className="text-sm text-gray-700">{cat.summary}</p>

                    {cat.findings.length > 0 && (
                      <div>
                        <h4 className="text-xs font-semibold text-gray-600 uppercase tracking-wide mb-1.5">
                          {t("fria.findings")}
                        </h4>
                        <ul className="space-y-1">
                          {cat.findings.map((finding, i) => (
                            <li
                              key={i}
                              className="text-sm text-gray-700 flex items-start gap-2"
                            >
                              <span
                                className="mt-1.5 w-1.5 h-1.5 rounded-full bg-amber-500 flex-shrink-0"
                                aria-hidden
                              />
                              {finding}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {cat.mitigations.length > 0 && (
                      <div>
                        <h4 className="text-xs font-semibold text-gray-600 uppercase tracking-wide mb-1.5">
                          {t("fria.mitigations")}
                        </h4>
                        <ul className="space-y-1">
                          {cat.mitigations.map((m, i) => (
                            <li
                              key={i}
                              className="text-sm text-gray-700 flex items-start gap-2"
                            >
                              <span
                                className="mt-1.5 w-1.5 h-1.5 rounded-full bg-green-500 flex-shrink-0"
                                aria-hidden
                              />
                              {m}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                </details>
              ))}
            </div>
          </div>

          {/* Recommendations */}
          {assessment.recommendations.length > 0 && (
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
              <h3 className="font-semibold text-blue-800 mb-3">
                {t("fria.recommendations")}
              </h3>
              <ul className="space-y-2">
                {assessment.recommendations.map((rec, i) => (
                  <li
                    key={i}
                    className="text-sm text-blue-700 flex items-start gap-2"
                  >
                    <span className="mt-0.5 font-bold flex-shrink-0">
                      {i + 1}.
                    </span>
                    {rec}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Assessor */}
          <div className="text-xs text-gray-500 border-t border-gray-100 pt-4 flex flex-wrap gap-4">
            <span>
              {t("fria.assessor")}: {assessment.assessor}
            </span>
            {assessment.approvedBy && (
              <span>
                {t("fria.approvedBy")}: {assessment.approvedBy}
              </span>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
