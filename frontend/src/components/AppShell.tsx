import { useLayoutEffect, useState } from "react";
import type { ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import GradientWaves from "./GradientWaves";
import Icon from "./Icon";

type Theme = "dark" | "light";

/** Shared visual shell; only the wave rendering is reused from the reference. */
export default function AppShell({ children }: { children: ReactNode }) {
  const isHome = useLocation().pathname === "/";
  const [theme, setTheme] = useState<Theme>(() =>
    document.documentElement.dataset.theme === "light" ? "light" : "dark",
  );

  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.querySelector('meta[name="theme-color"]')?.setAttribute(
      "content", theme === "dark" ? "#0a0a0a" : "#f7f8fb",
    );
    try { localStorage.setItem("skillvoyage-theme", theme); } catch { /* Storage is optional. */ }
  }, [theme]);

  return (
    <div className="app-shell">
      <div className="wave-backdrop" aria-hidden="true">
        <GradientWaves
          key={theme}
          horizonColor={theme === "dark" ? "#1a0a00" : "#eee3d8"}
          waveColor={theme === "dark" ? "#ff5a00" : "#df6c19"}
          crestColor={theme === "dark" ? "#ffb000" : "#ffc37f"}
          backgroundColor={theme === "dark" ? "#0a0a0a" : "#f7f8fb"}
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
      <a className="skip-link" href="#main-content">Skip to content</a>
      <header className="app-header">
        <Link to="/" className="brand-mark" aria-label="SkillVoyageAI home">
          <Icon name="compass" />
          <span>SkillVoyage<span className="brand-ai">AI</span></span>
        </Link>
        <div className="header-actions">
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
        <span>Local skills. Global connections.</span>
        <span>Made for Sri Lanka</span>
      </footer>
    </div>
  );
}
