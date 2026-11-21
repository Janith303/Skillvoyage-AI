import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import Icon from "../components/Icon";

/** One natural-language prompt starts profile discovery; no role or language picker. */
export default function RoleChoice() {
  const [query, setQuery] = useState("");
  const [sent, setSent] = useState<string | null>(null);
  const [error, setError] = useState("");
  const navigate = useNavigate();

  async function start() {
    const text = query.trim();
    if (!text || sent !== null) return;
    // Show the message straight away and clear the box, so the user sees what was sent.
    setSent(text);
    setQuery("");
    setError("");
    try {
      const conversation = await api.startOnboarding(text);
      navigate(`/worker?conversation=${conversation.id}`);
    } catch {
      setError("We couldn't reach your learning coach. Please try again in a moment.");
      setQuery(text);
      setSent(null);
    }
  }

  const busy = sent !== null;

  return (
    <main className="landing" id="main-content">
      <div className="landing-content">
        <div className="hero-heading">
          <p className="eyebrow">LEARN. CONNECT. GO FURTHER.</p>
          <h1 className="page-title">SkillVoyage<span>AI</span></h1>
          <p className="hero-description">Every conversation opens a new world.</p>
        </div>

        {sent !== null && (
          <div className="home-sent" aria-live="polite">
            <article className="chat-message user">
              <div className="message-author">You</div>
              <p>{sent}</p>
            </article>
            <p className="composer-hint" role="status">Getting your conversation ready…</p>
          </div>
        )}

        <form className="search-panel glass-panel" aria-busy={busy} onSubmit={(event) => { event.preventDefault(); void start(); }}>
          <label className="sr-only" htmlFor="local-search">Tell us about your work and learning goal</label>
          <textarea
            id="local-search"
            className="hero-search-input"
            placeholder="Tell me about your work and what you'd like to learn…"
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
            <span className="composer-hint">Your story. Your starting point.</span>
            <button type="submit" className="primary-button search-submit" disabled={!query.trim() || busy} aria-label="Start your learning plan">
              <Icon name="compass" />
            </button>
          </div>
        </form>
        {error && <p className="inline-error" role="alert">{error}</p>}
        <p className="hero-note">We'll get to know your experience, find your starting level, and build a learning roadmap around you.</p>
      </div>
    </main>
  );
}
