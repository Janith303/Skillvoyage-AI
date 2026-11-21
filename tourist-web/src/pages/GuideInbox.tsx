import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { LANGUAGE_LABELS, type Booking, type Guide } from "../types";

/**
 * The guide's side: accept or decline requests, and mark accepted trips complete.
 * There is no login yet, so the guide picks their own name. Nothing is accepted automatically.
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
      .catch((reason: unknown) => { if (current) setError(reason instanceof ApiError ? reason.message : "Requests couldn't load."); });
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

  return (
    <section>
      <h1>Guide inbox</h1>
      <label className="filters">Guide
        <select value={guideId ?? ""} onChange={(event) => setGuideId(Number(event.target.value))}>
          {(guides ?? []).map((guide) => <option key={guide.id} value={guide.id}>{guide.name} · {guide.town}</option>)}
        </select>
      </label>
      {error && <p className="error" role="alert">{error}</p>}
      {inbox?.length === 0 && <p className="muted">No requests yet.</p>}
      <ul className="cards">
        {guideId !== null && inbox?.map((booking) => (
          <li key={booking.id} className="card">
            <h2>{booking.tourist_name}</h2>
            <p className="muted">{LANGUAGE_LABELS[booking.language]} · requested {booking.requested_on} · {booking.status}</p>
            <p>{booking.message}</p>
            {booking.status === "requested" && (
              <div className="row">
                <button type="button" onClick={() => void act(() => api.respond(booking.id, guideId, true))}>Accept</button>
                <button type="button" className="secondary" onClick={() => void act(() => api.respond(booking.id, guideId, false))}>Decline</button>
              </div>
            )}
            {booking.status === "accepted" && (
              <button type="button" onClick={() => void act(() => api.complete(booking.id, guideId))}>Mark trip completed</button>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
