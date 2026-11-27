import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { accountRequest, touristUrl, useAdminData, type Account, type AccountProfile } from "./api";
import { LANGUAGE_LABELS, LEVEL_LABELS, type Guide, type Language } from "./types";

interface GuideControl {
  worker: Guide;
  account: Account | null;
  publicly_listed: boolean;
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
    <RegisteredGuides onChanged={() => { setRevision(n => n + 1); onChanged(); }} />
    <div className="member-card admin-guide-intro"><span className="account-kicker">SKILLVOYAGE GUIDE CONTROLS</span><h2>Give the right skills a head start.</h2><p>Approve a guide instantly, adjust their verified language level, or remove verification. Level 2 (Helper) is the minimum public level. Changes apply to learning access and tourist bookings.</p><div className="admin-guide-toolbar"><label>Language<select value={language} onChange={e => setLanguage(e.target.value as Language)}>{Object.entries(LANGUAGE_LABELS).map(([code, label]) => <option key={code} value={code}>{label}</option>)}</select></label><label>Find a guide<input placeholder="Name, town or email…" value={query} onChange={e => setQuery(e.target.value)} /></label><label>Show<select value={filter} onChange={e => setFilter(e.target.value)}><option value="all">All guides</option><option value="verified">Verified</option><option value="unverified">Not verified</option></select></label></div></div>
    {loading && <p role="status">Loading guide profiles…</p>}{error && <p className="alert" role="alert">{error} <button onClick={() => setRevision(n => n + 1)}>Try again</button></p>}
    {!loading && !error && visible.length === 0 && <div className="card empty"><h3>No matching guides</h3><p>Try a different name, language or verification filter.</p></div>}
    {!loading && !error && visible.map(guide => <GuideControls key={`${guide.worker.id}-${language}`} guide={guide} language={language} onUpdated={updated} />)}
  </section>;
}

function GuideControls({ guide, language, onUpdated }: { guide: GuideControl; language: Language; onUpdated: (guide: GuideControl) => void }) {
  const registered = useAdminData<AccountProfile[]>("/admin/accounts");
  const [linkId, setLinkId] = useState("");
  const [linkMessage, setLinkMessage] = useState("");
  const [linkError, setLinkError] = useState("");
  const [linkBusy, setLinkBusy] = useState(false);
  const state = guide.languages.find(item => item.language === language);
  const [level, setLevel] = useState(state?.badge?.level ?? 2);
  const [validity, setValidity] = useState(365);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  useEffect(() => { setLevel(state?.badge?.level ?? 2); }, [state?.badge?.level]);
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
  async function linkAccount(event: FormEvent) {
    event.preventDefault();
    if (!linkId || linkBusy) return;
    setLinkBusy(true); setLinkError(""); setLinkMessage("");
    try {
      await accountRequest(`/admin/accounts/${linkId}/worker`, { worker_id: guide.worker.id });
      setLinkMessage("Guide account linked. Level 2+ verification will publish this profile.");
      registered.reload();
      onUpdated(await accountRequest<GuideControl[]>("/admin/guides").then(items => items.find(item => item.worker.id === guide.worker.id) ?? guide));
    } catch (failure) { setLinkError(failure instanceof Error ? failure.message : "The guide account could not be linked."); }
    finally { setLinkBusy(false); }
  }
  return <article className="member-card admin-guide-control" aria-label={`Guide controls for ${guide.worker.name}`}>
    <div className="admin-guide-card-heading"><span className="member-avatar small">{guide.worker.name[0]?.toUpperCase()}</span><div><h3>{guide.worker.name}</h3><p>{guide.worker.job_description || guide.worker.job} · {guide.worker.town} · Worker #{guide.worker.id}</p></div><span className={`member-verification ${state?.badge ? "is-verified" : ""}`}>{state?.badge ? `${state.badge.source === "admin" ? "Admin verified" : "Exam verified"} · Level ${state.badge.level}` : "Not verified"}</span></div>
    <div className="admin-guide-summary"><span>{guide.account ? `Account: ${guide.account.email}` : "Existing worker · no account linked"}</span><span>{state?.progress?.quests_completed ?? 0} quests completed</span><span>{guide.publicly_listed ? "Visible on tourist site" : "Not public · needs an enabled listing and Level 2+"}</span>{state?.badge && <span>Valid until {state.badge.expires_on}</span>}{guide.account && !guide.account.enabled && <span>Account suspended</span>}{guide.account && !guide.account.listed && <span>Listing hidden</span>}</div>
    {!guide.account && <form className="admin-verification-form" onSubmit={event => void linkAccount(event)}><label className="admin-verification-reason">Link registered guide account<select value={linkId} onChange={event => setLinkId(event.target.value)} required><option value="">Choose account…</option>{registered.data?.filter(item => item.user.role === "guide" && item.user.enabled && item.user.worker_id === null && item.conversations.length === 0).map(item => <option key={item.user.id} value={item.user.id}>{item.user.name} · {item.user.email}</option>)}</select></label><button className="btn btn-secondary" disabled={linkBusy || !linkId}>{linkBusy ? "Linking…" : "Link account to this guide"}</button>{linkMessage && <p className="member-success" role="status">{linkMessage}</p>}{linkError && <p className="account-error" role="alert">{linkError}</p>}</form>}
    <form className="admin-verification-form" onSubmit={event => void save(event)}>
      <label>Verified {LANGUAGE_LABELS[language]} level<select value={level} onChange={e => setLevel(Number(e.target.value))} disabled={busy}>{[1, 2, 3].map(value => <option key={value} value={value}>Level {value} · {LEVEL_LABELS[value]}</option>)}</select></label>
      <label>Valid for<select value={validity} onChange={e => setValidity(Number(e.target.value))} disabled={busy}><option value={30}>30 days</option><option value={90}>90 days</option><option value={180}>180 days</option><option value={365}>1 year</option></select></label>
      <label className="admin-verification-reason">Reason for this change<textarea value={reason} onChange={e => setReason(e.target.value)} maxLength={500} rows={2} placeholder="For example, existing qualifications checked or a level adjustment." disabled={busy} required /></label>
      <div className="admin-verification-actions"><button className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : state?.badge ? "Update verified level" : "Verify guide instantly"}</button><button className="btn btn-secondary" type="button" disabled={busy || !state?.badge} onClick={() => void save(null, true)}>Revoke verification</button>{guide.publicly_listed && <a href={`${touristUrl()}/guides/${guide.worker.id}?language=${language}`} target="_blank" rel="noreferrer">View public profile ↗</a>}</div>
    </form>
    <p className="admin-verification-note">Admin approval is labelled separately from exam results. Each change is recorded with your name and reason.</p>
    {message && <p className="member-success" role="status">{message}</p>}{error && <p className="account-error" role="alert">{error}</p>}
    {guide.history.length > 0 && <details className="admin-verification-history"><summary>Verification history ({guide.history.length})</summary><ol>{guide.history.map(event => <li key={event.id}><strong>{LANGUAGE_LABELS[event.language]} · {event.new_level === null ? "Verification revoked" : `Level ${event.previous_level ?? "unverified"} → ${event.new_level}`}</strong><span>{event.created_on} · {event.admin_name}</span><p>{event.reason}</p></li>)}</ol></details>}
  </article>;
}

