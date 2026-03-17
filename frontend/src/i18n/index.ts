import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import fi from "./fi.json";
import en from "./en.json";
import sv from "./sv.json";

const savedLanguage =
  typeof window !== "undefined"
    ? (localStorage.getItem("ai-ombudsman-lang") ?? null)
    : null;

const browserLanguage = typeof navigator !== "undefined"
  ? navigator.language.split("-")[0]
  : "fi";

const supportedLanguages = ["fi", "en", "sv"];
const detectedLanguage =
  savedLanguage && supportedLanguages.includes(savedLanguage)
    ? savedLanguage
    : supportedLanguages.includes(browserLanguage)
      ? browserLanguage
      : "fi";

void i18n.use(initReactI18next).init({
  resources: {
    fi: { translation: fi },
    en: { translation: en },
    sv: { translation: sv },
  },
  lng: detectedLanguage,
  fallbackLng: "fi",
  interpolation: {
    escapeValue: false,
  },
  returnNull: false,
});

export default i18n;

export function setLanguage(lang: string): void {
  void i18n.changeLanguage(lang);
  localStorage.setItem("ai-ombudsman-lang", lang);
  // Update html lang attribute
  document.documentElement.lang = lang;
}
