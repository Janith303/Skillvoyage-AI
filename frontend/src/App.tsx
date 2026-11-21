import { Route, Routes } from "react-router-dom";
import RoleChoice from "./screens/RoleChoice";
import WorkerHome from "./screens/WorkerHome";
import SessionView from "./screens/SessionView";
import TouristSearch from "./screens/TouristSearch";

/** Routes follow the flow in ../README.md. Screens are placeholders until built. */
export default function App() {
  return (
    <Routes>
      <Route path="/" element={<RoleChoice />} />
      <Route path="/worker" element={<WorkerHome />} />
      <Route path="/worker/session/:sessionId" element={<SessionView />} />
      <Route path="/tourist" element={<TouristSearch />} />
      <Route path="*" element={<p>Page not found.</p>} />
    </Routes>
  );
}
