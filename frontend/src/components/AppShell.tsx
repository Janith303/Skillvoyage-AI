import { useLayoutEffect, useState } from "react";
import type { ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { useI18n } from "../i18n";
import GradientWaves from "./GradientWaves";
import Icon from "./Icon";
import { useAuth } from "../auth";

type Theme = "dark" | "light";

/** Shared visual shell; only the wave rendering is reused from the reference. */
export default function AppShell({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  const isHome = useLocation().pathname === "/";
  const { lang, setLang, t } = useI18n();
  const [theme, setTheme] = useState<Theme>(() =>
    document.documentElement.dataset.theme === "light" ? "light" : "dark",
  );

  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.querySelector('meta[name="theme-color"]')?.setAttribute(
      "content", theme === "dark" ? "#060d1b" : "#f5f8ff",
    );
    try { localStorage.setItem("skillvoyage-theme", theme); } catch { /* Storage is optional. */ }
  }, [theme]);

  return (
    <div className="app-shell">
      <div className="wave-backdrop" aria-hidden="true">
        <GradientWaves
          key={theme}
          horizonColor={theme === "dark" ? "#07152f" : "#dbe8ff"}
          waveColor={theme === "dark" ? "#1764de" : "#77a7f3"}
          crestColor={theme === "dark" ? "#68d7ff" : "#bddfff"}
          backgroundColor={theme === "dark" ? "#060d1b" : "#f5f8ff"}
          lightMode={theme === "light"}
          grain={theme === "dark" ? 0.2 : 0.04}
          quality="low"
          dpr={1}
          paused={!isHome}
          intro={isHome}
          mouseInteraction={isHome}
          swellOnClick={isHome}
        />
      </div>
      <a className="skip-link" href="#main-content">{t("shell.skip")}</a>
      <header className="app-header">
        <Link to="/" className="brand-mark" aria-label="SkillVoyageAI home">
          <Icon name="compass" />
          <span>SkillVoyage<span className="brand-ai">AI</span></span>
        </Link>
        <div className="header-actions">
          {!loading && (user ? <Link className="pill-link" to="/profile">{user.name.split(" ")[0]} · My profile</Link> : <><Link className="pill-link" to="/login">Sign in</Link><Link className="pill-link" to="/signup">Create account</Link></>)}
          <button
            type="button"
            className="icon-button lang-toggle"
            onClick={() => setLang(lang === "en" ? "si" : "en")}
            aria-label={t("lang.switchTo")}
            title={t("lang.switchTo")}
          >
            {lang === "en" ? t("lang.button") : "EN"}
          </button>
          <button
            type="button"
            className="icon-button theme-toggle"
            onClick={() => {
              const next = theme === "dark" ? "light" : "dark";
              document.documentElement.dataset.theme = next;
              setTheme(next);
            }}
            aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
            title={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
          >
            <Icon name={theme === "dark" ? "sun" : "moon"} />
          </button>
        </div>
      </header>
      {children}
      <footer className="app-footer">
        <span>{t("shell.footer1")}</span>
        <span>{t("shell.footer2")}</span>
      </footer>
    </div>
  );
}
