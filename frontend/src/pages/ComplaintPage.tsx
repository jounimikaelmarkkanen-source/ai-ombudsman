import { useState, useEffect } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { getMunicipalities, getSystems, getComplaintStatus } from "../api/client";
import type { Municipality, AISystem, ComplaintStatusResponse } from "../api/client";
import ComplaintForm from "../components/ComplaintForm";

const STATUS_COLORS: Record<string, string> = {
  received: "bg-blue-100 text-blue-700",
  processing: "bg-amber-100 text-amber-700",
  resolved: "bg-green-100 text-green-700",
  rejected: "bg-red-100 text-red-700",
};

function ComplaintStatusPanel({ referenceCode }: { referenceCode: string }) {
  const { t, i18n } = useTranslation();
  const [status, setStatus] = useState<ComplaintStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    getComplaintStatus(referenceCode)
      .then(setStatus)
      .catch(() => setError(t("errors.notFound")))
      .finally(() => setLoading(false));
  }, [referenceCode, t]);

  if (loading) {
    return (
      <div className="text-center py-8 text-gray-500">
        <svg className="animate-spin w-5 h-5 mx-auto mb-2" fill="none" viewBox="0 0 24 24" aria-hidden>
          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
        </svg>
        {t("loading")}
      </div>
    );
  }

  if (error || !status) {
    return (
      <div className="text-center py-8">
        <p className="text-danger">{error ?? t("errors.notFound")}</p>
      </div>
    );
  }

  const formatDate = (d: string) =>
    new Date(d).toLocaleDateString(i18n.language, {
      year: "numeric",
      month: "long",
      day: "numeric",
    });

  return (
    <div className="bg-white border border-gray-200 rounded-xl p-6">
      <h2 className="text-lg font-bold text-gray-800 mb-4">
        {t("complaint.statusTitle")}
      </h2>
      <dl className="space-y-4">
        <div>
          <dt className="text-xs text-gray-500 font-medium mb-1">
            {t("complaint.referenceCode")}
          </dt>
          <dd className="font-mono font-bold text-primary text-xl">
            {status.referenceCode}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-gray-500 font-medium mb-1">
            Tila
          </dt>
          <dd>
            <span
              className={[
                "inline-block text-sm px-3 py-1 rounded-full font-medium",
                STATUS_COLORS[status.status] ?? "bg-gray-100 text-gray-700",
              ].join(" ")}
            >
              {t(`complaint.status${status.status.charAt(0).toUpperCase()}${status.status.slice(1)}`)}
            </span>
          </dd>
        </div>
        <div>
          <dt className="text-xs text-gray-500 font-medium mb-1">
            {t("complaint.createdAt")}
          </dt>
          <dd className="text-sm text-gray-700">{formatDate(status.createdAt)}</dd>
        </div>
        <div>
          <dt className="text-xs text-gray-500 font-medium mb-1">
            {t("complaint.updatedAt")}
          </dt>
          <dd className="text-sm text-gray-700">{formatDate(status.updatedAt)}</dd>
        </div>
        {status.resolution && (
          <div className="bg-green-50 border border-green-200 rounded-lg p-4">
            <dt className="text-xs text-green-700 font-semibold mb-1">
              {t("complaint.resolution")}
            </dt>
            <dd className="text-sm text-green-800">{status.resolution}</dd>
          </div>
        )}
      </dl>
    </div>
  );
}

