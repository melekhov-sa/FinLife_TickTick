/**
 * API client for FinLife backend (v2 JSON API).
 *
 * Вход — cookie сессии (HttpOnly, свой вход с 27.12): браузер шлёт её сам,
 * токенов в коде нет и ждать перед запросом нечего. 401 — сессии нет или
 * она истекла: ведём на /login (один раз, даже если упало несколько
 * запросов экрана).
 */
import { isPublicPath, loginRedirectPath } from "@/lib/authRedirect";
import { createRequestTimer } from "@/lib/requestTiming";

const BASE = process.env.NEXT_PUBLIC_API_BASE ?? "";

// Медленные запросы — в журнал ошибок (см. lib/requestTiming.ts). Отчёт сам
// идёт через apiFetch — его не меряем.
const CLIENT_ERRORS_PATH = "/api/v2/system/client-errors";
const timeRequest = createRequestTimer({
  onVisible: (cb) => {
    if (typeof document === "undefined") return;
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible") cb();
    });
  },
});

// Медленный сервер тормозит сразу все запросы экрана — хватит одной записи.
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

let redirecting = false;

function goLogin(): void {
  if (redirecting || typeof window === "undefined") return;
  // На страницах без входа (вход, сброс пароля, общий список) 401 — не
  // повод уходить: на /login это была бы бесконечная перезагрузка.
  if (isPublicPath(window.location.pathname)) return;
  redirecting = true;
  window.location.href = loginRedirectPath(window.location.pathname + window.location.search);
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const timing = path === CLIENT_ERRORS_PATH ? null : timeRequest(init?.method ?? "GET", path);
  const isFormData = init?.body instanceof FormData;

  const res = await fetch(`${BASE}${path}`, {
    ...init,
    credentials: "same-origin",
    headers: {
      ...(isFormData ? {} : { "Content-Type": "application/json" }),
      ...init?.headers,
    },
  });
  reportSlow(timing?.done() ?? null);

  if (res.status === 401) {
    // Отчёт об ошибке уходит в фоне — сам по себе он никуда не уводит.
    if (path !== CLIENT_ERRORS_PATH) goLogin();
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
