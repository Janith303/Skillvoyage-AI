import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { api, ApiError } from "../api";
import GuideCard from "../components/GuideCard";
import { LANGUAGE_LABELS, type Language, type SearchResult } from "../types";

const LANGUAGES = Object.keys(LANGUAGE_LABELS) as Language[];


/** Verified guides for one language and town. Only guides who passed the exam appear. */
export default function Search() {
  const [params, setParams] = useSearchParams();
  const language: Language = LANGUAGES.find((code) => code === params.get("language")) ?? "de";
  const town = params.get("town") ?? "";
  const [draftTown, setDraftTown] = useState(town);
  const [results, setResults] = useState<SearchResult[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true;
    setError("");
    setResults(null);
    api.search(language, town || undefined)
      .then((found) => { if (current) setResults(found); })
      .catch((reason: unknown) => {
        if (current) setError(reason instanceof ApiError ? reason.message : "Guides couldn't load. Please try again.");
      });
    return () => { current = false; };
  }, [language, town]);

  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next = new URLSearchParams({ language });
    if (draftTown.trim()) next.set("town", draftTown.trim());
    setParams(next);
  }

  return (
    <div className="stack-xl">
      <header>
        <h1 className="page-title">Verified guides</h1>
        <p className="muted">
          {LANGUAGE_LABELS[language]} speakers
          {town ? ` in ${town}` : ""}. Each guide below has passed a spoken exam.
        </p>
      </header>

      <div className="search-layout">
        <aside className="card filters" aria-label="Filters">
          <h2 className="filters-title">Language</h2>
          <div className="pills" role="radiogroup" aria-label="Language">
            {LANGUAGES.map((code) => (
              <button
                key={code}
                type="button"
                role="radio"
                aria-checked={code === language}
                className={`pill-toggle${code === language ? " is-on" : ""}`}
                onClick={() => {
                  const next = new URLSearchParams({ language: code });
                  if (town) next.set("town", town);
                  setParams(next);
                }}
              >
                {LANGUAGE_LABELS[code]}
              </button>
            ))}
          </div>
          <form onSubmit={apply} className="stack">
            <label className="field">
              <span>Town</span>
              <input value={draftTown} onChange={(event) => setDraftTown(event.target.value)} placeholder="Any town" maxLength={80} />
            </label>
            <button className="btn btn-secondary" type="submit">Apply</button>
          </form>
        </aside>

        <section aria-live="polite">
          {error && <p className="alert" role="alert">{error}</p>}
          {results === null && !error && <p className="muted" role="status">Finding guides…</p>}
          {results?.length === 0 && (
            <div className="card empty">
              <p>No verified guides match yet.</p>
              <p className="muted">Try another town, or another language.</p>
            </div>
          )}
          {results && results.length > 0 && (
            <>
              <p className="muted">{results.length} verified {results.length === 1 ? "guide" : "guides"}</p>
              <div className="grid-2">
                {results.map((guide) => <GuideCard key={guide.worker_id} guide={guide} language={language} />)}
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
