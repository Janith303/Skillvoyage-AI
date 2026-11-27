import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link, NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { accountRequest, touristUrl, workerUrl, type Administrator } from "./api";
import { Accounts, Bookings, Learning, Overview, Reviews } from "./Pages";
import GuideControls from "./GuideControls";

const links = [ ["/", "◈", "Overview"], ["/accounts", "◉", "Accounts & profiles"], ["/guides", "✧", "Guides & verification"], ["/learning", "▤", "Learning activity"], ["/bookings", "▦", "Bookings"], ["/reviews", "☆", "Reviews"] ];

export default function App() {
  const [administrator, setAdministrator] = useState<Administrator | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo(0, 0); }, [pathname]);
  useEffect(() => {
    let current = true;
    const check = () => { void accountRequest<{ administrator: Administrator | null }>("/admin/auth/me").then(result => { if (current) { setAdministrator(result.administrator); setError(""); } }).catch(() => { if (current) setError("The API couldn't be reached. Start the shared API and try again."); }).finally(() => { if (current) setLoading(false); }); };
    const expire = () => setAdministrator(null);
    check(); window.addEventListener("focus", check); window.addEventListener("admin-session-expired", expire);
    return () => { current = false; window.removeEventListener("focus", check); window.removeEventListener("admin-session-expired", expire); };
  }, []);
  async function logout() {
    try { await accountRequest("/admin/auth/logout", {}); setAdministrator(null); setError(""); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Sign out failed."); }
  }
  if (loading) return <div className="console-loading" role="status">Opening SkillVoyage Console…</div>;
  if (!administrator) return <Login onSignedIn={operator => { setAdministrator(operator); setError(""); }} connectionError={error} />;
  const page = links.find(([path]) => path === pathname)?.[2] ?? "Overview";
  return <div className="console-shell">
    <a className="skip-link" href="#main">Skip to content</a>
    <aside className="console-sidebar"><Link to="/" className="console-brand"><span>SV</span><div>SkillVoyage<small>ADMIN CONSOLE</small></div></Link><p className="nav-caption">PLATFORM MANAGEMENT</p><nav aria-label="Administration">{links.map(([path, icon, title]) => <NavLink to={path} end={path === "/"} key={path}><span>{icon}</span>{title}</NavLink>)}</nav><div className="console-sidebar-bottom"><span className="system-light" /> Shared platform database<p>SkillVoyageAI + Trust Guide</p><div className="operator"><span>A</span><div>{administrator.username}<small>Console administrator</small></div></div><button onClick={() => void logout()}>↪ Sign out</button></div></aside>
    <div className="console-workspace"><header className="console-topbar"><div><span>Workspace</span><strong>{page}</strong></div><div className="topbar-links"><a href={workerUrl()} target="_blank" rel="noreferrer">SkillVoyage ↗</a><a href={touristUrl()} target="_blank" rel="noreferrer">Tourist site ↗</a><button className="btn btn-secondary" onClick={() => setRevision(n => n + 1)}>↻ Refresh</button></div></header>
      <main id="main" className="console-main">{error && <p className="alert" role="alert">{error}</p>}<Routes key={revision}><Route path="/" element={<Overview />} /><Route path="/accounts" element={<Accounts />} /><Route path="/guides" element={<><PageHeading title="Guides & verification" description="Manage every SkillVoyage worker and their verified language levels." /><GuideControls onChanged={() => { /* Controls update their own saved state. */ }} /></>} /><Route path="/learning" element={<Learning />} /><Route path="/bookings" element={<Bookings />} /><Route path="/reviews" element={<Reviews />} /><Route path="/login" element={<Navigate to="/" replace />} /><Route path="*" element={<Navigate to="/" replace />} /></Routes></main>
    </div>
  </div>;
}

export function PageHeading({ title, description }: { title: string; description: string }) {
  return <header className="page-heading"><div><p className="eyebrow">SKILLVOYAGE CONTROL CENTRE</p><h1>{title}</h1><p>{description}</p></div><span className="console-tag">Administrator workspace</span></header>;
}

function Login({ onSignedIn, connectionError }: { onSignedIn: (administrator: Administrator) => void; connectionError: string }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function signIn(event: FormEvent) {
    event.preventDefault(); if (busy) return; setBusy(true); setError("");
    try { const result = await accountRequest<{ administrator: Administrator }>("/admin/auth/login", { username, password }); onSignedIn(result.administrator); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Sign in failed."); }
    finally { setBusy(false); }
  }
  return <main className="console-login"><section className="login-story"><div className="console-brand"><span>SV</span><div>SkillVoyage<small>ADMIN CONSOLE</small></div></div><div><p className="eyebrow">THE WHOLE PLATFORM, TOGETHER</p><h1>One control centre.<br />Every connection.</h1><p>Manage the people, learning journeys, and travel experiences that bring SkillVoyage to life.</p><div className="login-products"><span>✧ SkillVoyageAI<small>Skills & language learning</small></span><span>◈ Trust Guide<small>Guides & tourist bookings</small></span></div></div><p className="login-story-footer">Shared data. Clear oversight.</p></section><section className="login-form-panel"><div className="login-form"><span className="login-console-icon">◈</span><p className="eyebrow">ADMINISTRATOR ACCESS</p><h2>Welcome to your console</h2><p>Sign in to manage SkillVoyage and the tourist platform.</p><form onSubmit={event => void signIn(event)}><label>Username<input autoComplete="username" value={username} onChange={event => setUsername(event.target.value)} maxLength={80} required /></label><label>Password<input type="password" autoComplete="current-password" value={password} onChange={event => setPassword(event.target.value)} maxLength={128} required /></label>{(error || connectionError) && <p className="alert" role="alert">{error || connectionError}</p>}<button className="btn btn-primary" disabled={busy}>{busy ? "Signing in…" : "Open admin console →"}</button></form><p className="login-caption">Console access is separate from traveller and guide sign-in.</p></div></section></main>;
}
