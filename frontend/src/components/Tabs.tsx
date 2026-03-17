import { useState } from "react";

export interface TabItem {
  id: string;
  label: string;
  badge?: string | number;
}

interface TabsProps {
  tabs: TabItem[];
  activeTab?: string;
  onTabChange?: (id: string) => void;
  children?: React.ReactNode;
  variant?: "default" | "pills" | "underline";
}

export default function Tabs({
  tabs,
  activeTab: controlledActive,
  onTabChange,
  variant = "underline",
}: TabsProps) {
  const [internalActive, setInternalActive] = useState(tabs[0]?.id ?? "");
  const activeTab = controlledActive ?? internalActive;

  const handleTabClick = (id: string) => {
    setInternalActive(id);
    onTabChange?.(id);
  };

  const baseClass = "inline-flex items-center gap-2 px-4 py-2.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent";

  const getTabClass = (id: string) => {
    const isActive = id === activeTab;
    if (variant === "underline") {
      return [
        baseClass,
        "border-b-2 -mb-px",
        isActive
          ? "border-accent text-accent"
          : "border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300",
      ].join(" ");
    }
    if (variant === "pills") {
      return [
        baseClass,
        "rounded-lg",
        isActive
          ? "bg-primary text-white"
          : "text-gray-600 hover:bg-gray-100",
      ].join(" ");
    }
    // default
    return [
      baseClass,
      "rounded-t-lg border border-b-0",
      isActive
        ? "bg-white border-gray-200 text-gray-800"
        : "bg-gray-50 border-transparent text-gray-500 hover:text-gray-700",
    ].join(" ");
  };

  return (
    <div role="tablist" aria-label="Välilehdet">
      <div
        className={
          variant === "underline"
            ? "flex border-b border-gray-200 overflow-x-auto"
            : "flex gap-1 overflow-x-auto"
        }
      >
        {tabs.map((tab) => (
          <button
            key={tab.id}
            role="tab"
            aria-selected={tab.id === activeTab}
            onClick={() => handleTabClick(tab.id)}
            className={getTabClass(tab.id)}
          >
            {tab.label}
            {tab.badge !== undefined && (
              <span
                className={[
                  "inline-flex items-center justify-center min-w-[1.25rem] h-5 px-1.5 rounded-full text-xs font-semibold",
                  tab.id === activeTab
                    ? "bg-white/20 text-white"
                    : "bg-gray-200 text-gray-600",
                ].join(" ")}
              >
                {tab.badge}
              </span>
            )}
          </button>
        ))}
      </div>
    </div>
  );
}
