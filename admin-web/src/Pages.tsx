import { useState } from "react";
import { Link } from "react-router-dom";
import { accountRequest, touristUrl, useAdminData, type AccountProfile } from "./api";
import { LANGUAGE_LABELS, type Booking, type Guide } from "./types";
import { PageHeading } from "./App";

function State({ error, loading, retry }: { error: string; loading: boolean; retry: () => void }) {
  if (error) return <p className="alert" role="alert">{error} <button onClick={retry}>Try again</button></p>;
  return loading ? <p className="loading-text" role="status">Loading shared platform data…</p> : null;
}

export function Overview() {
  const { data, error, reload } = useAdminData<Record<string, number>>("/admin/overview");
  return <><PageHeading title="Platform overview" description="One view of SkillVoyage learning and the tourist booking platform." /><State error={error} loading={!data} retry={reload} />{data && <>
    <section className="console-welcome"><div><span className="eyebrow">CONNECTED BY ONE DATABASE</span><h2>Your platform, at a glance.</h2><p>Manage accounts, support local guides, and keep track of every learning journey and trip.</p><Link className="btn btn-primary" to="/guides">Manage guides →</Link></div><div className="welcome-mark" aria-hidden="true">✧</div></section>
    <div className="overview-stats">{[["accounts", "Registered accounts", "◉"], ["workers", "Worker profiles", "✧"], ["verified_guides", "Verified guides", "✓"], ["bookings", "Total bookings", "▦"]].map(([key, title, icon]) => <article className="stat-card" key={key}><span>{icon}</span><p>{title}</p><strong>{data[key]}</strong></article>)}</div>
    <div className="overview-columns"><section className="panel"><div className="panel-heading"><div><span className="eyebrow">SKILLVOYAGEAI</span><h2>Learning & workers</h2></div><Link to="/learning">View activity →</Link></div><div className="metric-list">{[["guide_accounts", "Guide accounts"], ["sessions", "Learning sessions"], ["active_sessions", "Active sessions"], ["exams", "Assessments"]].map(([key, label]) => <div key={key}><span>{label}</span><strong>{data[key]}</strong></div>)}</div></section><section className="panel"><div className="panel-heading"><div><span className="eyebrow">TOURIST PLATFORM</span><h2>Travellers & experiences</h2></div><Link to="/bookings">View bookings →</Link></div><div className="metric-list">{[["travellers", "Traveller accounts"], ["pending_bookings", "Pending trip requests"], ["completed_bookings", "Completed trips"], ["reviews", "Traveller reviews"]].map(([key, label]) => <div key={key}><span>{label}</span><strong>{data[key]}</strong></div>)}</div></section></div>
    <section className="panel"><div className="panel-heading"><h2>Your next action</h2><span className="subtle">Platform controls</span></div><div className="quick-actions"><Link to="/accounts"><span>◉</span><strong>Manage accounts</strong><small>Profiles, access, and worker linking →</small></Link><Link to="/guides"><span>✧</span><strong>Control verification</strong><small>Approve guides and adjust language levels →</small></Link><Link to="/reviews"><span>☆</span><strong>Review feedback</strong><small>See what travellers are saying →</small></Link></div></section>
  </>}</>;
}

