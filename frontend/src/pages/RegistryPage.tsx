import { useState, useEffect, useMemo } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { getSystems, getMunicipalities, searchSystems } from "../api/client";
import type { AISystem, Municipality, RiskLevel, SystemStatus } from "../api/client";
import SystemCard from "../components/SystemCard";

type ViewMode = "grid" | "list";

export default function RegistryPage() {
  const { municipalityId } = useParams<{ municipalityId?: string }>();
  const navigate = useNavigate();
  const { t } = useTranslation();

  const [systems, setSystems] = useState<AISystem[]>([]);
  const [municipalities, setMunicipalities] = useState<Municipality[]>([]);
  const [selectedMunicipalityId, setSelectedMunicipalityId] = useState(
    municipalityId ?? "tampere"
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [filterRisk, setFilterRisk] = useState<RiskLevel | "">("");
  const [filterDepartment, setFilterDepartment] = useState("");
  const [filterStatus, setFilterStatus] = useState<SystemStatus | "">("");
  const [viewMode, setViewMode] = useState<ViewMode>("grid");
  const [searching, setSearching] = useState(false);

  useEffect(() => {
    getMunicipalities()
      .then(setMunicipalities)
      .catch(() => {
        setMunicipalities([
          {
            id: "tampere",
            name: "Tampere",
            region: "Pirkanmaa",
            population: 250000,
            systemCount: 0,
          },
        ]);
      });
  }, []);

  useEffect(() => {
    setLoading(true);
    setError(null);
    getSystems(selectedMunicipalityId)
      .then(setSystems)
      .catch(() => setError(t("registry.error")))
      .finally(() => setLoading(false));
  }, [selectedMunicipalityId, t]);

  const handleMunicipalityChange = (id: string) => {
    setSelectedMunicipalityId(id);
    navigate(`/registry/${id}`, { replace: true });
  };

  // Global search with debounce
  useEffect(() => {
    if (!searchQuery.trim()) return;
    const timer = setTimeout(() => {
      setSearching(true);
      searchSystems(searchQuery)
        .then(setSystems)
        .catch(() => {})
        .finally(() => setSearching(false));
    }, 400);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  // Unique departments for filter
  const departments = useMemo(
    () => Array.from(new Set(systems.map((s) => s.department))).sort(),
    [systems]
  );

  const filtered = useMemo(() => {
    return systems.filter((s) => {
      if (filterRisk && s.riskLevel !== filterRisk) return false;
      if (filterDepartment && s.department !== filterDepartment) return false;
      if (filterStatus && s.status !== filterStatus) return false;
      if (searchQuery && !searchQuery.trim()) return true;
      if (
        searchQuery.trim() &&
        !s.name.toLowerCase().includes(searchQuery.toLowerCase()) &&
        !s.description.toLowerCase().includes(searchQuery.toLowerCase()) &&
        !s.department.toLowerCase().includes(searchQuery.toLowerCase())
      )
        return false;
      return true;
    });
  }, [systems, filterRisk, filterDepartment, filterStatus, searchQuery]);

  const RISK_LEVELS: RiskLevel[] = ["minimal", "limited", "high", "unacceptable"];
  const STATUSES: SystemStatus[] = ["active", "pilot", "planned", "retired"];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-800">
          {t("registry.title")}
        </h1>
        <p className="text-gray-600 mt-1">{t("registry.subtitle")}</p>
      </div>

      {/* Municipality + Search row */}
      <div className="bg-white border border-gray-200 rounded-xl p-4 mb-6 space-y-3">
        <div className="flex flex-wrap gap-3 items-end">
          {/* Municipality */}
          <div className="flex-1 min-w-[180px] max-w-xs">
            <label
              htmlFor="registry-municipality"
              className="block text-xs font-medium text-gray-600 mb-1"
            >
              {t("header.municipality")}
            </label>
            <select
              id="registry-municipality"
              value={selectedMunicipalityId}
              onChange={(e) => handleMunicipalityChange(e.target.value)}
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm
                         focus:outline-none focus:ring-2 focus:ring-accent bg-white"
            >
              {municipalities.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </select>
          </div>

          {/* Search */}
          <div className="flex-1 min-w-[200px]">
            <label
              htmlFor="registry-search"
              className="block text-xs font-medium text-gray-600 mb-1"
            >
              {t("registry.searchLabel")}
            </label>
            <div className="relative">
              <input
                id="registry-search"
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder={t("registry.search")}
                className="w-full border border-gray-300 rounded-lg px-4 py-2 pl-9 text-sm
                           focus:outline-none focus:ring-2 focus:ring-accent"
              />
              <svg
                className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
                aria-hidden
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"
                />
              </svg>
              {searching && (
                <svg
                  className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400 animate-spin"
                  fill="none"
                  viewBox="0 0 24 24"
                  aria-hidden
                >
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                </svg>
              )}
            </div>
          </div>
        </div>

        {/* Filters row */}
        <div className="flex flex-wrap gap-3 items-end">
          {/* Risk filter */}
          <div>
            <label
              htmlFor="filter-risk"
              className="block text-xs font-medium text-gray-600 mb-1"
            >
              {t("registry.filterRisk")}
            </label>
            <select
              id="filter-risk"
              value={filterRisk}
              onChange={(e) => setFilterRisk(e.target.value as RiskLevel | "")}
              className="border border-gray-300 rounded-lg px-3 py-2 text-sm
                         focus:outline-none focus:ring-2 focus:ring-accent bg-white"
            >
              <option value="">{t("registry.allRisks")}</option>
              {RISK_LEVELS.map((r) => (
                <option key={r} value={r}>
                  {t(`risk.${r}`)}
                </option>
              ))}
            </select>
          </div>

          {/* Department filter */}
          {departments.length > 0 && (
            <div>
              <label
                htmlFor="filter-dept"
                className="block text-xs font-medium text-gray-600 mb-1"
              >
                {t("registry.filterDepartment")}
              </label>
              <select
                id="filter-dept"
                value={filterDepartment}
                onChange={(e) => setFilterDepartment(e.target.value)}
                className="border border-gray-300 rounded-lg px-3 py-2 text-sm
                           focus:outline-none focus:ring-2 focus:ring-accent bg-white"
              >
                <option value="">{t("registry.allDepartments")}</option>
                {departments.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>
          )}

          {/* Status filter */}
          <div>
            <label
              htmlFor="filter-status"
              className="block text-xs font-medium text-gray-600 mb-1"
            >
              {t("registry.filterStatus")}
            </label>
            <select
              id="filter-status"
              value={filterStatus}
              onChange={(e) =>
                setFilterStatus(e.target.value as SystemStatus | "")
              }
              className="border border-gray-300 rounded-lg px-3 py-2 text-sm
                         focus:outline-none focus:ring-2 focus:ring-accent bg-white"
            >
              <option value="">{t("registry.allStatuses")}</option>
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {t(`status.${s}`)}
                </option>
              ))}
            </select>
          </div>

          {/* View mode */}
          <div className="ml-auto flex items-end gap-2">
            <span className="text-xs font-medium text-gray-600">
              {t("registry.viewMode")}:
            </span>
            <div className="flex border border-gray-300 rounded-lg overflow-hidden">
              <button
                onClick={() => setViewMode("grid")}
                aria-pressed={viewMode === "grid"}
                title={t("registry.grid")}
                className={[
                  "p-2 transition-colors",
                  viewMode === "grid"
                    ? "bg-primary text-white"
                    : "text-gray-600 hover:bg-gray-50",
                ].join(" ")}
              >
                <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20" aria-hidden>
                  <path d="M5 3a2 2 0 00-2 2v2a2 2 0 002 2h2a2 2 0 002-2V5a2 2 0 00-2-2H5zM5 11a2 2 0 00-2 2v2a2 2 0 002 2h2a2 2 0 002-2v-2a2 2 0 00-2-2H5zM11 5a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V5zM11 13a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z" />
                </svg>
              </button>
              <button
                onClick={() => setViewMode("list")}
                aria-pressed={viewMode === "list"}
                title={t("registry.list")}
                className={[
                  "p-2 transition-colors",
                  viewMode === "list"
                    ? "bg-primary text-white"
                    : "text-gray-600 hover:bg-gray-50",
                ].join(" ")}
              >
                <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20" aria-hidden>
                  <path fillRule="evenodd" d="M3 4a1 1 0 011-1h12a1 1 0 110 2H4a1 1 0 01-1-1zm0 4a1 1 0 011-1h12a1 1 0 110 2H4a1 1 0 01-1-1zm0 4a1 1 0 011-1h12a1 1 0 110 2H4a1 1 0 01-1-1zm0 4a1 1 0 011-1h12a1 1 0 110 2H4a1 1 0 01-1-1z" clipRule="evenodd" />
                </svg>
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Count */}
      <p className="text-sm text-gray-600 mb-4">
        {t("registry.count", { count: filtered.length })}
      </p>

      {/* Loading */}
      {loading && (
        <div className="text-center py-16" role="status">
          <div className="inline-flex items-center gap-3 text-gray-600">
            <svg className="animate-spin w-5 h-5" fill="none" viewBox="0 0 24 24" aria-hidden>
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
            </svg>
            {t("registry.loading")}
          </div>
        </div>
      )}

      {/* Error */}
      {error && !loading && (
        <div
          role="alert"
          className="text-center py-12 bg-red-50 border border-red-200 rounded-xl"
        >
          <p className="text-danger font-medium mb-2">{error}</p>
          <button
            onClick={() => {
              setLoading(true);
              getSystems(selectedMunicipalityId)
                .then(setSystems)
                .catch(() => setError(t("registry.error")))
                .finally(() => setLoading(false));
            }}
            className="text-sm text-accent hover:underline"
          >
            {t("tryAgain")}
          </button>
        </div>
      )}

      {/* No results */}
      {!loading && !error && filtered.length === 0 && (
        <div className="text-center py-16 bg-white border border-gray-200 rounded-xl">
          <svg
            className="w-12 h-12 text-gray-300 mx-auto mb-3"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
            aria-hidden
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={1}
              d="M9.172 16.172a4 4 0 015.656 0M9 10h.01M15 10h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
            />
          </svg>
          <p className="text-gray-500 font-medium">{t("registry.noResults")}</p>
          <p className="text-sm text-gray-400 mt-1">
            {t("registry.noResultsHint")}
          </p>
        </div>
      )}

      {/* Grid / List */}
      {!loading && !error && filtered.length > 0 && (
        <div
          className={
            viewMode === "grid"
              ? "grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5"
              : "space-y-3"
          }
        >
          {filtered.map((system) => (
            <SystemCard key={system.id} system={system} view={viewMode} />
          ))}
        </div>
      )}
    </div>
  );
}
