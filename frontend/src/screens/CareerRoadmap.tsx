import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { CareerJourney, IntakeConversation, JourneyQuest } from "../api/types";
import ConversationMessages from "../components/ConversationMessages";
import Icon from "../components/Icon";

const LANGUAGES = { de: "German", ru: "Russian", zh: "Chinese" };
const JOBS = { driver: "Tourism driver", host: "Homestay host", guide: "Local guide", vendor: "Vendor", restaurant: "Restaurant professional", other: "Tourism professional" };

/** A learner can choose unlocked missions, take assessments, and work with their coach. */
export default function CareerRoadmap({ conversation }: { conversation: IntakeConversation }) {
  const [journey, setJourney] = useState<CareerJourney | null>(null);
  const [selectedLevel, setSelectedLevel] = useState<number | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  const [coachDraft, setCoachDraft] = useState("");
  const [coachBusy, setCoachBusy] = useState(false);
  const [coachError, setCoachError] = useState("");
  const [messages, setMessages] = useState(conversation.coach_messages ?? []);
  const [recommended, setRecommended] = useState<number | null>(null);
  const coachInput = useRef<HTMLTextAreaElement>(null);
  const navigate = useNavigate();

  useEffect(() => {
    let current = true;
    api.getJourney(conversation.id).then((value) => {
      if (current) { setJourney(value); setError(""); }
    }).catch(() => { if (current) setError("We couldn't load your roadmap. Please try again."); });
    return () => { current = false; };
  }, [conversation.id, reload]);

  async function openSession(kind: "quest" | "exam", level: number, itemId?: number) {
    if (!journey || busy) return;
    setBusy(itemId ? `quest-${itemId}` : `exam-${level}`);
    setError("");
    try {
      const response = await api.startSession({
        kind, worker_id: journey.worker_id, language: journey.language,
        level, roadmap_item_id: itemId,
      });
      navigate(`/worker/session/${response.session_id}?conversation=${conversation.id}`);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "We couldn't open this activity. Please try again.");
      setBusy("");
    }
  }

  async function askCoach(message = coachDraft) {
    if (!message.trim() || coachBusy) return;
    setCoachBusy(true);
    setCoachError("");
    try {
      const response = await api.askCoach(conversation.id, message.trim());
      setMessages((previous) => [...previous, { role: "user", text: message.trim() }, { role: "assistant", text: response.reply }]);
      setCoachDraft("");
      setRecommended(response.recommended_item_id);
      setJourney(response.journey);
    } catch (reason) {
      setCoachError(reason instanceof ApiError ? reason.message : "Your coach is unavailable for a moment. Your draft is still here.");
    } finally { setCoachBusy(false); }
  }

  if (!journey) return <main id="main-content" className="content-page"><div className="glass-panel search-state" role="status"><p>{error || "Mapping your next chapter…"}</p>{error && <button onClick={() => setReload((value) => value + 1)}>Try again</button>}</div></main>;

  const language = LANGUAGES[journey.language];
  const current = journey.levels.find((level) => level.level === (selectedLevel ?? journey.current_level)) ?? journey.levels[0];
  const chosenQuest = journey.levels.flatMap((level) => level.quests).find((quest) => quest.id === recommended);
  const percent = journey.total_quests ? Math.round(journey.completed_quests / journey.total_quests * 100) : 0;
  const profile = conversation.profile;
  const nextAvailable = journey.levels.flatMap((level) => level.quests).find((quest) => quest.available);

  function questButton(quest: JourneyQuest) {
    if (quest.status === "done") return "Completed";
    if (quest.status === "skipped") return "Already covered";
    if (!quest.available) return "Locked";
    if (busy === `quest-${quest.id}`) return "Opening…";
    return quest.session_id ? "Continue quest" : "Start quest";
  }

  return (
    <main id="main-content" className="career-page">
      <div className="career-topline"><span><Icon name="compass" />YOUR CAREER JOURNEY</span><Link to="/" className="pill-link">New learning goal</Link></div>
      <section className="career-hero">
        <div>
          <p className="eyebrow">{profile.custom_job || (profile.job ? JOBS[profile.job] : "Tourism professional")}{profile.areas.length ? ` · ${profile.areas.join(", ")}` : ""}</p>
          <h1>A little practice.<br /><span>A world of opportunity.</span></h1>
          <p>Your path to confident {language} conversations, built around your work and experience.</p>
        </div>
        <div className="journey-progress glass-panel">
          <div><span>Your progress</span><strong>{percent}%</strong></div>
          <progress value={journey.completed_quests} max={journey.total_quests || 1} aria-label="Quest completion" />
          <p>{journey.completed_quests} of {journey.total_quests} quests complete</p>
          <div className="progress-facts"><span><Icon name="language" />{language}</span><span><Icon name="shield" />{journey.badges.length} verified {journey.badges.length === 1 ? "badge" : "badges"}</span></div>
        </div>
      </section>
      {journey.practice && <p className="mode-note career-mode"><strong>Guided preview.</strong> Explore quests and practice assessments. Verified badges require a live graded exam; preview results stay separate.</p>}
      {error && <p className="inline-error" role="alert">{error}<button className="text-button" onClick={() => setReload((value) => value + 1)}>Refresh roadmap</button></p>}

      <div className="career-grid">
        <aside className="path-sidebar">
          <p className="section-kicker">YOUR LEARNING PATH</p>
          <nav className="path-navigation" aria-label="Learning levels">
            {journey.levels.map((level) => <button
              type="button" key={level.level}
              className={`path-node ${current?.level === level.level ? "selected" : ""} ${level.passed ? "passed" : ""}`}
              onClick={() => setSelectedLevel(level.level)} aria-current={current?.level === level.level ? "step" : undefined}
            >
              <span className="path-node-icon">{level.passed ? <Icon name="check" /> : !level.unlocked ? <Icon name="lock" /> : <span>{level.level}</span>}</span>
              <span><small>LEVEL {level.level}</small><strong>{level.title}</strong><em>{level.passed ? "Assessment passed" : !level.unlocked ? "Unlock your next step" : `${level.completed}/${level.total} quests complete`}</em></span>
            </button>)}
            <div className={`path-finish ${journey.path_complete ? "passed" : ""}`}><Icon name="flag" /><div><strong>Your next chapter</strong><small>{journey.path_complete ? "Language path complete" : "Confident customer conversations"}</small></div></div>
          </nav>
          <details className="career-profile glass-panel"><summary>Your professional profile</summary><dl><dt>Experience</dt><dd>{profile.experience}</dd><dt>Local knowledge</dt><dd>{profile.local_knowledge}</dd><dt>Goal</dt><dd>{profile.goal}</dd></dl><p>Self-described experience</p></details>
        </aside>

        <div className="missions-column">
          {current && <>
            <section className="level-intro">
              <div className="level-intro-top"><span className="level-chip">LEVEL {current.level}</span><span className="level-state">{current.passed ? "Passed" : current.unlocked ? "Ready to explore" : "Coming next"}</span></div>
              <h2>{current.title}</h2><p>{current.goal}</p>
              {!current.unlocked && <p className="level-lock"><Icon name="lock" />{current.lock_reason}</p>}
            </section>
            <div className="mission-grid">
              {current.quests.map((quest) => <article className={`mission-card glass-panel ${quest.status === "done" ? "completed" : ""} ${quest.available ? "available" : ""}`} key={quest.id}>
                <div className="mission-card-top"><span className="mission-icon"><Icon name={quest.status === "done" ? "check" : "book"} /></span><span>{quest.status === "done" ? "COMPLETE" : quest.added_by === "learning_coach" ? "COACH PRACTICE" : "SPEAKING QUEST"}</span></div>
                <h3>{quest.title}</h3><p>{quest.brief}</p>
                <div className="skill-tags">{quest.skills.slice(0, 3).map((skill) => <span key={skill}>{skill}</span>)}</div>
                <button type="button" className={quest.available ? "mission-button" : "mission-button secondary"} disabled={!quest.available || !!busy} onClick={() => void openSession("quest", quest.level, quest.id)}>{questButton(quest)}{quest.available && <Icon name="compass" />}</button>
              </article>)}
            </div>
            <section className={`assessment-card glass-panel ${current.exam.passed ? "passed" : ""}`}>
              <div className="assessment-icon"><Icon name={current.exam.passed ? "shield" : "flag"} /></div>
              <div className="assessment-copy"><span className="section-kicker">{current.level === 3 ? "THE FINAL MILESTONE" : "PROVE YOUR PROGRESS"}</span><h3>{current.exam.title}</h3><p>{current.exam.passed ? (journey.practice ? "Practice assessment passed. No verified badge was issued." : "You earned a verified language badge for this level.") : current.exam.session_id ? "Your assessment is in progress. Continue where you left off." : current.exam.available ? "A fresh customer situation. No hints. Pass mark: 75/100." : current.exam.reason}</p>
                {current.exam.last_result?.score !== undefined && <span className="assessment-score">Last score: {current.exam.last_result.score}/100</span>}
              </div>
              <button className="primary-button" type="button" disabled={!!busy || current.exam.passed || (!current.exam.available && !current.exam.session_id)} onClick={() => void openSession("exam", current.level)}>{current.exam.passed ? "Passed" : busy === `exam-${current.level}` ? "Opening…" : current.exam.session_id ? "Continue assessment" : journey.practice ? "Practice assessment" : "Take assessment"}</button>
            </section>
          </>}
          {journey.path_complete && <section className="completion-card glass-panel"><Icon name="flag" /><h2>Your next chapter starts now.</h2><p>{journey.practice ? "You've explored the full practice path. Take a live assessment to verify your language skills." : `You completed your ${language} language path. Keep practising and put your verified skills to work with your customers.`}</p></section>}
        </div>

        <aside className="coach-column">
          <section className="coach-card glass-panel" aria-label="Your learning coach">
            <div className="coach-heading"><span className="coach-symbol"><Icon name="sparkles" /></span><div><h2>Your personal coach</h2><p>{language} · Level {journey.current_level}</p></div></div>
            <p className="coach-intro">Small steps, chosen for you. Ask for an explanation, a practice phrase, or help with your next move.</p>
            {journey.weak_areas.length > 0 && <p className="coach-focus"><strong>Your focus:</strong> {journey.weak_areas.slice(0, 3).join(", ")}</p>}
            {messages.length > 0 && <ConversationMessages messages={messages} />}
            {messages.length === 0 && <div className="coach-welcome"><Icon name="compass" /><p>{nextAvailable ? `Ready when you are. “${nextAvailable.title}” is a good place to continue.` : "Your practice is complete for this stage. Let's look at your assessment readiness."}</p></div>}
            {chosenQuest?.available && <button type="button" className="coach-recommendation" disabled={!!busy} onClick={() => void openSession("quest", chosenQuest.level, chosenQuest.id)}><Icon name="book" /><span>Recommended quest<strong>{chosenQuest.title}</strong></span></button>}
            {coachError && <p className="inline-error" role="alert">{coachError}</p>}
            <form className="coach-composer" onSubmit={(event) => { event.preventDefault(); void askCoach(); }}>
              <label className="sr-only" htmlFor="coach-question">Ask your learning coach</label>
              <textarea ref={coachInput} id="coach-question" placeholder={`What feels difficult in ${language}?`} value={coachDraft} onChange={(event) => setCoachDraft(event.target.value)} rows={3} maxLength={4000} disabled={coachBusy} />
              <button type="submit" className="primary-button" disabled={coachBusy || !coachDraft.trim()}>{coachBusy ? "Thinking…" : "Ask coach"}</button>
            </form>
            <div className="coach-shortcuts"><button type="button" disabled={coachBusy} onClick={() => void askCoach("What should I practise next at my current level?")}>Recommend my next step</button><button type="button" disabled={coachBusy} onClick={() => { setCoachDraft("I'd like extra practice with "); coachInput.current?.focus(); }}>Add focused practice</button></div>
          </section>
        </aside>
      </div>
    </main>
  );
}
