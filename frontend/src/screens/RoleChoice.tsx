import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import Icon from "../components/Icon";

const SUGGESTIONS = ["A German-speaking driver in Kandy", "A homestay host in Ella", "A local guide in Galle"];

/** Search-first entry adapted from the reference, with SkillVoyage destinations. */
export default function RoleChoice() {
  const [query, setQuery] = useState("");
  const [language, setLanguage] = useState("de");
  const input = useRef<HTMLTextAreaElement>(null);
  const navigate = useNavigate();

  function search() {
    if (!query.trim()) return;
    const params = new URLSearchParams({ q: query.trim(), language });
    const town = ["Kandy", "Ella", "Galle", "Colombo"].find((name) =>
      new RegExp(`\\b${name}\\b`, "i").test(query),
    );
    if (town) params.set("town", town);
    if (/\b(russian|russisch)\b/i.test(query)) params.set("language", "ru");
    if (/\b(chinese|mandarin)\b/i.test(query)) params.set("language", "zh");
    if (/\b(german|deutsch)\b/i.test(query)) params.set("language", "de");
    navigate(`/tourist?${params.toString()}`);
  }

  return (
    <main className="landing" id="main-content">
      <div className="landing-content">
        <div className="hero-heading">
          <p className="eyebrow">LEARN. CONNECT. GO FURTHER.</p>
          <h1 className="page-title">SkillVoyage<span>AI</span></h1>
          <p className="hero-description">Every conversation opens a new world.</p>
        </div>
        <form className="search-panel glass-panel" role="search" onSubmit={(event) => { event.preventDefault(); search(); }}>
          <label className="sr-only" htmlFor="local-search">Who would you like to connect with?</label>
          <textarea
            ref={input}
            id="local-search"
            className="hero-search-input"
            placeholder="Find a local who speaks your language…"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                search();
              }
            }}
            rows={2}
            maxLength={300}
          />
          <div className="search-panel-actions">
            <label className="language-control">
              <Icon name="language" />
              <span className="sr-only">Preferred language</span>
              <select value={language} onChange={(event) => setLanguage(event.target.value)}>
                <option value="de">German</option>
                <option value="ru">Russian</option>
                <option value="zh">Chinese</option>
              </select>
            </label>
            <button type="submit" className="primary-button search-submit" disabled={!query.trim()} aria-label="Search for verified locals">
              <Icon name="search" />
            </button>
          </div>
        </form>
        <div className="suggestions" aria-label="Search suggestions">
          <span className="suggestions-label">Try asking</span>
          {SUGGESTIONS.map((suggestion) => (
            <button key={suggestion} type="button" onClick={() => { setQuery(suggestion); input.current?.focus(); }}>{suggestion}</button>
          ))}
        </div>
        <div className="entry-actions">
          <Link className="pill-link" to="/worker"><Icon name="book" />Learn a language</Link>
          <Link className="pill-link" to="/tourist"><Icon name="compass" />Explore verified locals</Link>
        </div>
        <p className="hero-note">Turn your language skills into opportunities. Discover Sri Lanka through its people.</p>
      </div>
    </main>
  );
}
