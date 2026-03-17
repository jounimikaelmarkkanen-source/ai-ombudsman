import { useTranslation } from "react-i18next";
import { setLanguage } from "../i18n";

const LANGUAGES = [
  { code: "fi", label: "Suomi" },
  { code: "en", label: "English" },
  { code: "sv", label: "Svenska" },
] as const;

export default function LanguageSwitcher() {
  const { i18n } = useTranslation();
  const current = i18n.language;

  return (
    <div
      className="flex items-center gap-1"
      role="group"
      aria-label={i18n.t("language.select")}
    >
      {LANGUAGES.map((lang, idx) => (
        <span key={lang.code} className="flex items-center">
          <button
            onClick={() => setLanguage(lang.code)}
            aria-pressed={current === lang.code}
            aria-label={lang.label}
            className={[
              "px-2 py-1 text-sm font-medium rounded transition-colors",
              current === lang.code
                ? "bg-white text-primary font-semibold"
                : "text-white/80 hover:text-white hover:bg-white/10",
            ].join(" ")}
          >
            {lang.label}
          </button>
          {idx < LANGUAGES.length - 1 && (
            <span className="text-white/40 text-sm select-none" aria-hidden>
              |
            </span>
          )}
        </span>
      ))}
    </div>
  );
}
