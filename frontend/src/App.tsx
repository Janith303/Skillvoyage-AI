import { Route, Routes } from "react-router-dom";
import RoleChoice from "./screens/RoleChoice";
import WorkerHome from "./screens/WorkerHome";
import SessionView from "./screens/SessionView";
import TouristSearch from "./screens/TouristSearch";
import AppShell from "./components/AppShell";

/** Existing learning routes share the SkillVoyage visual shell. */
export default function App() {
  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<RoleChoice />} />
        <Route path="/worker" element={<WorkerHome />} />
        <Route path="/worker/session/:sessionId" element={<SessionView />} />
        <Route path="/tourist" element={<TouristSearch />} />
        <Route path="*" element={<main id="main-content" className="content-page"><h1>Page not found</h1></main>} />
      </Routes>
    </AppShell>
  );
}
