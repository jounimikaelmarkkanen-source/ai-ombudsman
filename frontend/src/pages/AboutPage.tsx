import { useTranslation } from "react-i18next";

function ArticleCard({
  article,
  title,
  text,
}: {
  article: string;
  title: string;
  text: string;
}) {
  return (
    <div className="bg-white border border-gray-200 rounded-xl p-5 flex gap-4">
      <div className="flex-shrink-0">
        <span
          className="inline-flex items-center justify-center w-20 h-8 rounded
                     bg-primary text-white text-xs font-bold font-mono"
        >
          {article}
        </span>
      </div>
      <div>
        <h3 className="font-semibold text-gray-800 mb-1">{title}</h3>
        <p className="text-sm text-gray-600 leading-relaxed">{text}</p>
      </div>
    </div>
  );
}

function TimelineItem({
  date,
  description,
  highlight,
}: {
  date: string;
  description: string;
  highlight?: boolean;
}) {
  return (
    <div className="flex gap-4">
      <div className="flex flex-col items-center">
        <div
          className={[
            "w-3 h-3 rounded-full flex-shrink-0 mt-1",
            highlight ? "bg-warning" : "bg-primary",
          ].join(" ")}
          aria-hidden
        />
        <div className="w-px flex-1 bg-gray-200 mt-1" aria-hidden />
      </div>
      <div className="pb-6">
        <p
          className={[
            "text-sm font-bold font-mono",
            highlight ? "text-warning" : "text-primary",
          ].join(" ")}
        >
          {date}
        </p>
        <p className="text-sm text-gray-700 mt-0.5">{description}</p>
      </div>
    </div>
  );
}

export default function AboutPage() {
  const { t } = useTranslation();

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 py-8 space-y-10">
      {/* Title */}
      <div>
        <h1 className="text-3xl font-extrabold text-primary mb-3">
          {t("about.title")}
        </h1>
        <p className="text-gray-600 text-lg leading-relaxed">
          {t("about.whatText")}
        </p>
      </div>

      {/* EU AI Act */}
      <section aria-labelledby="euaiact-heading">
        <h2 id="euaiact-heading" className="text-xl font-bold text-gray-800 mb-2">
          {t("about.euAiActTitle")}
        </h2>
        <p className="text-gray-600 mb-5">{t("about.euAiActText")}</p>
        <div className="space-y-3">
          <ArticleCard
            article="Art. 13"
            title={t("about.art13Title").replace("Art. 13 — ", "")}
            text={t("about.art13Text")}
          />
          <ArticleCard
            article="Art. 14"
            title={t("about.art14Title").replace("Art. 14 — ", "")}
            text={t("about.art14Text")}
          />
          <ArticleCard
            article="Art. 27"
            title="FRIA — Perusoikeusvaikutusarviointi"
            text={t("about.art27Text")}
          />
          <ArticleCard
            article="Art. 49"
            title={t("about.art49Title").replace("Art. 49 — ", "")}
            text={t("about.art49Text")}
          />
          <ArticleCard
            article="Art. 50"
            title={t("about.art50Title").replace("Art. 50 — ", "")}
            text={t("about.art50Text")}
          />
          <ArticleCard
            article="Art. 86"
            title={t("about.art86Title").replace("Art. 86 — ", "")}
            text={t("about.art86Text")}
          />
        </div>
      </section>

      {/* Your rights */}
      <section aria-labelledby="rights-heading">
        <h2 id="rights-heading" className="text-xl font-bold text-gray-800 mb-4">
          {t("about.rightsTitle")}
        </h2>
        <div className="bg-white border border-gray-200 rounded-xl overflow-hidden">
          {[
            t("about.right1"),
            t("about.right2"),
            t("about.right3"),
            t("about.right4"),
            t("about.right5"),
          ].map((right, i) => (
            <div
              key={i}
              className="flex items-start gap-3 px-5 py-4 border-b border-gray-100 last:border-0"
            >
              <span
                className="flex-shrink-0 w-6 h-6 rounded-full bg-success/10 text-success
                           flex items-center justify-center text-xs font-bold"
                aria-hidden
              >
                {i + 1}
              </span>
              <p className="text-sm text-gray-700">{right}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Timeline */}
      <section aria-labelledby="timeline-heading">
        <h2 id="timeline-heading" className="text-xl font-bold text-gray-800 mb-5">
          {t("about.timelineTitle")}
        </h2>
        <div className="bg-white border border-gray-200 rounded-xl p-6">
          <TimelineItem
            date="1.8.2024"
            description={t("about.timeline1")}
          />
          <TimelineItem
            date="2.2.2025"
            description={t("about.timeline2")}
          />
          <TimelineItem
            date="2.8.2026"
            description={t("about.timeline3")}
            highlight
          />
          <TimelineItem
            date="2.8.2027"
            description={t("about.timeline4")}
          />
        </div>
        <p className="text-xs text-gray-500 mt-2">
          Korostettu: Lähestyvä kriittinen deadline (Art. 27 FRIA pakollinen)
        </p>
      </section>

      {/* How municipalities use it */}
      <section aria-labelledby="how-heading">
        <h2 id="how-heading" className="text-xl font-bold text-gray-800 mb-3">
          {t("about.howTitle")}
        </h2>
        <p className="text-gray-600">{t("about.howText")}</p>
      </section>

      {/* Open source */}
      <section
        aria-labelledby="oss-heading"
        className="bg-gray-50 border border-gray-200 rounded-xl p-6"
      >
        <h2 id="oss-heading" className="text-lg font-bold text-gray-800 mb-2">
          {t("about.openSourceTitle")}
        </h2>
        <p className="text-sm text-gray-600 mb-3">{t("about.openSourceText")}</p>
        <a
          href="https://github.com"
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-2 text-sm text-accent font-medium hover:underline"
        >
          <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 24 24" aria-hidden>
            <path fillRule="evenodd" clipRule="evenodd" d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.531 1.032 1.531 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z" />
          </svg>
          GitHub — ai-ombudsman
        </a>
      </section>

      {/* Official links */}
      <section aria-labelledby="links-heading">
        <h2 id="links-heading" className="text-xl font-bold text-gray-800 mb-4">
          {t("about.linksTitle")}
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {[
            {
              label: t("about.link1"),
              href: "https://eur-lex.europa.eu/legal-content/FI/TXT/?uri=CELEX:32024R1689",
            },
            {
              label: t("about.link2"),
              href: "https://www.traficom.fi/fi/tekoaly",
            },
            {
              label: t("about.link3"),
              href: "https://tietosuoja.fi/",
            },
            {
              label: t("about.link4"),
              href: "https://www.tampere.fi/",
            },
          ].map((link, i) => (
            <a
              key={i}
              href={link.href}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-2 px-4 py-3 bg-white border border-gray-200 rounded-lg
                         text-sm text-gray-700 hover:border-accent hover:text-accent transition-colors"
            >
              <svg className="w-4 h-4 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden>
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
              </svg>
              {link.label}
            </a>
          ))}
        </div>
      </section>
    </div>
  );
}
