import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";

function ActionCard({
  title,
  description,
  buttonLabel,
  to,
  icon,
  colorClass,
}: {
  title: string;
  description: string;
  buttonLabel: string;
  to: string;
  icon: React.ReactNode;
  colorClass: string;
}) {
  return (
    <article className="bg-white rounded-xl border border-gray-200 p-6 flex flex-col shadow-sm hover:shadow-md transition-all hover:-translate-y-0.5">
      <div
        className={["w-12 h-12 rounded-xl flex items-center justify-center mb-4", colorClass].join(" ")}
        aria-hidden
      >
        {icon}
      </div>
      <h2 className="text-lg font-bold text-gray-800 mb-2">{title}</h2>
      <p className="text-sm text-gray-600 flex-1 mb-5">{description}</p>
      <Link
        to={to}
        className="inline-flex items-center justify-center px-5 py-2.5 rounded-lg
                   bg-primary text-white text-sm font-medium
                   hover:bg-primary-light transition-colors"
      >
        {buttonLabel}
      </Link>
    </article>
  );
}

function HowStep({
  number,
  title,
  text,
}: {
  number: number;
  title: string;
  text: string;
}) {
  return (
    <div className="flex gap-4">
      <div className="flex-shrink-0 w-8 h-8 rounded-full bg-primary text-white flex items-center justify-center text-sm font-bold" aria-hidden>
        {number}
      </div>
      <div>
        <h3 className="font-semibold text-gray-800 mb-1">{title}</h3>
        <p className="text-sm text-gray-600">{text}</p>
      </div>
    </div>
  );
}

function ArticleRef({
  article,
  title,
  description,
}: {
  article: string;
  title: string;
  description: string;
}) {
  return (
    <div className="flex gap-3">
      <div className="flex-shrink-0">
        <span className="inline-flex items-center justify-center w-16 h-7 rounded text-xs font-bold bg-primary text-white font-mono">
          {article}
        </span>
      </div>
      <div>
        <p className="text-sm font-semibold text-gray-800">{title}</p>
        <p className="text-sm text-gray-600">{description}</p>
      </div>
    </div>
  );
}

