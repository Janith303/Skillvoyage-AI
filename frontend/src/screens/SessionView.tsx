import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { Turn, TurnOutcome } from "../api/types";
import ConversationMessages from "../components/ConversationMessages";

/** Continue the generated roadmap with the existing speaking partner and speech coach. */
export default function SessionView() {
  const { sessionId } = useParams();
  const [params] = useSearchParams();
  const conversation = params.get("conversation");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [status, setStatus] = useState("active");
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [outcome, setOutcome] = useState<TurnOutcome | null>(null);
  const [savedResult, setSavedResult] = useState<Record<string, unknown> | null>(null);
  const [guided, setGuided] = useState(false);

  useEffect(() => {
    let current = true;
    api.getSession(Number(sessionId)).then((value) => {
      if (current) {
        setTurns(value.turns);
        setStatus(value.session.status);
        setSavedResult(value.session.outcome);
        setGuided(value.mode === "guided");
      }
    }).catch(() => { if (current) setError("We couldn't load this quest. Please return to your roadmap and try again."); });
    return () => { current = false; };
  }, [sessionId]);

  async function answer() {
    if (busy || !draft.trim()) return;
    setBusy(true);
    setError("");
    try {
      const next = await api.sendAnswer(Number(sessionId), draft.trim());
      setOutcome(next);
      setStatus(next.status);
      setDraft("");
      const saved = await api.getSession(Number(sessionId));
      setTurns(saved.turns);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "We couldn't send your answer. Please try again.");
    } finally { setBusy(false); }
  }

  return <main id="main-content" className="content-page lesson-page">
    <div className="interview-heading"><div><p className="eyebrow">ONE CONVERSATION AT A TIME</p><h1>Your speaking quest</h1></div><Link className="pill-link" to={conversation ? `/worker?conversation=${conversation}` : "/"}>Back to roadmap</Link></div>
    {guided && <p className="mode-note"><strong>Guided practice.</strong> Responses are examples and don't verify your language ability.</p>}
    <section className="glass-panel interview-chat">
      {turns.length > 0 && <ConversationMessages messages={turns.map((turn) => ({ role: turn.speaker === "agent" ? "assistant" : "user", text: turn.text }))} />}
      {error && <p className="inline-error" role="alert">{error}</p>}
      {outcome?.feedback && <div className="lesson-feedback"><strong>Your coach</strong><p>{outcome.feedback.feedback}</p>{outcome.feedback.mistakes.map((mistake, index) => <p key={index}>{mistake.correct} — {mistake.explanation}</p>)}</div>}
      {status === "active" && turns.length > 0 && <form className="reply-composer" onSubmit={(event) => { event.preventDefault(); void answer(); }}><label className="sr-only" htmlFor="quest-answer">Your answer</label><textarea id="quest-answer" value={draft} onChange={(event) => setDraft(event.target.value)} placeholder="Reply to your customer…" rows={3} maxLength={4000} disabled={busy} /><div className="reply-actions"><span className="composer-hint" role="status">{busy ? "Your coach is thinking…" : "Practise at your own pace."}</span><button className="primary-button" disabled={busy || !draft.trim()}>Send</button></div></form>}
      {status === "finalized" && <div className="lesson-feedback" role="status"><h2>Quest finished</h2><p>{(outcome?.result?.passed ?? savedResult?.passed) ? "Well done. This quest is complete." : "Keep practising. Your roadmap has your next step."}</p><Link className="pill-link" to={conversation ? `/worker?conversation=${conversation}` : "/"}>Continue your roadmap</Link></div>}
    </section>
  </main>;
}
