import { useCallback, useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { SessionDetail, SessionStatus, TurnOutcome } from "../api/types";
import "./flow.css";

const KIND_LABEL: Record<string, string> = {
  interview: "Interview",
  placement: "Placement check",
  quest: "Quest",
  exam: "Exam",
};

function messageOf(error: unknown): string {
  return error instanceof ApiError ? error.message : "Something went wrong. Please try again.";
}

/**
 * Flow steps 2 to 5: one session. Shows the conversation, the answer box while it is open, and
 * the result when it ends. Coach feedback is shown only in quests, never in exams or placement.
 */
export default function SessionView() {
  const { sessionId } = useParams();
  const id = Number(sessionId);
  const [detail, setDetail] = useState<SessionDetail | null>(null);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [last, setLast] = useState<TurnOutcome | null>(null);
  const agentSpokeAt = useRef(Date.now());

  const refresh = useCallback(async () => {
    const next = await api.getSession(id);
    setDetail(next);
    agentSpokeAt.current = Date.now();
  }, [id]);

  useEffect(() => {
    if (!Number.isInteger(id)) {
      setError("This session link is not valid.");
      return;
    }
    refresh().catch((cause) => setError(messageOf(cause)));
  }, [id, refresh]);

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = draft.trim();
    if (!text || sending) return;
    setSending(true);
    setError(null);
    // Time since the agent's last line; the server enforces the exam limit, not the browser.
    const elapsed = (Date.now() - agentSpokeAt.current) / 1000;
    try {
      const outcome = await api.sendAnswer(id, text, elapsed);
      setLast(outcome);
      setDraft("");
      await refresh();
    } catch (cause) {
      setError(messageOf(cause));
    } finally {
      setSending(false);
    }
  }

  if (error && detail === null) {
    return (
      <main id="main-content" className="content-page">
        <h1>Session</h1>
        <p className="inline-error" role="alert">{error}</p>
        <Link to="/worker">Back to worker home</Link>
      </main>
    );
  }
  if (detail === null) {
    return <main id="main-content" className="content-page"><p className="muted" role="status">Loading session…</p></main>;
  }

  const { session, turns } = detail;
  const status: SessionStatus = session.status;
  const isOpen = status === "active";
  const showFeedback = session.kind === "quest";
  const outcome = last?.result ?? session.outcome;
  const passed = outcome && typeof outcome.passed === "boolean" ? outcome.passed : null;
  const score = outcome && typeof outcome.score === "number" ? outcome.score : null;

  return (
    <main id="main-content" className="content-page">
      <p className="eyebrow">{KIND_LABEL[session.kind] ?? session.kind}</p>
      <h1>{KIND_LABEL[session.kind] ?? "Session"}</h1>

      <section className="transcript" aria-label="Conversation">
        {turns.map((turn) => (
          <div key={turn.index} className={`bubble ${turn.speaker === "worker" ? "worker" : "agent"}${turn.timed_out ? " discarded" : ""}`}>
            <span className="bubble-who">{turn.speaker === "worker" ? "You" : "Tourist"}</span>
            <p>{turn.timed_out ? "(answer discarded: too slow)" : turn.text || "(no text)"}</p>
            {showFeedback && turn.assessment && (
              <div className="coach-note">
                <div>{turn.assessment.feedback}</div>
                {turn.assessment.mistakes.length > 0 && (
                  <ul>{turn.assessment.mistakes.map((mistake, index) => (
                    <li key={index}>
                      <strong>{mistake.wrong}</strong> → {mistake.correct}. {mistake.explanation}
                      {mistake.pronunciation && <> Say it like: {mistake.pronunciation}</>}
                    </li>
                  ))}</ul>
                )}
              </div>
            )}
          </div>
        ))}
      </section>

      {isOpen ? (
        <form className="glass-panel flow-card" onSubmit={send}>
          <label className="field">Your answer
            <textarea
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              maxLength={2000}
              disabled={sending}
              placeholder="Type your answer…"
            />
          </label>
          <button className="primary-button" type="submit" disabled={sending || !draft.trim()}>
            {sending ? "Sending…" : "Send"}
          </button>
          {error && <p className="inline-error" role="alert">{error}</p>}
        </form>
      ) : (
        <section className="glass-panel result-panel" aria-live="polite">
          <h2>{session.kind === "exam" ? "Exam result" : "Session finished"}</h2>
          {passed !== null && <p>{passed ? "Passed" : "Not passed yet"}{score !== null ? ` · score ${score} out of 100 (pass mark 75)` : ""}</p>}
          {session.kind === "exam" && passed && <p className="muted">Your badge appears on your worker home.</p>}
          {last?.plan_summary && <p className="muted">Coach Planner: {last.plan_summary}</p>}
          <div className="session-actions">
            <Link className="primary-button" to="/worker">Back to worker home</Link>
          </div>
        </section>
      )}
    </main>
  );
}
