import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import type { AISystem } from "../api/client";
import RiskBadge from "./RiskBadge";

interface SystemCardProps {
  system: AISystem;
  view?: "grid" | "list";
}

const STATUS_STYLES = {
  active: "bg-green-100 text-green-700",
  pilot: "bg-blue-100 text-blue-700",
  retired: "bg-gray-100 text-gray-600",
  planned: "bg-purple-100 text-purple-700",
};

function formatDate(dateStr?: string): string {
  if (!dateStr) return "";
  try {
    return new Date(dateStr).toLocaleDateString("fi-FI", {
      year: "numeric",
      month: "numeric",
      day: "numeric",
    });
  } catch {
    return dateStr;
  }
}

export default function SystemCard({ system, view = "grid" }: SystemCardProps) {
  const { t } = useTranslation();
  const detailUrl = `/registry/${system.municipalityId}/system/${system.id}`;

  if (view === "list") {
    return (
      <article className="bg-white border border-gray-200 rounded-lg p-4 hover:shadow-md transition-shadow">
        <div className="flex items-start gap-4 flex-wrap sm:flex-nowrap">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap mb-1">
              <Link
                to={detailUrl}
                className="text-primary font-semibold hover:underline text-lg leading-tight"
              >
                {system.name}
              </Link>
              <RiskBadge level={system.riskLevel} size="sm" />
              <span
                className={[
                  "text-xs px-2 py-0.5 rounded-full font-medium",
                  STATUS_STYLES[system.status],
                ].join(" ")}
              >
                {t(`status.${system.status}`)}
              </span>
            </div>
            <p className="text-sm text-gray-600 mb-1">{system.department}</p>
            <p className="text-sm text-gray-700 line-clamp-2">
              {system.description}
            </p>
          </div>
          <div className="flex-shrink-0 flex flex-col items-end gap-2">
            {system.deployedAt && (
              <span className="text-xs text-gray-500 whitespace-nowrap">
                {t("registry.deployedAt")}: {formatDate(system.deployedAt)}
              </span>
            )}
            <Link
              to={detailUrl}
              className="text-sm font-medium text-accent hover:text-primary hover:underline whitespace-nowrap"
              aria-label={`${t("registry.readMore")} — ${system.name}`}
            >
              {t("registry.readMore")} &rarr;
            </Link>
          </div>
        </div>
      </article>
    );
  }

  return (
    <article className="bg-white border border-gray-200 rounded-lg p-5 hover:shadow-md transition-shadow flex flex-col h-full">
      <div className="flex items-start justify-between gap-2 mb-3">
        <div className="flex-1 min-w-0">
          <Link
            to={detailUrl}
            className="text-primary font-semibold hover:underline text-lg leading-tight block"
          >
            {system.name}
          </Link>
          <p className="text-sm text-gray-600 mt-0.5">{system.department}</p>
        </div>
        <span
          className={[
            "text-xs px-2 py-0.5 rounded-full font-medium flex-shrink-0",
            STATUS_STYLES[system.status],
          ].join(" ")}
        >
          {t(`status.${system.status}`)}
        </span>
      </div>

      <RiskBadge level={system.riskLevel} size="sm" />

      <p className="text-sm text-gray-700 mt-3 line-clamp-3 flex-1">
        {system.description}
      </p>

      <div className="mt-4 pt-3 border-t border-gray-100 flex items-center justify-between">
        {system.deployedAt ? (
          <span className="text-xs text-gray-500">
            {t("registry.deployedAt")}: {formatDate(system.deployedAt)}
          </span>
        ) : (
          <span />
        )}
        <Link
          to={detailUrl}
          className="text-sm font-medium text-accent hover:text-primary hover:underline"
          aria-label={`${t("registry.readMore")} — ${system.name}`}
        >
          {t("registry.readMore")} &rarr;
        </Link>
      </div>
    </article>
  );
}
