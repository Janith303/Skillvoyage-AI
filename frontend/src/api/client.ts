import type {
  Language,
  IntakeConversation,
  CareerJourney,
  SearchResult,
  SessionKind,
  TurnOutcome,
  Turn,
  VoiceAnswerOutcome,
  Worker,
  WorkerState,
} from "./types";

/** Backend address. Set VITE_API_URL in frontend/.env.local when the API runs elsewhere. */
const BASE_URL: string = import.meta.env.VITE_API_URL ?? "/api";

/** Error from the server. ``message`` is safe to show the user as it is. */
export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE_URL}${path}`, {
    credentials: "include",
    ...init,
    headers: { "Content-Type": "application/json", "X-SkillVoyage-Request": "1", ...init?.headers },
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { detail?: unknown } | null;
    // FastAPI reports validation problems as a list; show a plain sentence instead.
    const detail = typeof body?.detail === "string"
      ? body.detail
      : response.status === 422 ? "Please check the values you entered." : undefined;
    throw new ApiError(response.status, detail ?? `Request failed (${response.status})`);
  }
  return (await response.json()) as T;
}

export const api = {
  startOnboarding: (prompt: string, language?: "en" | "si") => request<IntakeConversation>("/onboarding", {
    method: "POST", body: JSON.stringify({ prompt, language }),
  }),

  getOnboarding: (id: string) => request<IntakeConversation>(`/onboarding/${encodeURIComponent(id)}`),

  getJourney: (id: string) => request<CareerJourney>(`/onboarding/${encodeURIComponent(id)}/journey`),

  askCoach: (id: string, message: string, uiLanguage: "en" | "si") => request<{
    reply: string; recommended_item_id: number | null; journey: CareerJourney;
  }>(`/onboarding/${encodeURIComponent(id)}/coach`, {
    method: "POST", body: JSON.stringify({ message, ui_language: uiLanguage }),
  }),

  answerOnboarding: (id: string, text: string, revision: number, language?: "en" | "si") =>
    request<IntakeConversation>(`/onboarding/${encodeURIComponent(id)}/answers`, {
      method: "POST", body: JSON.stringify({ text, revision, language }),
    }),

  answerOnboardingVoice: (
    id: string,
    audio: Blob,
    revision: number,
    uiLanguage: "en" | "si",
  ) => request<{ transcript: string; conversation: IntakeConversation }>(
    `/onboarding/${encodeURIComponent(id)}/voice-answers?revision=${revision}&ui_language=${uiLanguage}`,
    {
      method: "POST",
      headers: { "Content-Type": audio.type.split(";")[0] || "audio/wav" },
      body: audio,
    },
  ),

  onboardingPromptAudioUrl: (id: string, revision: number) =>
    `${BASE_URL}/onboarding/${encodeURIComponent(id)}/prompt-audio?revision=${revision}`,

  listWorkers: () => request<Worker[]>("/workers"),

  workerState: (workerId: number, language: Language) =>
    request<WorkerState>(`/workers/${workerId}/state?language=${language}`),

  startSession: (body: {
    kind: SessionKind;
    worker_id: number;
    language?: Language;
    level?: number;
    roadmap_item_id?: number;
  }) => request<TurnOutcome>("/sessions", { method: "POST", body: JSON.stringify(body) }),

  getSession: (sessionId: number) =>
    request<{ session: { id: number; kind: SessionKind; status: string; outcome: Record<string, unknown>; language: Language; level: number; difficulty: number; max_turns: number }; turns: Turn[]; mode: "guided" | "live"; voice_input_enabled: boolean; voice_output_enabled: boolean }>(
      `/sessions/${sessionId}`,
    ),

  sendVoiceAnswer: (sessionId: number, audio: Blob, uiLanguage: "en" | "si") =>
    request<VoiceAnswerOutcome>(`/sessions/${sessionId}/voice-answers?ui_language=${uiLanguage}`, {
      method: "POST",
      headers: { "Content-Type": audio.type.split(";")[0] || "audio/webm" },
      body: audio,
    }),

  sessionSpeechUrl: (sessionId: number, turnIndex: number) =>
    `${BASE_URL}/sessions/${sessionId}/turns/${turnIndex}/audio`,

  sendAnswer: (sessionId: number, text: string, elapsedSeconds: number | undefined, uiLanguage: "en" | "si") =>
    request<TurnOutcome>(`/sessions/${sessionId}/answers`, {
      method: "POST",
      body: JSON.stringify({ text, elapsed_seconds: elapsedSeconds, ui_language: uiLanguage }),
    }),

  search: (language: Language, town?: string) =>
    request<SearchResult[]>(
      `/search?language=${language}${town ? `&town=${encodeURIComponent(town)}` : ""}`,
    ),

  submitReview: (body: {
    worker_id: number;
    language: Language;
    rating: number;
    comment: string;
  }) => request<{ summary: string }>("/reviews", { method: "POST", body: JSON.stringify(body) }),
};
