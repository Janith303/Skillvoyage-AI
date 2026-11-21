import { Link } from "react-router-dom";

/** Flow step 1: choose who you are. See ../README.md. */
export default function RoleChoice() {
  return (
    <main>
      <h1>SkillVoyage AI</h1>
      <p>TODO: welcome text and role choice (see README, "Entry").</p>
      <Link to="/worker">I am a worker</Link> {" | "}
      <Link to="/tourist">I am a tourist</Link>
    </main>
  );
}
