import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { Route } from "../types";

/** Checked routes from local guides, and the etiquette every visitor should know. */
export default function Routes() {
  const [routes, setRoutes] = useState<Route[] | null>(null);
  const [etiquette, setEtiquette] = useState<string[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api.routes(), api.etiquette()])
      .then(([found, tips]) => { setRoutes(found); setEtiquette(tips); })
      .catch((reason: unknown) => setError(reason instanceof ApiError ? reason.message : "Routes couldn't load."));
  }, []);

  return (
    <div className="stack-xl">
      <header>
        <h1 className="page-title">Routes</h1>
        <p className="muted">Trips checked by local guides. Ask the assistant for a route that fits your days.</p>
      </header>

      {error && <p className="alert" role="alert">{error}</p>}
      {routes === null && !error && <p className="muted" role="status">Loading routes…</p>}
      {routes?.length === 0 && (
        <div className="card empty">
          <p>No checked routes are published yet.</p>
          <p className="muted">Local guides are still checking them.</p>
        </div>
      )}
      <div className="grid-2">
        {routes?.map((route) => (
          <article key={route.id} className="card route">
            <div className="route-head">
              <h2>{route.title}</h2>
              <span className="pill">{route.days} day{route.days > 1 ? "s" : ""}</span>
            </div>
            <p className="muted">{route.region}</p>
            <ol className="stops">
              {route.stops.map((stop) => <li key={stop}>{stop}</li>)}
            </ol>
            <p>{route.notes}</p>
            <ul className="chips">
              {route.best_for.map((tag) => <li key={tag} className="chip">{tag}</li>)}
            </ul>
            {!route.verified && <p className="draft">Draft: not yet checked by a local guide.</p>}
          </article>
        ))}
      </div>

      {etiquette.length > 0 && (
        <section className="card">
          <h2 className="section-title">Before you go</h2>
          <ul className="list">
            {etiquette.map((tip) => <li key={tip}>{tip}</li>)}
          </ul>
        </section>
      )}
    </div>
  );
}