function RegisteredGuides({ onChanged }: { onChanged: () => void }) {
  const accounts = useAdminData<AccountProfile[]>("/admin/accounts");
  const [selected, setSelected] = useState("");
  const [town, setTown] = useState("");
  const [job, setJob] = useState("guide");
  const [language, setLanguage] = useState<Language>("de");
  const [level, setLevel] = useState(2);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const guides = accounts.data?.filter(item => item.user.role === "guide");
  function choose(id: string) {
    setSelected(id); setMessage(""); setError("");
    const profile = guides?.find(item => item.user.id === Number(id));
    setTown(profile?.worker?.town ?? ""); setJob(profile?.worker?.job ?? "guide");
  }
  async function activate(event: FormEvent) {
    event.preventDefault(); if (busy) return;
    setBusy(true); setError(""); setMessage("");
    try {
      await accountRequest(`/admin/accounts/${selected}/activate-guide`, { town, job, language, level, reason, validity_days: 365 });
      setMessage(`Guide approved at ${LANGUAGE_LABELS[language]} Level ${level}. ${level >= 2 ? "Enabled, published accounts can now appear on the tourist site." : "Level 2 is needed to appear publicly."}`);
      accounts.reload(); onChanged();
    } catch (failure) { setError(failure instanceof Error ? failure.message : "Approval failed."); }
    finally { setBusy(false); }
  }
  return <section className="member-card registered-guides"><span className="account-kicker">REGISTERED SKILLVOYAGE GUIDES</span><h2>Quick level approval</h2><p>Choose any registered guide, including new learners who have not finished onboarding. Complete their work details and approve a language level here.</p>
    {accounts.error && <p className="alert" role="alert">{accounts.error} <button onClick={accounts.reload}>Retry</button></p>}
    <form className="admin-verification-form" onSubmit={event => void activate(event)}>
      <label className="admin-verification-reason">Registered guide<select value={selected} onChange={e => choose(e.target.value)} required><option value="">Choose a registered guide…</option>{guides?.map(item => <option key={item.user.id} value={item.user.id}>{item.user.name} · {item.user.email}{!item.user.enabled ? " · suspended" : ""}</option>)}</select></label>
      <label>Service town<input value={town} onChange={e => setTown(e.target.value)} maxLength={80} required /></label>
      <label>Work type<select value={job} onChange={e => setJob(e.target.value)}>{["guide", "driver", "host", "vendor", "restaurant", "other"].map(value => <option key={value} value={value}>{value}</option>)}</select></label>
      <label>Language<select value={language} onChange={e => setLanguage(e.target.value as Language)}>{Object.entries(LANGUAGE_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
      <label>Verified level<select value={level} onChange={e => setLevel(Number(e.target.value))}>{[1, 2, 3].map(value => <option key={value} value={value}>Level {value} · {LEVEL_LABELS[value]}{value === 2 ? " · public minimum" : ""}</option>)}</select></label>
      <label className="admin-verification-reason">Approval reason<textarea value={reason} onChange={e => setReason(e.target.value)} maxLength={500} rows={2} required placeholder="Why is this level being approved?" /></label>
      <div className="admin-verification-actions"><button className="btn btn-primary" disabled={busy || !selected}>{busy ? "Approving…" : "Approve registered guide"}</button><button type="button" className="btn btn-secondary" onClick={accounts.reload}>Refresh registrations</button></div>
    </form>{guides?.length === 0 && <p>No guide accounts have registered yet.</p>}{message && <p className="success" role="status">{message}</p>}{error && <p className="alert" role="alert">{error}</p>}
  </section>;
}
