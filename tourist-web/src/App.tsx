import { Link, Route, Routes } from "react-router-dom";
import Search from "./pages/Search";
import Guide from "./pages/Guide";
import MyBookings from "./pages/MyBookings";
import GuideInbox from "./pages/GuideInbox";

/** Tourist booking site: find a verified guide, ask for a trip, review it after it is completed. */
export default function App() {
  return (
    <>
      <header className="site-header">
        <Link to="/" className="brand">SkillVoyage<span>AI</span></Link>
        <nav aria-label="Main">
          <Link to="/">Find a guide</Link>
          <Link to="/bookings">My bookings</Link>
          <Link to="/guide-inbox">Guide inbox</Link>
        </nav>
      </header>
      <main className="page">
        <Routes>
          <Route path="/" element={<Search />} />
          <Route path="/guides/:guideId" element={<Guide />} />
          <Route path="/bookings" element={<MyBookings />} />
          <Route path="/guide-inbox" element={<GuideInbox />} />
          <Route path="*" element={<p>Page not found.</p>} />
        </Routes>
      </main>
    </>
  );
}
