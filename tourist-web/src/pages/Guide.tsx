import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api, ApiError, rememberBooking } from "../api";
import { LANGUAGE_LABELS, type GuideState, type Language } from "../types";

const LEVELS: Record<number, string> = { 1: "Welcome", 2: "Helper", 3: "Guide" };
const MAX_MESSAGE = 500;

/** One guide: verified badges, and a request for a trip. The guide still has to approve it. */
export default function Guide() {
  const { guideId } = useParams();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const id = Number(guideId);
  const requested = params.get("language");
  const language: Language = requested === "ru" || requested === "zh" ? requested : "de";

  const [guide, setGuide] = useState<GuideState | null>(null);
  const [error, setError] = useState("");
  const [name, setName] = useState("");
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);

  useEffect(() => {
    let current = true;
    api.guideState(id, language)
      .then((state) => { if (current) setGuide(state); })
      .catch((reason: unknown) => {
        if (current) setError(reason instanceof ApiError ? reason.message : "This guide couldn't load.");
      });
    return () => { current = false; };
  }, [id, language]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSending(true);
    setError("");
    try {
      const booking = await api.requestBooking({
        worker_id: id,
        tourist_name: name.trim(),
        language,
        message: message.trim(),
      });
      rememberBooking(booking.id);
      navigate("/bookings");
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Your request couldn't be sent. Please try again.");
    } finally {
      setSending(false);
    }
  }

  if (error && !guide) return <p className="error" role="alert">{error}</p>;
  if (!guide) return <p className="muted" role="status">Loading guide…</p>;

  const badge = guide.badges.find((item) => item.language === language);
  return (
    <section>
      <h1>{guide.worker.name}</h1>
      <p className="muted">{guide.worker.job} · {guide.worker.town}</p>
      <p>
        {badge
          ? `${LANGUAGE_LABELS[language]} · verified Level ${badge.level} ${LEVELS[badge.level]} (valid until ${badge.expires})`
          : `No verified ${LANGUAGE_LABELS[language]} badge yet.`}
      </p>

      <h2>Request a trip</h2>
      <p className="muted">Your request goes to {guide.worker.name}. Nothing is confirmed until the guide accepts.</p>
      <form className="stack" onSubmit={submit}>
        <label>Your name
          <input value={name} onChange={(event) => setName(event.target.value)} maxLength={60} required />
        </label>
        <label>Describe your trip
          <textarea value={message} onChange={(event) => setMessage(event.target.value)} maxLength={MAX_MESSAGE} rows={4} required />
        </label>
        <button type="submit" disabled={sending || !name.trim() || !message.trim() || !badge}>
          {sending ? "Sending…" : "Send request"}
        </button>
        {!badge && <p className="muted">This guide has no verified badge in {LANGUAGE_LABELS[language]}, so requests are paused.</p>}
        {error && <p className="error" role="alert">{error}</p>}
      </form>
    </section>
  );
}
