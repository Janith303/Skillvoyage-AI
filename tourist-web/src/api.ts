import type {
  AssistantReply,
  Booking,
  Guide,
  GuideState,
  Language,
  Route,
  SearchResult,
} from "./types";

/** Error from the server; ``message`` is safe to show the user as it is. */
export class ApiError extends Error {
  constructor(public readonly status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    credentials: "include",
    ...init,
    headers: { "Content-Type": "application/json", "X-SkillVoyage-Request": "1", ...init?.headers },
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { detail?: unknown } | null;
    const detail = typeof body?.detail === "string"
      ? body.detail
      : response.status === 422 ? "Please check the values you entered." : undefined;
    throw new ApiError(response.status, detail ?? `Request failed (${response.status})`);
  }
  return (await response.json()) as T;
}

const post = <T>(path: string, body: unknown) =>
  request<T>(path, { method: "POST", body: JSON.stringify(body) });

export const api = {
  guides: () => request<Guide[]>("/workers"),

  search: (language: Language, town?: string, verifiedOnly = true) =>
    request<SearchResult[]>(
      `/search?language=${language}&verified_only=${verifiedOnly}${town ? `&town=${encodeURIComponent(town)}` : ""}`,
    ),

  guideState: (id: number, language: Language) =>
    request<GuideState>(`/workers/${id}/state?language=${language}`),

  requestBooking: (body: { worker_id: number; tourist_name: string; language: Language; message: string }) =>
    post<Booking>("/bookings", body),

  booking: (id: number) => request<Booking>(`/bookings/${id}`),
  myBookings: () => request<Booking[]>("/account/bookings"),

  guideInbox: (workerId: number) => request<Booking[]>(`/workers/${workerId}/bookings`),

  respond: (bookingId: number, workerId: number, accept: boolean) =>
    post<Booking>(`/bookings/${bookingId}/respond`, { worker_id: workerId, accept }),

  complete: (bookingId: number, workerId: number) =>
    post<Booking>(`/bookings/${bookingId}/complete`, { worker_id: workerId }),

  review: (bookingId: number, rating: number, comment: string) =>
    post<{ summary: string }>("/reviews", { booking_id: bookingId, rating, comment }),

  routes: () => request<Route[]>("/knowledge/routes"),

  etiquette: () => request<string[]>("/knowledge/etiquette"),

  ask: (message: string) => post<AssistantReply>("/assistant", { message }),
};

const KEY = "trust-guide-booking-ids";

/** Bookings made in this browser (there are no accounts yet). Storage may be blocked; that's fine. */
export function savedBookingIds(): number[] {
  try {
    const raw = window.localStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as number[]) : [];
  } catch {
    return [];
  }
}

export function rememberBooking(id: number): void {
  try {
    const ids = [id, ...savedBookingIds().filter((value) => value !== id)];
    window.localStorage.setItem(KEY, JSON.stringify(ids));
  } catch {
    /* Not remembered on this device; the booking still exists on the server. */
  }
}
