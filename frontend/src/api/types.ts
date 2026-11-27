/**
 * Shapes used by the React frontend. Onboarding, quest sessions, and search are served by
 * web/api.py; the broader worker-state and review contracts remain planned.
 */

export type Language = "de" | "ru" | "zh";
export type SessionKind = "interview" | "placement" | "quest" | "exam";
export type SessionStatus = "active" | "ended" | "finalized";
export type Speaker = "agent" | "worker";

export interface Worker {
  id: number;
  name: string;
  job: "driver" | "vendor" | "host" | "restaurant" | "guide" | "other";
  job_description?: string | null;
  town: string;
}

export interface Mistake {
  wrong: string;
  correct: string;
  explanation: string;
  pronunciation: string;
}

export interface TurnAssessment {
  understandable: number;
  correct: number;
  polite: number;
  feedback: string;
  mistakes: Mistake[];
  weak_areas: string[];
}

export interface Turn {
  index: number;
  speaker: Speaker;
  text: string;
  english_meaning?: string | null;
  sinhala_meaning?: string | null;
  pronunciation?: string | null;
  timed_out: boolean;
  assessment: TurnAssessment | null;
}

/** What the server returns after starting a session or sending an answer. */
export interface TurnOutcome {
  session_id: number;
  status: SessionStatus;
  agent_text: string | null;
  feedback: TurnAssessment | null;
  result: Record<string, unknown> | null;
  plan_summary: string | null;
}

export interface VoiceAnswerOutcome {
  transcript: string;
  outcome: TurnOutcome;
}

export interface RoadmapItem {
  item_id: number;
  quest_id: string;
  title: string;
  level: number;
  status: "pending" | "done" | "skipped";
  attempts: number;
  added_by: string;
  reason: string;
}

export interface Badge {
  language: Language;
  level: number;
  score: number | null;
  expires?: string;
  expires_on?: string;
  source?: "exam" | "admin";
}

export interface WorkerState {
  worker: Worker;
  roadmap: RoadmapItem[];
  badges: Badge[];
}

export interface SearchResult {
  worker_id: number;
  name: string;
  job: Worker["job"];
  job_description?: string | null;
  town: string;
  verified_level: number;
  score: number;
  strengths: string[];
  strengths_status: "confirmed" | "self-described";
}

export interface IntakeConversation {
  id: string;
  revision: number;
  stage: "discovery" | "placement" | "ready";
  awaiting: string;
  mode: "live" | "guided";
  voice_input_enabled: boolean;
  voice_output_enabled: boolean;
  messages: { role: "user" | "assistant"; text: string }[];
  worker_id: number | null;
  profile: {
    goal: string;
    job: Worker["job"] | null;
    custom_job: string;
    language: Language | null;
    experience: string;
    areas: string[];
    local_knowledge: string;
    knowledge: "none" | "some" | "comfortable" | null;
    knowledge_note: string;
  };
  placement: { level: number; confidence: number; evidence: string } | null;
  roadmap: RoadmapItem[];
  coach_messages: { role: "user" | "assistant"; text: string }[];
}

export interface JourneyQuest {
  id: number;
  quest_id: string;
  title: string;
  level: number;
  status: "pending" | "done" | "skipped";
  brief: string;
  skills: string[];
  available: boolean;
  session_id: number | null;
  attempts: number;
  added_by: string;
}

export interface JourneyLevel {
  level: number;
  title: string;
  goal: string;
  unlocked: boolean;
  lock_reason: string | null;
  passed: boolean;
  admin_approved: boolean;
  completed: number;
  total: number;
  quests: JourneyQuest[];
  exam: {
    title: string;
    available: boolean;
    reason: string | null;
    passed: boolean;
    practice: boolean;
    session_id: number | null;
    last_result: { passed?: boolean; score?: number; practice?: boolean } | null;
  };
}

export interface CareerJourney {
  worker_id: number;
  language: Language;
  current_level: number;
  completed_quests: number;
  total_quests: number;
  levels: JourneyLevel[];
  practice: boolean;
  path_complete: boolean;
  verification_source?: "exam" | "admin" | null;
  badges: Badge[];
  weak_areas: string[];
  next_step: { quest: string; reason: string; level: number } | null;
}
