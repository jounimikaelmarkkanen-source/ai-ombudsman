import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { RiskLevel } from "../api/client";

interface RiskBadgeProps {
  level: RiskLevel;
  showTooltip?: boolean;
  size?: "sm" | "md" | "lg";
}

const RISK_STYLES: Record<RiskLevel, string> = {
  minimal: "bg-green-100 text-green-800 border-green-200",
  limited: "bg-blue-100 text-blue-800 border-blue-200",
  high: "bg-amber-100 text-amber-800 border-amber-200",
  unacceptable: "bg-red-100 text-red-800 border-red-200",
};

const RISK_DOT: Record<RiskLevel, string> = {
  minimal: "bg-green-500",
  limited: "bg-blue-500",
  high: "bg-amber-500",
  unacceptable: "bg-red-500",
};

const SIZE_CLASSES = {
  sm: "text-xs px-2 py-0.5",
  md: "text-sm px-3 py-1",
  lg: "text-base px-4 py-1.5",
};

export default function RiskBadge({
  level,
  showTooltip = true,
  size = "md",
}: RiskBadgeProps) {
  const { t } = useTranslation();
  const [tooltipVisible, setTooltipVisible] = useState(false);

  const label = t(`risk.${level}`);
  const description = t(`risk.${level}_desc`);

  return (
    <span className="relative inline-flex">
      <span
        className={[
          "inline-flex items-center gap-1.5 rounded-full border font-medium",
          RISK_STYLES[level],
          SIZE_CLASSES[size],
          showTooltip ? "cursor-help" : "",
        ].join(" ")}
        onMouseEnter={() => showTooltip && setTooltipVisible(true)}
        onMouseLeave={() => setTooltipVisible(false)}
        onFocus={() => showTooltip && setTooltipVisible(true)}
        onBlur={() => setTooltipVisible(false)}
        tabIndex={showTooltip ? 0 : undefined}
        role={showTooltip ? "button" : undefined}
        aria-describedby={showTooltip ? `tooltip-${level}` : undefined}
      >
        <span
          className={["w-2 h-2 rounded-full flex-shrink-0", RISK_DOT[level]].join(" ")}
          aria-hidden
        />
        {label}
      </span>

      {showTooltip && tooltipVisible && (
        <span
          id={`tooltip-${level}`}
          role="tooltip"
          className="absolute bottom-full left-1/2 -translate-x-1/2 mb-2 z-50
                     w-56 px-3 py-2 bg-gray-900 text-white text-xs rounded-lg shadow-lg
                     pointer-events-none"
        >
          {description}
          <span
            className="absolute top-full left-1/2 -translate-x-1/2
                       border-4 border-transparent border-t-gray-900"
            aria-hidden
          />
        </span>
      )}
    </span>
  );
}
