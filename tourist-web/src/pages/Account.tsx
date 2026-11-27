import { useEffect, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { accountRequest, useAuth, type AccountProfile } from "../auth";
import { api } from "../api";
import type { Booking } from "../types";
import MyTrips from "./MyBookings";
import GuideInbox from "./GuideInbox";
import GuideReviews from "../components/GuideReviews";

export const workerUrl = () => import.meta.env.VITE_WORKER_URL ?? `${window.location.protocol}//${window.location.hostname}:5173`;

export function DashboardLayout({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState("");
  return <div className="member-layout">
    <aside className="member-sidebar">
      <Link className="member-back" to="/">← Back to exploring</Link>
      <div className="member-identity"><span className="member-avatar">{user?.name.slice(0, 1).toUpperCase()}</span><h2>{user?.name}</h2><span className="member-role">{user?.role === "tourist" ? "Traveller" : "Local guide"}</span></div>
      <nav aria-label="Your account" className="member-nav">
        {user?.role === "guide" && <NavLink to="/guide-dashboard">▦ <span>Guide dashboard</span></NavLink>}
        <NavLink to="/profile" end>◉ <span>My profile</span></NavLink>
        {user?.role === "tourist" && <NavLink to="/trips">▤ <span>My bookings</span></NavLink>}
        {user?.role === "guide" && <a href={`${workerUrl()}/profile`}>✧ <span>Learning & skills ↗</span></a>}
        <NavLink to="/search">⌕ <span>Explore local guides</span></NavLink>
      </nav>
      <div className="member-sidebar-bottom"><p>Good journeys begin<br />with a human connection.</p><button onClick={() => { void logout().then(() => navigate("/login")).catch(() => setError("Sign out failed. Please try again.")); }}>↪ Sign out</button>{error && <p role="alert">{error}</p>}</div>
    </aside>
    <div className="member-main">{children}</div>
  </div>;
}

export function useAccountProfile() {
  const [profile, setProfile] = useState<AccountProfile | null>(null);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let current = true;
    accountRequest<AccountProfile>("/account").then(value => { if (current) { setProfile(value); setError(""); } }).catch(reason => { if (current) setError(reason instanceof Error ? reason.message : "Your profile couldn't load."); });
    return () => { current = false; };
  }, [revision]);
  return { profile, setProfile, error, reload: () => setRevision(value => value + 1) };
}

export function ProfileEditor({ profile, onSaved }: { profile: AccountProfile; onSaved: (profile: AccountProfile) => void }) {
  const { setUser } = useAuth();
  const [name, setName] = useState(profile.user.name);
  const [phone, setPhone] = useState(profile.user.phone);
  const [country, setCountry] = useState(profile.user.country);
  const [bio, setBio] = useState(profile.user.bio);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  async function save(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(""); setMessage("");
    try {
      const result = await accountRequest<AccountProfile>("/account/profile", { name, phone, country, bio });
      onSaved(result); setUser(result.user); setMessage("Your profile has been updated.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Profile couldn't save."); }
    finally { setBusy(false); }
  }
  return <section className="member-card"><div className="member-section-title"><div><span className="account-kicker">THE DETAILS</span><h2>Make yourself at home</h2></div><span className="member-small-tag">Profile settings</span></div><form className="account-form profile-form" onSubmit={save}>
    <label>Full name<input value={name} onChange={e => setName(e.target.value)} maxLength={60} required /></label>
    <label>Email address<input value={profile.user.email} readOnly /><small>Your sign-in email.</small></label>
    <label>Phone number <small>(optional)</small><input type="tel" autoComplete="tel" value={phone} onChange={e => setPhone(e.target.value)} maxLength={40} /></label>
    <label>Home country <small>(optional)</small><input autoComplete="country-name" value={country} onChange={e => setCountry(e.target.value)} maxLength={80} /></label>
    <label className="profile-form-wide">{profile.user.role === "guide" ? "About you · shown on your guide profile" : "A little about you"}<textarea value={bio} onChange={e => setBio(e.target.value)} maxLength={1000} rows={4} /></label>
    <div className="profile-save"><button className="account-primary" disabled={busy}>{busy ? "Saving…" : "Save changes"}</button>{message && <p className="member-success" role="status">{message}</p>}{error && <p className="account-error" role="alert">{error}</p>}</div>
  </form></section>;
}

