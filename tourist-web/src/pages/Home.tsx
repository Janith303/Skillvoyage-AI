import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import GuideCard from "../components/GuideCard";
import { LANGUAGE_LABELS, type Language, type SearchResult } from "../types";

const STEPS = [
  { n: "1", title: "Find a verified guide", text: "Every guide has passed a spoken exam in the language you want." },
  { n: "2", title: "Request your trip", text: "Describe the day you want. The guide reads it and decides." },
  { n: "3", title: "Review after you travel", text: "Once the guide completes the trip, you can leave an honest review." },
];

/* Small line icons, drawn inline so nothing extra loads. */
const Icon = ({ children }: { children: React.ReactNode }) => (
  <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    {children}
  </svg>
);

/** Home: hero, real numbers from the platform, how it works, and featured guides. */
export default function Home() {
  const navigate = useNavigate();
  const [language, setLanguage] = useState<Language>("de");
  const [town, setTown] = useState("");
  const [featured, setFeatured] = useState<SearchResult[]>([]);
  const [guideCount, setGuideCount] = useState<number | null>(null);

  useEffect(() => {
    api.search("de").then((found) => setFeatured(found.slice(0, 3))).catch(() => setFeatured([]));
    api.guides().then((list) => setGuideCount(list.length)).catch(() => setGuideCount(null));
  }, []);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const params = new URLSearchParams({ language });
    if (town.trim()) params.set("town", town.trim());
    navigate(`/search?${params.toString()}`);
  }

  return (
    <div className="stack-xl">
      <section className="hero">
        <div className="hero-grid">
          <div className="hero-copy">
            <span className="hero-badge">
              <Icon><path d="M12 3l2.6 5.3 5.8.8-4.2 4.1 1 5.8L12 16.4 6.8 19l1-5.8-4.2-4.1 5.8-.8z" /></Icon>
              Verified local guides across Sri Lanka
            </span>
            <h1 className="hero-title">
              Discover the island <span className="accent">through</span> <span className="accent-green">local eyes</span>
            </h1>
            <p className="lead">
              Connect with guides who speak your language, know the hidden corners, and have proved it in a spoken exam.
            </p>
            <div className="hero-actions">
              <Link className="btn btn-primary btn-xl" to="/search">
                <Icon><circle cx="11" cy="11" r="6.5" /><path d="M16 16l4.5 4.5" /></Icon>
                Find your guide
              </Link>
              <a className="btn btn-secondary btn-xl" href="#how">
                <Icon><circle cx="12" cy="12" r="9" /><path d="M10 9l5 3-5 3z" /></Icon>
                How it works
              </a>
            </div>
            <div className="hero-stats" aria-label="Platform at a glance">
              <div className="stat">
                <Icon><circle cx="9" cy="8" r="3.2" /><path d="M3.5 19c.6-3 2.8-4.6 5.5-4.6s4.9 1.6 5.5 4.6" /><circle cx="17" cy="9" r="2.4" /><path d="M16.5 14.6c2.3.2 3.7 1.6 4 4.1" /></Icon>
                <div>
                  <strong>{guideCount ?? "—"}</strong>
                  <span>Verified guides</span>
                </div>
              </div>
              <div className="stat">
                <Icon><path d="M4 6h10M9 4v2m3 0c-1 4-3.5 6.8-6 8m1-4c1 2.4 3 4.4 5.4 5.6M14 20l3.4-8 3.4 8M15.2 17h4.4" /></Icon>
                <div>
                  <strong>3</strong>
                  <span>Languages: German, Russian, Chinese</span>
                </div>
              </div>
              <div className="stat">
                <Icon><circle cx="12" cy="9" r="5" /><path d="M9 13.5L7.5 21l4.5-2 4.5 2-1.5-7.5" /></Icon>
                <div>
                  <strong>1 exam</strong>
                  <span>Spoken, before any badge</span>
                </div>
              </div>
            </div>
          </div>

          <div className="hero-visual" aria-hidden="true">
            <div className="hero-blob">
              <div className="hero-photo" />
            </div>
            <div className="hero-chip">
              <Icon><path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0113 0c0 5.4-6.5 11-6.5 11z" /><circle cx="12" cy="10" r="2.4" /></Icon>
              <div>
                <strong>Kandy</strong>
                <span>Temple road at dusk</span>
              </div>
            </div>
          </div>
        </div>

        <form className="hero-search" onSubmit={submit} role="search" aria-label="Search guides">
          <label className="field">
            <span>Language</span>
            <select value={language} onChange={(event) => setLanguage(event.target.value as Language)}>
              {(Object.keys(LANGUAGE_LABELS) as Language[]).map((code) => (
                <option key={code} value={code}>{LANGUAGE_LABELS[code]}</option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Town</span>
            <input value={town} onChange={(event) => setTown(event.target.value)} placeholder="Kandy, Ella, Galle…" maxLength={80} />
          </label>
          <button className="btn btn-primary btn-lg" type="submit">Search guides</button>
        </form>
      </section>

      <section id="how" aria-labelledby="how-title">
        <h2 id="how-title" className="section-title">How it works</h2>
        <div className="grid-3">
          {STEPS.map((step) => (
            <article key={step.n} className="card step">
              <span className="step-number">{step.n}</span>
              <h3>{step.title}</h3>
              <p className="muted">{step.text}</p>
            </article>
          ))}
        </div>
      </section>

      {featured.length > 0 && (
        <section aria-labelledby="featured">
          <div className="section-head">
            <h2 id="featured" className="section-title">German-speaking guides</h2>
            <Link to="/search?language=de">See all</Link>
          </div>
          <div className="grid-3">
            {featured.map((guide) => <GuideCard key={guide.worker_id} guide={guide} language="de" />)}
          </div>
        </section>
      )}

      <section className="band">
        <div>
          <h2 className="section-title">Not sure where to go?</h2>
          <p className="muted">Routes checked by local guides: temples, hill trains, beaches and safaris.</p>
        </div>
        <Link className="btn btn-primary" to="/routes">Browse routes</Link>
      </section>
    </div>
  );
}
