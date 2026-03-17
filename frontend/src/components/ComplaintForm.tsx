import { useState } from "react";
import { useTranslation } from "react-i18next";
import { fileComplaint } from "../api/client";
import type { ComplaintType, ComplaintResponse, AISystem } from "../api/client";

interface ComplaintFormProps {
  municipalityId: string;
  systems?: AISystem[];
  initialSystemId?: string;
  onSuccess?: (response: ComplaintResponse) => void;
}

type Step = 1 | 2 | 3 | 4 | 5;

const COMPLAINT_TYPES: ComplaintType[] = [
  "information_request",
  "explanation_request",
  "complaint",
  "correction_request",
];

function validateEmail(email: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
}

export default function ComplaintForm({
  municipalityId,
  systems = [],
  initialSystemId,
  onSuccess,
}: ComplaintFormProps) {
  const { t, i18n } = useTranslation();
  const [step, setStep] = useState<Step>(1);
  const [selectedType, setSelectedType] = useState<ComplaintType | null>(null);
  const [selectedSystemId, setSelectedSystemId] = useState<string>(
    initialSystemId ?? ""
  );
  const [systemSearch, setSystemSearch] = useState("");
  const [description, setDescription] = useState("");
  const [email, setEmail] = useState("");
  const [privacyAccepted, setPrivacyAccepted] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ComplaintResponse | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  const filteredSystems = systems.filter(
    (s) =>
      s.name.toLowerCase().includes(systemSearch.toLowerCase()) ||
      s.department.toLowerCase().includes(systemSearch.toLowerCase())
  );

  const selectedSystem = systems.find((s) => s.id === selectedSystemId);

  const validate = (): boolean => {
    const errors: Record<string, string> = {};
    if (step === 1 && !selectedType) {
      errors.type = t("errors.required");
    }
    if (step === 3) {
      if (!description.trim()) {
        errors.description = t("errors.required");
      } else if (description.trim().length < 20) {
        errors.description = t("errors.tooShort", { min: 20 });
      }
    }
    if (step === 4) {
      if (email && !validateEmail(email)) {
        errors.email = t("errors.invalidEmail");
      }
    }
    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleNext = () => {
    if (!validate()) return;
    setStep((prev) => (prev < 5 ? ((prev + 1) as Step) : prev));
  };

  const handleBack = () => {
    setStep((prev) => (prev > 1 ? ((prev - 1) as Step) : prev));
    setFieldErrors({});
  };

  const handleSubmit = async () => {
    if (!selectedType) return;
    if (!privacyAccepted) {
      setFieldErrors({ privacy: t("errors.required") });
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const response = await fileComplaint(municipalityId, {
        type: selectedType,
        systemId: selectedSystemId || undefined,
        description,
        contactEmail: email || undefined,
        language: i18n.language,
      });
      setResult(response);
      onSuccess?.(response);
    } catch {
      setError(t("complaint.error"));
    } finally {
      setSubmitting(false);
    }
  };

  if (result) {
    return (
      <div className="bg-white border border-gray-200 rounded-xl p-8 text-center">
        <div
          className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-green-100 mb-4"
          aria-hidden
        >
          <svg
            className="w-8 h-8 text-green-600"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M5 13l4 4L19 7"
            />
          </svg>
        </div>
        <h2 className="text-xl font-bold text-gray-800 mb-2">
          {t("complaint.success")}
        </h2>
        <p className="text-gray-600 mb-4">{t("complaint.successText")}</p>
        <div className="inline-block bg-gray-100 rounded-lg px-6 py-3 mb-6">
          <span className="text-2xl font-mono font-bold text-primary tracking-wider">
            {result.referenceCode}
          </span>
        </div>
        <dl className="text-sm text-gray-600 space-y-2 max-w-sm mx-auto text-left bg-blue-50 rounded-lg p-4">
          <div className="flex justify-between gap-4">
            <dt className="font-medium">{t("complaint.routedTo")}</dt>
            <dd className="text-gray-700">{result.routedTo}</dd>
          </div>
          <div className="flex justify-between gap-4">
            <dt className="font-medium">{t("complaint.estimatedResponse", { days: 0 }).split(":")[0]}:</dt>
            <dd className="text-gray-700">
              {t("complaint.estimatedResponse", {
                days: result.estimatedResponseDays,
              })}
            </dd>
          </div>
        </dl>
        <p className="text-xs text-gray-500 mt-4">{result.message}</p>
      </div>
    );
  }

  const steps: { label: string; num: Step }[] = [
    { label: t("complaint.step1"), num: 1 },
    { label: t("complaint.step2"), num: 2 },
    { label: t("complaint.step3"), num: 3 },
    { label: t("complaint.step4"), num: 4 },
    { label: t("complaint.step5"), num: 5 },
  ];

  return (
    <div className="bg-white border border-gray-200 rounded-xl overflow-hidden">
      {/* Step indicator */}
      <nav aria-label="Form progress" className="px-6 pt-6 pb-4">
        <ol className="flex items-center gap-1 overflow-x-auto">
          {steps.map((s, idx) => (
            <li key={s.num} className="flex items-center gap-1 flex-shrink-0">
              <div
                className={[
                  "flex items-center gap-1.5",
                  step === s.num
                    ? "text-primary"
                    : step > s.num
                      ? "text-green-600"
                      : "text-gray-400",
                ].join(" ")}
                aria-current={step === s.num ? "step" : undefined}
              >
                <span
                  className={[
                    "w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold border-2",
                    step === s.num
                      ? "border-primary bg-primary text-white"
                      : step > s.num
                        ? "border-green-600 bg-green-600 text-white"
                        : "border-gray-300 text-gray-400",
                  ].join(" ")}
                >
                  {step > s.num ? (
                    <svg
                      className="w-3 h-3"
                      fill="currentColor"
                      viewBox="0 0 20 20"
                      aria-hidden
                    >
                      <path
                        fillRule="evenodd"
                        d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z"
                        clipRule="evenodd"
                      />
                    </svg>
                  ) : (
                    s.num
                  )}
                </span>
                <span className="text-xs font-medium hidden sm:block">
                  {s.label}
                </span>
              </div>
              {idx < steps.length - 1 && (
                <span
                  className="w-4 h-px bg-gray-300 mx-1 hidden sm:block"
                  aria-hidden
                />
              )}
            </li>
          ))}
        </ol>
      </nav>

      <div className="border-t border-gray-100" />

      <div className="p-6">
        {/* Step 1: Type */}
        {step === 1 && (
          <fieldset>
            <legend className="text-lg font-semibold text-gray-800 mb-4">
              {t("complaint.step1")}
            </legend>
            <div className="space-y-3">
              {COMPLAINT_TYPES.map((type) => (
                <label
                  key={type}
                  className={[
                    "flex items-start gap-3 p-4 rounded-lg border-2 cursor-pointer transition-colors",
                    selectedType === type
                      ? "border-primary bg-blue-50"
                      : "border-gray-200 hover:border-gray-300",
                  ].join(" ")}
                >
                  <input
                    type="radio"
                    name="complaintType"
                    value={type}
                    checked={selectedType === type}
                    onChange={() => {
                      setSelectedType(type);
                      setFieldErrors({});
                    }}
                    className="mt-0.5 accent-primary"
                  />
                  <div>
                    <span className="block font-medium text-gray-800">
                      {t(`complaint.type_${type}`)}
                    </span>
                    <span className="block text-sm text-gray-600 mt-0.5">
                      {t(`complaint.type_${type}_desc`)}
                    </span>
                  </div>
                </label>
              ))}
            </div>
            {fieldErrors.type && (
              <p className="mt-2 text-sm text-danger" role="alert">
                {fieldErrors.type}
              </p>
            )}
          </fieldset>
        )}

        {/* Step 2: System */}
        {step === 2 && (
          <div>
            <h3 className="text-lg font-semibold text-gray-800 mb-1">
              {t("complaint.selectSystem")}
            </h3>
            <p className="text-sm text-gray-600 mb-4">
              {t("complaint.selectSystemHint")}
            </p>

            {systems.length > 0 && (
              <div className="mb-3">
                <input
                  type="search"
                  placeholder={t("complaint.systemSearch")}
                  value={systemSearch}
                  onChange={(e) => setSystemSearch(e.target.value)}
                  className="w-full px-4 py-2.5 border border-gray-300 rounded-lg text-sm
                             focus:outline-none focus:ring-2 focus:ring-accent"
                  aria-label={t("complaint.systemSearch")}
                />
              </div>
            )}

            <div className="space-y-2 max-h-64 overflow-y-auto">
              <label
                className={[
                  "flex items-center gap-3 p-3 rounded-lg border cursor-pointer transition-colors",
                  selectedSystemId === ""
                    ? "border-primary bg-blue-50"
                    : "border-gray-200 hover:border-gray-300",
                ].join(" ")}
              >
                <input
                  type="radio"
                  name="system"
                  value=""
                  checked={selectedSystemId === ""}
                  onChange={() => setSelectedSystemId("")}
                  className="accent-primary"
                />
                <span className="text-sm text-gray-700">
                  {t("complaint.noSystem")}
                </span>
              </label>
              {filteredSystems.map((sys) => (
                <label
                  key={sys.id}
                  className={[
                    "flex items-center gap-3 p-3 rounded-lg border cursor-pointer transition-colors",
                    selectedSystemId === sys.id
                      ? "border-primary bg-blue-50"
                      : "border-gray-200 hover:border-gray-300",
                  ].join(" ")}
                >
                  <input
                    type="radio"
                    name="system"
                    value={sys.id}
                    checked={selectedSystemId === sys.id}
                    onChange={() => setSelectedSystemId(sys.id)}
                    className="accent-primary"
                  />
                  <div>
                    <span className="block text-sm font-medium text-gray-800">
                      {sys.name}
                    </span>
                    <span className="block text-xs text-gray-500">
                      {sys.department}
                    </span>
                  </div>
                </label>
              ))}
            </div>
          </div>
        )}

        {/* Step 3: Description */}
        {step === 3 && (
          <div>
            <label
              htmlFor="description"
              className="block text-lg font-semibold text-gray-800 mb-1"
            >
              {t("complaint.description")}
            </label>
            <p className="text-sm text-gray-600 mb-3">
              {t("complaint.descriptionHint")}
            </p>
            <textarea
              id="description"
              value={description}
              onChange={(e) => {
                setDescription(e.target.value);
                if (fieldErrors.description) setFieldErrors({});
              }}
              rows={7}
              placeholder={t("complaint.descriptionPlaceholder")}
              className={[
                "w-full px-4 py-3 border rounded-lg text-sm resize-vertical",
                "focus:outline-none focus:ring-2 focus:ring-accent",
                "placeholder-gray-400",
                fieldErrors.description
                  ? "border-danger"
                  : "border-gray-300",
              ].join(" ")}
              aria-describedby={
                fieldErrors.description ? "description-error" : undefined
              }
              aria-invalid={!!fieldErrors.description}
            />
            <div className="flex items-center justify-between mt-1">
              {fieldErrors.description ? (
                <p
                  id="description-error"
                  className="text-sm text-danger"
                  role="alert"
                >
                  {fieldErrors.description}
                </p>
              ) : (
                <span />
              )}
              <span className="text-xs text-gray-400">
                {description.length} / 2000
              </span>
            </div>
          </div>
        )}

        {/* Step 4: Contact */}
        {step === 4 && (
          <div>
            <h3 className="text-lg font-semibold text-gray-800 mb-1">
              {t("complaint.email")}
            </h3>
            <p className="text-sm text-gray-600 mb-4">
              {t("complaint.emailHint")}
            </p>
            <div>
              <label
                htmlFor="email"
                className="block text-sm font-medium text-gray-700 mb-1"
              >
                {t("complaint.email")}
              </label>
              <input
                type="email"
                id="email"
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                  if (fieldErrors.email) setFieldErrors({});
                }}
                placeholder={t("complaint.emailPlaceholder")}
                className={[
                  "w-full px-4 py-2.5 border rounded-lg text-sm",
                  "focus:outline-none focus:ring-2 focus:ring-accent",
                  fieldErrors.email ? "border-danger" : "border-gray-300",
                ].join(" ")}
                aria-describedby={
                  fieldErrors.email ? "email-error" : undefined
                }
                aria-invalid={!!fieldErrors.email}
              />
              {fieldErrors.email && (
                <p
                  id="email-error"
                  className="mt-1 text-sm text-danger"
                  role="alert"
                >
                  {fieldErrors.email}
                </p>
              )}
            </div>
          </div>
        )}

        {/* Step 5: Review */}
        {step === 5 && (
          <div>
            <h3 className="text-lg font-semibold text-gray-800 mb-4">
              {t("complaint.step5")}
            </h3>
            <dl className="space-y-3 mb-6">
              <div className="flex gap-3">
                <dt className="text-sm font-medium text-gray-500 w-32 flex-shrink-0">
                  {t("complaint.step1")}
                </dt>
                <dd className="text-sm text-gray-800">
                  {selectedType
                    ? t(`complaint.type_${selectedType}`)
                    : t("unknown")}
                </dd>
              </div>
              <div className="flex gap-3">
                <dt className="text-sm font-medium text-gray-500 w-32 flex-shrink-0">
                  {t("registry.title")}
                </dt>
                <dd className="text-sm text-gray-800">
                  {selectedSystem?.name ?? t("complaint.noSystem")}
                </dd>
              </div>
              <div className="flex gap-3 items-start">
                <dt className="text-sm font-medium text-gray-500 w-32 flex-shrink-0">
                  {t("complaint.description")}
                </dt>
                <dd className="text-sm text-gray-800 line-clamp-3">
                  {description}
                </dd>
              </div>
              {email && (
                <div className="flex gap-3">
                  <dt className="text-sm font-medium text-gray-500 w-32 flex-shrink-0">
                    {t("complaint.email")}
                  </dt>
                  <dd className="text-sm text-gray-800">{email}</dd>
                </div>
              )}
            </dl>

            <label
              className={[
                "flex items-start gap-3 p-4 rounded-lg border cursor-pointer",
                fieldErrors.privacy ? "border-danger bg-red-50" : "border-gray-200",
              ].join(" ")}
            >
              <input
                type="checkbox"
                checked={privacyAccepted}
                onChange={(e) => {
                  setPrivacyAccepted(e.target.checked);
                  if (fieldErrors.privacy) setFieldErrors({});
                }}
                className="mt-0.5 accent-primary w-4 h-4"
              />
              <span className="text-sm text-gray-700">
                {t("complaint.privacy")}
              </span>
            </label>
            {fieldErrors.privacy && (
              <p className="mt-1 text-sm text-danger" role="alert">
                {fieldErrors.privacy}
              </p>
            )}

            {error && (
              <div
                role="alert"
                className="mt-4 p-4 bg-red-50 border border-red-200 rounded-lg text-sm text-danger"
              >
                <p className="font-medium">{error}</p>
                <p className="text-gray-600 mt-1">{t("complaint.errorHint")}</p>
              </div>
            )}
          </div>
        )}

        {/* Navigation */}
        <div className="mt-6 flex items-center justify-between">
          {step > 1 ? (
            <button
              type="button"
              onClick={handleBack}
              className="px-4 py-2.5 text-sm font-medium text-gray-700 border border-gray-300
                         rounded-lg hover:bg-gray-50 transition-colors"
            >
              &larr; {t("complaint.back")}
            </button>
          ) : (
            <span />
          )}

          {step < 5 ? (
            <button
              type="button"
              onClick={handleNext}
              className="px-6 py-2.5 text-sm font-medium text-white bg-primary
                         rounded-lg hover:bg-primary-light transition-colors"
            >
              {t("complaint.next")} &rarr;
            </button>
          ) : (
            <button
              type="button"
              onClick={() => void handleSubmit()}
              disabled={submitting}
              className="px-6 py-2.5 text-sm font-medium text-white bg-primary
                         rounded-lg hover:bg-primary-light disabled:opacity-50
                         disabled:cursor-not-allowed transition-colors flex items-center gap-2"
            >
              {submitting && (
                <svg
                  className="animate-spin w-4 h-4"
                  fill="none"
                  viewBox="0 0 24 24"
                  aria-hidden
                >
                  <circle
                    className="opacity-25"
                    cx="12"
                    cy="12"
                    r="10"
                    stroke="currentColor"
                    strokeWidth="4"
                  />
                  <path
                    className="opacity-75"
                    fill="currentColor"
                    d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
                  />
                </svg>
              )}
              {t("complaint.submit")}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