export function Accounts() {
  const { data, error, reload } = useAdminData<AccountProfile[]>("/admin/accounts");
  const workers = useAdminData<Guide[]>("/admin/workers");
  const [query, setQuery] = useState("");
  const [role, setRole] = useState("all");
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const [message, setMessage] = useState("");
  const [editing, setEditing] = useState<number | null>(null);
  const linked = new Set(data?.map(item => item.user.worker_id));
  const visible = data?.filter(item => (role === "all" || item.user.role === role) && `${item.user.name} ${item.user.email} ${item.worker?.town ?? ""}`.toLowerCase().includes(query.toLowerCase()));
  async function change(id: number, action: string, body: unknown) {
    if (busy) return; setBusy(true); setFailure(""); setMessage("");
    try { await accountRequest(`/admin/accounts/${id}/${action}`, body); reload(); setEditing(null); setMessage("Account updated across the platform."); }
    catch (reason) { setFailure(reason instanceof Error ? reason.message : "The account couldn't be changed."); }
    finally { setBusy(false); }
  }
  return <><PageHeading title="Accounts & profiles" description="Manage traveller and guide accounts across both sites. Console operators are kept separate." /><State error={error} loading={!data} retry={reload} />{failure && <p className="alert" role="alert">{failure}</p>}{message && <p className="success" role="status">{message}</p>}
    <section className="panel"><div className="filter-bar"><label>Search accounts<input value={query} onChange={e => setQuery(e.target.value)} placeholder="Name, email or town…" /></label><label>Account type<select value={role} onChange={e => setRole(e.target.value)}><option value="all">All accounts</option><option value="guide">Guides / workers</option><option value="tourist">Travellers</option></select></label><span className="result-count">{visible?.length ?? 0} accounts</span></div>
    <div className="people-list">{visible?.map(profile => <article className="person-card" key={profile.user.id}><div className="person-heading"><span className="person-avatar">{profile.user.name[0]?.toUpperCase()}</span><div><h3>{profile.user.name}</h3><p>{profile.user.email}</p></div><span className={`status status-${profile.user.enabled ? "accepted" : "declined"}`}>{profile.user.enabled ? profile.user.role === "guide" ? "Guide" : "Traveller" : "Suspended"}</span></div><div className="person-meta"><span>Account #{profile.user.id}</span><span>Joined {profile.user.created_on}</span>{profile.worker && <span>{profile.worker.town} · Worker #{profile.worker.id}</span>}{profile.user.role === "guide" && <span>{profile.verification === "verified" ? "Language verified" : "Not yet verified"} · {profile.user.listed ? "Listing enabled" : "Listing hidden"}</span>}</div>
      <div className="person-actions"><button className="btn btn-secondary" disabled={busy} onClick={() => setEditing(editing === profile.user.id ? null : profile.user.id)}>Edit profile</button><button className="btn btn-secondary" disabled={busy} onClick={() => void change(profile.user.id, "access", { enabled: !profile.user.enabled, listed: profile.user.listed })}>{profile.user.enabled ? "Suspend account" : "Restore account"}</button>{profile.user.role === "guide" && <button className="btn btn-secondary" disabled={busy} onClick={() => void change(profile.user.id, "access", { enabled: profile.user.enabled, listed: !profile.user.listed })}>{profile.user.listed ? "Hide listing" : "Publish listing"}</button>}
      {profile.user.role === "guide" && !profile.user.worker_id && !profile.conversations.length && <label className="link-worker">Link existing worker<select aria-label={`Link worker to ${profile.user.name}`} value="" disabled={busy || !workers.data} onChange={e => { if (e.target.value) void change(profile.user.id, "worker", { worker_id: Number(e.target.value) }); }}><option value="">Choose a worker…</option>{workers.data?.filter(worker => !linked.has(worker.id)).map(worker => <option key={worker.id} value={worker.id}>{worker.name} · {worker.town} · #{worker.id}</option>)}</select></label>}
      {profile.worker && <Link className="text-link" to="/guides">Manage verified levels →</Link>}</div>
      {editing === profile.user.id && <form className="profile-edit" onSubmit={e => { e.preventDefault(); void change(profile.user.id, "profile", Object.fromEntries(new FormData(e.currentTarget))); }}><label>Full name<input name="name" defaultValue={profile.user.name} maxLength={60} required /></label><label>Phone<input name="phone" defaultValue={profile.user.phone} maxLength={40} /></label><label>Country<input name="country" defaultValue={profile.user.country} maxLength={80} /></label><label className="wide">Biography<textarea name="bio" defaultValue={profile.user.bio} rows={3} maxLength={1000} /></label><div className="wide person-actions"><button className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save profile"}</button><button type="button" className="btn btn-secondary" onClick={() => setEditing(null)}>Cancel</button></div></form>}
    </article>)}</div>{visible?.length === 0 && <p className="empty-state">No accounts match this search.</p>}{workers.error && <p className="alert" role="alert">Worker linking is unavailable. {workers.error}</p>}</section>
  </>;
}

export function Bookings() {
  const { data, error, reload } = useAdminData<Booking[]>("/admin/bookings");
  const [filter, setFilter] = useState("all");
  const [query, setQuery] = useState("");
  const visible = data?.filter(item => (filter === "all" || item.status === filter) && `${item.tourist_name} ${item.worker_name} ${item.worker_town}`.toLowerCase().includes(query.toLowerCase()));
  return <><PageHeading title="Bookings" description="Every trip request and its current status, across all travellers and guides." /><State error={error} loading={!data} retry={reload} /><section className="panel"><div className="filter-bar"><label>Search bookings<input value={query} onChange={e => setQuery(e.target.value)} placeholder="Traveller, guide or town…" /></label><label>Status<select value={filter} onChange={e => setFilter(e.target.value)}>{["all", "requested", "accepted", "completed", "declined"].map(value => <option key={value} value={value}>{value === "all" ? "All bookings" : value}</option>)}</select></label></div><div className="table-wrap"><table><thead><tr><th>Booking</th><th>Traveller</th><th>Guide</th><th>Language</th><th>Status</th><th>Requested</th></tr></thead><tbody>{visible?.map(trip => <tr key={trip.id}><td>#{trip.id}</td><td>{trip.tourist_name}</td><td>{trip.worker_name}<small>{trip.worker_town}</small></td><td>{LANGUAGE_LABELS[trip.language]}</td><td><span className={`status status-${trip.status}`}>{trip.status}</span>{trip.reviewed && <small>Review submitted</small>}</td><td>{trip.requested_on}<details><summary>Trip details</summary><p className="booking-message">{trip.message}</p>{trip.completed_on && <small>Completed {trip.completed_on}</small>}</details></td></tr>)}</tbody></table></div>{visible?.length === 0 && <p className="empty-state">No bookings match these filters.</p>}</section></>;
}

interface LearningSession { id: number; worker_id: number; worker_name: string; kind: string; language: string | null; level: number | null; status: string; started_on: string; outcome: Record<string, unknown> }
interface ActivityDetails { session?: LearningSession; turns?: { speaker: string; text: string }[]; messages?: { role: string; text: string }[]; profile?: Record<string, unknown>; stage?: string }
export function Learning() {
  const sessions = useAdminData<LearningSession[]>("/admin/sessions");
  const accounts = useAdminData<AccountProfile[]>("/admin/accounts");
  const [kind, setKind] = useState("all");
  const [query, setQuery] = useState("");
  const [details, setDetails] = useState<ActivityDetails | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const visible = sessions.data?.filter(item => (kind === "all" || item.kind === kind) && item.worker_name.toLowerCase().includes(query.toLowerCase()));
  async function inspect(path: string) { setBusy(true); setError(""); setDetails(null); try { setDetails(await accountRequest<ActivityDetails>(path)); } catch (failure) { setError(failure instanceof Error ? failure.message : "Activity couldn't load."); } finally { setBusy(false); } }
  return <><PageHeading title="Learning activity" description="Follow SkillVoyage onboarding, practice quests, placement and assessment sessions." /><State error={sessions.error || accounts.error} loading={!sessions.data || !accounts.data} retry={() => { sessions.reload(); accounts.reload(); }} />
    <section className="panel"><div className="panel-heading"><h2>Saved learning journeys</h2><Link to="/guides">Levels & verification →</Link></div><div className="journey-list">{accounts.data?.filter(item => item.conversations.length).map(item => <div key={item.user.id}><div><strong>{item.user.name}</strong><small>{item.user.email}</small></div>{item.conversations.map(conversation => <button key={conversation.id} className="btn btn-secondary" onClick={() => void inspect(`/admin/journeys/${encodeURIComponent(conversation.id)}`)}>{conversation.language?.toUpperCase() ?? "Discovery"} · {conversation.stage} →</button>)}</div>)}{accounts.data && !accounts.data.some(item => item.conversations.length) && <p className="empty-state">No account-owned learning journeys yet.</p>}</div></section>
    <section className="panel"><div className="filter-bar"><label>Search learners<input value={query} onChange={e => setQuery(e.target.value)} placeholder="Worker name…" /></label><label>Activity type<select value={kind} onChange={e => setKind(e.target.value)}>{["all", "quest", "exam", "placement", "interview"].map(value => <option value={value} key={value}>{value === "all" ? "All activity" : value}</option>)}</select></label></div><div className="table-wrap"><table><thead><tr><th>Session</th><th>Learner</th><th>Activity</th><th>Level</th><th>Status</th><th>Result</th><th /></tr></thead><tbody>{visible?.map(session => <tr key={session.id}><td>#{session.id}<small>{session.started_on}</small></td><td>{session.worker_name}</td><td>{session.kind}<small>{session.language?.toUpperCase()}</small></td><td>{session.level ?? "—"}</td><td>{session.status}</td><td>{typeof session.outcome.score === "number" ? `${session.outcome.score}/100` : "—"}{session.outcome.practice === true && <small>Practice only</small>}</td><td><button className="btn btn-secondary" onClick={() => void inspect(`/admin/sessions/${session.id}`)}>View</button></td></tr>)}</tbody></table></div>{visible?.length === 0 && <p className="empty-state">No learning sessions match these filters.</p>}</section>
    {busy && <p role="status">Loading activity details…</p>}{error && <p className="alert" role="alert">{error}</p>}{details && <section className="panel activity-detail" aria-label="Learning activity details"><div className="panel-heading"><h2>{details.session ? `Session #${details.session.id}` : "Discovery & placement"}</h2><button className="btn btn-secondary" onClick={() => setDetails(null)}>Close details</button></div>{details.profile && <dl className="profile-facts">{Object.entries(details.profile).filter(([, value]) => Boolean(value)).map(([key, value]) => <div key={key}><dt>{key.replace(/_/g, " ")}</dt><dd>{Array.isArray(value) ? value.join(", ") : String(value)}</dd></div>)}</dl>}<div className="transcript">{(details.turns?.map(turn => ({ role: turn.speaker, text: turn.text })) ?? details.messages ?? []).map((message, index) => <article key={index}><strong>{message.role}</strong><p>{message.text}</p></article>)}</div></section>}
  </>;
}

interface Review { id: number; worker_id: number; worker_name: string; town: string; rating: number; comment: string; created_on: string }
export function Reviews() {
  const { data, error, reload } = useAdminData<Review[]>("/admin/reviews");
  const [query, setQuery] = useState("");
  const visible = data?.filter(item => `${item.worker_name} ${item.town} ${item.comment}`.toLowerCase().includes(query.toLowerCase()));
  return <><PageHeading title="Traveller reviews" description="Feedback from the tourist platform, connected to each worker's profile." /><State error={error} loading={!data} retry={reload} /><section className="panel"><div className="filter-bar"><label>Search feedback<input value={query} onChange={e => setQuery(e.target.value)} placeholder="Guide, town or comment…" /></label><span className="result-count">{visible?.length ?? 0} reviews</span></div><div className="reviews-list">{visible?.map(review => <article key={review.id}><div><strong>{review.worker_name}</strong><span className="review-rating">{"★".repeat(review.rating)} <small>{review.rating}/5</small></span></div><small>{review.town} · {review.created_on} · Review #{review.id}</small><p>{review.comment || "Rating only — no comment provided."}</p><a href={`${touristUrl()}/guides/${review.worker_id}`} target="_blank" rel="noreferrer">View guide profile ↗</a></article>)}</div>{visible?.length === 0 && <p className="empty-state">No reviews match this search.</p>}</section></>;
}
