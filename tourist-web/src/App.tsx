import { NavLink, Route, Routes } from "react-router-dom";
import { BRAND } from "./brand";
import Assistant from "./components/Assistant";
import Home from "./pages/Home";
import Search from "./pages/Search";
import Guide from "./pages/Guide";
import RouteList from "./pages/Routes";
import MyTrips from "./pages/MyBookings";
import GuideInbox from "./pages/GuideInbox";

/** The tourist site: find a verified guide, request a trip, review it after it is completed. */
export default function App() {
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
            <NavLink to="/trips">My trips</NavLink>
            <button
              type="button"
              className="nav-link-button"
              onClick={() => window.dispatchEvent(new Event("lanka-assistant-open"))}
            >
              AI Travel Assistant
            </button>
          </nav>
          <div className="header-cta">
            <NavLink to="/guide-inbox" className="btn btn-secondary">For guides</NavLink>
            <NavLink to="/search" className="btn btn-primary">Get started</NavLink>
          </div>
        </div>
      </header>

      <main id="main" className="container page">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/search" element={<Search />} />
          <Route path="/guides/:guideId" element={<Guide />} />
          <Route path="/routes" element={<RouteList />} />
          <Route path="/trips" element={<MyTrips />} />
          <Route path="/guide-inbox" element={<GuideInbox />} />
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
