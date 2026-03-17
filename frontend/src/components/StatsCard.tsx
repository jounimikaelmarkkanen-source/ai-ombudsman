interface StatsCardProps {
  label: string;
  value: number | string;
  sub?: string;
  trend?: "up" | "down" | "neutral";
  trendValue?: string;
  icon?: React.ReactNode;
  color?: "primary" | "success" | "warning" | "danger" | "info";
}

const COLOR_MAP = {
  primary: "text-primary",
  success: "text-green-600",
  warning: "text-amber-600",
  danger: "text-red-600",
  info: "text-blue-600",
};

const TREND_COLORS = {
  up: "text-green-600",
  down: "text-red-600",
  neutral: "text-gray-500",
};

export default function StatsCard({
  label,
  value,
  sub,
  trend,
  trendValue,
  icon,
  color = "primary",
}: StatsCardProps) {
  return (
    <div className="bg-white border border-gray-200 rounded-xl p-5">
      <div className="flex items-start justify-between gap-2">
        <div className="flex-1">
          <p className="text-sm font-medium text-gray-500 mb-1">{label}</p>
          <p className={["text-3xl font-bold", COLOR_MAP[color]].join(" ")}>
            {value}
          </p>
          {sub && <p className="text-xs text-gray-500 mt-1">{sub}</p>}
          {trend && trendValue && (
            <p className={["text-xs mt-1 font-medium", TREND_COLORS[trend]].join(" ")}>
              {trend === "up" ? "+" : trend === "down" ? "-" : ""}
              {trendValue}
            </p>
          )}
        </div>
        {icon && (
          <div className="w-10 h-10 rounded-lg bg-gray-50 flex items-center justify-center text-gray-400 flex-shrink-0">
            {icon}
          </div>
        )}
      </div>
    </div>
  );
}
