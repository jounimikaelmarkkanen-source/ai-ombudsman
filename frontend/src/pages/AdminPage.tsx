import { useState, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { getStats, seedData, exportRegistry } from "../api/client";
import type { Stats, RiskLevel } from "../api/client";
import RiskBadge from "../components/RiskBadge";

const RISK_LEVELS: RiskLevel[] = ["minimal", "limited", "high", "unacceptable"];
const RISK_COLORS: Record<RiskLevel, string> = {
  minimal: "bg-green-500",
  limited: "bg-blue-500",
  high: "bg-amber-500",
  unacceptable: "bg-red-500",
};

const COMPLAINT_STATUS_LABELS: Record<string, string> = {
  received: "Vastaanotettu",
  processing: "Käsittelyssä",
  resolved: "Ratkaistu",
  rejected: "Hylätty",
};

const COMPLAINT_STATUS_COLORS: Record<string, string> = {
  received: "bg-blue-100 text-blue-700",
  processing: "bg-amber-100 text-amber-700",
  resolved: "bg-green-100 text-green-700",
  rejected: "bg-red-100 text-red-700",
};

function StatCard({
  label,
  value,
  sub,
}: {
  label: string;
  value: number | string;
  sub?: string;
}) {
  return (
    <div className="bg-white border border-gray-200 rounded-xl p-5">
      <p className="text-sm font-medium text-gray-500 mb-1">{label}</p>
      <p className="text-3xl font-bold text-primary">{value}</p>
      {sub && <p className="text-xs text-gray-500 mt-1">{sub}</p>}
    </div>
  );
}

export default function AdminPage() {
  const { t } = useTranslation();
  const [apiKey, setApiKey] = useState(
    () => sessionStorage.getItem("admin-api-key") ?? ""
  );
  const [enteredKey, setEnteredKey] = useState("");
  const [stats, setStats] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [seedMsg, setSeedMsg] = useState<string | null>(null);

  const loadStats = (key: string) => {
    setLoading(true);
    setError(null);
    getStats(key)
      .then((s) => {
        setStats(s);
        sessionStorage.setItem("admin-api-key", key);
        setApiKey(key);
      })
      .catch((err) => {
        if (err?.status === 401) {
          setError(t("admin.unauthorized"));
        } else {
          setError(t("admin.error"));
        }
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    if (apiKey) loadStats(apiKey);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const handleLogin = () => {
    if (!enteredKey.trim()) return;
    loadStats(enteredKey.trim());
  };

  const handleLogout = () => {
    sessionStorage.removeItem("admin-api-key");
    setApiKey("");
    setStats(null);
    setEnteredKey("");
  };

  const handleSeed = () => {
    setSeedMsg(null);
    seedData(apiKey)
      .then((r) => setSeedMsg(r.message || t("admin.seedSuccess")))
      .catch(() => setSeedMsg(t("admin.error")));
  };

  const handleExport = () => {
    exportRegistry(apiKey)
      .then((r) => {
        if (r.url) {
          window.open(r.url, "_blank");
        }
      })
      .catch(() => {});
  };

  if (!apiKey) {
    return (
      <div className="max-w-md mx-auto px-4 py-16">
        <div className="bg-white border border-gray-200 rounded-xl p-8">
          <h1 className="text-2xl font-bold text-gray-800 mb-6">
            {t("admin.title")}
          </h1>
          <div className="space-y-4">
            <div>
              <label
                htmlFor="admin-key"
                className="block text-sm font-medium text-gray-700 mb-1"
              >
                {t("admin.apiKeyLabel")}
              </label>
              <input
                id="admin-key"
                type="password"
                value={enteredKey}
                onChange={(e) => setEnteredKey(e.target.value)}
                placeholder={t("admin.apiKeyPlaceholder")}
                className="w-full border border-gray-300 rounded-lg px-4 py-2.5 text-sm
                           focus:outline-none focus:ring-2 focus:ring-accent"
                onKeyDown={(e) => {
                  if (e.key === "Enter") handleLogin();
                }}
                autoFocus
              />
            </div>
            {error && (
              <p className="text-sm text-danger" role="alert">
                {error}
              </p>
            )}
            <button
              onClick={handleLogin}
              disabled={loading || !enteredKey.trim()}
              className="w-full px-4 py-3 bg-primary text-white text-sm font-medium
                         rounded-lg hover:bg-primary-light disabled:opacity-50 transition-colors"
            >
              {loading ? t("loading") : t("admin.login")}
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6">
      <div className="flex items-center justify-between mb-6 flex-wrap gap-3">
        <h1 className="text-2xl font-bold text-gray-800">{t("admin.title")}</h1>
        <div className="flex items-center gap-3">
          <button
            onClick={() => loadStats(apiKey)}
            className="px-3 py-2 text-sm text-gray-600 border border-gray-300 rounded-lg
                       hover:bg-gray-50 transition-colors"
          >
            Päivitä
          </button>
          <button
            onClick={handleLogout}
            className="px-3 py-2 text-sm text-danger border border-red-200 rounded-lg
                       hover:bg-red-50 transition-colors"
          >
            {t("admin.logout")}
          </button>
        </div>
      </div>

      {loading && !stats && (
        <div className="text-center py-12 text-gray-500">
          {t("admin.loading")}
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="mb-6 p-4 bg-red-50 border border-red-200 rounded-xl text-danger text-sm"
        >
          {error}
        </div>
      )}

      {stats && (
        <div className="space-y-6">
          {/* Stats grid */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
            <StatCard
              label={t("admin.totalMunicipalities")}
              value={stats.totalMunicipalities}
            />
            <StatCard label={t("admin.totalSystems")} value={stats.totalSystems} />
            <StatCard
              label={t("admin.totalComplaints")}
              value={stats.totalComplaints}
            />
            <StatCard
              label={t("admin.openComplaints")}
              value={stats.openComplaints}
            />
            <StatCard
              label={t("admin.resolvedComplaints")}
              value={stats.resolvedComplaints}
            />
            <StatCard label={t("admin.chatSessions")} value={stats.chatSessions} />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Systems by risk */}
            <div className="bg-white border border-gray-200 rounded-xl p-5">
              <h2 className="font-semibold text-gray-800 mb-4">
                {t("admin.systemsByRisk")}
              </h2>
              <div className="space-y-3">
                {RISK_LEVELS.map((level) => {
                  const count = stats.systemsByRisk[level] ?? 0;
                  const total = stats.totalSystems || 1;
                  const pct = Math.round((count / total) * 100);
                  return (
                    <div key={level}>
                      <div className="flex items-center justify-between mb-1">
                        <RiskBadge level={level} size="sm" showTooltip={false} />
                        <span className="text-sm font-medium text-gray-700">
                          {count}
                        </span>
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
              <h2 className="font-semibold text-gray-800 mb-4">
                {t("admin.recentComplaints")}
              </h2>
              {stats.recentComplaints.length === 0 ? (
                <p className="text-sm text-gray-500 text-center py-6">
                  {t("noData")}
                </p>
              ) : (
                <div className="overflow-x-auto -mx-2">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="text-left text-xs text-gray-500 uppercase tracking-wide border-b border-gray-100">
                        <th className="px-2 pb-2">Koodi</th>
                        <th className="px-2 pb-2">Kunta</th>
                        <th className="px-2 pb-2">Tila</th>
                        <th className="px-2 pb-2">Päivämäärä</th>
                      </tr>
                    </thead>
                    <tbody>
                      {stats.recentComplaints.map((c) => (
                        <tr
                          key={c.referenceCode}
                          className="border-b border-gray-50 last:border-0"
                        >
                          <td className="px-2 py-2 font-mono text-xs text-primary">
                            {c.referenceCode}
                          </td>
                          <td className="px-2 py-2 text-gray-700">
                            {c.municipalityName}
                          </td>
                          <td className="px-2 py-2">
                            <span
                              className={[
                                "text-xs px-2 py-0.5 rounded-full font-medium",
                                COMPLAINT_STATUS_COLORS[c.status] ??
                                  "bg-gray-100 text-gray-600",
                              ].join(" ")}
                            >
                              {COMPLAINT_STATUS_LABELS[c.status] ?? c.status}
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
            <h2 className="font-semibold text-gray-800 mb-4">
              Pikatoiminnot
            </h2>
            <div className="flex flex-wrap gap-3">
              <button
                onClick={handleSeed}
                className="px-4 py-2.5 bg-primary text-white text-sm font-medium
                           rounded-lg hover:bg-primary-light transition-colors"
              >
                {t("admin.seedData")}
              </button>
              <button
                onClick={handleExport}
                className="px-4 py-2.5 border border-gray-300 text-gray-700 text-sm font-medium
                           rounded-lg hover:bg-gray-50 transition-colors"
              >
                {t("admin.exportRegistry")}
              </button>
            </div>
            {seedMsg && (
              <p className="mt-3 text-sm text-success" role="status">
                {seedMsg}
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
