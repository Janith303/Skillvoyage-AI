import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api, ApiError, rememberBooking } from "../api";
import VerifiedBadge from "../components/VerifiedBadge";
import { LANGUAGE_LABELS, type GuideState, type Language } from "../types";

const MAX_MESSAGE = 500;

/** One guide: their verified badges, and a request for a trip that the guide still has to accept. */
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
      const booking = await api.requestBooking({ worker_id: id, tourist_name: name.trim(), language, message: message.trim() });
      rememberBooking(booking.id);
      navigate("/trips");
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Your request couldn't be sent. Please try again.");
    } finally {
      setSending(false);
    }
  }

  if (error && !guide) return <p className="alert" role="alert">{error}</p>;
  if (!guide) return <p className="muted" role="status">Loading guide…</p>;

  const badges = guide.badges.filter((b) => b.language === language);
  const initials = guide.worker.name.split(" ").map((part) => part[0]).join("").slice(0, 2);

  return (
    <div className="guide-layout">
      <section className="stack">
        <article className="card profile">
          <div className="guide-head">
            <span className="avatar avatar-lg" aria-hidden="true">{initials}</span>
            <div>
              <h1 className="page-title">{guide.worker.name}</h1>
              <p className="muted capitalize">{guide.worker.job_description || guide.worker.job} · {guide.worker.town}</p>
            </div>
          </div>
          <h2 className="section-title">Verified in {LANGUAGE_LABELS[language]}</h2>
          {badges.length > 0 ? (
            <div className="stack-sm">
              {badges.map((badge) => (
                <VerifiedBadge key={`${badge.language}-${badge.level}`} language={badge.language} level={badge.level} expires={badge.expires} />
              ))}
            </div>
          ) : (
            <p className="muted">No verified {LANGUAGE_LABELS[language]} badge yet, so requests are paused.</p>
          )}
        </article>
      </section>

      <aside className="card request">
        <h2 className="section-title">Request a trip</h2>
        <p className="muted small">Nothing is confirmed until {guide.worker.name} accepts.</p>
        <form className="stack" onSubmit={submit}>
          <label className="field">
            <span>Your name</span>
            <input value={name} onChange={(event) => setName(event.target.value)} maxLength={60} required />
          </label>
          <label className="field">
            <span>Describe your trip</span>
            <textarea value={message} onChange={(event) => setMessage(event.target.value)} maxLength={MAX_MESSAGE} rows={5} required />
            <span className="counter">{message.length}/{MAX_MESSAGE}</span>
          </label>
          <button className="btn btn-primary btn-block" type="submit" disabled={sending || !name.trim() || !message.trim() || badges.length === 0}>
            {sending ? "Sending…" : "Send request"}
          </button>
          {error && <p className="alert" role="alert">{error}</p>}
        </form>
      </aside>
    </div>
  );
}
