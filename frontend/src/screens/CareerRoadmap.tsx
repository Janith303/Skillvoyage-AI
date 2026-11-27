import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { CareerJourney, IntakeConversation, JourneyQuest } from "../api/types";
import ConversationMessages from "../components/ConversationMessages";
import Icon from "../components/Icon";
import { useI18n, type Key } from "../i18n";

const LANGUAGES = { de: "German", ru: "Russian", zh: "Chinese" };
const SINHALA_LANGUAGES = { de: "ජර්මන්", ru: "රුසියානු", zh: "චීන" };
const JOB_KEYS: Record<string, Key> = {
  driver: "journey.job.driver",
  host: "journey.job.host",
  guide: "journey.job.guide",
  vendor: "journey.job.vendor",
  restaurant: "journey.job.restaurant",
  other: "journey.job.other",
};
const LEVEL_KEYS: Record<number, { title: Key; goal: Key }> = {
  1: { title: "journey.level1Title", goal: "journey.level1Goal" },
  2: { title: "journey.level2Title", goal: "journey.level2Goal" },
  3: { title: "journey.level3Title", goal: "journey.level3Goal" },
};
const QUEST_KEYS: Record<string, { title: Key; brief: Key }> = {
  "greetings-l1": { title: "journey.quest.greetings.title", brief: "journey.quest.greetings.brief" },
  "prices-l1": { title: "journey.quest.prices.title", brief: "journey.quest.prices.brief" },
  "bargaining-l1": { title: "journey.quest.bargaining.title", brief: "journey.quest.bargaining.brief" },
  "directions-l2": { title: "journey.quest.directions.title", brief: "journey.quest.directions.brief" },
  "transport-l2": { title: "journey.quest.transport.title", brief: "journey.quest.transport.brief" },
  "checkin-l2": { title: "journey.quest.checkin.title", brief: "journey.quest.checkin.brief" },
  "food-order-l2": { title: "journey.quest.food.title", brief: "journey.quest.food.brief" },
  "problems-l2": { title: "journey.quest.problems.title", brief: "journey.quest.problems.brief" },
  "history-l3": { title: "journey.quest.history.title", brief: "journey.quest.history.brief" },
  "complaints-l3": { title: "journey.quest.complaints.title", brief: "journey.quest.complaints.brief" },
  "emergency-l3": { title: "journey.quest.emergency.title", brief: "journey.quest.emergency.brief" },
};
const SINHALA_SKILLS: Record<string, string> = {
  greetings: "ආචාර කිරීම",
  politeness: "ආචාරශීලී බව",
  prices: "මිල ගණන්",
  numbers: "සංඛ්‍යා",
  bargaining: "කේවල් කිරීම",
  directions: "මඟ පෙන්වීම",
  transport: "ප්‍රවාහනය",
  "check-in": "නවාතැන් ගැනීම",
  food: "ආහාර",
  menu: "ආහාර ලැයිස්තුව",
  problems: "ගැටලු විසඳීම",
  help: "උදව් කිරීම",
  history: "ඉතිහාසය",
  storytelling: "කතාන්දර කීම",
  complaints: "පැමිණිලි හසුරුවීම",
  emergency: "හදිසි අවස්ථා",
};

