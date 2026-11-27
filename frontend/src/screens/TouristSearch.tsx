import { useEffect, useState } from "react";

import { useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import type { Language, SearchResult } from "../api/types";
import Icon from "../components/Icon";
import "./flow.css";

const LANGUAGES: Record<Language, string> = { de: "German", ru: "Russian", zh: "Chinese" };
const LEVELS: Record<number, string> = { 1: "Welcome", 2: "Helper", 3: "Guide" };

/** Keep landing searches in the URL and use the existing verified-worker API. */
export default function TouristSearch() {
  const [params, setParams] = useSearchParams();
  const rawLanguage = params.get("language");
  const language: Language = rawLanguage === "ru" || rawLanguage === "zh" ? rawLanguage : "de";
  const town = params.get("town") ?? "";
  const query = params.get("q") ?? "";
  const [results, setResults] = useState<SearchResult[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    let current = true;
    setLoading(true);
    setError(false);
    api.search(language, town || undefined)
      .then((workers) => { if (current) setResults(workers); })
      .catch(() => { if (current) setError(true); })
      .finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [language, town, retry]);

  const job = /\b(driver|host|guide|vendor)\b/i.exec(query)?.[1].toLowerCase();
  const matches = job ? results.filter((worker) => worker.job === job) : results;

  return (
    <main className="content-page" id="main-content">
      <p className="eyebrow">MEET THE PEOPLE BEHIND THE PLACES</p>
      <h1>Find a local who speaks your language</h1>
      <p>{query ? `Your search: “${query}”` : "A shared language is the start of a better journey."}</p>
      <form className="search-filters glass-panel" onSubmit={(event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        const next = new URLSearchParams({ language: String(data.get("language")) });
        const nextTown = String(data.get("town") ?? "").trim();
        if (nextTown) next.set("town", nextTown);
        setParams(next);
      }}>
        <label className="filter-field">Language
          <select name="language" defaultValue={language} key={language}>
            {Object.entries(LANGUAGES).map(([code, label]) => <option value={code} key={code}>{label}</option>)}
          </select>
        </label>
        <label className="filter-field">Town
          <input name="town" defaultValue={town} key={town} placeholder="Any town" maxLength={80} />
        </label>
        <button className="primary-button" type="submit"><Icon name="search" />Search locals</button>
      </form>
      <div className="result-heading">
        <h2>{LANGUAGES[language]}-speaking locals{town ? ` in ${town}` : ""}</h2>
        {!loading && !error && <span>{matches.length} {matches.length === 1 ? "match" : "matches"}</span>}
      </div>
      {loading ? <div className="search-state glass-panel" role="status"><p>Finding verified locals…</p></div>
        : error ? <div className="search-state glass-panel" role="alert"><p>We couldn’t load locals right now. Please try again.</p><button type="button" onClick={() => setRetry((value) => value + 1)}>Try again</button></div>
        : matches.length === 0 ? <div className="search-state glass-panel" role="status"><p>No verified locals match this search yet.</p><p>Try another town or language.</p></div>
        : <div className="result-grid">
          {matches.map((worker) => <article className="worker-card glass-panel" key={worker.worker_id}>
            <div className="worker-card-top">
              <div className="worker-avatar" aria-hidden="true">{worker.name.charAt(0)}</div>
              <div><h3>{worker.name}</h3><p className="worker-meta">{worker.job_description || worker.job} · {worker.town}</p></div>
            </div>
            <p className="verified-badge"><Icon name="shield" />{LANGUAGES[language]} · Level {worker.verified_level} {LEVELS[worker.verified_level]}</p>
            {worker.strengths.length > 0 && <><p className="strengths">{worker.strengths.join(" · ")}</p><p className="strengths-label">Strengths: {worker.strengths_status === "confirmed" ? "confirmed" : "self-described"}</p></>}
          </article>)}
        </div>}
    </main>
  );
}
