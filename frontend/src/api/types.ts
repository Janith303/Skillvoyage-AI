/**
 * Shapes the backend returns. These describe the PROPOSED API (see ../README.md, "Backend
 * contract"). The Python backend does not serve this API yet; update these types when it does.
 */

export type Language = "de" | "ru" | "zh";
export type SessionKind = "interview" | "placement" | "quest" | "exam";
export type SessionStatus = "active" | "ended" | "finalized";
export type Speaker = "agent" | "worker";

export interface Worker {
  id: number;
  name: string;
  job: "driver" | "vendor" | "host" | "restaurant" | "guide";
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
  score: number;
  expires: string;
}

export interface WorkerState {
  worker: Worker;
  roadmap: RoadmapItem[];
  badges: Badge[];
}

/** A session with its transcript, as returned by GET /sessions/{id}. */
export interface SessionDetail {
  session: {
    id: number;
    kind: SessionKind;
    status: SessionStatus;
    language: Language | null;
    level: number | null;
    outcome: Record<string, unknown> | null;
  };
  turns: Turn[];
}

export interface SearchResult {
  worker_id: number;
  name: string;
  job: Worker["job"];
  town: string;
  verified_level: number;
  score: number;
  strengths: string[];
  strengths_status: "confirmed" | "self-described";
}
