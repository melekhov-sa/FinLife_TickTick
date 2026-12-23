/**
 * Ошибки браузера → журнал ошибок бэкенда (Настройки → «Ошибки»).
 *
 * Раньше ошибка на iPhone была видна только на самом iPhone, да и то не
 * всегда: необработанный промис или упавший обработчик клика выглядят как
 * «кнопка ничего не делает». Теперь они уходят на сервер вместе с адресом
 * страницы и версией сборки.
 *
 * Шум отсекаем здесь же: обрывы сети (их лечит повтор, а не код), ошибки
 * API (бэкенд уже записал их сам), протухшие чанки после деплоя (их лечит
 * ChunkReloadGuard перезагрузкой) и чужие скрипты без подробностей.
 */
import { api } from "@/lib/api";
import { isChunkLoadError } from "@/lib/chunkError";

export type ClientErrorKind = "error" | "unhandledrejection" | "react";

const MAX_PER_SESSION = 20;
const sent = new Set<string>();
let sentCount = 0;

const NOISE = [
  /^Script error\.?$/i,          // чужой скрипт, браузер скрыл подробности
  /ResizeObserver loop/i,        // безвредное предупреждение браузера
  /^API error \d+/,              // бэкенд записал ошибку сам
  /^Unauthenticated$/,           // сессия кончилась — это не поломка
  /Failed to fetch/i,            // нет сети (Chrome)
  /Load failed/i,                // нет сети (Safari)
  /NetworkError/i,               // нет сети (Firefox)
  /The network connection was lost/i,
  /AbortError|The operation was aborted/i,
];

function describe(err: unknown): { message: string; stack?: string } {
  if (err instanceof Error) return { message: `${err.name}: ${err.message}`, stack: err.stack };
  if (typeof err === "string") return { message: err };
  try {
    return { message: JSON.stringify(err).slice(0, 500) };
  } catch {
    return { message: String(err) };
  }
}

export function reportClientError(kind: ClientErrorKind, err: unknown): void {
  if (typeof window === "undefined") return;
  if (isChunkLoadError(err)) return;

  const { message, stack } = describe(err);
  if (!message || NOISE.some((re) => re.test(message))) return;

  const url = window.location.pathname + window.location.search;
  const key = `${kind}|${message}|${window.location.pathname}`;
  if (sent.has(key) || sentCount >= MAX_PER_SESSION) return;
  sent.add(key);
  sentCount += 1;

  // apiFetch асинхронный: любой сбой отправки — отклонённый промис, его
  // гасит catch, и сюда он уже не вернётся.
  api
    .post("/api/v2/system/client-errors", {
      kind,
      message: message.slice(0, 1000),
      stack: stack?.slice(0, 3000),
      url: url.slice(0, 255),
      version: process.env.NEXT_PUBLIC_APP_VERSION ?? "dev",
    })
    .catch(() => {});
}

/** Ловушки на window — ставятся один раз (см. ClientErrorReporter). */
export function installGlobalErrorHandlers(): () => void {
  const onError = (event: ErrorEvent) => {
    // Упавший <script>/<img> приходит без error — это не ошибка кода.
    if (!event.error && !event.message) return;
    reportClientError("error", event.error ?? event.message);
  };
  const onRejection = (event: PromiseRejectionEvent) => {
    reportClientError("unhandledrejection", event.reason);
  };
  window.addEventListener("error", onError);
  window.addEventListener("unhandledrejection", onRejection);
  return () => {
    window.removeEventListener("error", onError);
    window.removeEventListener("unhandledrejection", onRejection);
  };
}
