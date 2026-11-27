import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { accountRequest, useAuth, type AccountProfile } from "../auth";

export function touristSiteUrl() {
  return import.meta.env.VITE_TOURIST_URL ?? `${window.location.protocol}//${window.location.hostname}:5174`;
}

export default function AccountProfilePage() {
  const { user, setUser, logout } = useAuth();
  const navigate = useNavigate();
  const [profile, setProfile] = useState<AccountProfile | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let current = true;
    accountRequest<AccountProfile>("/account").then(value => { if (current) { setProfile(value); setError(""); } }).catch(reason => { if (current) setError(reason instanceof Error ? reason.message : "Your profile couldn't load."); });
    return () => { current = false; };
  }, [revision]);
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true); setError(""); setMessage("");
    try {
      const result = await accountRequest<AccountProfile>("/account/profile", Object.fromEntries(data));
      setProfile(result); setUser(result.user); setMessage("Your profile is saved on both sites.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Your changes couldn't save."); }
    finally { setBusy(false); }
  }
  if (!profile) return <main id="main-content" className="content-page account-state">{error || "Opening your profile…"}{error && <button onClick={() => setRevision(n => n + 1)}>Try again</button>}</main>;
  const conversation = profile.conversations[0];
  return <main id="main-content" className="content-page learning-account">
    <header className="interview-heading"><div><p className="eyebrow">YOUR SKILLS. YOUR NEXT CHAPTER.</p><h1>Hello, {user?.name.split(" ")[0]}.</h1><p>Your learning, professional profile, and guide account stay connected.</p></div><button className="pill-link" onClick={() => { void logout().then(() => navigate("/login")).catch(() => setError("Sign out failed. Please try again.")); }}>Sign out</button></header>
    <div className="learning-account-grid"><section className="glass-panel learning-account-card"><span className="eyebrow">LEARNING JOURNEY</span><h2>{conversation ? conversation.stage === "ready" ? "Your roadmap is waiting." : "Let’s finish your introduction." : "Start with your story."}</h2><p>{conversation ? "Continue exactly where you left off. Your progress is saved to your account." : "Tell your coach about your work, local knowledge, and the language you want to learn."}</p>{user?.role === "guide" || user?.role === "admin" ? <Link className="primary-button" to={conversation ? `/worker?conversation=${conversation.id}` : "/"}>{conversation ? "Continue my journey →" : "Build my learning plan →"}</Link> : <a className="primary-button" href={`${touristSiteUrl()}/profile`}>Open traveller profile ↗</a>}</section>
      <section className="glass-panel learning-account-card"><span className="eyebrow">GUIDE PROFILE</span><h2>{profile.verification === "verified" ? "Language verified" : profile.worker ? "Skills in progress" : "Your opportunity starts here"}</h2><p>{profile.verification === "verified" ? "Your active language badges appear on your public guide profile." : "A passed language assessment earns a verified badge. Practice assessments do not issue badges."}</p><div className="learning-badges">{profile.badges.map(badge => <span className="pill-link" key={`${badge.language}-${badge.level}`}>{badge.language.toUpperCase()} · Level {badge.level} · {badge.source === "admin" ? "Admin verified" : `${badge.score}/100`}</span>)}</div>{user?.role === "guide" && <a className="pill-link" href={`${touristSiteUrl()}/guide-dashboard`}>My bookings & guide dashboard ↗</a>}{user?.role === "admin" && <a className="pill-link" href={`${touristSiteUrl()}/admin`}>Administration ↗</a>}{profile.worker && <p className="composer-hint">{profile.worker.town} · {profile.user.listed ? "Directory listing enabled" : "Directory listing hidden"}</p>}</section>
    </div>
    <section className="glass-panel learning-account-card"><h2>My profile</h2><p>Your name and guide biography are shared with Trust Guide. Contact details stay private.</p><form className="account-form learning-profile-form" onSubmit={save} key={profile.user.id}>
      <label>Your name<input name="name" defaultValue={profile.user.name} maxLength={60} required /></label><label>Email<input value={profile.user.email} readOnly /></label><label>Phone (optional)<input name="phone" type="tel" defaultValue={profile.user.phone} maxLength={40} /></label><label>Home country (optional)<input name="country" defaultValue={profile.user.country} maxLength={80} /></label><label className="profile-form-wide">Guide biography<textarea name="bio" defaultValue={profile.user.bio} maxLength={1000} rows={4} /></label><div className="profile-save"><button className="primary-button" disabled={busy}>{busy ? "Saving…" : "Save profile"}</button>{message && <p role="status">{message}</p>}{error && <p className="account-error" role="alert">{error}</p>}</div>
    </form></section>
  </main>;
}
