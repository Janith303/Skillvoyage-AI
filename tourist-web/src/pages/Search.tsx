import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../api";
import { LANGUAGE_LABELS, type Language, type SearchResult } from "../types";

const LEVELS: Record<number, string> = { 1: "Welcome", 2: "Helper", 3: "Guide" };

/** Find verified local guides by language and town. Only verified (badge-holding) guides appear. */
export default function Search() {
  const [language, setLanguage] = useState<Language>("de");
  const [town, setTown] = useState("");
  const [applied, setApplied] = useState("");
  const [results, setResults] = useState<SearchResult[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true;
    setError("");
    api.search(language, applied || undefined)
      .then((found) => { if (current) setResults(found); })
      .catch((reason: unknown) => {
        if (current) setError(reason instanceof ApiError ? reason.message : "Guides couldn't load. Please try again.");
      });
    return () => { current = false; };
  }, [language, applied]);

  return (
    <section>
      <h1>Find a verified local guide</h1>
      <p className="muted">Every guide here has passed a spoken exam in the language. Strengths marked self-described are not yet confirmed by reviews.</p>
      <form className="filters" onSubmit={(event) => { event.preventDefault(); setApplied(town.trim()); }}>
        <label>Language
          <select value={language} onChange={(event) => setLanguage(event.target.value as Language)}>
            {(Object.keys(LANGUAGE_LABELS) as Language[]).map((code) => (
              <option key={code} value={code}>{LANGUAGE_LABELS[code]}</option>
            ))}
          </select>
        </label>
        <label>Town
          <input value={town} onChange={(event) => setTown(event.target.value)} placeholder="Any town" maxLength={80} />
        </label>
        <button type="submit">Search</button>
      </form>

      {error && <p className="error" role="alert">{error}</p>}
      {results === null && !error && <p className="muted" role="status">Finding guides…</p>}
      {results?.length === 0 && <p className="muted">No verified guides match yet. Try another town or language.</p>}
      <ul className="cards">
        {results?.map((guide) => (
          <li key={guide.worker_id} className="card">
            <h2><Link to={`/guides/${guide.worker_id}?language=${language}`}>{guide.name}</Link></h2>
            <p className="muted">{guide.job} · {guide.town}</p>
            <p>{LANGUAGE_LABELS[language]} · Level {guide.verified_level} {LEVELS[guide.verified_level]}</p>
            {guide.strengths.length > 0 && (
              <p className="muted">{guide.strengths.join(" · ")} ({guide.strengths_status})</p>
            )}
            <Link className="button-link" to={`/guides/${guide.worker_id}?language=${language}`}>View and request a trip</Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
