import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api, ApiError, savedBookingIds } from "../api";
import { LANGUAGE_LABELS, type Booking } from "../types";

const STATUS_TEXT: Record<Booking["status"], string> = {
  requested: "Waiting for the guide to answer.",
  accepted: "Accepted. The guide marks the trip complete after it happens.",
  declined: "The guide could not take this trip.",
  completed: "Trip completed.",
};

/** Bookings made from this browser. A review is only possible after the guide completes the trip. */
export default function MyBookings() {
  const [bookings, setBookings] = useState<Booking[] | null>(null);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let current = true;
    const ids = savedBookingIds();
    if (ids.length === 0) {
      setBookings([]);
      return undefined;
    }
    Promise.all(ids.map((id) => api.booking(id).catch(() => null)))
      .then((found) => { if (current) setBookings(found.filter((b): b is Booking => b !== null)); })
      .catch(() => { if (current) setError("Your bookings couldn't load. Please try again."); });
    return () => { current = false; };
  }, [reload]);

  if (bookings === null && !error) return <p className="muted" role="status">Loading your bookings…</p>;

  return (
    <section>
      <h1>My bookings</h1>
      <p className="muted">Bookings made on this device. There are no accounts yet.</p>
      {error && <p className="error" role="alert">{error}</p>}
      {bookings?.length === 0 && <p className="muted">No bookings yet. Find a guide to request a trip.</p>}
      <ul className="cards">
        {bookings?.map((booking) => (
          <li key={booking.id} className="card">
            <h2>{booking.worker_name}</h2>
            <p className="muted">{LANGUAGE_LABELS[booking.language]} · requested {booking.requested_on}</p>
            <p><strong>{booking.status}</strong>: {STATUS_TEXT[booking.status]}</p>
            <p className="muted">“{booking.message}”</p>
            {booking.status === "completed" && !booking.reviewed && (
              <ReviewForm bookingId={booking.id} onDone={() => setReload((value) => value + 1)} />
            )}
            {booking.reviewed && <p className="muted">Thanks, your review is saved.</p>}
          </li>
        ))}
      </ul>
    </section>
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
    <form className="stack" onSubmit={submit}>
      <label>Rating
        <select value={rating} onChange={(event) => setRating(Number(event.target.value))}>
          {[5, 4, 3, 2, 1].map((value) => <option key={value} value={value}>{value} / 5</option>)}
        </select>
      </label>
      <label>Comment
        <textarea value={comment} onChange={(event) => setComment(event.target.value)} maxLength={500} rows={3} />
      </label>
      <button type="submit" disabled={sending}>{sending ? "Saving…" : "Submit review"}</button>
      {error && <p className="error" role="alert">{error}</p>}
    </form>
  );
}