export default function ProfilePage() {
  const { profile, setProfile, error, reload } = useAccountProfile();
  const [bookings, setBookings] = useState<Booking[]>([]);
  const [bookingError, setBookingError] = useState(false);
  useEffect(() => { api.myBookings().then(setBookings).catch(() => setBookingError(true)); }, []);
  if (!profile) return <DashboardLayout><div className="account-state" role="status">{error || "Loading your profile…"}{error && <button onClick={reload}>Try again</button>}</div></DashboardLayout>;
  const active = bookings.filter(trip => trip.status === "requested" || trip.status === "accepted");
  return <DashboardLayout>
    <header className="member-page-heading"><div><span className="account-kicker">YOUR LITTLE CORNER OF SRI LANKA</span><h1>My profile</h1><p>A familiar place for your plans and personal details.</p></div><span className="member-small-tag">Member since {profile.user.created_on.slice(0, 4)}</span></header>
    <section className="member-welcome"><div><span className="member-welcome-label">IT’S GOOD TO SEE YOU</span><h2>Ayubowan, {profile.user.name.split(" ")[0]}.</h2><p>{profile.user.role === "tourist" ? "A new experience is always around the corner. Where will you go next?" : "Your learning journey and local connections, all in one place."}</p><Link className="btn btn-primary" to={profile.user.role === "guide" ? "/guide-dashboard" : "/search"}>{profile.user.role === "guide" ? "Open guide dashboard" : "Find my next local guide"} →</Link></div></section>
    <div className="member-stats"><div><span>◷</span><strong>{active.length}</strong><p>Current bookings</p></div><div><span>✓</span><strong>{bookings.filter(trip => trip.status === "completed").length}</strong><p>Completed journeys</p></div><div><span>♡</span><strong>{bookings.filter(trip => trip.reviewed).length}</strong><p>Reviews shared</p></div></div>
    {bookingError && <p className="alert" role="alert">Booking totals couldn’t load. <Link to="/trips">Open your bookings to try again.</Link></p>}
    {profile.user.role === "tourist" && <section className="member-card member-next"><div><h2>Your next chapter</h2><p>{active.length ? `${active.length} booking${active.length === 1 ? " is" : "s are"} in progress. See your guide’s response and trip details.` : "No plans on the calendar yet. Your next story is waiting."}</p></div><Link className="btn btn-secondary" to="/trips">View my bookings →</Link></section>}
    <ProfileEditor profile={profile} onSaved={setProfile} />
  </DashboardLayout>;
}

export function BookingsPage() { return <DashboardLayout><MyTrips /></DashboardLayout>; }

export function GuideDashboard() {
  const { profile, error, reload } = useAccountProfile();
  if (!profile) return <DashboardLayout><div className="account-state" role="status">{error || "Opening your guide dashboard…"}{error && <button onClick={reload}>Try again</button>}</div></DashboardLayout>;
  const verified = profile.publicly_listed;
  return <DashboardLayout>
    <header className="member-page-heading"><div><span className="account-kicker">LOCAL KNOWLEDGE. REAL CONNECTIONS.</span><h1>Guide dashboard</h1><p>Welcome back, {profile.user.name.split(" ")[0]}. Your next guests start here.</p></div><span className={`member-verification ${verified ? "is-verified" : ""}`}>{verified ? "✓ Language verified" : "◷ In training"}</span></header>
    <section className="guide-learning-banner"><div><span className="account-kicker">YOUR SKILLS OPEN DOORS</span><h2>{verified ? "Ready for your next connection." : "Your guide journey is taking shape."}</h2><p>{verified ? "Your verified language skills appear on your public guide profile. Keep practising and grow your skills." : "Reach verified Level 2 (Helper) to appear on the tourist site. Pass your language assessments or ask the administrator to approve your level. Your account and listing must also be enabled."}</p><div className="row"><a className="btn btn-primary" href={`${workerUrl()}/profile`}>Continue learning ↗</a>{verified && profile.user.worker_id && <Link className="btn btn-secondary" to={`/guides/${profile.user.worker_id}?language=${profile.badges.find(badge => badge.level >= 2)?.language ?? "de"}`}>View public profile</Link>}</div></div><span className="guide-learning-symbol" aria-hidden="true">✧</span></section>
    {!profile.user.listed && <p className="alert" role="status">Your public listing is currently hidden. Your existing bookings are still available below.</p>}
    {!profile.user.worker_id && <p className="member-notice">New guide? Start your work and language profile in SkillVoyageAI. Already have a guide profile? Your administrator can link it to this account.</p>}
    <GuideInbox />
    <GuideReviews reviews={profile.reviews} />
  </DashboardLayout>;
}
