/**
 * API client for FinLife backend (v2 JSON API).
 *
 * Auth: Supabase JWT sent as Authorization: Bearer <token> header.
 * Refresh mutex prevents thundering herd when parallel requests hit expired token.
 * IMPORTANT: Never calls signOut() — only AuthGuard handles logout.
 */
import { supabase } from "@/lib/supabase";
import { createRequestTimer } from "@/lib/requestTiming";

const BASE = process.env.NEXT_PUBLIC_API_BASE ?? "";

// Медленные запросы — в журнал ошибок, с разбивкой «вход / ответ сервера»
// (см. lib/requestTiming.ts). Отчёт сам идёт через apiFetch — его не меряем.
const CLIENT_ERRORS_PATH = "/api/v2/system/client-errors";
const timeRequest = createRequestTimer({
  onVisible: (cb) => {
    if (typeof document === "undefined") return;
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible") cb();
    });
  },
});

// Зависший вход тормозит сразу все запросы экрана — хватит одной записи.
let lastSlowReportAt = 0;

function reportSlow(text: string | null): void {
  if (!text || Date.now() - lastSlowReportAt < 30_000) return;
  lastSlowReportAt = Date.now();
  // Динамический импорт: errorReporter сам импортирует api.
  void import("@/lib/errorReporter").then(
    (m) => m.reportClientError("error", new Error(text)),
    () => {},
  );
}

// ── Refresh mutex ─────────────────────────────────────────────────────────
let refreshPromise: Promise<string | null> | null = null;

async function refreshOnce(): Promise<string | null> {
  if (refreshPromise) return refreshPromise;

  refreshPromise = (async () => {
    try {
      const { data, error } = await supabase.auth.refreshSession();
      if (error || !data.session?.access_token) return null;
      return data.session.access_token;
    } catch {
      return null;
    } finally {
      setTimeout(() => { refreshPromise = null; }, 2000);
    }
  })();

  return refreshPromise;
}

async function getToken(): Promise<string | null> {
  const { data: { session } } = await supabase.auth.getSession();
  if (session?.access_token) return session.access_token;
  return refreshOnce();
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const timing = path === CLIENT_ERRORS_PATH ? null : timeRequest(init?.method ?? "GET", path);
  const token = await getToken();
  timing?.authDone(token);

  const isFormData = init?.body instanceof FormData;
  const contentHeaders: Record<string, string> = isFormData ? {} : { "Content-Type": "application/json" };

  const res = await fetch(`${BASE}${path}`, {
    credentials: "include",
    headers: {
      ...contentHeaders,
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init?.headers,
    },
    ...init,
  });
  reportSlow(timing?.responseDone() ?? null);

  if (res.status === 401) {
    const newToken = await refreshOnce();
    if (newToken) {
      const retryRes = await fetch(`${BASE}${path}`, {
        credentials: "include",
        headers: {
          ...contentHeaders,
          Authorization: `Bearer ${newToken}`,
          ...init?.headers,
        },
        ...init,
      });
      if (retryRes.ok) {
        if (retryRes.status === 204 || retryRes.headers.get("content-length") === "0") {
          return undefined as T;
        }
        return retryRes.json() as Promise<T>;
      }
      // Retry also failed — throw, do NOT signOut
      const text = await retryRes.text().catch(() => "");
      throw new Error(`API error ${retryRes.status}: ${text}`);
    }
    // No token at all — throw auth error but do NOT signOut
    // AuthGuard will detect session loss via onAuthStateChange
    throw new Error("Unauthenticated");
  }

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API error ${res.status}: ${text}`);
  }

  if (res.status === 204 || res.headers.get("content-length") === "0") {
    return undefined as T;
  }

  return res.json() as Promise<T>;
}

export const api = {
  get:    <T>(path: string) => apiFetch<T>(path),
  post:   <T>(path: string, body?: unknown) =>
    apiFetch<T>(path, { method: "POST",   body: body ? JSON.stringify(body) : undefined }),
  put:    <T>(path: string, body?: unknown) =>
    apiFetch<T>(path, { method: "PUT",    body: body ? JSON.stringify(body) : undefined }),
  patch:  <T>(path: string, body?: unknown) =>
    apiFetch<T>(path, { method: "PATCH",  body: body ? JSON.stringify(body) : undefined }),
  delete: <T>(path: string) =>
    apiFetch<T>(path, { method: "DELETE" }),
  postForm: <T>(path: string, formData: FormData) =>
    apiFetch<T>(path, { method: "POST", body: formData }),
};
