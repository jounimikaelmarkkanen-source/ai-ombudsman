import { useState, useEffect } from "react";
import { useParams, Link, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { getSystem, getSystemFRIA } from "../api/client";
import type { AISystem, FRIAAssessment } from "../api/client";
import RiskBadge from "../components/RiskBadge";
import FRIADisplay from "../components/FRIADisplay";
import Tabs from "../components/Tabs";
import type { TabItem } from "../components/Tabs";

function InfoRow({
  label,
  badge,
  children,
}: {
  label: string;
  badge?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <div className="flex gap-3 py-3 border-b border-gray-100 last:border-0">
      <dt className="text-sm font-medium text-gray-500 w-40 flex-shrink-0 flex items-center gap-1">
        {label}
        {badge}
      </dt>
      <dd className="text-sm text-gray-800 flex-1">{children}</dd>
    </div>
  );
}

function ArticleBadge({ label }: { label: string }) {
  return (
    <span className="inline-flex items-center justify-center px-1.5 py-0.5 rounded text-xs font-mono font-bold bg-primary text-white leading-none">
      {label}
    </span>
  );
}

function formatDate(dateStr?: string, lang?: string): string {
  if (!dateStr) return "";
  try {
    return new Date(dateStr).toLocaleDateString(lang ?? "fi-FI", {
      year: "numeric",
      month: "long",
      day: "numeric",
    });
  } catch {
    return dateStr;
  }
}

const STATUS_STYLES = {
  active: "bg-green-100 text-green-700",
  pilot: "bg-blue-100 text-blue-700",
  retired: "bg-gray-100 text-gray-600",
  planned: "bg-purple-100 text-purple-700",
};

export default function SystemDetailPage() {
  const { municipalityId, systemId } = useParams<{
    municipalityId: string;
    systemId: string;
  }>();
  const navigate = useNavigate();
  const { t, i18n } = useTranslation();

  const [system, setSystem] = useState<AISystem | null>(null);
  const [fria, setFria] = useState<FRIAAssessment | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadingFria, setLoadingFria] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState("overview");

  useEffect(() => {
    if (!municipalityId || !systemId) return;
    setLoading(true);
    setError(null);
    getSystem(municipalityId, systemId)
      .then((s) => {
        setSystem(s);
        setLoadingFria(true);
        getSystemFRIA(municipalityId, systemId)
          .then(setFria)
          .catch(() => setFria(null))
          .finally(() => setLoadingFria(false));
      })
      .catch(() => setError(t("system.notFound")))
      .finally(() => setLoading(false));
  }, [municipalityId, systemId, t]);

  if (loading) {
    return (
      <div className="max-w-4xl mx-auto px-4 sm:px-6 py-12 text-center">
        <div className="inline-flex items-center gap-3 text-gray-600">
          <svg className="animate-spin w-5 h-5" fill="none" viewBox="0 0 24 24" aria-hidden>
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
          </svg>
          {t("system.loading")}
        </div>
      </div>
    );
  }

  if (error || !system) {
    return (
      <div className="max-w-4xl mx-auto px-4 sm:px-6 py-12 text-center">
        <h1 className="text-xl font-bold text-gray-800 mb-2">{t("system.notFound")}</h1>
        <p className="text-gray-600 mb-6">{t("system.notFoundHint")}</p>
        <Link
          to={`/registry/${municipalityId}`}
          className="inline-block px-5 py-2.5 bg-primary text-white rounded-lg text-sm font-medium hover:bg-primary-light transition-colors"
        >
          &larr; {t("system.back")}
        </Link>
      </div>
    );
  }

  const tabs: TabItem[] = [
    { id: "overview", label: t("system.tabOverview") },
    { id: "fria", label: t("system.tabFria") },
    { id: "technical", label: t("system.tabTechnical") },
  ];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6">
      {/* Breadcrumb */}
      <nav aria-label="Murupolku" className="mb-4">
        <ol className="flex items-center gap-2 text-sm text-gray-500 flex-wrap">
          <li>
            <Link to="/registry" className="hover:text-accent hover:underline">
              {t("nav.registry")}
            </Link>
          </li>
          <li aria-hidden>/</li>
          <li>
            <Link
              to={`/registry/${municipalityId}`}
              className="hover:text-accent hover:underline capitalize"
            >
              {municipalityId}
            </Link>
          </li>
          <li aria-hidden>/</li>
          <li className="text-gray-700 font-medium truncate max-w-[200px]">
            {system.name}
          </li>
        </ol>
      </nav>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Main content */}
        <div className="lg:col-span-2 space-y-4">
          {/* Hero card */}
          <div className="bg-white border border-gray-200 rounded-xl p-6">
            <div className="flex items-start justify-between gap-4 flex-wrap mb-4">
              <div>
                <h1 className="text-2xl font-bold text-gray-800 mb-1">{system.name}</h1>
                <p className="text-gray-600">{system.department}</p>
              </div>
              <div className="flex items-center gap-2 flex-wrap">
                <RiskBadge level={system.riskLevel} size="lg" />
                <span
                  className={[
                    "text-sm px-3 py-1 rounded-full font-medium",
                    STATUS_STYLES[system.status],
                  ].join(" ")}
                >
                  {t(`status.${system.status}`)}
                </span>
              </div>
            </div>

            {system.makesAutomatedDecisions && (
              <div className="flex items-center gap-2 text-amber-700 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2 text-sm mb-4">
                <svg className="w-4 h-4 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden>
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                </svg>
                {t("system.automatedDecisions")}
              </div>
            )}

            <div>
              <h2 className="font-semibold text-gray-700 mb-2 text-sm uppercase tracking-wide">
                {t("system.purpose")}
              </h2>
              <p className="text-gray-700 leading-relaxed">{system.purpose}</p>
            </div>
          </div>

          {/* Tabs */}
          <Tabs tabs={tabs} activeTab={activeTab} onTabChange={setActiveTab} />

          {/* Tab: Overview */}
          {activeTab === "overview" && (
            <div className="bg-white border border-gray-200 rounded-xl p-6">
              <dl>
                <InfoRow label={t("system.description")}>
                  {system.description}
                </InfoRow>
                <InfoRow
                  label={t("system.humanOversight")}
                  badge={<ArticleBadge label="Art. 14" />}
                >
                  {system.humanOversight}
                </InfoRow>
                {system.dataSubjects && system.dataSubjects.length > 0 && (
                  <InfoRow label={t("system.dataSubjects")}>
                    <div className="flex flex-wrap gap-1.5">
                      {system.dataSubjects.map((d, i) => (
                        <span key={i} className="text-xs px-2 py-0.5 bg-gray-100 rounded-full text-gray-700">
                          {d}
                        </span>
                      ))}
                    </div>
                  </InfoRow>
                )}
                {system.transparencyMeasures && system.transparencyMeasures.length > 0 && (
                  <InfoRow
                    label={t("system.transparencyMeasures")}
                    badge={<ArticleBadge label="Art. 13" />}
                  >
                    <ul className="space-y-1">
                      {system.transparencyMeasures.map((m, i) => (
                        <li key={i} className="flex items-start gap-2">
                          <span className="mt-1.5 w-1.5 h-1.5 rounded-full bg-green-500 flex-shrink-0" aria-hidden />
                          {m}
                        </li>
                      ))}
                    </ul>
                  </InfoRow>
                )}
                {system.dataSources && system.dataSources.length > 0 && (
                  <InfoRow label={t("system.dataSources")}>
                    <ul className="space-y-0.5">
                      {system.dataSources.map((d, i) => (
                        <li key={i} className="flex items-center gap-2">
                          <span className="w-1.5 h-1.5 rounded-full bg-gray-400" aria-hidden />
                          {d}
                        </li>
                      ))}
                    </ul>
                  </InfoRow>
                )}
                {system.tags && system.tags.length > 0 && (
                  <InfoRow label={t("system.tags")}>
                    <div className="flex flex-wrap gap-1.5">
                      {system.tags.map((tag, i) => (
                        <span key={i} className="text-xs px-2 py-0.5 bg-blue-50 text-accent rounded-full border border-blue-100">
                          {tag}
                        </span>
                      ))}
                    </div>
                  </InfoRow>
                )}
              </dl>
            </div>
          )}

          {/* Tab: FRIA */}
          {activeTab === "fria" && (
            <div>
              {loadingFria && (
                <div className="bg-white border border-gray-200 rounded-xl p-6 text-center text-gray-500 text-sm">
                  <svg className="animate-spin w-5 h-5 mx-auto mb-2" fill="none" viewBox="0 0 24 24" aria-hidden>
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                  </svg>
                  {t("system.friaSubtitle")}...
                </div>
              )}
              {!loadingFria && fria && <FRIADisplay assessment={fria} />}
              {!loadingFria && !fria && (
                <div className="bg-gray-50 border border-gray-200 rounded-xl p-8 text-center">
                  <svg className="w-10 h-10 text-gray-300 mx-auto mb-3" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden>
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                  </svg>
                  <p className="text-gray-600 font-medium">
                    {system.riskLevel === "high" || system.riskLevel === "unacceptable"
                      ? t("fria.notAvailable")
                      : t("system.friaNotRequired")}
                  </p>
                  {(system.riskLevel === "high" || system.riskLevel === "unacceptable") && (
                    <Link
                      to={`/admin/fria-wizard/${system.id}`}
                      className="inline-block mt-4 text-sm text-accent font-medium hover:underline"
                    >
                      {t("fria.wizard.startNew")} &rarr;
                    </Link>
                  )}
                </div>
              )}
            </div>
          )}

          {/* Tab: Technical */}
          {activeTab === "technical" && (
            <div className="bg-white border border-gray-200 rounded-xl p-6">
              <dl>
                {system.vendor && (
                  <InfoRow label={t("system.vendor")}>{system.vendor}</InfoRow>
                )}
                {system.deployedAt && (
                  <InfoRow label={t("system.deployedAt")}>
                    {formatDate(system.deployedAt, i18n.language)}
                  </InfoRow>
                )}
                {system.lastReviewedAt && (
                  <InfoRow label={t("system.lastReviewed")}>
                    {formatDate(system.lastReviewedAt, i18n.language)}
                  </InfoRow>
                )}
                {system.documentationUrl && (
                  <InfoRow label={t("system.documentation")}>
                    <a
                      href={system.documentationUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-accent hover:underline flex items-center gap-1"
                    >
                      <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden>
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
                      </svg>
                      {system.documentationUrl}
                    </a>
                  </InfoRow>
                )}
                {system.sourceCodeUrl && (
                  <InfoRow label={t("system.sourceCode")}>
                    <a
                      href={system.sourceCodeUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-accent hover:underline flex items-center gap-1"
                    >
                      <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden>
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 20l4-16m4 4l4 4-4 4M6 16l-4-4 4-4" />
                      </svg>
                      {system.sourceCodeUrl}
                    </a>
                  </InfoRow>
                )}
                {system.euAiActArticles && system.euAiActArticles.length > 0 && (
                  <InfoRow label={t("system.euArticles")}>
                    <div className="flex flex-wrap gap-1.5">
                      {system.euAiActArticles.map((art, i) => (
                        <span key={i} className="text-xs px-2 py-1 bg-blue-100 text-blue-800 rounded font-mono font-medium">
                          {art}
                        </span>
                      ))}
                    </div>
                  </InfoRow>
                )}
              </dl>
            </div>
          )}
        </div>

        {/* Sidebar */}
        <aside className="space-y-4">
          {/* Actions */}
          <div className="bg-white border border-gray-200 rounded-xl p-4 space-y-3">
            <Link
              to={`/chat/${municipalityId}?system=${system.id}`}
              className="block w-full text-center px-4 py-3 bg-primary text-white text-sm font-medium rounded-lg hover:bg-primary-light transition-colors"
            >
              {t("system.askAbout")}
            </Link>
            <Link
              to={`/complaint?municipality=${municipalityId}&system=${system.id}`}
              className="block w-full text-center px-4 py-3 border border-gray-300 text-gray-700 text-sm font-medium rounded-lg hover:bg-gray-50 transition-colors"
            >
              {t("system.fileComplaint")}
            </Link>
          </div>

          {/* Risk explanation */}
          <div className="bg-amber-50 border border-amber-200 rounded-xl p-4">
            <h3 className="font-semibold text-amber-800 text-sm mb-2">
              {t("system.riskCategory")}: {t(`risk.${system.riskLevel}`)}
            </h3>
            <p className="text-xs text-amber-700">
              {t(`risk.${system.riskLevel}_desc`)}
            </p>
          </div>

          {/* EU Articles */}
          {system.euAiActArticles && system.euAiActArticles.length > 0 && (
            <div className="bg-blue-50 border border-blue-200 rounded-xl p-4">
              <h3 className="font-semibold text-blue-800 text-sm mb-2">
                {t("system.euArticles")}
              </h3>
              <div className="flex flex-wrap gap-1.5">
                {system.euAiActArticles.map((art, i) => (
                  <span key={i} className="text-xs px-2 py-1 bg-blue-100 text-blue-800 rounded font-mono font-medium">
                    {art}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Back */}
          <button
            onClick={() => navigate(`/registry/${municipalityId}`)}
            className="w-full text-sm text-gray-600 hover:text-gray-800 flex items-center gap-1.5 px-2 py-1"
          >
            &larr; {t("system.back")}
          </button>
        </aside>
      </div>
    </div>
  );
}