export default function HomePage() {
  const { t } = useTranslation();

  return (
    <div>
      {/* Hero */}
      <section className="bg-primary text-white py-16 px-4">
        <div className="max-w-4xl mx-auto text-center">
          <h1 className="text-3xl sm:text-4xl font-extrabold mb-4 leading-tight">
            {t("home.heroTitle")}
          </h1>
          <p className="text-lg sm:text-xl text-white/80 max-w-2xl mx-auto">
            {t("home.heroSubtitle")}
          </p>
          <div className="mt-8 flex flex-wrap justify-center gap-3">
            <Link
              to="/registry"
              className="px-6 py-3 bg-white text-primary font-semibold rounded-lg
                         hover:bg-gray-100 transition-colors text-sm"
            >
              {t("home.registryButton")}
            </Link>
            <Link
              to="/about"
              className="px-6 py-3 bg-white/10 text-white font-semibold rounded-lg
                         hover:bg-white/20 transition-colors text-sm border border-white/20"
            >
              {t("about.title")}
            </Link>
          </div>
        </div>
      </section>

      {/* Stats bar */}
      <section aria-label={t("home.statsTitle")} className="bg-primary-dark text-white py-4 px-4">
        <div className="max-w-4xl mx-auto flex flex-wrap justify-center gap-8">
          <div className="text-center">
            <span className="block text-2xl font-extrabold">12</span>
            <span className="text-sm text-white/70">{t("home.statsSystems")}</span>
          </div>
          <div className="w-px bg-white/20 self-stretch hidden sm:block" aria-hidden />
          <div className="text-center">
            <span className="block text-2xl font-extrabold">5</span>
            <span className="text-sm text-white/70">{t("home.statsFria")}</span>
          </div>
          <div className="w-px bg-white/20 self-stretch hidden sm:block" aria-hidden />
          <div className="text-center">
            <span className="block text-2xl font-extrabold">3</span>
            <span className="text-sm text-white/70">{t("home.statsLanguages")}</span>
          </div>
        </div>
      </section>

      {/* Action cards */}
      <section
        className="max-w-7xl mx-auto px-4 sm:px-6 py-12"
        aria-labelledby="actions-heading"
      >
        <h2 id="actions-heading" className="sr-only">
          Pääominaisuudet
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-6">
          <ActionCard
            title={t("home.askTitle")}
            description={t("home.askDescription")}
            buttonLabel={t("home.askButton")}
            to="/chat"
            icon={
              <svg className="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" />
              </svg>
            }
            colorClass="bg-primary"
          />
          <ActionCard
            title={t("home.registryTitle")}
            description={t("home.registryDescription")}
            buttonLabel={t("home.registryButton")}
            to="/registry"
            icon={
              <svg className="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
              </svg>
            }
            colorClass="bg-accent"
          />
          <ActionCard
            title={t("home.complaintTitle")}
            description={t("home.complaintDescription")}
            buttonLabel={t("home.complaintButton")}
            to="/complaint"
            icon={
              <svg className="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
              </svg>
            }
            colorClass="bg-success"
          />
        </div>
      </section>

      {/* How it works */}
      <section className="bg-gray-50 py-12 px-4" aria-labelledby="how-heading">
        <div className="max-w-4xl mx-auto">
          <h2 id="how-heading" className="text-2xl font-bold text-gray-800 mb-8 text-center">
            {t("home.howTitle")}
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-8">
            <HowStep number={1} title={t("home.howStep1Title")} text={t("home.howStep1Text")} />
            <HowStep number={2} title={t("home.howStep2Title")} text={t("home.howStep2Text")} />
            <HowStep number={3} title={t("home.howStep3Title")} text={t("home.howStep3Text")} />
          </div>
        </div>
      </section>

      {/* EU AI Act info */}
      <section className="max-w-4xl mx-auto px-4 sm:px-6 py-12">
        <div className="bg-white rounded-xl border border-gray-200 p-6">
          <h2 className="font-semibold text-gray-800 mb-4 text-lg">
            EU tekoälyasetus — keskeisiä artikloja kansalaisille
          </h2>
          <div className="space-y-4">
            <ArticleRef
              article="Art. 13"
              title={t("about.art13Title").replace("Art. 13 — ", "")}
              description={t("about.art13Text")}
            />
            <ArticleRef
              article="Art. 14"
              title={t("about.art14Title").replace("Art. 14 — ", "")}
              description={t("about.art14Text")}
            />
            <ArticleRef
              article="Art. 27"
              title="FRIA"
              description={t("about.art27Text")}
            />
            <ArticleRef
              article="Art. 86"
              title={t("about.art86Title").replace("Art. 86 — ", "")}
              description={t("about.art86Text")}
            />
          </div>
          <div className="mt-4 pt-4 border-t border-gray-100">
            <Link to="/about" className="text-sm text-accent font-medium hover:underline">
              {t("about.title")} &rarr;
            </Link>
          </div>
        </div>
      </section>

      {/* Trust section */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 pb-12">
        <div className="bg-primary-dark rounded-xl p-6 sm:p-8 text-white">
          <h2 className="text-xl font-bold mb-2">{t("home.trustTitle")}</h2>
          <p className="text-white/70 max-w-2xl">{t("home.trustText")}</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <div className="bg-white/10 rounded-lg px-4 py-2 text-sm font-medium">
              EU AI Act 2024/1689
            </div>
            <div className="bg-white/10 rounded-lg px-4 py-2 text-sm font-medium">
              Tampereen kaupunki
            </div>
            <div className="bg-white/10 rounded-lg px-4 py-2 text-sm font-medium">
              AIRA Project
            </div>
            <div className="bg-white/10 rounded-lg px-4 py-2 text-sm font-medium">
              EuGenAI
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
