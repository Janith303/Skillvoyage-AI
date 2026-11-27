import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { api, ApiError } from "../api";
import GuideCard from "../components/GuideCard";
import { LANGUAGE_LABELS, type Language, type SearchResult } from "../types";

const LANGUAGES = Object.keys(LANGUAGE_LABELS) as Language[];
const JOB_TYPE_LABELS: Record<string, string> = {
  driver: "Driver",
  guide: "Guide",
  host: "Host",
  other: "Other",
  restaurant: "Restaurant",
  vendor: "Vendor",
};

type SortOption = "match" | "name" | "location";

function jobTypeLabel(job: string) {
  return JOB_TYPE_LABELS[job.toLowerCase()] ?? job.replace(/[_-]/g, " ");
}

/** Search verified local guides while keeping the URL as the source of truth for filters. */
export default function Search() {
  const [params, setParams] = useSearchParams();
  const language: Language = LANGUAGES.find((code) => code === params.get("language")) ?? "de";
  const town = params.get("town") ?? "";
  const [draftLanguage, setDraftLanguage] = useState(language);
  const [draftTown, setDraftTown] = useState(town);
  const [availableGuides, setAvailableGuides] = useState<SearchResult[] | null>(null);
  const [results, setResults] = useState<SearchResult[] | null>(null);
  const [error, setError] = useState("");
  const [selectedJobTypes, setSelectedJobTypes] = useState<string[]>([]);
  const [sortBy, setSortBy] = useState<SortOption>("match");
  const [filtersOpen, setFiltersOpen] = useState(true);
  const [verifiedOnly, setVerifiedOnly] = useState(true);

  useEffect(() => {
    setDraftLanguage(language);
    setDraftTown(town);
  }, [language, town]);

  useEffect(() => {
    let current = true;
    setError("");
    setAvailableGuides(null);
    setResults(null);

    const allGuidesRequest = api.search(language, undefined, verifiedOnly);
    const matchingGuidesRequest = town ? api.search(language, town, verifiedOnly) : allGuidesRequest;
    Promise.all([allGuidesRequest, matchingGuidesRequest])
      .then(([allGuides, matchingGuides]) => {
        if (current) {
          setAvailableGuides(allGuides);
          setResults(matchingGuides);
        }
      })
      .catch((reason: unknown) => {
        if (current) {
          setError(reason instanceof ApiError ? reason.message : "Guides couldn't load. Please try again.");
        }
      });

    return () => {
      current = false;
    };
  }, [language, town, verifiedOnly]);

  const townOptions = Array.from(
    new Set((availableGuides ?? []).map((guide) => guide.town.trim()).filter(Boolean)),
  ).sort((left, right) => left.localeCompare(right));
  const jobTypes = Array.from(new Set((availableGuides ?? []).map((guide) => guide.job))).sort(
    (left, right) => jobTypeLabel(left).localeCompare(jobTypeLabel(right)),
  );
  const filteredResults = (results ?? []).filter(
    (guide) => selectedJobTypes.length === 0 || selectedJobTypes.includes(guide.job),
  );
  const visibleResults = [...filteredResults];

  if (sortBy === "name") {
    visibleResults.sort((left, right) => left.name.localeCompare(right.name));
  } else if (sortBy === "location") {
    visibleResults.sort(
      (left, right) => left.town.localeCompare(right.town) || left.name.localeCompare(right.name),
    );
  }

  function applySearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next = new URLSearchParams({ language: draftLanguage });
    if (draftTown.trim()) next.set("town", draftTown.trim());
    setParams(next);
  }

  function selectLanguage(nextLanguage: Language) {
    const next = new URLSearchParams({ language: nextLanguage });
    if (town) next.set("town", town);
    setParams(next);
  }

  function selectTown(nextTown: string) {
    const next = new URLSearchParams({ language });
    if (nextTown) next.set("town", nextTown);
    setParams(next);
    setDraftTown(nextTown);
  }

  function toggleJobType(job: string) {
    setSelectedJobTypes((selected) =>
      selected.includes(job) ? selected.filter((item) => item !== job) : [...selected, job],
    );
  }

  function clearFilters() {
    setSelectedJobTypes([]);
    setSortBy("match");
    setVerifiedOnly(true);
    setDraftLanguage("de");
    setDraftTown("");
    setParams(new URLSearchParams({ language: "de" }));
  }

  function openAssistant() {
    window.dispatchEvent(new Event("lanka-assistant-open"));
  }

  return (
    <div className="search-page">
      <section className="search-hero" aria-labelledby="search-title">
        <div className="search-hero-content">
          <h1 id="search-title">Find a local guide</h1>
          <p>
            Connect with trusted local guides in Sri Lanka. Choose your language and town to find
            the perfect guide for your trip.
          </p>
        </div>
      </section>

      <form className="search-query-panel" onSubmit={applySearch} role="search" aria-label="Search guides">
        <label className="search-query-field">
          <span>Language</span>
          <span className="search-query-control">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <circle cx="12" cy="12" r="9" />
              <path d="M3 12h18M12 3a14 14 0 0 1 0 18m0-18a14 14 0 0 0 0 18" />
            </svg>
            <select
              value={draftLanguage}
              onChange={(event) => setDraftLanguage(event.target.value as Language)}
            >
              {LANGUAGES.map((code) => (
                <option key={code} value={code}>{LANGUAGE_LABELS[code]}</option>
              ))}
            </select>
          </span>
        </label>

        <label className="search-query-field">
          <span>Town</span>
          <span className="search-query-control">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z" />
              <circle cx="12" cy="10" r="2.5" />
            </svg>
            <input
              value={draftTown}
              onChange={(event) => setDraftTown(event.target.value)}
              placeholder="Any town"
              list="search-town-options"
              maxLength={80}
            />
            <datalist id="search-town-options">
              {townOptions.map((option) => <option key={option} value={option} />)}
            </datalist>
          </span>
        </label>

        <button className="btn btn-primary search-submit" type="submit">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <circle cx="10.8" cy="10.8" r="6.8" />
            <path d="m16 16 4.5 4.5" />
          </svg>
          Search guides
        </button>
      </form>

      <div className="search-layout">
        <aside className="card search-filter-card" aria-label="Filter guides">
          <button
            className="search-filter-toggle"
            type="button"
            aria-expanded={filtersOpen}
            onClick={() => setFiltersOpen((open) => !open)}
          >
            <span className="search-filter-title">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M4 6h16M7 12h10m-7 6h4" />
              </svg>
              Filter guides
            </span>
            <svg className="search-chevron" viewBox="0 0 24 24" aria-hidden="true">
              <path d="m6 9 6 6 6-6" />
            </svg>
          </button>

          {filtersOpen && (
            <div className="search-filter-content">
              <label className="search-job-option verified-filter"><input type="checkbox" checked={verifiedOnly} onChange={event => setVerifiedOnly(event.target.checked)} /><span>Verified guides only</span></label>
              <fieldset className="search-filter-group">
                <legend>Languages</legend>
                <div className="search-language-options" role="radiogroup" aria-label="Languages">
                  {LANGUAGES.map((code) => (
                    <button
                      key={code}
                      type="button"
                      role="radio"
                      aria-checked={code === language}
                      className={`search-language-option${code === language ? " is-active" : ""}`}
                      onClick={() => selectLanguage(code)}
                    >
                      {LANGUAGE_LABELS[code]}
                    </button>
                  ))}
                </div>
              </fieldset>

              <label className="search-filter-group">
                <span>Town</span>
                <select value={town} onChange={(event) => selectTown(event.target.value)}>
                  <option value="">Any town</option>
                  {townOptions.map((option) => (
                    <option key={option} value={option}>{option}</option>
                  ))}
                </select>
              </label>

              {jobTypes.length > 0 && (
                <fieldset className="search-filter-group">
                  <legend>Guide type</legend>
                  <div className="search-job-options">
                    {jobTypes.map((job) => (
                      <label key={job} className="search-job-option">
                        <input
                          type="checkbox"
                          checked={selectedJobTypes.includes(job)}
                          onChange={() => toggleJobType(job)}
                        />
                        <span>{jobTypeLabel(job)}</span>
                      </label>
                    ))}
                  </div>
                </fieldset>
              )}

              <button className="search-clear-filters" type="button" onClick={clearFilters}>
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M4 7v5h5M5.5 16a7.5 7.5 0 1 0 .3-8.8L4 12" />
                </svg>
                Clear filters
              </button>
            </div>
          )}
        </aside>

        <section className="search-results" aria-live="polite">
          <div className="search-results-toolbar">
            <div>
              <h2 className="search-results-title">
                {results
                  ? `${visibleResults.length} ${visibleResults.length === 1 ? "guide" : "guides"} found`
                  : "Matching guides"}
              </h2>
              {results && results.length > 0 && (
                <p className="search-results-caption">
                  {LANGUAGE_LABELS[language]} speakers{town ? ` in ${town}` : ""}
                </p>
              )}
            </div>
            <label className="search-sort">
              <span>Sort by</span>
              <select value={sortBy} onChange={(event) => setSortBy(event.target.value as SortOption)}>
                <option value="match">Best match</option>
                <option value="name">Name</option>
                <option value="location">Location</option>
              </select>
            </label>
          </div>

          {error && <p className="alert" role="alert">{error}</p>}
          {results === null && !error && (
            <p className="muted" role="status">Finding guides…</p>
          )}
          {results?.length === 0 && (
            <div className="card empty search-empty">
              <p>No verified guides match yet.</p>
              <p className="muted">Try another town, or another language.</p>
            </div>
          )}
          {results && results.length > 0 && visibleResults.length === 0 && (
            <div className="card empty search-empty">
              <p>No guides match the selected guide types.</p>
              <p className="muted">Clear the guide type filters to see available guides.</p>
            </div>
          )}
          {results && visibleResults.length > 0 && (
            <div className="search-results-grid">
              {visibleResults.map((guide) => (
                <GuideCard key={guide.worker_id} guide={guide} language={language} />
              ))}
            </div>
          )}
        </section>
      </div>

      <section className="search-route-promo" aria-labelledby="search-route-title">
        <svg className="search-route-illustration" viewBox="0 0 88 64" aria-hidden="true">
          <path d="m5 49 17-28 15 16 11-13 18 27H5Z" />
          <path d="m43 52 15-21 25 21H43Z" />
          <path d="M57 12c-6 0-10 4-10 10 0 8 10 18 10 18s10-10 10-18c0-6-4-10-10-10Z" />
          <circle cx="57" cy="22" r="3" />
          <path d="M9 55c13-5 25 5 38 0s21-2 32 2" />
        </svg>
        <div className="search-route-copy">
          <h2 id="search-route-title">Plan a custom route</h2>
          <p>
            Tell our AI Travel Assistant your interests, number of days and travel style, and get a
            personalized route.
          </p>
        </div>
        <button className="search-route-button" type="button" onClick={openAssistant}>
          Design my route with AI <span aria-hidden="true">→</span>
        </button>
      </section>
    </div>
  );
}
