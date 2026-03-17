import { useState, useEffect, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import {
  getStats,
  seedData,
  exportRegistry,
  exportSystemsCSV,
  exportComplaintsCSV,
  getAuditLog,
} from "../api/client";
import type { Stats, RiskLevel, AuditLogEntry, ComplaintStatus } from "../api/client";
import RiskBadge from "../components/RiskBadge";
import StatsCard from "../components/StatsCard";
import Tabs from "../components/Tabs";
import type { TabItem } from "../components/Tabs";
import DataTable from "../components/DataTable";
import type { Column } from "../components/DataTable";
import { useToast } from "../components/Toast";

const RISK_LEVELS: RiskLevel[] = ["minimal", "limited", "high", "unacceptable"];

const RISK_COLORS: Record<RiskLevel, string> = {
  minimal: "bg-green-500",
  limited: "bg-blue-500",
  high: "bg-amber-500",
  unacceptable: "bg-red-500",
};

const STATUS_COLORS: Record<ComplaintStatus, string> = {
  received: "bg-blue-100 text-blue-700",
  processing: "bg-amber-100 text-amber-700",
  resolved: "bg-green-100 text-green-700",
  rejected: "bg-red-100 text-red-700",
};

// Simple CSS bar chart for analytics
function BarChart({ data, maxVal }: { data: { label: string; value: number; color?: string }[]; maxVal?: number }) {
  const max = maxVal ?? Math.max(...data.map((d) => d.value), 1);
  return (
    <div className="space-y-2">
      {data.map((d, i) => (
        <div key={i} className="flex items-center gap-3">
          <span className="text-xs text-gray-600 w-24 flex-shrink-0 truncate">{d.label}</span>
          <div className="flex-1 h-5 bg-gray-100 rounded overflow-hidden">
            <div
              className={["h-full rounded transition-all duration-500", d.color ?? "bg-primary"].join(" ")}
              style={{ width: `${(d.value / max) * 100}%` }}
            />
          </div>
          <span className="text-sm font-semibold text-gray-700 w-8 text-right">{d.value}</span>
        </div>
      ))}
    </div>
  );
}

function LoginForm({
  onLogin,
  loading,
  error,
}: {
  onLogin: (key: string) => void;
  loading: boolean;
  error: string | null;
}) {
  const { t } = useTranslation();
  const [enteredKey, setEnteredKey] = useState("");

  return (
    <div className="max-w-md mx-auto px-4 py-16">
      <div className="bg-white border border-gray-200 rounded-xl p-8 shadow-sm">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-10 h-10 rounded-xl bg-primary flex items-center justify-center">
            <svg className="w-5 h-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden>
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
            </svg>
          </div>
          <div>
            <h1 className="text-xl font-bold text-gray-800">{t("admin.title")}</h1>
            <p className="text-sm text-gray-500">{t("admin.loginSubtitle")}</p>
          </div>
        </div>
        <div className="space-y-4">
          <div>
            <label htmlFor="admin-key" className="block text-sm font-medium text-gray-700 mb-1">
              {t("admin.apiKeyLabel")}
            </label>
            <input
              id="admin-key"
              type="password"
              value={enteredKey}
              onChange={(e) => setEnteredKey(e.target.value)}
              placeholder={t("admin.apiKeyPlaceholder")}
              className="w-full border border-gray-300 rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-accent"
              onKeyDown={(e) => { if (e.key === "Enter") onLogin(enteredKey.trim()); }}
              autoFocus
            />
          </div>
          {error && (
            <p className="text-sm text-danger" role="alert">{error}</p>
          )}
          <button
            onClick={() => onLogin(enteredKey.trim())}
            disabled={loading || !enteredKey.trim()}
            className="w-full px-4 py-3 bg-primary text-white text-sm font-medium rounded-lg hover:bg-primary-light disabled:opacity-50 transition-colors flex items-center justify-center gap-2"
          >
            {loading && (
              <svg className="animate-spin w-4 h-4" fill="none" viewBox="0 0 24 24" aria-hidden>
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
            )}
            {loading ? t("loading") : t("admin.login")}
          </button>
        </div>
      </div>
    </div>
  );
}

const ADMIN_TABS: TabItem[] = [
  { id: "dashboard", label: "Yleiskatsaus" },
  { id: "systems", label: "Järjestelmät" },
  { id: "complaints", label: "Valitukset" },
  { id: "fria", label: "FRIA-arvioinnit" },
  { id: "analytics", label: "Analytiikka" },
  { id: "audit", label: "Audit-loki" },
];

const COMPLAINT_COLS: Column<Record<string, unknown>>[] = [
  {
    key: "referenceCode",
    header: "Koodi",
    render: (row) => (
      <span className="font-mono text-xs text-primary">{String(row.referenceCode)}</span>
    ),
    sortable: true,
  },
  { key: "municipalityName", header: "Kunta", sortable: true },
  {
    key: "type",
    header: "Tyyppi",
    render: (row) => <span className="text-xs">{String(row.type).replace(/_/g, " ")}</span>,
  },
  {
    key: "status",
    header: "Tila",
    sortable: true,
    render: (row) => {
      const s = row.status as ComplaintStatus;
      return (
        <span className={["text-xs px-2 py-0.5 rounded-full font-medium", STATUS_COLORS[s] ?? "bg-gray-100 text-gray-600"].join(" ")}>
          {s}
        </span>
      );
    },
  },
  {
    key: "createdAt",
    header: "Päivämäärä",
    sortable: true,
    render: (row) => (
      <span className="text-xs text-gray-500">
        {new Date(String(row.createdAt)).toLocaleDateString("fi-FI")}
      </span>
    ),
  },
];

const AUDIT_COLS: Column<Record<string, unknown>>[] = [
  {
    key: "timestamp",
    header: "Aika",
    render: (row) => (
      <span className="text-xs text-gray-500">
        {new Date(String(row.timestamp)).toLocaleString("fi-FI")}
      </span>
    ),
    sortable: true,
  },
  { key: "action", header: "Toiminto", sortable: true },
  { key: "user", header: "Käyttäjä" },
  { key: "subject", header: "Kohde" },
  { key: "ipAddress", header: "IP-osoite" },
];

export default function AdminPage() {
  const { t } = useTranslation();
  const toast = useToast();

  const [apiKey, setApiKey] = useState(
    () => sessionStorage.getItem("admin-api-key") ?? ""
  );
  const [stats, setStats] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState("dashboard");
  const [auditLog, setAuditLog] = useState<AuditLogEntry[]>([]);
  const [auditLoading, setAuditLoading] = useState(false);

  const loadStats = useCallback((key: string) => {
    setLoading(true);
    setError(null);
    getStats(key)
      .then((s) => {
        setStats(s);
        sessionStorage.setItem("admin-api-key", key);
        setApiKey(key);
      })
      .catch((err) => {
        if ((err as { status?: number }).status === 401) {
          setError(t("admin.unauthorized"));
        } else {
          setError(t("admin.error"));
        }
      })
      .finally(() => setLoading(false));
  }, [t]);

  useEffect(() => {
    if (apiKey) loadStats(apiKey);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // Load audit log when that tab is active
  useEffect(() => {
    if (activeTab === "audit" && apiKey && auditLog.length === 0) {
      setAuditLoading(true);
      getAuditLog(apiKey)
        .then((r) => setAuditLog(r.entries))
        .catch(() => {})
        .finally(() => setAuditLoading(false));
    }
  }, [activeTab, apiKey, auditLog.length]);

  const handleLogout = () => {
    sessionStorage.removeItem("admin-api-key");
    setApiKey("");
    setStats(null);
    setError(null);
  };

  const handleSeed = () => {
    seedData(apiKey)
      .then((r) => toast.success(r.message || t("admin.seedSuccess")))
      .catch(() => toast.error(t("admin.error")));
  };

  const handleExport = () => {
    exportRegistry(apiKey)
      .then((r) => { if (r.url) window.open(r.url, "_blank"); })
      .catch(() => toast.error(t("admin.error")));
  };

  const downloadBlob = (blob: Blob, filename: string) => {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleExportSystemsCSV = () => {
    exportSystemsCSV(apiKey)
      .then((blob) => downloadBlob(blob, "systems.csv"))
      .catch(() => toast.error(t("admin.error")));
  };

  const handleExportComplaintsCSV = () => {
    exportComplaintsCSV(apiKey)
      .then((blob) => downloadBlob(blob, "complaints.csv"))
      .catch(() => toast.error(t("admin.error")));
  };

  if (!apiKey) {
    return (
      <LoginForm
        onLogin={(key) => loadStats(key)}
        loading={loading}
        error={error}
      />
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6">
      {/* Header */}
      <div className="flex items-center justify-between mb-6 flex-wrap gap-3">
        <div>
          <h1 className="text-2xl font-bold text-gray-800">{t("admin.title")}</h1>
          <p className="text-sm text-gray-500">{t("admin.subtitle")}</p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => loadStats(apiKey)}
            disabled={loading}
            className="px-3 py-2 text-sm text-gray-600 border border-gray-300 rounded-lg hover:bg-gray-50 transition-colors disabled:opacity-50"
          >
            {loading ? (
              <svg className="animate-spin w-4 h-4" fill="none" viewBox="0 0 24 24" aria-hidden>
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
            ) : (
              t("admin.refresh")
            )}
          </button>
          <button
            onClick={handleLogout}
            className="px-3 py-2 text-sm text-danger border border-red-200 rounded-lg hover:bg-red-50 transition-colors"
          >
            {t("admin.logout")}
          </button>
        </div>
      </div>

      {error && (
        <div role="alert" className="mb-6 p-4 bg-red-50 border border-red-200 rounded-xl text-danger text-sm">
          {error}
        </div>
      )}

      {loading && !stats && (
        <div className="text-center py-12 text-gray-500">{t("admin.loading")}</div>
      )}

      {stats && (
        <div className="space-y-6">
          {/* Tabs */}
          <Tabs
            tabs={ADMIN_TABS}
            activeTab={activeTab}
            onTabChange={setActiveTab}
          />

          {/* Tab: Dashboard */}
          {activeTab === "dashboard" && (
            <div className="space-y-6">
              {/* Stats grid */}
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
                <StatsCard label={t("admin.totalMunicipalities")} value={stats.totalMunicipalities} color="primary" />
                <StatsCard label={t("admin.totalSystems")} value={stats.totalSystems} color="info" />
                <StatsCard label={t("admin.totalComplaints")} value={stats.totalComplaints} color="warning" />
                <StatsCard label={t("admin.openComplaints")} value={stats.openComplaints} color="danger" />
                <StatsCard label={t("admin.resolvedComplaints")} value={stats.resolvedComplaints} color="success" />
                <StatsCard label={t("admin.chatSessions")} value={stats.chatSessions} color="primary" />
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {/* Systems by risk */}
                <div className="bg-white border border-gray-200 rounded-xl p-5">
                  <h2 className="font-semibold text-gray-800 mb-4">{t("admin.systemsByRisk")}</h2>
                  <div className="space-y-3">
                    {RISK_LEVELS.map((level) => {
                      const count = stats.systemsByRisk[level] ?? 0;
                      const total = stats.totalSystems || 1;
                      const pct = Math.round((count / total) * 100);
                      return (
                        <div key={level}>
                          <div className="flex items-center justify-between mb-1">
                            <RiskBadge level={level} size="sm" showTooltip={false} />
                            <span className="text-sm font-medium text-gray-700">{count}</span>
                          </div>
                          <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                            <div
                              className={["h-full rounded-full", RISK_COLORS[level]].join(" ")}
                              style={{ width: `${pct}%` }}
                              role="progressbar"
                              aria-valuenow={pct}
                              aria-valuemin={0}
                              aria-valuemax={100}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* Recent complaints */}
                <div className="bg-white border border-gray-200 rounded-xl p-5">
                  <h2 className="font-semibold text-gray-800 mb-4">{t("admin.recentComplaints")}</h2>
                  {stats.recentComplaints.length === 0 ? (
                    <p className="text-sm text-gray-500 text-center py-6">{t("noData")}</p>
                  ) : (
                    <div className="overflow-x-auto -mx-2">
                      <table className="w-full text-sm">
                        <thead>
                          <tr className="text-left text-xs text-gray-500 uppercase tracking-wide border-b border-gray-100">
                            <th className="px-2 pb-2">{t("admin.colCode")}</th>
                            <th className="px-2 pb-2">{t("admin.colMunicipality")}</th>
                            <th className="px-2 pb-2">{t("admin.colStatus")}</th>
                            <th className="px-2 pb-2">{t("admin.colDate")}</th>
                          </tr>
                        </thead>
                        <tbody>
                          {stats.recentComplaints.map((c) => (
                            <tr key={c.referenceCode} className="border-b border-gray-50 last:border-0">
                              <td className="px-2 py-2 font-mono text-xs text-primary">{c.referenceCode}</td>
                              <td className="px-2 py-2 text-gray-700">{c.municipalityName}</td>
                              <td className="px-2 py-2">
                                <span className={["text-xs px-2 py-0.5 rounded-full font-medium", STATUS_COLORS[c.status] ?? "bg-gray-100 text-gray-600"].join(" ")}>
                                  {t(`complaint.status${c.status.charAt(0).toUpperCase()}${c.status.slice(1)}`)}
                                </span>
                              </td>
                              <td className="px-2 py-2 text-gray-500 text-xs whitespace-nowrap">
                                {new Date(c.createdAt).toLocaleDateString("fi-FI")}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </div>

              {/* Quick actions */}
              <div className="bg-white border border-gray-200 rounded-xl p-5">
                <h2 className="font-semibold text-gray-800 mb-4">{t("admin.quickActions")}</h2>
                <div className="flex flex-wrap gap-3">
                  <button
                    onClick={handleSeed}
                    className="px-4 py-2.5 bg-primary text-white text-sm font-medium rounded-lg hover:bg-primary-light transition-colors"
                  >
                    {t("admin.seedData")}
                  </button>
                  <button
                    onClick={handleExport}
                    className="px-4 py-2.5 border border-gray-300 text-gray-700 text-sm font-medium rounded-lg hover:bg-gray-50 transition-colors"
                  >
                    {t("admin.exportRegistry")}
                  </button>
                  <Link
                    to="/admin/fria-wizard"
                    className="px-4 py-2.5 border border-accent text-accent text-sm font-medium rounded-lg hover:bg-blue-50 transition-colors"
                  >
                    {t("fria.wizard.title")}
                  </Link>
                </div>
              </div>
            </div>
          )}

          {/* Tab: Systems */}
          {activeTab === "systems" && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold text-gray-800">{t("admin.systemsTitle")}</h2>
                <div className="flex gap-2">
                  <button
                    onClick={handleExportSystemsCSV}
                    className="px-3 py-2 text-sm border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition-colors"
                  >
                    CSV
                  </button>
                </div>
              </div>
              <div className="bg-white border border-gray-200 rounded-xl p-4">
                <p className="text-sm text-gray-500 text-center py-4">
                  {t("admin.systemsCount", { count: stats.totalSystems })}
                </p>
                <div className="space-y-3">
                  {RISK_LEVELS.map((level) => (
                    <div key={level} className="flex items-center justify-between py-2 border-b border-gray-50 last:border-0">
                      <RiskBadge level={level} size="sm" />
                      <span className="font-semibold text-gray-700">{stats.systemsByRisk[level] ?? 0} {t("admin.systemsUnit")}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Tab: Complaints */}
          {activeTab === "complaints" && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold text-gray-800">{t("admin.complaintsTitle")}</h2>
                <button
                  onClick={handleExportComplaintsCSV}
                  className="px-3 py-2 text-sm border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition-colors"
                >
                  CSV
                </button>
              </div>
              <DataTable
                columns={COMPLAINT_COLS}
                data={stats.recentComplaints as unknown as Record<string, unknown>[]}
                emptyTitle={t("noData")}
                keyExtractor={(row) => String(row.referenceCode)}
              />
            </div>
          )}

          {/* Tab: FRIA */}
          {activeTab === "fria" && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold text-gray-800">{t("admin.friaTitle")}</h2>
                <Link
                  to="/admin/fria-wizard"
                  className="px-4 py-2 text-sm bg-primary text-white font-medium rounded-lg hover:bg-primary-light transition-colors"
                >
                  + {t("fria.wizard.title")}
                </Link>
              </div>
              <div className="bg-white border border-gray-200 rounded-xl p-6 text-center">
                <p className="text-gray-500 text-sm">{t("admin.friaCount", { count: stats.friaAssessments ?? 0 })}</p>
                <Link
                  to="/admin/fria-wizard"
                  className="inline-block mt-4 px-5 py-2.5 bg-primary text-white text-sm font-medium rounded-lg hover:bg-primary-light transition-colors"
                >
                  {t("fria.wizard.startNew")}
                </Link>
              </div>
            </div>
          )}

          {/* Tab: Analytics */}
          {activeTab === "analytics" && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {/* Risk distribution chart */}
                <div className="bg-white border border-gray-200 rounded-xl p-5">
                  <h3 className="font-semibold text-gray-800 mb-4">{t("admin.riskDistribution")}</h3>
                  <BarChart
                    data={RISK_LEVELS.map((level) => ({
                      label: level,
                      value: stats.systemsByRisk[level] ?? 0,
                      color: RISK_COLORS[level],
                    }))}
                  />
                </div>

                {/* Language distribution */}
                {stats.languageDistribution && (
                  <div className="bg-white border border-gray-200 rounded-xl p-5">
                    <h3 className="font-semibold text-gray-800 mb-4">{t("admin.languageDistribution")}</h3>
                    <BarChart
                      data={Object.entries(stats.languageDistribution).map(([lang, count]) => ({
                        label: lang.toUpperCase(),
                        value: count,
                      }))}
                    />
                  </div>
                )}
              </div>

              {/* Complaint stats */}
              {stats.complaintsByStatus && (
                <div className="bg-white border border-gray-200 rounded-xl p-5">
                  <h3 className="font-semibold text-gray-800 mb-4">{t("admin.complaintsByStatus")}</h3>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                    {(Object.entries(stats.complaintsByStatus) as [ComplaintStatus, number][]).map(([status, count]) => (
                      <div key={status} className={["rounded-lg p-4 text-center border", STATUS_COLORS[status] ?? "bg-gray-50"].join(" ")}>
                        <p className="text-2xl font-bold">{count}</p>
                        <p className="text-xs font-medium mt-1">
                          {t(`complaint.status${status.charAt(0).toUpperCase()}${status.slice(1)}`)}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Export buttons */}
              <div className="bg-white border border-gray-200 rounded-xl p-5">
                <h3 className="font-semibold text-gray-800 mb-3">{t("admin.exportData")}</h3>
                <div className="flex flex-wrap gap-3">
                  <button onClick={handleExportSystemsCSV} className="px-4 py-2 text-sm border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition-colors">
                    {t("admin.exportSystemsCSV")}
                  </button>
                  <button onClick={handleExportComplaintsCSV} className="px-4 py-2 text-sm border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition-colors">
                    {t("admin.exportComplaintsCSV")}
                  </button>
                  <button onClick={handleExport} className="px-4 py-2 text-sm border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition-colors">
                    {t("admin.exportRegistry")}
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* Tab: Audit log */}
          {activeTab === "audit" && (
            <div className="space-y-4">
              <h2 className="font-semibold text-gray-800">{t("admin.auditLog")}</h2>
              <DataTable
                columns={AUDIT_COLS}
                data={auditLog as unknown as Record<string, unknown>[]}
                loading={auditLoading}
                emptyTitle={t("noData")}
                keyExtractor={(row) => String(row.id)}
              />
            </div>
          )}
        </div>
      )}
    </div>
  );
}
