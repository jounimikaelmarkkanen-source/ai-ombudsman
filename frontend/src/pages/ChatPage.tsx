import { useState, useEffect } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { getMunicipalities } from "../api/client";
import type { Municipality } from "../api/client";
import ChatWidget from "../components/ChatWidget";

export default function ChatPage() {
  const { municipalityId } = useParams<{ municipalityId?: string }>();
  const navigate = useNavigate();
  const { t } = useTranslation();
  const [municipalities, setMunicipalities] = useState<Municipality[]>([]);
  const [loadingMunicipalities, setLoadingMunicipalities] = useState(true);
  const [selectedId, setSelectedId] = useState(
    municipalityId ?? "tampere"
  );

  useEffect(() => {
    setLoadingMunicipalities(true);
    getMunicipalities()
      .then(setMunicipalities)
      .catch(() => {
        // Fallback municipality for demo
        setMunicipalities([
          {
            id: "tampere",
            name: "Tampere",
            region: "Pirkanmaa",
            population: 250000,
            systemCount: 0,
          },
        ]);
      })
      .finally(() => setLoadingMunicipalities(false));
  }, []);

  const handleMunicipalityChange = (id: string) => {
    setSelectedId(id);
    navigate(`/chat/${id}`, { replace: true });
  };

  const currentMunicipality = municipalities.find((m) => m.id === selectedId);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6">
      <h1 className="text-2xl font-bold text-gray-800 mb-6">
        {t("chat.title")}
      </h1>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Chat area */}
        <div className="lg:col-span-3">
          {/* Municipality selector */}
          <div className="bg-white border border-gray-200 rounded-xl mb-4 px-4 py-3 flex items-center gap-3 flex-wrap">
            <label
              htmlFor="chat-municipality"
              className="text-sm font-medium text-gray-700 whitespace-nowrap"
            >
              {t("header.municipality")}:
            </label>
            {loadingMunicipalities ? (
              <div className="h-9 w-40 bg-gray-100 rounded-lg animate-pulse" />
            ) : (
              <select
                id="chat-municipality"
                value={selectedId}
                onChange={(e) => handleMunicipalityChange(e.target.value)}
                className="flex-1 min-w-0 max-w-xs border border-gray-300 rounded-lg px-3 py-2 text-sm
                           focus:outline-none focus:ring-2 focus:ring-accent bg-white"
              >
                {municipalities.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                  </option>
                ))}
              </select>
            )}
            {currentMunicipality && (
              <span className="text-xs text-gray-500">
                {currentMunicipality.region} &middot;{" "}
                {currentMunicipality.population.toLocaleString("fi-FI")} as.
              </span>
            )}
          </div>

          {/* Chat widget */}
          <div
            className="bg-white border border-gray-200 rounded-xl overflow-hidden"
            style={{ height: "calc(100vh - 300px)", minHeight: "480px" }}
          >
            <ChatWidget municipalityId={selectedId} />
          </div>
        </div>

        {/* Sidebar */}
        <aside className="lg:col-span-1 space-y-4">
          {/* Quick links */}
          <div className="bg-white border border-gray-200 rounded-xl p-4">
            <h2 className="font-semibold text-gray-800 mb-3 text-sm uppercase tracking-wide">
              {t("nav.registry")}
            </h2>
            <Link
              to={`/registry/${selectedId}`}
              className="block w-full text-left px-4 py-2.5 rounded-lg border border-gray-200
                         text-sm text-gray-700 hover:border-accent hover:text-accent
                         hover:bg-blue-50 transition-colors"
            >
              {t("registry.title")} &rarr;
            </Link>
            <Link
              to={`/complaint`}
              className="block w-full text-left px-4 py-2.5 rounded-lg border border-gray-200
                         text-sm text-gray-700 hover:border-accent hover:text-accent
                         hover:bg-blue-50 transition-colors mt-2"
            >
              {t("nav.complaint")} &rarr;
            </Link>
          </div>

          {/* Rights summary */}
          <div className="bg-blue-50 border border-blue-200 rounded-xl p-4">
            <h2 className="font-semibold text-blue-800 mb-3 text-sm">
              {t("about.rightsTitle")}
            </h2>
            <ul className="space-y-2">
              {[
                t("about.right1"),
                t("about.right2"),
                t("about.right3"),
                t("about.right4"),
              ].map((right, i) => (
                <li
                  key={i}
                  className="text-xs text-blue-700 flex items-start gap-2"
                >
                  <span
                    className="mt-1 w-1.5 h-1.5 rounded-full bg-blue-500 flex-shrink-0"
                    aria-hidden
                  />
                  {right}
                </li>
              ))}
            </ul>
            <Link
              to="/about"
              className="block text-xs text-accent font-medium mt-3 hover:underline"
            >
              {t("about.title")} &rarr;
            </Link>
          </div>

          {/* EU AI Act reference */}
          <div className="bg-gray-50 border border-gray-200 rounded-xl p-4">
            <h2 className="font-semibold text-gray-700 mb-2 text-xs uppercase tracking-wide">
              EU AI Act
            </h2>
            <p className="text-xs text-gray-600">
              Voimaan 1.8.2024 — yleiset velvoitteet 2.8.2026
            </p>
          </div>
        </aside>
      </div>
    </div>
  );
}
