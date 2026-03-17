import { useState, useEffect } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { getSystems, getMunicipalities } from "../api/client";
import type { AISystem, Municipality } from "../api/client";
import RiskBadge from "../components/RiskBadge";
import type { RiskLevel } from "../api/client";
import FRIAWizardStep from "../components/FRIAWizardStep";

const DRAFT_KEY = "fria-wizard-draft";

interface CategoryData {
  categoryId: string;
  score: number;
  notes: string;
}

interface WizardState {
  systemId: string;
  assessorName: string;
  assessorTitle: string;
  assessorDate: string;
  categories: CategoryData[];
  mitigations: string;
}

const FRIA_CATEGORIES = [
  {
    id: "dignity",
    descKey: "fria.wizard.cat_dignity_desc",
    questions: [
      { id: "d1", text: "fria.wizard.q_dignity_1" },
      { id: "d2", text: "fria.wizard.q_dignity_2" },
      { id: "d3", text: "fria.wizard.q_dignity_3" },
    ],
  },
  {
    id: "privacy",
    descKey: "fria.wizard.cat_privacy_desc",
    questions: [
      { id: "p1", text: "fria.wizard.q_privacy_1" },
      { id: "p2", text: "fria.wizard.q_privacy_2" },
      { id: "p3", text: "fria.wizard.q_privacy_3" },
      { id: "p4", text: "fria.wizard.q_privacy_4" },
    ],
  },
  {
    id: "nondiscrimination",
    descKey: "fria.wizard.cat_nondiscrimination_desc",
    questions: [
      { id: "n1", text: "fria.wizard.q_nondiscrimination_1" },
      { id: "n2", text: "fria.wizard.q_nondiscrimination_2" },
      { id: "n3", text: "fria.wizard.q_nondiscrimination_3" },
    ],
  },
  {
    id: "fairJustice",
    descKey: "fria.wizard.cat_fairJustice_desc",
    questions: [
      { id: "fj1", text: "fria.wizard.q_fairJustice_1" },
      { id: "fj2", text: "fria.wizard.q_fairJustice_2" },
      { id: "fj3", text: "fria.wizard.q_fairJustice_3" },
    ],
  },
  {
    id: "freedom",
    descKey: "fria.wizard.cat_freedom_desc",
    questions: [
      { id: "fr1", text: "fria.wizard.q_freedom_1" },
      { id: "fr2", text: "fria.wizard.q_freedom_2" },
      { id: "fr3", text: "fria.wizard.q_freedom_3" },
    ],
  },
  {
    id: "solidarity",
    descKey: "fria.wizard.cat_solidarity_desc",
    questions: [
      { id: "s1", text: "fria.wizard.q_solidarity_1" },
      { id: "s2", text: "fria.wizard.q_solidarity_2" },
      { id: "s3", text: "fria.wizard.q_solidarity_3" },
    ],
  },
  {
    id: "democracy",
    descKey: "fria.wizard.cat_democracy_desc",
    questions: [
      { id: "de1", text: "fria.wizard.q_democracy_1" },
      { id: "de2", text: "fria.wizard.q_democracy_2" },
      { id: "de3", text: "fria.wizard.q_democracy_3" },
    ],
  },
  {
    id: "ruleOfLaw",
    descKey: "fria.wizard.cat_ruleOfLaw_desc",
    questions: [
      { id: "r1", text: "fria.wizard.q_ruleOfLaw_1" },
      { id: "r2", text: "fria.wizard.q_ruleOfLaw_2" },
      { id: "r3", text: "fria.wizard.q_ruleOfLaw_3" },
    ],
  },
];

const TOTAL_STEPS = 13; // 1 system + 1 assessor + 8 categories + 1 mitigations + 1 review + 1 confirm

function calculateOverallRisk(categories: CategoryData[]): RiskLevel {
  const scores = categories.map((c) => c.score).filter((s) => s > 0);
  if (scores.length === 0) return "minimal";
  const avg = scores.reduce((a, b) => a + b, 0) / scores.length;
  const max = Math.max(...scores);
  if (max >= 5 || avg >= 4) return "unacceptable";
  if (max >= 4 || avg >= 3) return "high";
  if (avg >= 2) return "limited";
  return "minimal";
}

function ProgressBar({ current, total }: { current: number; total: number }) {
  const pct = Math.round((current / total) * 100);
  return (
    <div className="mb-6">
      <div className="flex justify-between text-xs text-gray-500 mb-1">
        <span>
          Vaihe {current} / {total}
        </span>
        <span>{pct}%</span>
      </div>
      <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
        <div
          className="h-full bg-primary rounded-full transition-all duration-300"
          style={{ width: `${pct}%` }}
          role="progressbar"
          aria-valuenow={pct}
          aria-valuemin={0}
          aria-valuemax={100}
        />
      </div>
    </div>
  );
}

