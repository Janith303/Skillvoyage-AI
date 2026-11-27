import { useEffect, useState } from "react";
import { accountRequest, type AccountProfile } from "../auth";
import type { Booking, Guide } from "../types";
import { DashboardLayout } from "./Account";
import AdminGuides from "./AdminGuides";

export default function Admin() {
  const [accounts, setAccounts] = useState<AccountProfile[]>([]);
  const [workers, setWorkers] = useState<Guide[]>([]);
  const [bookings, setBookings] = useState<Booking[]>([]);
  const [tab, setTab] = useState("accounts");
  const [filter, setFilter] = useState("all");
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let current = true;
    Promise.all([accountRequest<AccountProfile[]>("/admin/accounts"), accountRequest<Guide[]>("/admin/workers"), accountRequest<Booking[]>("/admin/bookings")]).then(([a, w, b]) => { if (current) { setAccounts(a); setWorkers(w); setBookings(b); setError(""); } }).catch(reason => { if (current) setError(reason instanceof Error ? reason.message : "Administration couldn't load."); }).finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [revision]);
  async function change(id: number, path: string, body: unknown) {
    if (busy !== null) return;
    setBusy(id); setError("");
    try { await accountRequest(`/admin/accounts/${id}/${path}`, body); setRevision(value => value + 1); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "This change couldn't be saved."); }
    finally { setBusy(null); }
  }
  const visible = accounts.filter(item => (filter === "all" || item.user.role === filter) && `${item.user.name} ${item.user.email}`.toLowerCase().includes(query.toLowerCase()));
  const linked = new Set(accounts.map(item => item.user.worker_id));
  return <DashboardLayout>
    <header className="member-page-heading"><div><span className="account-kicker">PLATFORM OVERVIEW</span><h1>Administration</h1><p>People, guide profiles, and journeys in one place.</p></div><span className="member-small-tag">Admin workspace</span></header>
    <div className="member-stats"><div><span>◉</span><strong>{accounts.length}</strong><p>Registered accounts</p></div><div><span>✓</span><strong>{accounts.filter(a => a.user.role === "guide" && a.verification === "verified").length}</strong><p>Verified guide accounts</p></div><div><span>▤</span><strong>{bookings.length}</strong><p>Total bookings</p></div></div>
    <div className="member-tabs" role="tablist" aria-label="Administration sections"><button role="tab" aria-selected={tab === "accounts"} onClick={() => setTab("accounts")}>Accounts & guides</button><button role="tab" aria-selected={tab === "guides"} onClick={() => setTab("guides")}>Guide controls</button><button role="tab" aria-selected={tab === "bookings"} onClick={() => setTab("bookings")}>Booking activity</button></div>
    {tab === "guides" && <AdminGuides onChanged={() => setRevision(value => value + 1)} />}
    {error && <p className="alert" role="alert">{error} <button onClick={() => setRevision(value => value + 1)}>Retry</button></p>}
    {loading && <p role="status">Loading platform activity…</p>}
    {tab === "accounts" && <section className="member-card"><div className="member-section-title"><div><h2>People on the platform</h2><p>Manage access and listing visibility. Open Guide controls to adjust language verification and levels.</p></div></div><div className="admin-filters"><label className="sr-only" htmlFor="account-search">Search accounts</label><input id="account-search" value={query} onChange={e => setQuery(e.target.value)} placeholder="Search name or email…" /><label className="sr-only" htmlFor="account-role">Filter role</label><select id="account-role" value={filter} onChange={e => setFilter(e.target.value)}><option value="all">All roles</option><option value="tourist">Travellers</option><option value="guide">Guides</option><option value="admin">Admins</option></select></div>
      <div className="admin-people">{visible.map(item => <article className="admin-person" key={item.user.id}><div className="admin-person-heading"><span className="member-avatar small">{item.user.name[0]?.toUpperCase()}</span><div><h3>{item.user.name}</h3><p>{item.user.email}</p></div><span className={`status ${item.user.enabled ? "status-accepted" : "status-declined"}`}>{item.user.enabled ? item.user.role : "Suspended"}</span></div>
        {item.user.role === "guide" && <div className="admin-guide-info"><span className={`member-verification ${item.verification === "verified" ? "is-verified" : ""}`}>{item.verification === "verified" ? "✓ Verified" : "◷ Not verified"}</span><span>{item.worker ? `${item.worker.town} · Worker #${item.worker.id}` : "No worker profile linked"}</span>{item.badges.map(b => <span key={`${b.language}-${b.level}`}>{b.language.toUpperCase()} · Level {b.level}</span>)}</div>}
        {item.user.role !== "admin" && <div className="admin-actions"><button className="btn btn-secondary" disabled={busy !== null} onClick={() => void change(item.user.id, "access", { enabled: !item.user.enabled, listed: item.user.listed })}>{item.user.enabled ? "Suspend account" : "Restore account"}</button>{item.user.role === "guide" && <button className="btn btn-secondary" disabled={busy !== null} onClick={() => void change(item.user.id, "access", { enabled: item.user.enabled, listed: !item.user.listed })}>{item.user.listed ? "Hide guide listing" : "Publish guide listing"}</button>}
          {item.user.role === "guide" && item.user.worker_id === null && item.conversations.length === 0 && <label className="admin-worker-link">Link an existing guide<select aria-label={`Link existing worker to ${item.user.name}`} value="" disabled={busy !== null} onChange={e => { if (e.target.value) void change(item.user.id, "worker", { worker_id: Number(e.target.value) }); }}><option value="">Choose an existing worker…</option>{workers.filter(w => !linked.has(w.id)).map(w => <option value={w.id} key={w.id}>{w.name} · {w.town} · #{w.id}</option>)}</select></label>}
        </div>}
      </article>)}{!loading && visible.length === 0 && <p className="muted">No accounts match this search.</p>}</div>
    </section>}
    {tab === "bookings" && <section className="member-card"><h2>Booking activity</h2><p className="muted">All trip requests, including older records, with their current status.</p><div className="admin-table-wrap"><table className="admin-table"><thead><tr><th>Trip</th><th>Traveller</th><th>Guide</th><th>Requested</th><th>Status</th><th>Review</th></tr></thead><tbody>{bookings.map(b => <tr key={b.id}><td>#{b.id}</td><td>{b.tourist_name}</td><td>{b.worker_name}<small>{b.worker_town}</small></td><td>{b.requested_on}</td><td><span className={`status status-${b.status}`}>{b.status}</span></td><td>{b.reviewed ? "Reviewed" : "—"}</td></tr>)}</tbody></table></div>{!loading && bookings.length === 0 && <p className="muted">No bookings yet.</p>}</section>}
  </DashboardLayout>;
}
