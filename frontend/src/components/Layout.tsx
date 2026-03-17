import { useState } from "react";
import { Outlet, NavLink, Link, useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";
import LanguageSwitcher from "./LanguageSwitcher";

function ShieldIcon({ className }: { className?: string }) {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.5}
      aria-hidden
    >
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M9 12.75L11.25 15 15 9.75m-3-7.036A11.959 11.959 0 013.598 6 11.99 11.99 0 003 9.749c0 5.592 3.824 10.29 9 11.623 5.176-1.332 9-6.03 9-11.622 0-1.31-.21-2.571-.598-3.751h-.152c-3.196 0-6.1-1.248-8.25-3.285z"
      />
    </svg>
  );
}

function HamburgerIcon({ open }: { open: boolean }) {
  return (
    <svg
      className="w-6 h-6"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      viewBox="0 0 24 24"
      aria-hidden
    >
      {open ? (
        <path
          strokeLinecap="round"
          strokeLinejoin="round"
          d="M6 18L18 6M6 6l12 12"
        />
      ) : (
        <path
          strokeLinecap="round"
          strokeLinejoin="round"
          d="M4 6h16M4 12h16M4 18h16"
        />
      )}
    </svg>
  );
}

export default function Layout() {
  const { t } = useTranslation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  // Close mobile menu on navigation
  const handleNavClick = () => setMobileOpen(false);

  const navItems = [
    { to: "/", label: t("nav.home"), exact: true },
    { to: "/chat", label: t("nav.chat"), exact: false },
    { to: "/registry", label: t("nav.registry"), exact: false },
    { to: "/complaint", label: t("nav.complaint"), exact: false },
    { to: "/about", label: t("nav.about"), exact: false },
  ];

  const activeClass =
    "text-white font-semibold border-b-2 border-white pb-0.5";
  const inactiveClass =
    "text-white/80 hover:text-white transition-colors font-medium";

  return (
    <div className="min-h-screen flex flex-col bg-gray-50">
      {/* Skip to content */}
      <a href="#main-content" className="skip-link">
        {t("nav.skipToContent")}
      </a>

      {/* Header */}
      <header className="bg-primary shadow-sm sticky top-0 z-40">
        <div className="max-w-7xl mx-auto px-4 sm:px-6">
          <div className="flex items-center justify-between h-16">
            {/* Logo */}
            <Link
              to="/"
              className="flex items-center gap-2.5 group"
              aria-label={t("header.title")}
            >
              <ShieldIcon className="w-8 h-8 text-white" />
              <div>
                <span className="block text-white font-bold text-lg leading-tight tracking-tight">
                  {t("header.title")}
                </span>
                <span className="hidden sm:block text-white/60 text-xs leading-none">
                  {t("header.subtitle")}
                </span>
              </div>
            </Link>

            {/* Desktop nav */}
            <nav
              className="hidden lg:flex items-center gap-6"
              aria-label="Päävalikko"
            >
              {navItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.exact}
                  className={({ isActive }) =>
                    isActive ? activeClass : inactiveClass
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </nav>

            {/* Right side: language + mobile menu */}
            <div className="flex items-center gap-3">
              <LanguageSwitcher />
              <button
                className="lg:hidden p-2 text-white hover:bg-white/10 rounded-lg transition-colors"
                onClick={() => setMobileOpen(!mobileOpen)}
                aria-expanded={mobileOpen}
                aria-controls="mobile-menu"
                aria-label={mobileOpen ? t("nav.closeMenu") : t("nav.openMenu")}
              >
                <HamburgerIcon open={mobileOpen} />
              </button>
            </div>
          </div>
        </div>

        {/* Mobile menu */}
        {mobileOpen && (
          <nav
            id="mobile-menu"
            className="lg:hidden border-t border-white/20 bg-primary-dark"
            aria-label="Mobiilinavigaatio"
          >
            <div className="max-w-7xl mx-auto px-4 py-3 space-y-1">
              {navItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.exact}
                  onClick={handleNavClick}
                  className={({ isActive }) =>
                    [
                      "block px-3 py-2 rounded-lg text-sm font-medium transition-colors",
                      isActive
                        ? "bg-white/20 text-white"
                        : "text-white/80 hover:bg-white/10 hover:text-white",
                    ].join(" ")
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </div>
          </nav>
        )}
      </header>

      {/* Breadcrumb hint for inner pages */}
      {location.pathname !== "/" && (
        <div className="bg-primary-dark py-1">
          <div className="max-w-7xl mx-auto px-4 sm:px-6">
            <p className="text-white/50 text-xs">{location.pathname}</p>
          </div>
        </div>
      )}

      {/* Main content */}
      <main id="main-content" className="flex-1" tabIndex={-1}>
        <Outlet />
      </main>

      {/* Footer */}
      <footer className="bg-primary text-white mt-auto">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-10">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-8 mb-8">
            <div>
              <div className="flex items-center gap-2 mb-3">
                <ShieldIcon className="w-6 h-6 text-white" />
                <span className="font-bold">{t("header.title")}</span>
              </div>
              <p className="text-white/60 text-sm">{t("header.subtitle")}</p>
            </div>

            <div>
              <h3 className="font-semibold text-sm mb-3 uppercase tracking-wide text-white/70">
                {t("nav.home")}
              </h3>
              <ul className="space-y-1.5">
                {navItems.slice(1).map((item) => (
                  <li key={item.to}>
                    <Link
                      to={item.to}
                      className="text-sm text-white/70 hover:text-white transition-colors"
                    >
                      {item.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <h3 className="font-semibold text-sm mb-3 uppercase tracking-wide text-white/70">
                EU AI Act
              </h3>
              <ul className="space-y-1.5 text-sm text-white/70">
                <li>Art. 13 — Avoimuus</li>
                <li>Art. 14 — Ihmisten valvonta</li>
                <li>Art. 27 — FRIA</li>
                <li>Art. 86 — Selitysoikeus</li>
              </ul>
            </div>

            <div>
              <h3 className="font-semibold text-sm mb-3 uppercase tracking-wide text-white/70">
                {t("footer.contact")}
              </h3>
              <ul className="space-y-1.5 text-sm text-white/70">
                <li>
                  <a
                    href="/about"
                    className="hover:text-white transition-colors"
                  >
                    {t("nav.about")}
                  </a>
                </li>
                <li>
                  <a href="#" className="hover:text-white transition-colors">
                    {t("footer.privacyPolicy")}
                  </a>
                </li>
                <li>
                  <a href="#" className="hover:text-white transition-colors">
                    {t("footer.accessibility")}
                  </a>
                </li>
              </ul>
            </div>
          </div>

          <div className="border-t border-white/20 pt-6 flex flex-wrap items-center justify-between gap-4 text-xs text-white/50">
            <div className="flex flex-wrap gap-4">
              <span>{t("footer.euAiAct")}</span>
              <span>{t("footer.fundedBy")}</span>
            </div>
            <div className="flex gap-4">
              <span>{t("footer.version")} 0.1.0</span>
              <a
                href="https://github.com"
                target="_blank"
                rel="noopener noreferrer"
                className="hover:text-white transition-colors"
              >
                {t("footer.openSource")}
              </a>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
