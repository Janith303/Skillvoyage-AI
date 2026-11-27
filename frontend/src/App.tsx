import { useEffect } from "react";
import { Route, Routes, useLocation } from "react-router-dom";
import RoleChoice from "./screens/RoleChoice";
import WorkerHome from "./screens/WorkerHome";
import SessionView from "./screens/SessionView";
import TouristSearch from "./screens/TouristSearch";
import AppShell from "./components/AppShell";
import { AuthPage, RequireAccount } from "./auth";
import AccountProfilePage from "./screens/AccountProfile";

/** Existing learning routes share the SkillVoyage visual shell. */
export default function App() {
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo(0, 0); }, [pathname]);
  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<RoleChoice />} />
        <Route path="/login" element={<main id="main-content" className="content-page"><AuthPage site="worker" /></main>} />
        <Route path="/signup" element={<main id="main-content" className="content-page"><AuthPage site="worker" /></main>} />
        <Route path="/profile" element={<RequireAccount role="guide"><AccountProfilePage /></RequireAccount>} />
        <Route path="/worker" element={<RequireAccount role="guide"><WorkerHome /></RequireAccount>} />
        <Route path="/worker/session/:sessionId" element={<RequireAccount role="guide"><SessionView /></RequireAccount>} />
        <Route path="/tourist" element={<TouristSearch />} />
        <Route path="*" element={<main id="main-content" className="content-page"><h1>Page not found</h1></main>} />
      </Routes>
    </AppShell>
  );
}