const initialState = (systemId?: string): WizardState => ({
  systemId: systemId ?? "",
  assessorName: "",
  assessorTitle: "",
  assessorDate: new Date().toISOString().split("T")[0],
  categories: FRIA_CATEGORIES.map((c) => ({
    categoryId: c.id,
    score: 0,
    notes: "",
  })),
  mitigations: "",
});

export default function FRIAWizardPage() {
  const { systemId: paramSystemId } = useParams<{ systemId?: string }>();
  const navigate = useNavigate();
  const { t } = useTranslation();

  const [step, setStep] = useState(1);
  const [municipalities, setMunicipalities] = useState<Municipality[]>([]);
  const [systems, setSystems] = useState<AISystem[]>([]);
  const [loadingSystems, setLoadingSystems] = useState(false);
  const [selectedMunicipality, setSelectedMunicipality] = useState("tampere");
  const [submitted, setSubmitted] = useState(false);

  const [state, setState] = useState<WizardState>(() => {
    const draft = localStorage.getItem(DRAFT_KEY);
    if (draft) {
      try {
        const parsed = JSON.parse(draft) as WizardState;
        if (paramSystemId) parsed.systemId = paramSystemId;
        return parsed;
      } catch {
        // ignore
      }
    }
    return initialState(paramSystemId);
  });

  // Load municipalities
  useEffect(() => {
    getMunicipalities()
      .then(setMunicipalities)
      .catch(() => {
        setMunicipalities([{ id: "tampere", name: "Tampere", region: "Pirkanmaa", population: 250000, systemCount: 0 }]);
      });
  }, []);

  // Load systems when municipality changes
  useEffect(() => {
    if (!selectedMunicipality) return;
    setLoadingSystems(true);
    getSystems(selectedMunicipality)
      .then(setSystems)
      .catch(() => setSystems([]))
      .finally(() => setLoadingSystems(false));
  }, [selectedMunicipality]);

  // Auto-save draft
  useEffect(() => {
    localStorage.setItem(DRAFT_KEY, JSON.stringify(state));
  }, [state]);

  const updateCategory = (categoryId: string, field: "score" | "notes", value: number | string) => {
    setState((prev) => ({
      ...prev,
      categories: prev.categories.map((c) =>
        c.categoryId === categoryId ? { ...c, [field]: value } : c
      ),
    }));
  };

  const getCategoryData = (categoryId: string): CategoryData => {
    return (
      state.categories.find((c) => c.categoryId === categoryId) ?? {
        categoryId,
        score: 0,
        notes: "",
      }
    );
  };

  const overallRisk = calculateOverallRisk(state.categories);
  const selectedSystem = systems.find((s) => s.id === state.systemId);

  const handleSubmit = () => {
    localStorage.removeItem(DRAFT_KEY);
    setSubmitted(true);
  };

  // Step range: 1=system, 2=assessor, 3-10=categories, 11=mitigations, 12=review, 13=confirm
  const getCategoryIndex = () => step - 3; // 0-based index

  if (submitted) {
    return (
      <div className="max-w-2xl mx-auto px-4 sm:px-6 py-12 text-center">
        <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-green-100 mb-4" aria-hidden>
          <svg className="w-8 h-8 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
          </svg>
        </div>
        <h1 className="text-2xl font-bold text-gray-800 mb-2">{t("fria.wizard.submitted")}</h1>
        <p className="text-gray-600 mb-6">{t("fria.wizard.submittedText")}</p>
        <div className="flex justify-center gap-3">
          <Link
            to="/registry"
            className="px-5 py-2.5 bg-primary text-white text-sm font-medium rounded-lg hover:bg-primary-light transition-colors"
          >
            {t("nav.registry")}
          </Link>
          <Link
            to="/admin"
            className="px-5 py-2.5 border border-gray-300 text-gray-700 text-sm font-medium rounded-lg hover:bg-gray-50 transition-colors"
          >
            {t("nav.admin") ?? "Hallinta"}
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 py-6">
      {/* Breadcrumb */}
      <nav aria-label="Murupolku" className="mb-4">
        <ol className="flex items-center gap-2 text-sm text-gray-500">
          <li>
            <Link to="/admin" className="hover:text-accent hover:underline">
              {t("admin.title")}
            </Link>
          </li>
          <li aria-hidden>/</li>
          <li className="text-gray-700 font-medium">{t("fria.wizard.title")}</li>
        </ol>
      </nav>

      <div className="bg-white border border-gray-200 rounded-xl overflow-hidden">
        {/* Header */}
        <div className="bg-primary px-6 py-4">
          <h1 className="text-white font-semibold text-lg">{t("fria.wizard.title")}</h1>
          <p className="text-white/70 text-sm">{t("fria.wizard.subtitle")}</p>
        </div>

        <div className="p-6">
          <ProgressBar current={step} total={TOTAL_STEPS} />

          {/* Step 1: Select system */}
          {step === 1 && (
            <div className="space-y-4">
              <h2 className="text-lg font-semibold text-gray-800">{t("fria.wizard.step1Title")}</h2>

              <div>
                <label htmlFor="wizard-municipality" className="block text-sm font-medium text-gray-700 mb-1">
                  {t("header.municipality")}
                </label>
                <select
                  id="wizard-municipality"
                  value={selectedMunicipality}
                  onChange={(e) => setSelectedMunicipality(e.target.value)}
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-accent bg-white"
                >
                  {municipalities.map((m) => (
                    <option key={m.id} value={m.id}>{m.name}</option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="wizard-system" className="block text-sm font-medium text-gray-700 mb-1">
                  {t("fria.wizard.selectSystem")}
                </label>
                {loadingSystems ? (
                  <div className="h-10 bg-gray-100 rounded-lg animate-pulse" />
                ) : (
                  <select
                    id="wizard-system"
                    value={state.systemId}
                    onChange={(e) => setState((prev) => ({ ...prev, systemId: e.target.value }))}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-accent bg-white"
                  >
                    <option value="">{t("fria.wizard.selectSystemPlaceholder")}</option>
                    {systems.map((s) => (
                      <option key={s.id} value={s.id}>{s.name} — {s.department}</option>
                    ))}
                  </select>
                )}
              </div>

              {selectedSystem && (
                <div className="bg-gray-50 border border-gray-200 rounded-lg p-4">
                  <div className="flex items-center gap-3 flex-wrap">
                    <span className="font-semibold text-gray-800">{selectedSystem.name}</span>
                    <RiskBadge level={selectedSystem.riskLevel} size="sm" />
                  </div>
                  <p className="text-sm text-gray-600 mt-1">{selectedSystem.department}</p>
                </div>
              )}
            </div>
          )}

          {/* Step 2: Assessor */}
          {step === 2 && (
            <div className="space-y-4">
              <h2 className="text-lg font-semibold text-gray-800">{t("fria.wizard.step2Title")}</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label htmlFor="assessor-name" className="block text-sm font-medium text-gray-700 mb-1">
                    {t("fria.wizard.assessorName")}
                  </label>
                  <input
                    id="assessor-name"
                    type="text"
                    value={state.assessorName}
                    onChange={(e) => setState((prev) => ({ ...prev, assessorName: e.target.value }))}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-accent"
                    placeholder={t("fria.wizard.assessorNamePlaceholder")}
                  />
                </div>
                <div>
                  <label htmlFor="assessor-title" className="block text-sm font-medium text-gray-700 mb-1">
                    {t("fria.wizard.assessorTitle")}
                  </label>
                  <input
                    id="assessor-title"
                    type="text"
                    value={state.assessorTitle}
                    onChange={(e) => setState((prev) => ({ ...prev, assessorTitle: e.target.value }))}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-accent"
                    placeholder={t("fria.wizard.assessorTitlePlaceholder")}
                  />
                </div>
                <div>
                  <label htmlFor="assessor-date" className="block text-sm font-medium text-gray-700 mb-1">
                    {t("fria.wizard.assessorDate")}
                  </label>
                  <input
                    id="assessor-date"
                    type="date"
                    value={state.assessorDate}
                    onChange={(e) => setState((prev) => ({ ...prev, assessorDate: e.target.value }))}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-accent"
                  />
                </div>
              </div>
            </div>
          )}

          {/* Steps 3-10: Categories */}
          {step >= 3 && step <= 10 && (() => {
            const catIdx = getCategoryIndex();
            const cat = FRIA_CATEGORIES[catIdx];
            if (!cat) return null;
            const catData = getCategoryData(cat.id);
            return (
              <FRIAWizardStep
                categoryId={cat.id}
                categoryName={t(`fria.cat_${cat.id}`)}
                categoryDescription={t(cat.descKey)}
                questions={cat.questions.map((q) => ({ id: q.id, text: t(q.text) }))}
                score={catData.score}
                notes={catData.notes}
                onScoreChange={(v) => updateCategory(cat.id, "score", v)}
                onNotesChange={(v) => updateCategory(cat.id, "notes", v)}
              />
            );
          })()}

          {/* Step 11: Mitigations */}
          {step === 11 && (
            <div className="space-y-4">
              <h2 className="text-lg font-semibold text-gray-800">{t("fria.wizard.mitigationsTitle")}</h2>
              <p className="text-sm text-gray-600">{t("fria.wizard.mitigationsDesc")}</p>
              <textarea
                value={state.mitigations}
                onChange={(e) => setState((prev) => ({ ...prev, mitigations: e.target.value }))}
                rows={8}
                placeholder={t("fria.wizard.mitigationsPlaceholder")}
                className="w-full px-4 py-3 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-accent resize-vertical placeholder-gray-400"
              />
            </div>
          )}

          {/* Step 12: Review */}
          {step === 12 && (
            <div className="space-y-6">
              <h2 className="text-lg font-semibold text-gray-800">{t("fria.wizard.reviewTitle")}</h2>

              <div className="bg-gray-50 border border-gray-200 rounded-lg p-4">
                <dl className="grid grid-cols-2 gap-3 text-sm">
                  <div>
                    <dt className="text-gray-500 font-medium">{t("fria.wizard.selectSystem")}</dt>
                    <dd className="text-gray-800">{selectedSystem?.name ?? "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-gray-500 font-medium">{t("fria.wizard.assessorName")}</dt>
                    <dd className="text-gray-800">{state.assessorName || "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-gray-500 font-medium">{t("fria.overallRisk")}</dt>
                    <dd><RiskBadge level={overallRisk} size="sm" /></dd>
                  </div>
                  <div>
                    <dt className="text-gray-500 font-medium">{t("fria.wizard.assessorDate")}</dt>
                    <dd className="text-gray-800">{state.assessorDate}</dd>
                  </div>
                </dl>
              </div>

              <div>
                <h3 className="font-semibold text-gray-700 mb-3 text-sm uppercase tracking-wide">
                  {t("fria.categories")}
                </h3>
                <div className="space-y-2">
                  {FRIA_CATEGORIES.map((cat) => {
                    const d = getCategoryData(cat.id);
                    const scoreColors = [
                      "",
                      "bg-green-500",
                      "bg-green-400",
                      "bg-amber-400",
                      "bg-orange-500",
                      "bg-red-500",
                    ];
                    return (
                      <div key={cat.id} className="flex items-center gap-3">
                        <span className="text-sm text-gray-700 w-40 flex-shrink-0">
                          {t(`fria.cat_${cat.id}`)}
                        </span>
                        <div className="flex-1 h-3 bg-gray-100 rounded-full overflow-hidden">
                          <div
                            className={["h-full rounded-full transition-all", scoreColors[d.score] ?? "bg-gray-300"].join(" ")}
                            style={{ width: `${d.score > 0 ? (d.score / 5) * 100 : 0}%` }}
                          />
                        </div>
                        <span className="text-sm font-medium text-gray-600 w-6 text-center">
                          {d.score > 0 ? d.score : "—"}
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

          {/* Step 13: Confirm */}
          {step === 13 && (
            <div className="space-y-4">
              <h2 className="text-lg font-semibold text-gray-800">{t("fria.wizard.confirmTitle")}</h2>
              <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
                <p className="text-sm text-blue-700">{t("fria.wizard.confirmText")}</p>
              </div>
              <div className="flex items-center gap-3 p-4 bg-gray-50 border border-gray-200 rounded-lg">
                <div>
                  <span className="font-semibold text-gray-700">{t("fria.overallRisk")}: </span>
                  <RiskBadge level={overallRisk} size="md" />
                </div>
              </div>
            </div>
          )}

          {/* Navigation */}
          <div className="mt-8 flex items-center justify-between">
            <div className="flex gap-2">
              {step > 1 && (
                <button
                  onClick={() => setStep((s) => s - 1)}
                  className="px-4 py-2.5 text-sm font-medium text-gray-700 border border-gray-300 rounded-lg hover:bg-gray-50 transition-colors"
                >
                  &larr; {t("complaint.back")}
                </button>
              )}
              <button
                onClick={() => navigate(-1)}
                className="px-4 py-2.5 text-sm font-medium text-gray-500 hover:text-gray-700 transition-colors"
              >
                {t("cancel")}
              </button>
            </div>

            <div className="flex gap-2">
              {step < TOTAL_STEPS ? (
                <button
                  onClick={() => setStep((s) => s + 1)}
                  disabled={step === 1 && !state.systemId}
                  className="px-6 py-2.5 text-sm font-medium text-white bg-primary rounded-lg hover:bg-primary-light disabled:opacity-40 transition-colors"
                >
                  {t("complaint.next")} &rarr;
                </button>
              ) : (
                <button
                  onClick={handleSubmit}
                  className="px-6 py-2.5 text-sm font-medium text-white bg-success rounded-lg hover:bg-green-700 transition-colors"
                >
                  {t("fria.wizard.submit")}
                </button>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
