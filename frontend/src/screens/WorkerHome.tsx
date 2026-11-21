<<<<<<< HEAD
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
=======
﻿import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
>>>>>>> 03af1cb38f31560ffeb319b2c95a531b45338fde
import { api, ApiError } from "../api/client";
import type { IntakeConversation } from "../api/types";
import ConversationMessages from "../components/ConversationMessages";
import Icon from "../components/Icon";
import CareerRoadmap from "./CareerRoadmap";

const LANGUAGES = { de: "German", ru: "Russian", zh: "Chinese" };

/** Experience-led interview, knowledge check, and the saved personal learning roadmap. */
export default function WorkerHome() {
  const [params] = useSearchParams();
  const id = params.get("conversation");
  const [conversation, setConversation] = useState<IntakeConversation | null>(null);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);

  useEffect(() => {
    if (!id) return;
    let current = true;
    setError("");
    api.getOnboarding(id)
      .then((value) => { if (current) setConversation(value); })
      .catch((reason: unknown) => {
        if (current) setError(reason instanceof ApiError ? reason.message : "We couldn't load your conversation. Please try again.");
      });
    return () => { current = false; };
  }, [id, reload]);

  async function answer() {
    if (!conversation || !draft.trim() || busy) return;
    setBusy(true);
    setError("");
    try {
      setConversation(await api.answerOnboarding(conversation.id, draft.trim(), conversation.revision));
      setDraft("");
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Your answer couldn't be sent. Please try again; your draft is still here.");
    } finally { setBusy(false); }
  }

  if (!id) return <main id="main-content" className="content-page"><h1>Start with your story</h1><p>Tell us about your work and learning goal to build your personal roadmap.</p><Link className="pill-link" to="/">Start a conversation</Link></main>;
  if (!conversation) return <main id="main-content" className="content-page"><div className="glass-panel search-state" role="status"><p>{error || "Getting your conversation ready…"}</p>{error && <button onClick={() => setReload((value) => value + 1)}>Try again</button>}</div></main>;
  if (conversation.stage === "ready") return <CareerRoadmap conversation={conversation} />;

  const { profile, stage } = conversation;
  const labels = { discovery: "Getting to know you", placement: "Find your starting point", ready: "Your learning roadmap" };

  return (
    <main id="main-content" className="content-page interview-page">
      <div className="interview-heading">
        <div><p className="eyebrow">A PLAN THAT STARTS WITH YOU</p><h1>{labels[stage]}</h1></div>
        <Link className="pill-link" to="/">New conversation</Link>
      </div>
      {conversation.mode === "guided" && <p className="mode-note"><strong>Guided preview.</strong> This uses a short fixed interview. Language recommendations stay provisional until an AI or instructor checks your ability.</p>}
      <div className="interview-grid">
        <section className="glass-panel interview-chat" aria-label="Your learning coach">
          <ConversationMessages messages={conversation.messages} />
          {error && <div className="inline-error" role="alert">{error}<button className="text-button" type="button" onClick={() => setReload((value) => value + 1)}>Reload conversation</button></div>}
          <form className="reply-composer" aria-busy={busy} onSubmit={(event) => { event.preventDefault(); void answer(); }}>
            <label className="sr-only" htmlFor="interview-answer">Your answer</label>
            <textarea id="interview-answer" placeholder={stage === "placement" ? `Reply in ${profile.language ? LANGUAGES[profile.language] : "your target language"}, or say you don't know…` : "Tell me a little more…"} value={draft} onChange={(event) => setDraft(event.target.value)} rows={3} maxLength={4000} disabled={busy} onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); void answer(); }
            }} />
            <div className="reply-actions"><span className="composer-hint" role="status">{busy ? "Your coach is thinking…" : "Enter to send · Shift + Enter for a new line"}</span><button className="primary-button" disabled={busy || !draft.trim()} type="submit">Send</button></div>
          </form>
        </section>
        <aside className="profile-column">
          <section className="glass-panel profile-card">
            <h2><Icon name="compass" />Your professional profile</h2>
            <p className="profile-disclaimer">Self-described · built from your answers</p>
            <dl>
              <dt>Work</dt><dd>{profile.job === "driver" ? "Tourism driver" : profile.job || "Let's discover your work"}</dd>
              <dt>Learning goal</dt><dd>{profile.language ? `${LANGUAGES[profile.language]} for your customers` : "We'll find the right language"}</dd>
              {profile.experience && <><dt>Experience</dt><dd>{profile.experience}</dd></>}
              {profile.areas.length > 0 && <><dt>Service areas</dt><dd>{profile.areas.join(", ")}</dd></>}
              {profile.local_knowledge && <><dt>Local knowledge</dt><dd>{profile.local_knowledge}</dd></>}
              {profile.knowledge_note && <><dt>Your language experience</dt><dd>{profile.knowledge_note}</dd></>}
            </dl>
          </section>

        </aside>
      </div>
    </main>
  );
}
