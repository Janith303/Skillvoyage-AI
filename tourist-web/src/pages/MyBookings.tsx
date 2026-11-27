import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../api";
import { LANGUAGE_LABELS, type Booking } from "../types";

const STEPS = ["Requested", "Accepted", "Completed", "Reviewed"] as const;

function currentStep(booking: Booking): number {
  if (booking.reviewed) return 3;
  if (booking.status === "completed") return 2;
  if (booking.status === "accepted") return 1;
  return 0;
}

/** Account-owned current and previous trips, available on every device. */
export default function MyTrips() {
  const [trips, setTrips] = useState<Booking[] | null>(null);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  const [tab, setTab] = useState("current");

  useEffect(() => {
    let current = true;
    setError("");
    api.myBookings()
      .then((found) => { if (current) setTrips(found); })
      .catch((reason: unknown) => { if (current) setError(reason instanceof ApiError ? reason.message : "Your trips couldn't load. Please try again."); });
    return () => { current = false; };
  }, [reload]);

  const visible = trips?.filter(trip => tab === "all" || (tab === "current" ? ["requested", "accepted"].includes(trip.status) : ["completed", "declined"].includes(trip.status)));
  return (
    <div className="stack-xl">
      <header className="member-page-heading">
        <div><span className="account-kicker">EVERY JOURNEY HAS A STORY</span><h1>My bookings</h1>
        <p>Your upcoming plans and the memories you’ve made.</p></div><Link className="btn btn-primary" to="/search">Plan another journey →</Link>
      </header>
      <div className="member-tabs" role="tablist" aria-label="Booking history">{[["current", "Current bookings"], ["past", "Past journeys"], ["all", "All bookings"]].map(([value, label]) => <button key={value} role="tab" aria-selected={tab === value} onClick={() => setTab(value)}>{label}</button>)}</div>
      {error && <p className="alert" role="alert">{error} <button onClick={() => setReload(value => value + 1)}>Try again</button></p>}
      {trips === null && !error && <p className="muted" role="status">Loading your trips…</p>}
      {visible?.length === 0 && (
        <div className="card empty">
          <h2>{tab === "past" ? "The memories are still ahead." : "Your next adventure starts here."}</h2><p>No {tab === "all" ? "" : tab} bookings yet.</p>
          <Link className="btn btn-primary" to="/search">Find a guide</Link>
        </div>
      )}
      <div className="stack">
        {visible?.map((trip) => (
          <article key={trip.id} className="card trip">
            <div className="trip-head">
              <div>
                <h2>{trip.worker_name}</h2>
                <p className="muted">{LANGUAGE_LABELS[trip.language]} · requested {trip.requested_on}</p>
              </div>
              <span className={`status status-${trip.status}`}>{trip.status}</span>
            </div>
            {trip.status !== "declined" && <ol className="timeline" aria-label="Trip progress">
              {STEPS.map((step, index) => (
                <li key={step} className={index <= currentStep(trip) ? "done" : ""}>{step}</li>
              ))}
            </ol>}
            <p className="quote">“{trip.message}”</p>
            {trip.status === "declined" && <p className="muted">This guide could not take the trip. Try another guide.</p>}
            {trip.status === "completed" && !trip.reviewed && (
              <ReviewForm bookingId={trip.id} onDone={() => setReload((value) => value + 1)} />
            )}
            {trip.reviewed && <p className="muted">Thank you, your review is saved.</p>}
          </article>
        ))}
      </div>
    </div>
  );
}

function ReviewForm({ bookingId, onDone }: { bookingId: number; onDone: () => void }) {
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSending(true);
    setError("");
    try {
      await api.review(bookingId, rating, comment.trim());
      onDone();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Your review couldn't be saved.");
    } finally {
      setSending(false);
    }
  }

  return (
    <form className="review" onSubmit={submit}>
      <h3>How was your trip?</h3>
      <div className="stars" role="radiogroup" aria-label="Rating">
        {[1, 2, 3, 4, 5].map((value) => (
          <button
            key={value}
            type="button"
            role="radio"
            aria-checked={rating === value}
            className={`star${value <= rating ? " is-on" : ""}`}
            onClick={() => setRating(value)}
            aria-label={`${value} star${value > 1 ? "s" : ""}`}
          >★</button>
        ))}
      </div>
      <label className="field">
        <span>Comment (optional)</span>
        <textarea value={comment} onChange={(event) => setComment(event.target.value)} maxLength={500} rows={3} />
      </label>
      <button className="btn btn-primary" type="submit" disabled={sending}>{sending ? "Saving…" : "Submit review"}</button>
      {error && <p className="alert" role="alert">{error}</p>}
    </form>
  );
}
