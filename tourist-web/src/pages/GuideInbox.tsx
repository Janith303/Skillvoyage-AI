import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { LANGUAGE_LABELS, type Booking, type Guide } from "../types";

/**
 * For guides: accept or decline each request, and mark accepted trips complete.
 * There are no logins yet, so pick your name. Nothing is accepted automatically.
 */
export default function GuideInbox() {
  const [guides, setGuides] = useState<Guide[] | null>(null);
  const [guideId, setGuideId] = useState<number | null>(null);
  const [inbox, setInbox] = useState<Booking[] | null>(null);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);

  useEffect(() => {
    api.guides()
      .then((list) => { setGuides(list); setGuideId(list[0]?.id ?? null); })
      .catch((reason: unknown) => setError(reason instanceof ApiError ? reason.message : "Guides couldn't load."));
  }, []);

  useEffect(() => {
    if (guideId === null) return undefined;
    let current = true;
    api.guideInbox(guideId)
      .then((list) => { if (current) setInbox(list); })
      .catch((reason: unknown) => {
        if (current) setError(reason instanceof ApiError ? reason.message : "Requests couldn't load.");
      });
    return () => { current = false; };
  }, [guideId, reload]);

  async function act(action: () => Promise<Booking>) {
    setError("");
    try {
      await action();
      setReload((value) => value + 1);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "That couldn't be saved. Please try again.");
    }
  }

  const pending = inbox?.filter((b) => b.status === "requested").length ?? 0;

  return (
    <div className="stack-xl">
      <header className="inbox-head">
        <div>
          <h1 className="page-title">Guide inbox</h1>
          <p className="muted">{pending} request{pending === 1 ? "" : "s"} waiting for your answer.</p>
        </div>
        <label className="field">
          <span>I am</span>
          <select value={guideId ?? ""} onChange={(event) => setGuideId(Number(event.target.value))}>
            {(guides ?? []).map((guide) => (
              <option key={guide.id} value={guide.id}>{guide.name} · {guide.town}</option>
            ))}
          </select>
        </label>
      </header>

      {error && <p className="alert" role="alert">{error}</p>}
      {inbox?.length === 0 && (
        <div className="card empty"><p>No requests yet.</p></div>
      )}
      <div className="stack">
        {guideId !== null && inbox?.map((booking) => (
          <article key={booking.id} className="card trip">
            <div className="trip-head">
              <div>
                <h2>{booking.tourist_name}</h2>
                <p className="muted">{LANGUAGE_LABELS[booking.language]} · requested {booking.requested_on}</p>
              </div>
              <span className={`status status-${booking.status}`}>{booking.status}</span>
            </div>
            <p className="quote">“{booking.message}”</p>
            {booking.status === "requested" && (
              <div className="row">
                <button type="button" className="btn btn-primary" onClick={() => void act(() => api.respond(booking.id, guideId, true))}>Accept</button>
                <button type="button" className="btn btn-secondary" onClick={() => void act(() => api.respond(booking.id, guideId, false))}>Decline</button>
              </div>
            )}
            {booking.status === "accepted" && (
              <button type="button" className="btn btn-primary" onClick={() => void act(() => api.complete(booking.id, guideId))}>
                Mark trip completed
              </button>
            )}
          </article>
        ))}
      </div>
    </div>
  );
}
