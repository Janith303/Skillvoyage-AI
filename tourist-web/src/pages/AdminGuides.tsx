import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import { accountRequest, type Account } from "../auth";
import { LANGUAGE_LABELS, LEVEL_LABELS, type Guide, type Language } from "../types";

interface GuideControl {
  worker: Guide;
  account: Account | null;
  languages: { language: Language; badge: { level: number; source: "admin" | "exam"; expires_on: string } | null; progress: { placement_level: number | null; quests_completed: number } | null }[];
  history: { id: number; language: Language; previous_level: number | null; new_level: number | null; reason: string; created_on: string; admin_name: string }[];
}

export default function AdminGuides({ onChanged }: { onChanged: () => void }) {
  const [guides, setGuides] = useState<GuideControl[]>([]);
  const [language, setLanguage] = useState<Language>("de");
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let current = true;
    setLoading(true); setError("");
    accountRequest<GuideControl[]>("/admin/guides").then(data => { if (current) setGuides(data); }).catch(reason => { if (current) setError(reason instanceof Error ? reason.message : "Guide controls couldn't load."); }).finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [revision]);
  const visible = guides.filter(item => {
    const badge = item.languages.find(entry => entry.language === language)?.badge;
    return (filter === "all" || (filter === "verified" ? Boolean(badge) : !badge)) && `${item.worker.name} ${item.worker.town} ${item.account?.email ?? ""}`.toLowerCase().includes(query.toLowerCase());
  });
  function updated(value: GuideControl) { setGuides(old => old.map(item => item.worker.id === value.worker.id ? value : item)); onChanged(); }
  return <section className="admin-guide-section">
    <div className="member-card admin-guide-intro"><span className="account-kicker">SKILLVOYAGE GUIDE CONTROLS</span><h2>Give the right skills a head start.</h2><p>Approve a guide instantly, adjust their verified language level, or remove verification. Changes apply to their SkillVoyage profile, learning level access, and tourist bookings.</p><div className="admin-guide-toolbar"><label>Language<select value={language} onChange={e => setLanguage(e.target.value as Language)}>{Object.entries(LANGUAGE_LABELS).map(([code, label]) => <option key={code} value={code}>{label}</option>)}</select></label><label>Find a guide<input placeholder="Name, town or email…" value={query} onChange={e => setQuery(e.target.value)} /></label><label>Show<select value={filter} onChange={e => setFilter(e.target.value)}><option value="all">All guides</option><option value="verified">Verified</option><option value="unverified">Not verified</option></select></label></div></div>
    {loading && <p role="status">Loading guide profiles…</p>}{error && <p className="alert" role="alert">{error} <button onClick={() => setRevision(n => n + 1)}>Try again</button></p>}
    {!loading && !error && visible.length === 0 && <div className="card empty"><h3>No matching guides</h3><p>Try a different name, language or verification filter.</p></div>}
    {!loading && !error && visible.map(guide => <GuideControls key={`${guide.worker.id}-${language}`} guide={guide} language={language} onUpdated={updated} />)}
  </section>;
}

function GuideControls({ guide, language, onUpdated }: { guide: GuideControl; language: Language; onUpdated: (guide: GuideControl) => void }) {
  const state = guide.languages.find(item => item.language === language);
  const [level, setLevel] = useState(state?.badge?.level ?? 1);
  const [validity, setValidity] = useState(365);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  useEffect(() => { setLevel(state?.badge?.level ?? 1); }, [state?.badge?.level]);
  async function save(event: FormEvent | null, revoke = false) {
    event?.preventDefault();
    if (busy) return;
    if (!reason.trim()) { setError("Add a short reason before changing this guide's verification."); return; }
    setBusy(true); setError(""); setMessage("");
    try {
      const result = await accountRequest<GuideControl>(`/admin/guides/${guide.worker.id}/verification`, { language, level: revoke ? null : level, validity_days: validity, reason: reason.trim() });
      onUpdated(result); setReason(""); setMessage(revoke ? `${LANGUAGE_LABELS[language]} verification revoked.` : `${LANGUAGE_LABELS[language]} Level ${level} is now admin verified.`);
    } catch (failure) { setError(failure instanceof Error ? failure.message : "Verification couldn't be changed."); }
    finally { setBusy(false); }
  }
  return <article className="member-card admin-guide-control" aria-label={`Guide controls for ${guide.worker.name}`}>
    <div className="admin-guide-card-heading"><span className="member-avatar small">{guide.worker.name[0]?.toUpperCase()}</span><div><h3>{guide.worker.name}</h3><p>{guide.worker.job_description || guide.worker.job} · {guide.worker.town} · Worker #{guide.worker.id}</p></div><span className={`member-verification ${state?.badge ? "is-verified" : ""}`}>{state?.badge ? `${state.badge.source === "admin" ? "Admin verified" : "Exam verified"} · Level ${state.badge.level}` : "Not verified"}</span></div>
    <div className="admin-guide-summary"><span>{guide.account ? `Account: ${guide.account.email}` : "Existing worker · no account linked"}</span><span>{state?.progress?.quests_completed ?? 0} quests completed</span>{state?.badge && <span>Valid until {state.badge.expires_on}</span>}{guide.account && !guide.account.enabled && <span>Account suspended</span>}{guide.account && !guide.account.listed && <span>Listing hidden</span>}</div>
    <form className="admin-verification-form" onSubmit={event => void save(event)}>
      <label>Verified {LANGUAGE_LABELS[language]} level<select value={level} onChange={e => setLevel(Number(e.target.value))} disabled={busy}>{[1, 2, 3].map(value => <option key={value} value={value}>Level {value} · {LEVEL_LABELS[value]}</option>)}</select></label>
      <label>Valid for<select value={validity} onChange={e => setValidity(Number(e.target.value))} disabled={busy}><option value={30}>30 days</option><option value={90}>90 days</option><option value={180}>180 days</option><option value={365}>1 year</option></select></label>
      <label className="admin-verification-reason">Reason for this change<textarea value={reason} onChange={e => setReason(e.target.value)} maxLength={500} rows={2} placeholder="For example, existing qualifications checked or a level adjustment." disabled={busy} required /></label>
      <div className="admin-verification-actions"><button className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : state?.badge ? "Update verified level" : "Verify guide instantly"}</button><button className="btn btn-secondary" type="button" disabled={busy || !state?.badge} onClick={() => void save(null, true)}>Revoke verification</button>{(!guide.account || (guide.account.enabled && guide.account.listed)) && <Link to={`/guides/${guide.worker.id}?language=${language}`}>View public profile ↗</Link>}</div>
    </form>
    <p className="admin-verification-note">Admin approval is labelled separately from exam results. Each change is recorded with your name and reason.</p>
    {message && <p className="member-success" role="status">{message}</p>}{error && <p className="account-error" role="alert">{error}</p>}
    {guide.history.length > 0 && <details className="admin-verification-history"><summary>Verification history ({guide.history.length})</summary><ol>{guide.history.map(event => <li key={event.id}><strong>{LANGUAGE_LABELS[event.language]} · {event.new_level === null ? "Verification revoked" : `Level ${event.previous_level ?? "unverified"} → ${event.new_level}`}</strong><span>{event.created_on} · {event.admin_name}</span><p>{event.reason}</p></li>)}</ol></details>}
  </article>;
}
