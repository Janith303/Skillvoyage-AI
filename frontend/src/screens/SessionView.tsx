import { useParams } from "react-router-dom";

/**
 * Flow steps 3 to 5: one session (interview, placement, quest or exam). The conversation,
 * the answer box and the result. See ../README.md, "Session flow" and "Rules for the frontend".
 */
export default function SessionView() {
  const { sessionId } = useParams();
  return (
    <main id="main-content" className="content-page">
      <h1>Session {sessionId}</h1>
      <p>TODO: transcript, answer box, coach feedback, result.</p>
    </main>
  );
}
