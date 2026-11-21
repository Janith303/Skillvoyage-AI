import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { Language, SessionKind, Worker, WorkerState } from "../api/types";
import "./flow.css";

const LANGUAGES: Record<Language, string> = { de: "German", ru: "Russian", zh: "Chinese" };
const LEVELS: Record<number, string> = { 1: "Welcome", 2: "Helper", 3: "Guide" };
const STATUS: Record<string, string> = { pending: "To do", done: "Done", skipped: "Skipped" };

function messageOf(error: unknown): string {
  return error instanceof ApiError ? error.message : "Something went wrong. Please try again.";
}

/**
 * Flow step 2: worker home. Pick a worker and language, see the roadmap and badges, and start
 * the next session. The server decides what is allowed; errors are shown as the server words them.
 */
export default function WorkerHome() {
  const navigate = useNavigate();
  const [workers, setWorkers] = useState<Worker[] | null>(null);
  const [workerId, setWorkerId] = useState<number | null>(null);
  const [language, setLanguage] = useState<Language>("de");
  const [state, setState] = useState<WorkerState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [starting, setStarting] = useState<SessionKind | null>(null);

  useEffect(() => {
    api.listWorkers()
      .then((list) => {
        setWorkers(list);
        setWorkerId(list[0]?.id ?? null);
      })
      .catch((cause) => setError(messageOf(cause)));
  }, []);

  useEffect(() => {
    if (workerId === null) return undefined;
    let current = true;
    setError(null);
    api.workerState(workerId, language)
      .then((next) => { if (current) setState(next); })
      .catch((cause) => { if (current) setError(messageOf(cause)); });
    return () => { current = false; };
  }, [workerId, language]);

  async function start(kind: SessionKind) {
    if (workerId === null) return;
    setStarting(kind);
    setError(null);
    try {
      const outcome = await api.startSession({
        kind,
        worker_id: workerId,
        language,
        level: kind === "exam" ? 2 : undefined,
      });
      navigate(`/worker/session/${outcome.session_id}`);
    } catch (cause) {
      setError(messageOf(cause));
    } finally {
      setStarting(null);
    }
  }

  if (workers === null && error === null) {
    return <main id="main-content" className="content-page"><p className="muted" role="status">Loading workers…</p></main>;
  }

  return (
    <main id="main-content" className="content-page">
      <h1>Worker home</h1>
      <p>Pick up where you left off, or start something new.</p>

      <div className="flow-columns">
        <section className="flow-card glass-panel" aria-labelledby="worker-pick">
          <h2 id="worker-pick">You</h2>
          <label className="field">Worker
            <select value={workerId ?? ""} onChange={(event) => setWorkerId(Number(event.target.value))}>
              {(workers ?? []).map((worker) => (
                <option key={worker.id} value={worker.id}>{worker.name} · {worker.job} · {worker.town}</option>
              ))}
            </select>
          </label>
          <label className="field">Language
            <select value={language} onChange={(event) => setLanguage(event.target.value as Language)}>
              {Object.entries(LANGUAGES).map(([code, label]) => <option key={code} value={code}>{label}</option>)}
            </select>
          </label>
          <div className="session-actions">
            <button className="primary-button" type="button" disabled={starting !== null || workerId === null} onClick={() => start("interview")}>Interview</button>
            <button className="pill-link" type="button" disabled={starting !== null || workerId === null} onClick={() => start("placement")}>Placement check</button>
            <button className="pill-link" type="button" disabled={starting !== null || workerId === null} onClick={() => start("quest")}>Next quest</button>
            <button className="pill-link" type="button" disabled={starting !== null || workerId === null} onClick={() => start("exam")}>Exam (level 2)</button>
          </div>
          {starting && <p className="muted" role="status">Starting…</p>}
          {error && <p className="inline-error" role="alert">{error}</p>}
        </section>

        <section className="flow-card glass-panel" aria-labelledby="badges-heading">
          <h2 id="badges-heading">Badges</h2>
          {state === null ? <p className="muted">Loading…</p>
            : state.badges.length === 0 ? <p className="muted">No badges yet. Pass an exam to earn one.</p>
            : <ul>{state.badges.map((badge) => (
              <li key={`${badge.language}-${badge.level}-${badge.expires}`}>
                {LANGUAGES[badge.language]} · Level {badge.level} {LEVELS[badge.level]} · score {badge.score} · valid until {badge.expires}
              </li>
            ))}</ul>}
        </section>
      </div>

      <section className="flow-card glass-panel" aria-labelledby="roadmap-heading" style={{ marginTop: 18 }}>
        <h2 id="roadmap-heading">Roadmap · {LANGUAGES[language]}</h2>
        {state === null ? <p className="muted">Loading…</p>
          : state.roadmap.length === 0 ? <p className="muted">No roadmap yet. Run an interview, then a placement check.</p>
          : <table className="roadmap-table">
            <thead><tr><th>Quest</th><th>Level</th><th>Status</th><th>Tries</th></tr></thead>
            <tbody>{state.roadmap.map((item) => (
              <tr key={item.item_id}>
                <td>{item.title}</td>
                <td>{item.level} · {LEVELS[item.level]}</td>
                <td className={`status-${item.status}`}>{STATUS[item.status] ?? item.status}</td>
                <td>{item.attempts}</td>
              </tr>
            ))}</tbody>
          </table>}
      </section>
    </main>
  );
}
