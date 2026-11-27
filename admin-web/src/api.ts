import { useCallback, useEffect, useState } from "react";

export interface Administrator { id: number; username: string; enabled: boolean }
export interface Account {
  id: number; email: string; name: string; role: "tourist" | "guide"; worker_id: number | null;
  enabled: boolean; listed: boolean; phone: string; country: string; bio: string; created_on: string;
}
export interface AccountProfile {
  user: Account;
  worker: { id: number; name: string; town: string; job: string } | null;
  conversations: { id: string; stage: string; language: string | null }[];
  verification: string;
  badges: { language: string; level: number; source: string }[];
}
export const workerUrl = () => import.meta.env.VITE_WORKER_URL ?? `${location.protocol}//${location.hostname}:5173`;
export const touristUrl = () => import.meta.env.VITE_TOURIST_URL ?? `${location.protocol}//${location.hostname}:5174`;
const BASE: string = import.meta.env.VITE_API_URL ?? "/api";

export async function accountRequest<T>(path: string, body?: unknown): Promise<T> {
  if (!path.startsWith("/admin/")) throw new Error("This console uses administrator endpoints only.");
  const response = await fetch(`${BASE}${path}`, {
    method: body === undefined ? "GET" : "POST", credentials: "include",
    headers: { "Content-Type": "application/json", "X-SkillVoyage-Request": "1" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => null) as { detail?: unknown } | null;
  if (!response.ok) {
    if (response.status === 401 && !path.includes("/auth/")) window.dispatchEvent(new Event("admin-session-expired"));
    throw new Error(typeof data?.detail === "string" ? data.detail : "This request couldn't be completed. Please try again.");
  }
  return data as T;
}

export function useAdminData<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const reload = useCallback(() => setRevision(n => n + 1), []);
  useEffect(() => {
    let current = true;
    setError("");
    accountRequest<T>(path).then(value => { if (current) setData(value); }).catch(reason => { if (current) setError(reason instanceof Error ? reason.message : "Data couldn't load."); });
    return () => { current = false; };
  }, [path, revision]);
  return { data, error, reload };
}
