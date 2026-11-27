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
const DASHBOARD_COPY = {
  en: {
    workspace: "WORKER LEARNING",
    dashboard: "Learning dashboard",
    workerHome: "Worker Home",
    collapseMenu: "Collapse menu",
    expandMenu: "Expand menu",
    learningRoadmap: "Learning roadmap",
    speakingPractice: "Speaking practice",
    achievements: "Achievements",
    progress: "Progress",
    settings: "Settings",
    settingsHint: "Use the language and theme controls above",
    helpTitle: "Need a hand?",
    helpDescription: "Your AI coach can help you choose the next step.",
    askCoach: "Ask your coach",
    aiCoach: "AI Coach",
    learnerProfile: "Learner profile",
    experience: "Experience",
    goal: "Learning goal",
    localKnowledge: "Local knowledge",
    areas: "Areas of expertise",
    learnLanguages: "Learn languages",
    verifySkills: "Verify skills",
    opportunities: "Discover opportunities",
    roadmapDescription: "Build confidence one conversation at a time.",
    currentLevel: "Current level",
    levelProgress: "Current level progress",
    lessonsCompleted: "Lessons completed",
    badgesEarned: "Badges earned",
    streak: "Learning streak",
    streakUnavailable: "Not tracked yet",
    noQuests: "There are no lessons in this level yet.",
    noBadges: "Verified badges will appear here when you earn them.",
    badgeExpires: "Valid until",
    current: "Current",
    completed: "Completed",
    locked: "Locked",
  },
  si: {
    workspace: "සේවක ඉගෙනුම",
    dashboard: "ඉගෙනුම් පුවරුව",
    workerHome: "සේවක මුල් පිටුව",
    collapseMenu: "මෙනුව හකුළන්න",
    expandMenu: "මෙනුව විහිදුවන්න",
    learningRoadmap: "ඉගෙනුම් මාර්ගය",
    speakingPractice: "කථන පුහුණුව",
    achievements: "ජයග්‍රහණ",
    progress: "ප්‍රගතිය",
    settings: "සැකසුම්",
    settingsHint: "ඉහළ ඇති භාෂා සහ තේමා පාලක භාවිතා කරන්න",
    helpTitle: "උදව් අවශ්‍යද?",
    helpDescription: "ඊළඟ පියවර තෝරා ගැනීමට ඔබගේ AI උපදේශකයාට උදව් කළ හැකිය.",
    askCoach: "උපදේශකයාගෙන් අසන්න",
    aiCoach: "AI උපදේශකයා",
    learnerProfile: "ඉගෙනුම් පැතිකඩ",
    experience: "අත්දැකීම්",
    goal: "ඉගෙනුම් ඉලක්කය",
    localKnowledge: "ප්‍රදේශීය දැනුම",
    areas: "විශේෂ දැනුම ඇති ප්‍රදේශ",
    learnLanguages: "භාෂා ඉගෙන ගන්න",
    verifySkills: "කුසලතා තහවුරු කරන්න",
    opportunities: "අවස්ථා සොයාගන්න",
    roadmapDescription: "සෑම සංවාදයකින්ම විශ්වාසය ගොඩනඟා ගන්න.",
    currentLevel: "වත්මන් මට්ටම",
    levelProgress: "වත්මන් මට්ටමේ ප්‍රගතිය",
    lessonsCompleted: "සම්පූර්ණ කළ පාඩම්",
    badgesEarned: "ලැබූ ලාංඡන",
    streak: "ඉගෙනුම් අඛණ්ඩතාව",
    streakUnavailable: "තවම දත්ත නැත",
    noQuests: "මෙම මට්ටමේ තවම පාඩම් නොමැත.",
    noBadges: "තහවුරු කළ ලාංඡන ලැබුණු විට මෙහි පෙන්වනු ඇත.",
    badgeExpires: "වලංගු කාලය",
    current: "වත්මන්",
    completed: "සම්පූර්ණයි",
    locked: "අගුළු දමා ඇත",
  },
} as const;