/** A learner can choose unlocked missions, take assessments, and work with their coach. */
export default function CareerRoadmap({ conversation }: { conversation: IntakeConversation }) {
  const { lang, t } = useI18n();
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
    }).catch(() => { if (current) setError(t("journey.loadError")); });
    return () => { current = false; };
  }, [conversation.id, reload, t]);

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
      setError(reason instanceof ApiError ? reason.message : t("journey.openError"));
      setBusy("");
    }
  }

  async function askCoach(message = coachDraft) {
    if (!message.trim() || coachBusy) return;
    setCoachBusy(true);
    setCoachError("");
    try {
      const response = await api.askCoach(conversation.id, message.trim(), lang);
      setMessages((previous) => [...previous, { role: "user", text: message.trim() }, { role: "assistant", text: response.reply }]);
      setCoachDraft("");
      setRecommended(response.recommended_item_id);
      setJourney(response.journey);
    } catch (reason) {
      setCoachError(reason instanceof ApiError ? reason.message : t("journey.coachError"));
    } finally { setCoachBusy(false); }
  }

  if (!journey) return <main id="main-content" className="content-page"><div className="glass-panel search-state" role="status"><p>{error || t("journey.load")}</p>{error && <button onClick={() => setReload((value) => value + 1)}>{t("journey.tryAgain")}</button>}</div></main>;

  const language = lang === "si" ? SINHALA_LANGUAGES[journey.language] : LANGUAGES[journey.language];
  const current = journey.levels.find((level) => level.level === (selectedLevel ?? journey.current_level)) ?? journey.levels[0];
  const chosenQuest = journey.levels.flatMap((level) => level.quests).find((quest) => quest.id === recommended);
  const percent = journey.total_quests ? Math.round(journey.completed_quests / journey.total_quests * 100) : 0;
  const profile = conversation.profile;
  const nextAvailable = journey.levels.flatMap((level) => level.quests).find((quest) => quest.available);
  const job = profile.custom_job || (profile.job
    ? t(JOB_KEYS[profile.job] ?? "journey.defaultJob")
    : t("journey.defaultJob"));

  function levelText(level: number, field: "title" | "goal", value: string) {
    const keys = LEVEL_KEYS[level];
    return lang === "si" && keys ? t(keys[field]) : value;
  }

  function questText(quest: JourneyQuest, field: "title" | "brief", value: string) {
    const keys = lang === "si" ? QUEST_KEYS[quest.quest_id] : undefined;
    return keys ? t(keys[field]) : value;
  }

  function skillText(skill: string) {
    return lang === "si" ? SINHALA_SKILLS[skill] ?? skill : skill;
  }

  function reasonText(reason: string | null) {
    if (!reason || lang !== "si") return reason;
    const previousLevel = reason.match(/Pass the Level (\d+) assessment/);
    if (previousLevel) return t("journey.lockReason", { level: previousLevel[1] });
    const notReady = reason.match(/Not ready: finish every quest up to level (\d+)/);
    if (notReady) return t("journey.examNotReady", { level: notReady[1] });
    const verified = reason.match(/Already verified at level (\d+) until the badge expires/);
    if (verified) return t("journey.alreadyVerified", { level: verified[1] });
    if (reason === "An exam for this level is already in progress") return t("journey.examInProgress");
    const cooldown = reason.match(/Retake cooldown: try again on (.+)/);
    if (cooldown) return t("journey.retakeCooldown", { date: cooldown[1] });
    return reason;
  }

  function questButton(quest: JourneyQuest) {
    if (quest.status === "done") return t("journey.questCompleted");
    if (quest.status === "skipped") return t("journey.alreadyCovered");
    if (!quest.available) return t("journey.locked");
    if (busy === `quest-${quest.id}`) return t("journey.opening");
    return quest.session_id ? t("journey.continueQuest") : t("journey.startQuest");
  }

  return (
    <main id="main-content" className="career-page">
      <div className="career-topline"><span><Icon name="compass" />{t("journey.title")}</span><Link to="/" className="pill-link">{t("journey.newGoal")}</Link></div>
      <section className="career-hero">
        <div>
          <p className="eyebrow">{job}{profile.areas.length ? ` · ${profile.areas.join(", ")}` : ""}</p>
          <h1>{t("journey.heroTitle")}<br /><span>{t("journey.heroSubtitle")}</span></h1>
          <p>{t("journey.heroDescription", { language })}</p>
        </div>
        <div className="journey-progress glass-panel">
          <div><span>{t("journey.progress")}</span><strong>{percent}%</strong></div>
          <progress value={journey.completed_quests} max={journey.total_quests || 1} aria-label={t("journey.questCompletion")} />
          <p>{t("journey.questsComplete", { completed: String(journey.completed_quests), total: String(journey.total_quests) })}</p>
          <div className="progress-facts"><span><Icon name="language" />{language}</span><span><Icon name="shield" />{journey.badges.length} {t(journey.badges.length === 1 ? "journey.badgeSingular" : "journey.badgePlural")}</span></div>
        </div>
      </section>
      {journey.practice && <p className="mode-note career-mode"><strong>{t("journey.guidedTitle")}</strong> {t("journey.guidedBody")}</p>}
      {error && <p className="inline-error" role="alert">{error}<button className="text-button" onClick={() => setReload((value) => value + 1)}>{t("journey.refresh")}</button></p>}

      <div className="career-grid">
        <aside className="path-sidebar">
          <p className="section-kicker">{t("journey.learningPath")}</p>
          <nav className="path-navigation" aria-label={t("journey.levels")}>
            {journey.levels.map((level) => <button
              type="button" key={level.level}
              className={`path-node ${current?.level === level.level ? "selected" : ""} ${level.passed ? "passed" : ""}`}
              onClick={() => setSelectedLevel(level.level)} aria-current={current?.level === level.level ? "step" : undefined}
            >
              <span className="path-node-icon">{level.passed ? <Icon name="check" /> : !level.unlocked ? <Icon name="lock" /> : <span>{level.level}</span>}</span>
              <span><small>{t("journey.level", { level: String(level.level) })}</small><strong>{levelText(level.level, "title", level.title)}</strong><em>{level.passed ? t("journey.assessmentPassed") : !level.unlocked ? t("journey.unlockNext") : t("journey.levelQuestsComplete", { completed: String(level.completed), total: String(level.total) })}</em></span>
            </button>)}
            <div className={`path-finish ${journey.path_complete ? "passed" : ""}`}><Icon name="flag" /><div><strong>{t("journey.nextChapter")}</strong><small>{journey.path_complete ? t("journey.pathComplete") : t("journey.confidentConversations")}</small></div></div>
          </nav>
          <details className="career-profile glass-panel"><summary>{t("journey.profile")}</summary><dl><dt>{t("journey.experience")}</dt><dd>{profile.experience}</dd><dt>{t("journey.localKnowledge")}</dt><dd>{profile.local_knowledge}</dd><dt>{t("journey.goal")}</dt><dd>{profile.goal}</dd></dl><p>{t("journey.selfDescribed")}</p></details>
        </aside>

        <div className="missions-column">
          {current && <>
            <section className="level-intro">
              <div className="level-intro-top"><span className="level-chip">{t("journey.level", { level: String(current.level) })}</span><span className="level-state">{current.passed ? t("journey.levelPassed") : current.unlocked ? t("journey.readyExplore") : t("journey.comingNext")}</span></div>
              <h2>{levelText(current.level, "title", current.title)}</h2><p>{levelText(current.level, "goal", current.goal)}</p>
              {!current.unlocked && <p className="level-lock"><Icon name="lock" />{reasonText(current.lock_reason)}</p>}
            </section>
            <div className="mission-grid">
              {current.quests.map((quest) => <article className={`mission-card glass-panel ${quest.status === "done" ? "completed" : ""} ${quest.available ? "available" : ""}`} key={quest.id}>
                <div className="mission-card-top"><span className="mission-icon"><Icon name={quest.status === "done" ? "check" : "book"} /></span><span>{quest.status === "done" ? t("journey.complete") : quest.added_by === "learning_coach" ? t("journey.coachPractice") : t("journey.speakingQuest")}</span></div>
                <h3>{questText(quest, "title", quest.title)}</h3><p>{questText(quest, "brief", quest.brief)}</p>
                <div className="skill-tags">{quest.skills.slice(0, 3).map((skill) => <span key={skill}>{skillText(skill)}</span>)}</div>
                <button type="button" className={quest.available ? "mission-button" : "mission-button secondary"} disabled={!quest.available || !!busy} onClick={() => void openSession("quest", quest.level, quest.id)}>{questButton(quest)}{quest.available && <Icon name="compass" />}</button>
              </article>)}
            </div>
            <section className={`assessment-card glass-panel ${current.exam.passed ? "passed" : ""}`}>
              <div className="assessment-icon"><Icon name={current.exam.passed ? "shield" : "flag"} /></div>
              <div className="assessment-copy"><span className="section-kicker">{current.level === 3 ? t("journey.finalMilestone") : t("journey.proveProgress")}</span><h3>{lang === "si" ? t(current.level === 3 ? "journey.finalExamTitle" : "journey.examTitle", { level: String(current.level) }) : current.exam.title}</h3><p>{current.exam.passed ? (journey.practice ? t("journey.practicePassed") : t("journey.badgeEarned")) : current.exam.session_id ? t("journey.assessmentInProgress") : current.exam.available ? t("journey.freshSituation") : reasonText(current.exam.reason)}</p>
                {current.exam.last_result?.score !== undefined && <span className="assessment-score">{t("journey.lastScore", { score: String(current.exam.last_result.score) })}</span>}
              </div>
              <button className="primary-button" type="button" disabled={!!busy || current.exam.passed || (!current.exam.available && !current.exam.session_id)} onClick={() => void openSession("exam", current.level)}>{current.exam.passed ? t("journey.assessmentPassedButton") : busy === `exam-${current.level}` ? t("journey.opening") : current.exam.session_id ? t("journey.continueAssessment") : journey.practice ? t("journey.practiceAssessment") : t("journey.takeAssessment")}</button>
            </section>
          </>}
          {journey.path_complete && <section className="completion-card glass-panel"><Icon name="flag" /><h2>{t("journey.nextChapterStarts")}</h2><p>{journey.practice ? t("journey.practicePathComplete") : t("journey.pathCompleteBody", { language })}</p></section>}
        </div>

        <aside className="coach-column">
          <section className="coach-card glass-panel" aria-label={t("journey.coachLabel")}>
            <div className="coach-heading"><span className="coach-symbol"><Icon name="sparkles" /></span><div><h2>{t("journey.personalCoach")}</h2><p>{language} · {t("journey.level", { level: String(journey.current_level) })}</p></div></div>
            <p className="coach-intro">{t("journey.coachIntro")}</p>
            {journey.weak_areas.length > 0 && <p className="coach-focus"><strong>{t("journey.yourFocus")}</strong> {journey.weak_areas.slice(0, 3).map(skillText).join(", ")}</p>}
            {messages.length > 0 && <ConversationMessages messages={messages} />}
            {messages.length === 0 && <div className="coach-welcome"><Icon name="compass" /><p>{nextAvailable ? t("journey.coachReady", { quest: questText(nextAvailable, "title", nextAvailable.title) }) : t("journey.coachComplete")}</p></div>}
            {chosenQuest?.available && <button type="button" className="coach-recommendation" disabled={!!busy} onClick={() => void openSession("quest", chosenQuest.level, chosenQuest.id)}><Icon name="book" /><span>{t("journey.recommendedQuest")}<strong>{questText(chosenQuest, "title", chosenQuest.title)}</strong></span></button>}
            {coachError && <p className="inline-error" role="alert">{coachError}</p>}
            <form className="coach-composer" onSubmit={(event) => { event.preventDefault(); void askCoach(); }}>
              <label className="sr-only" htmlFor="coach-question">{t("journey.askCoach")}</label>
              <textarea ref={coachInput} id="coach-question" placeholder={t("journey.coachPlaceholder", { language })} value={coachDraft} onChange={(event) => setCoachDraft(event.target.value)} rows={3} maxLength={4000} disabled={coachBusy} />
              <button type="submit" className="primary-button" disabled={coachBusy || !coachDraft.trim()}>{coachBusy ? t("journey.thinking") : t("journey.ask")}</button>
            </form>
            <div className="coach-shortcuts"><button type="button" disabled={coachBusy} onClick={() => void askCoach(lang === "si" ? "මගේ වත්මන් මට්ටමේදී ඊළඟට පුහුණු විය යුත්තේ කුමක්ද?" : "What should I practise next at my current level?")}>{t("journey.recommendNext")}</button><button type="button" disabled={coachBusy} onClick={() => { setCoachDraft(t("journey.extraPracticePrompt")); coachInput.current?.focus(); }}>{t("journey.addPractice")}</button></div>
          </section>
        </aside>
      </div>
    </main>
  );
}
