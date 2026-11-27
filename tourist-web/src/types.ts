/** Shapes returned by the shared SkillVoyage API (web/api.py). */

export type Language = "de" | "ru" | "zh";
export type BookingStatus = "requested" | "accepted" | "declined" | "completed";

export const LANGUAGE_LABELS: Record<Language, string> = {
  de: "German",
  ru: "Russian",
  zh: "Chinese",
};

export const LEVEL_LABELS: Record<number, string> = {
  1: "Welcome",
  2: "Helper",
  3: "Guide",
};

export interface Guide {
  id: number;
  name: string;
  job: string;
  job_description?: string | null;
  town: string;
}

export interface SearchResult {
  worker_id: number;
  name: string;
  job: string;
  job_description?: string | null;
  town: string;
  verified_level: number;
  verification_source?: "exam" | "admin";
  score: number;
  review_count: number;
  average_rating: number | null;
  strengths: string[];
  strengths_status: "confirmed" | "self-described";
}

export interface GuideBadge {
  language: Language;
  level: number;
  score: number | null;
  source?: "exam" | "admin";
  expires: string;
}

export interface GuideState {
  worker: Guide;
  roadmap: unknown[];
  badges: GuideBadge[];
  bio?: string;
  strengths?: string[];
  strengths_status?: string;
  reviews: { id: number; rating: number; comment: string; created_on: string }[];
}

export interface Booking {
  id: number;
  worker_id: number;
  worker_name: string;
  worker_job: string;
  worker_town: string;
  tourist_name: string;
  language: Language;
  message: string;
  status: BookingStatus;
  requested_on: string;
  decided_on: string | null;
  completed_on: string | null;
  reviewed: boolean;
}

export interface Route {
  id: string;
  title: string;
  days: number;
  region: string;
  stops: string[];
  best_for: string[];
  notes: string;
  verified: boolean;
}

export interface AssistantReply {
  reply: string;
  routes: Route[];
  mode: "live" | "guided";
}
