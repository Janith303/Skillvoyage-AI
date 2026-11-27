import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import Icon from "../components/Icon";
import { useI18n } from "../i18n";
import { useAuth } from "../auth";

/** One natural-language prompt starts profile discovery; no role or language picker. */
export default function RoleChoice() {
  const { t, lang } = useI18n();
  const { user, loading } = useAuth();
  const [query, setQuery] = useState(() => {
    try { return sessionStorage.getItem("skillvoyage-pending-prompt") ?? ""; } catch { return ""; }
  });
  const [sent, setSent] = useState<string | null>(null);
  const [error, setError] = useState("");
  const navigate = useNavigate();

  async function start() {
    const text = query.trim();
    if (!text || sent !== null) return;
    if (!user) {
      try { sessionStorage.setItem("skillvoyage-pending-prompt", text); } catch { /* Optional draft storage. */ }
      navigate("/signup?role=guide&next=%2F");
      return;
    }
    if (user.role === "tourist") { navigate("/profile"); return; }
    // Show the message straight away and clear the box, so the user sees what was sent.
    setSent(text);
    setQuery("");
    setError("");
    try {
      const conversation = await api.startOnboarding(text, lang);
      try { sessionStorage.removeItem("skillvoyage-pending-prompt"); } catch { /* Optional draft storage. */ }
      navigate(`/worker?conversation=${conversation.id}`);
    } catch {
      setError(t("home.error"));
      setQuery(text);
      setSent(null);
    }
  }

  const busy = sent !== null;

  return (
    <main className="landing" id="main-content">
      <div className="landing-content">
        <div className="hero-heading">
          <p className="eyebrow">{t("home.eyebrow")}</p>
          <h1 className="page-title">SkillVoyage<span>AI</span></h1>
          <p className="hero-description">{t("home.description")}</p>
        </div>

        {sent !== null && (
          <div className="home-sent" aria-live="polite">
            <article className="chat-message user">
              <div className="message-author">{t("home.you")}</div>
              <p>{sent}</p>
            </article>
            <p className="composer-hint" role="status">{t("home.busy")}</p>
          </div>
        )}

        <form className="search-panel glass-panel" aria-busy={busy} onSubmit={(event) => { event.preventDefault(); void start(); }}>
          <label className="sr-only" htmlFor="local-search">{t("home.placeholder")}</label>
          <textarea
            id="local-search"
            className="hero-search-input"
            placeholder={t("home.placeholder")}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                void start();
              }
            }}
            rows={2}
            maxLength={4000}
            disabled={busy}
          />
          <div className="search-panel-actions">
            <span className="composer-hint">{t("home.hint")}</span>
            <button type="submit" className="primary-button search-submit" disabled={!query.trim() || busy || loading} aria-label={t("home.send")}>
              <Icon name="compass" />
            </button>
          </div>
        </form>
        <p className="composer-hint language-help">{t("home.inputHelp")}</p>
        {error && <p className="inline-error" role="alert">{error}</p>}
        <p className="hero-note">{t("home.note")}</p>
      </div>
    </main>
  );
}