/** A learner can choose unlocked missions, take assessments, and work with their coach. */
export default function CareerRoadmap({ conversation }: { conversation: IntakeConversation }) {
  const { lang, t } = useI18n();
  const copy = DASHBOARD_COPY[lang];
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
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const coachInput = useRef<HTMLTextAreaElement>(null);
  const navigate = useNavigate();

  useEffect(() => {
    let active = true;
    api.getJourney(conversation.id).then((value) => {
      if (active) {
        setJourney(value);
        setError("");
      }
    }).catch(() => {
      if (active) setError(t("journey.loadError"));
    });
    return () => { active = false; };
  }, [conversation.id, reload, t]);

  async function openSession(kind: "quest" | "exam", level: number, itemId?: number) {
    if (!journey || busy) return;
    setBusy(itemId ? `quest-${itemId}` : `exam-${level}`);
    setError("");
    try {
      const response = await api.startSession({
        kind,
        worker_id: journey.worker_id,
        language: journey.language,
        level,
        roadmap_item_id: itemId,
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
      setMessages((previous) => [
        ...previous,
        { role: "user", text: message.trim() },
        { role: "assistant", text: response.reply },
      ]);
      setCoachDraft("");
      setRecommended(response.recommended_item_id);
      setJourney(response.journey);
    } catch (reason) {
      setCoachError(reason instanceof ApiError ? reason.message : t("journey.coachError"));
    } finally {
      setCoachBusy(false);
    }
  }

  if (!journey) {
    return (
      <main id="main-content" className="career-page career-state-page">
        <div className="career-state-card" role="status" aria-live="polite">
          <span className="career-state-mark"><Icon name={error ? "flag" : "compass"} /></span>
          <p>{error || t("journey.load")}</p>
          {error && <button className="career-retry-button" type="button" onClick={() => setReload((value) => value + 1)}>{t("journey.tryAgain")}</button>}
        </div>
      </main>
    );
  }

  const language = lang === "si" ? SINHALA_LANGUAGES[journey.language] : LANGUAGES[journey.language];
  const current = journey.levels.find((level) => level.level === (selectedLevel ?? journey.current_level)) ?? journey.levels[0];
  const chosenQuest = journey.levels.flatMap((level) => level.quests).find((quest) => quest.id === recommended);
  const percent = journey.total_quests ? Math.round((journey.completed_quests / journey.total_quests) * 100) : 0;
  const levelPercent = current?.total ? Math.round((current.completed / current.total) * 100) : 0;
  const profile = conversation.profile;
  const nextAvailable = journey.levels.flatMap((level) => level.quests).find((quest) => quest.available);
  const job = profile.custom_job || (profile.job
    ? t(JOB_KEYS[profile.job] ?? "journey.defaultJob")
    : t("journey.defaultJob"));
  const homeUrl = `/worker?conversation=${encodeURIComponent(conversation.id)}#main-content`;
  const adminLabel = lang === "si" ? "පරිපාලක අනුමැතිය" : "Admin approved";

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
    <main id="main-content" className={`career-page career-dashboard${sidebarCollapsed ? " is-sidebar-collapsed" : ""}`}>
      <div className="career-layout">
        <aside className="career-sidebar">
          <div className="career-sidebar-header">
            <Link to={homeUrl} className="career-brand" aria-label={`${copy.workerHome} · SkillVoyage AI`}>
              <span className="career-brand-mark"><Icon name="compass" /></span>
              <span>SkillVoyage<span className="career-brand-ai">AI</span><small>{copy.workspace}</small></span>
            </Link>
            <button
              className="career-sidebar-toggle"
              type="button"
              aria-label={sidebarCollapsed ? copy.expandMenu : copy.collapseMenu}
              aria-expanded={!sidebarCollapsed}
              aria-controls="career-navigation"
              title={sidebarCollapsed ? copy.expandMenu : copy.collapseMenu}
              onClick={() => setSidebarCollapsed((collapsed) => !collapsed)}
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true">
                <path d="M4 6h16M4 12h16M4 18h16" />
              </svg>
            </button>
          </div>

          <nav id="career-navigation" className="career-nav" aria-label={copy.workspace}>
            <Link to={homeUrl} className="career-nav-item is-active" aria-current="page" aria-label={copy.workerHome} title={copy.workerHome}>
              <Icon name="compass" /><span>{copy.workerHome}</span>
            </Link>
            <a href="#learning-roadmap" className="career-nav-item" aria-label={copy.learningRoadmap} title={copy.learningRoadmap}>
              <Icon name="book" /><span>{copy.learningRoadmap}</span>
            </a>
            <a href="#quests" className="career-nav-item" aria-label={copy.speakingPractice} title={copy.speakingPractice}>
              <Icon name="language" /><span>{copy.speakingPractice}</span>
            </a>
            <a href="#achievements" className="career-nav-item" aria-label={copy.achievements} title={copy.achievements}>
              <Icon name="shield" /><span>{copy.achievements}</span>
            </a>
            <a href="#learning-progress" className="career-nav-item" aria-label={copy.progress} title={copy.progress}>
              <Icon name="flag" /><span>{copy.progress}</span>
            </a>
            <span className="career-nav-item is-disabled" aria-disabled="true" aria-label={copy.settings} title={copy.settingsHint}>
              <Icon name="lock" /><span>{copy.settings}<small>{copy.settingsHint}</small></span>
            </span>
          </nav>

          <Link to="/" className="career-new-goal" aria-label={t("journey.newGoal")} title={t("journey.newGoal")}><Icon name="compass" /><span>{t("journey.newGoal")}</span></Link>
          <a className="career-help-card" href="#ai-coach" aria-label={`${copy.helpTitle} ${copy.askCoach}`}>
            <span className="career-help-icon"><Icon name="sparkles" /></span>
            <strong>{copy.helpTitle}</strong>
            <span>{copy.helpDescription}</span>
            <span className="career-help-link">{copy.askCoach}<span aria-hidden="true">→</span></span>
          </a>
        </aside>

        <section className="career-hero" aria-labelledby="career-hero-title">
            <div className="career-hero-content">
              <p className="career-hero-eyebrow"><Icon name="pin" />{job}{profile.areas.length ? ` · ${profile.areas.join(", ")}` : ""}</p>
              <h1 id="career-hero-title">
                <span className="career-hero-title-main">{t("journey.heroTitle")}</span>
                <span className="career-hero-title-accent">{t("journey.heroSubtitle")}</span>
              </h1>
              <p className="career-hero-description">{t("journey.heroDescription", { language })}</p>
              <div className="career-hero-features">
                <div><Icon name="language" /><span>{copy.learnLanguages}</span></div>
                <div><Icon name="shield" /><span>{copy.verifySkills}</span></div>
                <div><Icon name="compass" /><span>{copy.opportunities}</span></div>
              </div>
            </div>
          </section>

        <div className="career-main-column">
          {journey.practice && <p className="career-mode-note"><strong>{t("journey.guidedTitle")}</strong> {t("journey.guidedBody")}</p>}
          {error && <p className="career-inline-error" role="alert">{error}<button type="button" onClick={() => setReload((value) => value + 1)}>{t("journey.refresh")}</button></p>}

          <section id="learning-roadmap" className="career-section roadmap-section" aria-labelledby="roadmap-title">
            <div className="career-section-heading">
              <div>
                <p className="career-section-kicker">{t("journey.learningPath")}</p>
                <h2 id="roadmap-title">{copy.learningRoadmap}</h2>
                <p>{copy.roadmapDescription}</p>
              </div>
              {current && <span className="career-current-level"><Icon name="sparkles" />{t("journey.level", { level: String(journey.current_level) })}</span>}
            </div>

            <ol className="career-level-timeline" aria-label={t("journey.levels")}>
              {journey.levels.map((level) => {
                const isCurrent = level.level === journey.current_level;
                const isSelected = current?.level === level.level;
                const status = level.admin_approved ? adminLabel : level.passed ? copy.completed : !level.unlocked ? copy.locked : isCurrent ? copy.current : t("journey.readyExplore");
                return (
                  <li className={`career-level-item${isCurrent ? " is-current" : ""}${level.passed ? " is-complete" : ""}${!level.unlocked ? " is-locked" : ""}${isSelected ? " is-selected" : ""}`} key={level.level}>
                    <button
                      type="button"
                      className="career-level-button"
                      onClick={() => setSelectedLevel(level.level)}
                      aria-current={isSelected ? "step" : undefined}
                      aria-label={`${t("journey.level", { level: String(level.level) })}: ${levelText(level.level, "title", level.title)}. ${status}. ${t("journey.levelQuestsComplete", { completed: String(level.completed), total: String(level.total) })}.`}
                    >
                      <span className="career-level-marker">
                        {level.passed ? <Icon name="check" /> : !level.unlocked ? <Icon name="lock" /> : level.level}
                      </span>
                      <span className="career-level-copy">
                        <span className="career-level-meta"><small>{t("journey.level", { level: String(level.level) })}</small><em>{status}</em></span>
                        <strong>{levelText(level.level, "title", level.title)}</strong>
                        <span className="career-level-goal">{levelText(level.level, "goal", level.goal)}</span>
                        <span className="career-level-count">{t("journey.levelQuestsComplete", { completed: String(level.completed), total: String(level.total) })}</span>
                      </span>
                    </button>
                  </li>
                );
              })}
            </ol>
          </section>

          {current && <>
            <section id="quests" className="career-section quest-section" aria-labelledby="quest-title">
              <div className="career-section-heading career-quest-heading">
                <div>
                  <p className="career-section-kicker">{t("journey.level", { level: String(current.level) })}</p>
                  <h2 id="quest-title">{levelText(current.level, "title", current.title)}</h2>
                  <p>{levelText(current.level, "goal", current.goal)}</p>
                </div>
                <span className={`career-level-status${current.passed ? " is-passed" : current.unlocked ? " is-ready" : " is-locked"}`}>
                  {current.admin_approved ? adminLabel : current.passed ? t("journey.levelPassed") : current.unlocked ? t("journey.readyExplore") : t("journey.comingNext")}
                </span>
              </div>
              {!current.unlocked && <p className="career-level-lock"><Icon name="lock" />{reasonText(current.lock_reason)}</p>}

              {current.quests.length > 0 ? (
                <div className="mission-grid">
                  {current.quests.map((quest) => (
                    <article className={`mission-card${quest.status === "done" ? " is-complete" : ""}${quest.available ? " is-available" : ""}`} key={quest.id}>
                      <div className="mission-card-top">
                        <span className="mission-icon"><Icon name={quest.status === "done" ? "check" : "book"} /></span>
                        <span>{quest.status === "done" ? t("journey.complete") : quest.added_by === "learning_coach" ? t("journey.coachPractice") : t("journey.speakingQuest")}</span>
                      </div>
                      <h3>{questText(quest, "title", quest.title)}</h3>
                      <p className="mission-description">{questText(quest, "brief", quest.brief)}</p>
                      <div className="skill-tags">{quest.skills.slice(0, 3).map((skill) => <span key={skill}>{skillText(skill)}</span>)}</div>
                      <button
                        type="button"
                        className={`mission-button${quest.available ? "" : " is-secondary"}`}
                        disabled={!quest.available || !!busy}
                        onClick={() => void openSession("quest", quest.level, quest.id)}
                      >
                        {questButton(quest)}{quest.available && <Icon name="compass" />}
                      </button>
                    </article>
                  ))}
                </div>
              ) : <p className="career-empty-state">{copy.noQuests}</p>}
            </section>

            <section className={`assessment-card${current.exam.passed ? " is-passed" : ""}`} aria-labelledby="assessment-title">
              <div className="assessment-card-heading">
                <span className="assessment-icon"><Icon name={current.exam.passed ? "shield" : "flag"} /></span>
                <div className="assessment-copy">
                  <p className="career-section-kicker">{current.level === 3 ? t("journey.finalMilestone") : t("journey.proveProgress")}</p>
                  <h2 id="assessment-title">{lang === "si" ? t(current.level === 3 ? "journey.finalExamTitle" : "journey.examTitle", { level: String(current.level) }) : current.exam.title}</h2>
                  <p>{current.admin_approved ? adminLabel : current.exam.passed ? (journey.practice ? t("journey.practicePassed") : t("journey.badgeEarned")) : current.exam.session_id ? t("journey.assessmentInProgress") : current.exam.available ? t("journey.freshSituation") : reasonText(current.exam.reason)}</p>
                  {current.exam.last_result?.score !== undefined && <span className="assessment-score">{t("journey.lastScore", { score: String(current.exam.last_result.score) })}</span>}
                </div>
              </div>
              <div className="assessment-progress">
                <div><span>{copy.levelProgress}</span><strong>{levelPercent}%</strong></div>
                <progress value={current.completed} max={current.total || 1} aria-label={copy.levelProgress} />
                <small>{t("journey.levelQuestsComplete", { completed: String(current.completed), total: String(current.total) })}</small>
              </div>
              <button
                className="career-action-button"
                type="button"
                disabled={!!busy || current.exam.passed || (!current.exam.available && !current.exam.session_id)}
                onClick={() => void openSession("exam", current.level)}
              >
                {current.admin_approved ? adminLabel : current.exam.passed ? t("journey.assessmentPassedButton") : busy === `exam-${current.level}` ? t("journey.opening") : current.exam.session_id ? t("journey.continueAssessment") : journey.practice ? t("journey.practiceAssessment") : t("journey.takeAssessment")}
                <Icon name="compass" />
              </button>
            </section>
          </>}

          {journey.path_complete && <section className="completion-card" aria-labelledby="completion-title">
            <Icon name="flag" />
            <h2 id="completion-title">{t("journey.nextChapterStarts")}</h2>
            <p>{journey.verification_source === "admin" ? `${adminLabel} · ${language}.` : journey.practice ? t("journey.practicePathComplete") : t("journey.pathCompleteBody", { language })}</p>
          </section>}
        </div>

        <aside className="career-insights">
          <section id="learning-progress" className="progress-card" aria-labelledby="progress-title">
            <div className="career-panel-heading">
              <span className="career-panel-icon"><Icon name="flag" /></span>
              <div><p className="career-section-kicker">{copy.currentLevel}: {t("journey.level", { level: String(journey.current_level) })}</p><h2 id="progress-title">{copy.progress}</h2></div>
            </div>
            <div className="overall-progress">
              <div><span>{t("journey.progress")}</span><strong>{percent}%</strong></div>
              <progress value={journey.completed_quests} max={journey.total_quests || 1} aria-label={t("journey.questCompletion")} />
              <small>{t("journey.questsComplete", { completed: String(journey.completed_quests), total: String(journey.total_quests) })}</small>
            </div>
            <div className="progress-stats">
              <div className="progress-stat"><span className="progress-stat-icon"><Icon name="book" /></span><span><small>{copy.lessonsCompleted}</small><strong>{journey.completed_quests}</strong></span></div>
              <div className="progress-stat"><span className="progress-stat-icon"><Icon name="shield" /></span><span><small>{copy.badgesEarned}</small><strong>{journey.badges.length}</strong></span></div>
              <div className="progress-stat progress-stat-streak"><span className="progress-stat-icon"><Icon name="clock" /></span><span><small>{copy.streak}</small><strong>—</strong><em>{copy.streakUnavailable}</em></span></div>
            </div>
            <div id="achievements" className="career-achievements">
              <div className="career-achievements-heading"><h3>{copy.achievements}</h3><span>{journey.badges.length}</span></div>
              {journey.badges.length > 0 ? (
                <ul>
                  {journey.badges.map((badge) => (
                    <li key={`${badge.language}-${badge.level}-${badge.expires}-${badge.score}`}>
                      <span className="career-badge-icon"><Icon name="shield" /></span>
                      <span><strong>{t("journey.level", { level: String(badge.level) })}</strong><small>{badge.source === "admin" ? adminLabel : `${badge.score}/100`} · {copy.badgeExpires} {badge.expires_on ?? badge.expires}</small></span>
                    </li>
                  ))}
                </ul>
              ) : <p className="career-no-badges">{copy.noBadges}</p>}
            </div>
          </section>

          <section id="ai-coach" className="coach-card" aria-label={t("journey.coachLabel")} aria-busy={coachBusy}>
            <div className="coach-heading">
              <span className="coach-symbol"><Icon name="sparkles" /></span>
              <div><h2>{copy.aiCoach}</h2><p>{language} · {t("journey.level", { level: String(journey.current_level) })}</p></div>
              <span className={`coach-status${coachBusy ? " is-thinking" : ""}`} aria-label={coachBusy ? t("journey.thinking") : t("journey.personalCoach")} />
            </div>
            <p className="coach-intro">{t("journey.coachIntro")}</p>
            {journey.weak_areas.length > 0 && <p className="coach-focus"><strong>{t("journey.yourFocus")}</strong> {journey.weak_areas.slice(0, 3).map(skillText).join(", ")}</p>}
            {messages.length > 0 ? <ConversationMessages messages={messages} /> : (
              <div className="coach-welcome">
                <Icon name="compass" />
                <p>{nextAvailable ? t("journey.coachReady", { quest: questText(nextAvailable, "title", nextAvailable.title) }) : t("journey.coachComplete")}</p>
              </div>
            )}
            {chosenQuest?.available && <button type="button" className="coach-recommendation" disabled={!!busy} onClick={() => void openSession("quest", chosenQuest.level, chosenQuest.id)}><Icon name="book" /><span>{t("journey.recommendedQuest")}<strong>{questText(chosenQuest, "title", chosenQuest.title)}</strong></span></button>}
            {coachError && <p className="career-inline-error coach-error" role="alert">{coachError}</p>}
            <form className="coach-composer" onSubmit={(event) => { event.preventDefault(); void askCoach(); }}>
              <label className="sr-only" htmlFor="coach-question">{t("journey.askCoach")}</label>
              <textarea ref={coachInput} id="coach-question" placeholder={t("journey.coachPlaceholder", { language })} value={coachDraft} onChange={(event) => setCoachDraft(event.target.value)} rows={1} maxLength={4000} disabled={coachBusy} />
              <button type="submit" className="career-action-button" aria-label={coachBusy ? t("journey.thinking") : t("journey.ask")} disabled={coachBusy || !coachDraft.trim()}><Icon name="compass" /></button>
            </form>
            <div className="coach-shortcuts">
              <button type="button" disabled={coachBusy} onClick={() => void askCoach(lang === "si" ? "මගේ වත්මන් මට්ටමේදී ඊළඟට පුහුණු විය යුත්තේ කුමක්ද?" : "What should I practise next at my current level?")}>{t("journey.recommendNext")}</button>
              <button type="button" disabled={coachBusy} onClick={() => { setCoachDraft(t("journey.extraPracticePrompt")); coachInput.current?.focus(); }}>{t("journey.addPractice")}</button>
            </div>
          </section>
        </aside>
        <details className="career-profile-menu" id="learner-profile">
          <summary aria-label={`${copy.learnerProfile}: ${job}`}>
            <span className="career-profile-avatar" aria-hidden="true">{job.slice(0, 1)}</span>
            <span className="career-profile-summary"><strong>{job}</strong><small>{copy.learnerProfile}</small></span>
            <span className="career-profile-chevron" aria-hidden="true" />
          </summary>
          <div className="career-profile-popover">
            <h3>{copy.learnerProfile}</h3>
            <dl>
              <dt>{copy.experience}</dt><dd>{profile.experience}</dd>
              <dt>{copy.goal}</dt><dd>{profile.goal}</dd>
              <dt>{copy.localKnowledge}</dt><dd>{profile.local_knowledge}</dd>
              {profile.areas.length > 0 && <><dt>{copy.areas}</dt><dd>{profile.areas.join(", ")}</dd></>}
            </dl>
          </div>
        </details>
      </div>
    </main>
  );
}