export default function ComplaintPage() {
  const { referenceCode } = useParams<{ referenceCode?: string }>();
  const [searchParams] = useSearchParams();
  const { t } = useTranslation();

  const municipalityId = searchParams.get("municipality") ?? "tampere";
  const systemId = searchParams.get("system") ?? undefined;

  const [municipalities, setMunicipalities] = useState<Municipality[]>([]);
  const [systems, setSystems] = useState<AISystem[]>([]);
  const [checkCode, setCheckCode] = useState(referenceCode ?? "");
  const [submittedCode, setSubmittedCode] = useState(referenceCode ?? "");
  const [showStatusCheck, setShowStatusCheck] = useState(!!referenceCode);

  useEffect(() => {
    getMunicipalities().catch(() => {});
    getSystems(municipalityId).then(setSystems).catch(() => {});
  }, [municipalityId]);

  const handleCheckStatus = () => {
    if (checkCode.trim()) {
      setSubmittedCode(checkCode.trim());
      setShowStatusCheck(true);
    }
  };

  const faqs = [
    { q: t("complaint.faqQ1"), a: t("complaint.faqA1") },
    { q: t("complaint.faqQ2"), a: t("complaint.faqA2") },
    { q: t("complaint.faqQ3"), a: t("complaint.faqA3") },
    { q: t("complaint.faqQ4"), a: t("complaint.faqA4") },
  ];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6">
      <h1 className="text-2xl font-bold text-gray-800 mb-2">
        {t("complaint.title")}
      </h1>
      <p className="text-gray-600 mb-8">{t("complaint.subtitle")}</p>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Main */}
        <div className="lg:col-span-2 space-y-6">
          {/* Status check */}
          <div className="bg-white border border-gray-200 rounded-xl p-5">
            <h2 className="font-semibold text-gray-800 mb-3">
              {t("complaint.checkStatus")}
            </h2>
            <div className="flex gap-2">
              <input
                type="text"
                value={checkCode}
                onChange={(e) => setCheckCode(e.target.value)}
                placeholder={t("complaint.referenceCodePlaceholder")}
                className="flex-1 border border-gray-300 rounded-lg px-4 py-2.5 text-sm
                           focus:outline-none focus:ring-2 focus:ring-accent"
                onKeyDown={(e) => {
                  if (e.key === "Enter") handleCheckStatus();
                }}
                aria-label={t("complaint.referenceCode")}
              />
              <button
                onClick={handleCheckStatus}
                className="px-4 py-2.5 bg-primary text-white text-sm font-medium rounded-lg
                           hover:bg-primary-light transition-colors whitespace-nowrap"
              >
                {t("complaint.checkButton")}
              </button>
            </div>
          </div>

          {/* Status result */}
          {showStatusCheck && submittedCode && (
            <ComplaintStatusPanel referenceCode={submittedCode} />
          )}

          {/* Complaint form */}
          <div>
            <h2 className="text-lg font-bold text-gray-800 mb-4">
              {t("complaint.title")}
            </h2>
            <ComplaintForm
              municipalityId={municipalityId}
              systems={systems}
              initialSystemId={systemId}
            />
          </div>
        </div>

        {/* Sidebar */}
        <aside className="space-y-6">
          {/* FAQ */}
          <div className="bg-white border border-gray-200 rounded-xl p-5">
            <h2 className="font-semibold text-gray-800 mb-4">
              {t("complaint.faq")}
            </h2>
            <div className="space-y-4">
              {faqs.map((faq, i) => (
                <details key={i} className="group">
                  <summary className="cursor-pointer text-sm font-medium text-gray-700 hover:text-primary list-none flex justify-between items-start gap-2">
                    <span>{faq.q}</span>
                    <svg
                      className="w-4 h-4 flex-shrink-0 mt-0.5 text-gray-400 transition-transform group-open:rotate-180"
                      fill="none"
                      stroke="currentColor"
                      viewBox="0 0 24 24"
                      aria-hidden
                    >
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                    </svg>
                  </summary>
                  <p className="mt-2 text-sm text-gray-600 leading-relaxed">
                    {faq.a}
                  </p>
                </details>
              ))}
            </div>
          </div>

          {/* Process info */}
          <div className="bg-blue-50 border border-blue-200 rounded-xl p-4">
            <h3 className="font-semibold text-blue-800 text-sm mb-3">
              Käsittelyajat
            </h3>
            <ul className="space-y-2 text-xs text-blue-700">
              <li className="flex justify-between gap-2">
                <span>{t("complaint.type_information_request")}</span>
                <span className="font-medium">14 pv</span>
              </li>
              <li className="flex justify-between gap-2">
                <span>{t("complaint.type_explanation_request")}</span>
                <span className="font-medium">21 pv</span>
              </li>
              <li className="flex justify-between gap-2">
                <span>{t("complaint.type_complaint")}</span>
                <span className="font-medium">30 pv</span>
              </li>
              <li className="flex justify-between gap-2">
                <span>{t("complaint.type_correction_request")}</span>
                <span className="font-medium">30 pv</span>
              </li>
            </ul>
          </div>

          {/* EU basis */}
          <div className="bg-gray-50 border border-gray-200 rounded-xl p-4 text-xs text-gray-600">
            <p className="font-semibold mb-1">Oikeusperusta</p>
            <p>EU tekoälyasetus (2024/1689) Art. 86 — Oikeus selitykseen</p>
            <p className="mt-1">GDPR Art. 22 — Automaattinen päätöksenteko</p>
          </div>
        </aside>
      </div>
    </div>
  );
}
