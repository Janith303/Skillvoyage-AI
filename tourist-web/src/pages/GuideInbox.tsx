import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { LANGUAGE_LABELS, type Booking } from "../types";

/**
 * For guides: accept or decline each request, and mark accepted trips complete.
 * The signed-in guide sees only their own requests. Nothing is accepted automatically.
 */
export default function GuideInbox() {
  const { user } = useAuth();
  const guideId = user?.worker_id ?? null;
  const [inbox, setInbox] = useState<Booking[] | null>(null);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState("requests");

  useEffect(() => {
    if (guideId === null) { setInbox([]); return undefined; }
    let current = true;
    setError("");
    api.guideInbox(guideId)
      .then((list) => { if (current) setInbox(list); })
      .catch((reason: unknown) => {
        if (current) setError(reason instanceof ApiError ? reason.message : "Requests couldn't load.");
      });
    return () => { current = false; };
  }, [guideId, reload]);

  async function act(action: () => Promise<Booking>) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await action();
      setReload((value) => value + 1);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "That couldn't be saved. Please try again.");
    } finally { setBusy(false); }
  }

  const pending = inbox?.filter((b) => b.status === "requested").length ?? 0;
  const visible = inbox?.filter(b => tab === "requests" ? b.status === "requested" : tab === "upcoming" ? b.status === "accepted" : ["completed", "declined"].includes(b.status));

  return (
    <div className="stack-xl">
      <div className="member-stats"><div><span>✉</span><strong>{pending}</strong><p>New requests</p></div><div><span>◷</span><strong>{inbox?.filter(b => b.status === "accepted").length ?? 0}</strong><p>Upcoming trips</p></div><div><span>✓</span><strong>{inbox?.filter(b => b.status === "completed").length ?? 0}</strong><p>Completed trips</p></div></div>
      <header className="inbox-head">
        <div>
          <h2 className="section-title">Your bookings</h2>
          <p className="muted">{pending} request{pending === 1 ? "" : "s"} waiting for your answer.</p>
        </div>
      </header>
      <div className="member-tabs" role="tablist" aria-label="Guide bookings">{[["requests", `Requests (${pending})`], ["upcoming", "Upcoming trips"], ["history", "Trip history"]].map(([key, label]) => <button key={key} role="tab" aria-selected={tab === key} onClick={() => setTab(key)}>{label}</button>)}</div>

      {error && <p className="alert" role="alert">{error} <button onClick={() => setReload(value => value + 1)}>Try again</button></p>}
      {inbox === null && !error && <p role="status">Loading your booking requests…</p>}
      {visible?.length === 0 && (
        <div className="card empty"><h3>{tab === "requests" ? "A new connection is on its way." : "Nothing here just yet."}</h3><p>{tab === "requests" ? "New trip requests will appear here. You decide which ones to accept." : "Your trips will be saved here as they progress."}</p></div>
      )}
      <div className="stack">
        {guideId !== null && visible?.map((booking) => (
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
                <button type="button" className="btn btn-primary" disabled={busy} onClick={() => void act(() => api.respond(booking.id, guideId, true))}>Accept</button>
                <button type="button" className="btn btn-secondary" disabled={busy} onClick={() => void act(() => api.respond(booking.id, guideId, false))}>Decline</button>
              </div>
            )}
            {booking.status === "accepted" && (
              <button type="button" className="btn btn-primary" disabled={busy} onClick={() => void act(() => api.complete(booking.id, guideId))}>
                Mark trip completed
              </button>
            )}
          </article>
        ))}
      </div>
    </div>
  );
}
