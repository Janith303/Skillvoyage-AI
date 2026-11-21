import { useLayoutEffect, useState } from "react";
import type { ReactNode } from "react";
import { Link, NavLink } from "react-router-dom";
import GradientWaves from "./GradientWaves";
import Icon from "./Icon";

type Theme = "dark" | "light";

/** Shared visual shell; only the wave rendering is reused from the reference. */
export default function AppShell({ children }: { children: ReactNode }) {
  const [theme, setTheme] = useState<Theme>(() =>
    document.documentElement.dataset.theme === "light" ? "light" : "dark",
  );

  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.querySelector('meta[name="theme-color"]')?.setAttribute(
      "content", theme === "dark" ? "#0a0a0a" : "#fffaf5",
    );
    try { localStorage.setItem("skillvoyage-theme", theme); } catch { /* Storage is optional. */ }
  }, [theme]);

  return (
    <div className="app-shell">
      <div className="wave-backdrop" aria-hidden="true">
        <GradientWaves
          horizonColor={theme === "dark" ? "#1a0a00" : "#fff8ed"}
          waveColor={theme === "dark" ? "#ff5a00" : "#ffb765"}
          crestColor={theme === "dark" ? "#ffb000" : "#ffe7c2"}
          backgroundColor={theme === "dark" ? "#0a0a0a" : "#fffaf5"}
          lightMode={theme === "light"}
          quality="low"
          dpr={1.5}
        />
      </div>
      <a className="skip-link" href="#main-content">Skip to content</a>
      <header className="app-header">
        <Link to="/" className="brand-mark" aria-label="SkillVoyageAI home">
          <Icon name="compass" />
          <span>SkillVoyage<span className="brand-ai">AI</span></span>
        </Link>
        <nav className="header-actions" aria-label="Main navigation">
          <NavLink className="nav-link" to="/worker">For workers</NavLink>
          <NavLink className="nav-link" to="/tourist">Find a local</NavLink>
          <button
            type="button"
            className="icon-button theme-toggle"
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
            title={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
          >
            <Icon name={theme === "dark" ? "sun" : "moon"} />
          </button>
        </nav>
      </header>
      {children}
      <footer className="app-footer">
        <span>Local skills. Global connections.</span>
        <span>Made for Sri Lanka</span>
      </footer>
    </div>
  );
}
