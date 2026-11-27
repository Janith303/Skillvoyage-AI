import { useEffect } from "react";
import { Navigate, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { AuthPage, RequireAccount, useAuth } from "./auth";
import { BRAND } from "./brand";
import Assistant from "./components/Assistant";
import Home from "./pages/Home";
import Search from "./pages/Search";
import Guide from "./pages/Guide";
import RouteList from "./pages/Routes";
import ProfilePage, { BookingsPage, GuideDashboard } from "./pages/Account";

/** The tourist site: find a verified guide, request a trip, review it after it is completed. */
export default function App() {
  const { user, loading } = useAuth();
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo(0, 0); }, [pathname]);
  return (
    <div className="shell">
      <a className="skip-link" href="#main">Skip to content</a>
      <header className="topbar">
        <div className="container topbar-inner">
          <NavLink to="/" className="brand" aria-label={`${BRAND.name} home`}>
            <svg className="brand-logo" viewBox="0 0 44 36" aria-hidden="true">
              <path d="M2 30 L15 9 L23 22 L29 14 L42 30 Z" fill="#2f7a5e" />
              <path d="M15 9 L19 16 L13 16 Z" fill="#ef7a2b" />
              <path d="M2 33 Q14 27 24 32 T42 31" fill="none" stroke="#ef7a2b" strokeWidth="2.2" strokeLinecap="round" />
            </svg>
            <span className="brand-text">
              <span className="brand-name">{BRAND.name}</span>
              <span className="brand-sub">Local guides from Sri Lanka</span>
            </span>
          </NavLink>
          <nav className="nav" aria-label="Main">
            <NavLink to="/search">Find a guide</NavLink>
            <NavLink to="/routes">Experiences</NavLink>
            {user?.role === "tourist" && <NavLink to="/trips">My bookings</NavLink>}
            <button
              type="button"
              className="nav-link-button"
              onClick={() => window.dispatchEvent(new Event("lanka-assistant-open"))}
            >
              AI Travel Assistant
            </button>
          </nav>
          <div className="header-cta">
            {!loading && !user && <><NavLink to="/login?role=guide" className="guide-login-link">Guide sign in</NavLink><NavLink to="/login" className="btn btn-secondary">Sign in</NavLink><NavLink to="/signup" className="btn btn-primary">Create account</NavLink></>}
            {user && <>{user.role !== "tourist" && <NavLink to={"/guide-dashboard"} className="guide-login-link">Guide dashboard</NavLink>}<NavLink to="/profile" className="header-profile"><span>{user.name[0]?.toUpperCase()}</span><span>{user.name.split(" ")[0]}</span></NavLink></>}
          </div>
        </div>
      </header>

      <main id="main" className="container page">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/search" element={<Search />} />
          <Route path="/guides/:guideId" element={<Guide />} />
          <Route path="/routes" element={<RouteList />} />
          <Route path="/login" element={<AuthPage />} />
          <Route path="/signup" element={<AuthPage />} />
          <Route path="/profile" element={<RequireAccount><ProfilePage /></RequireAccount>} />
          <Route path="/trips" element={<RequireAccount role="tourist"><BookingsPage /></RequireAccount>} />
          <Route path="/guide-dashboard" element={<RequireAccount role="guide"><GuideDashboard /></RequireAccount>} />
          <Route path="/guide-inbox" element={<Navigate to="/guide-dashboard" replace />} />
          <Route path="/admin/*" element={<AdminConsoleRedirect />} />
          <Route path="*" element={<p className="muted">This page doesn't exist.</p>} />
        </Routes>
      </main>

      <footer className="footer">
        <div className="container footer-inner">
          <span>{BRAND.name}</span>
          <span className="muted">{BRAND.tagline}</span>
        </div>
      </footer>

      <Assistant />
    </div>
  );
}

function AdminConsoleRedirect() {
  const url = import.meta.env.VITE_ADMIN_URL ?? `${window.location.protocol}//${window.location.hostname}:5175`;
  useEffect(() => { window.location.assign(url); }, [url]);
  return <p>Opening the separate <a href={url}>administrator console</a>…</p>;
}
