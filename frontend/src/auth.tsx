import { createContext, useCallback, useContext, useEffect, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from "react-router-dom";

export type Role = "tourist" | "guide";
export interface Account {
  id: number; email: string; name: string; role: Role; worker_id: number | null;
  enabled: boolean; listed: boolean; phone: string; country: string; bio: string; created_on: string;
}
export interface AccountProfile {
  user: Account;
  conversations: { id: string; stage: string; language: string | null }[];
  worker: { id: number; name: string; town: string; job: string; strengths: string[] } | null;
  verification: "verified" | "in_training" | "not_started";
  publicly_listed: boolean; minimum_public_level: number;
  reviews: { id: number; rating: number; comment: string; created_on: string }[];
  badges: { language: string; level: number; score: number | null; expires_on: string; source: "exam" | "admin" }[];
}

const BASE: string = import.meta.env.VITE_API_URL ?? "/api";
export async function accountRequest<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    method: body === undefined ? "GET" : "POST", credentials: "include",
    headers: { "Content-Type": "application/json", "X-SkillVoyage-Request": "1" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => null) as { detail?: unknown } | null;
  if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Please check your details and try again.");
  return data as T;
}

interface AuthState {
  user: Account | null; loading: boolean; error: string;
  refresh: () => Promise<void>; setUser: (user: Account | null) => void; logout: () => Promise<void>;
}
const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Account | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const refresh = useCallback(async () => {
    try { const result = await accountRequest<{ user: Account | null }>("/auth/me"); setUser(result.user); setError(""); }
    catch { setError("We couldn't connect to your account. Please try again."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => {
    void refresh();
    const focus = () => { void refresh(); };
    window.addEventListener("focus", focus);
    return () => window.removeEventListener("focus", focus);
  }, [refresh]);
  async function logout() { await accountRequest("/auth/logout", {}); setUser(null); }
  return <AuthContext.Provider value={{ user, loading, error, refresh, setUser, logout }}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("AuthProvider is required");
  return context;
}

export function RequireAccount({ children, role }: { children: ReactNode; role?: Role }) {
  const { user, loading, error, refresh } = useAuth();
  const location = useLocation();
  if (loading) return <div className="account-state" role="status">Opening your account…</div>;
  if (error) return <div className="account-state" role="alert"><p>{error}</p><button className="account-primary" onClick={() => void refresh()}>Try again</button></div>;
  if (!user) return <Navigate to={`/login?next=${encodeURIComponent(location.pathname + location.search)}${role === "guide" ? "&role=guide" : ""}`} replace />;
  if (role && user.role !== role) return <div className="account-state"><h1>A {role} account is needed</h1><p>You are signed in as {user.name}, a {user.role}.</p><Link to="/profile">Open my profile</Link></div>;
  return <>{children}</>;
}

export function AuthPage({ site = "tourist" }: { site?: "tourist" | "worker" }) {
  const { user, setUser, loading, logout } = useAuth();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const location = useLocation();
  const signup = location.pathname === "/signup";
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const requestedRole = params.get("role");
  const role: Role = site === "worker" || requestedRole === "guide" ? "guide" : "tourist";
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const defaultPath = (account: Account) => site === "worker" ? "/profile" : account.role === "guide" ? "/guide-dashboard" : "/profile";
  const destination = (account: Account) => {
    const next = params.get("next");
    return next?.startsWith("/") && !next.startsWith("//") && !next.startsWith("/login") && !next.startsWith("/signup") ? next : defaultPath(account);
  };
  if (!loading && user?.role === role) return <Navigate to={destination(user)} replace />;
  if (!loading && user && user.role !== role) return <div className="account-state"><h1>{role === "guide" ? "Guide sign in" : "Traveller sign in"}</h1><p>You are signed in with a {user.role === "guide" ? "guide" : "traveller"} account. This entrance is for {role === "guide" ? "guides" : "travellers"}.</p><button className="account-primary" onClick={() => void logout().catch(() => setError("Sign out failed. Try again."))}>Sign out and switch account</button>{error && <p role="alert">{error}</p>}</div>;
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    setError("");
    if (signup && password !== confirm) { setError("Your passwords do not match."); return; }
    setBusy(true);
    try {
      const result = await accountRequest<{ user: Account }>(signup ? "/auth/signup" : "/auth/login", { email, password, role, ...(signup ? { name } : {}) });
      setUser(result.user);
      navigate(destination(result.user), { replace: true });
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Sign-in failed. Please try again."); }
    finally { setBusy(false); }
  }
  const query = params.toString() ? `?${params.toString()}` : "";
  return <div className={`account-auth ${site === "worker" ? "worker-account" : ""}`}>
    <section className="account-auth-story">
      <span className="account-kicker">{site === "worker" || role === "guide" ? "YOUR NEXT CHAPTER" : "LESS PLANNING. MORE DISCOVERING."}</span>
      <h1>{site === "worker" || role === "guide" ? <>Your skills.<br />A world of opportunity.</> : <>Great journeys<br />start with a local.</>}</h1>
      <p>{site === "worker" || role === "guide" ? "One account for your learning journey, verified language skills, and guide bookings." : "Find your people, keep your plans together, and experience Sri Lanka through local eyes."}</p>
      <div className="account-story-note"><span>✧</span><div><strong>One account. Every step.</strong><p>{role === "guide" ? "Your guide account connects learning and guide bookings." : "Your traveller account keeps your bookings and reviews together."}</p></div></div>
    </section>
    <section className="account-auth-card">
      <span className="account-kicker">{signup ? "MAKE IT YOURS" : "WELCOME BACK"}</span>
      <h2>{signup ? role === "guide" ? "Create a guide account" : "Create a traveller account" : role === "guide" || site === "worker" ? "Guide sign in" : "Traveller sign in"}</h2>
      <p className="account-muted">{signup ? "A little about you, then you're ready to go." : "Your bookings, progress, and next adventure are waiting."}</p>
      <form onSubmit={submit} className="account-form">

        {signup && <label>Your name<input autoComplete="name" value={name} onChange={e => setName(e.target.value)} maxLength={60} required /></label>}
        <label>Email address<input type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} maxLength={254} required /></label>
        <label>Password<input type="password" autoComplete={signup ? "new-password" : "current-password"} minLength={signup ? 10 : undefined} maxLength={128} value={password} onChange={e => setPassword(e.target.value)} required />{signup && <small>At least 10 characters.</small>}</label>
        {signup && <label>Confirm password<input type="password" autoComplete="new-password" maxLength={128} value={confirm} onChange={e => setConfirm(e.target.value)} required /></label>}
        {error && <p className="account-error" role="alert">{error}</p>}
        <button className="account-primary" disabled={busy || loading}>{busy ? "Please wait…" : signup ? "Create account →" : "Sign in →"}</button>
      </form>
      {site === "tourist" && <p className="account-auth-switch">{role === "guide" ? "Travelling instead?" : "Are you a local guide?"} <Link to={`${signup ? "/signup" : "/login"}${role === "guide" ? "" : "?role=guide"}`}>{role === "guide" ? "Traveller sign in" : "Guide sign in"}</Link></p>}
      <p className="account-auth-switch">{signup ? "Already part of the journey?" : "New around here?"} <Link to={`${signup ? "/login" : "/signup"}${query}`}>{signup ? "Sign in" : "Create an account"}</Link></p>
      <p className="account-fine-print">{role === "guide" || site === "worker" ? "Already an existing guide? Sign in with your linked account. Ask your administrator to connect your existing profile if needed." : "Your trips are saved to your account, so you can return on any device."}</p>
    </section>
  </div>;
}
