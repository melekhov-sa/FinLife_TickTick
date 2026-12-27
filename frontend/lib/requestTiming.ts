/**
 * Замер медленных запросов к API — чтобы видеть, где застревает сохранение.
 *
 * 26.12 операция на iPhone сохранялась очень долго: каждый запрос ждал
 * обновления токена у supabase.co. С 27.12 вход свой (cookie сессии), запрос
 * уходит сразу — остаётся мерить ответ сервера. Медленный запрос уходит в
 * журнал ошибок вместе с обстоятельствами: давно ли открыли приложение,
 * когда был прошлый запрос, есть ли сеть.
 */

export const RESPONSE_SLOW_MS = 5_000;

export interface SlowRequestFacts {
  method: string;
  path: string;
  /** Ожидание ответа сервера. */
  responseMs: number;
  /** Сколько прошло с возврата приложения на экран до начала запроса. */
  sinceVisibleMs: number;
  /** Сколько прошло с начала прошлого запроса (null — запрос первый). */
  sincePrevRequestMs: number | null;
  online: boolean;
}

const sec = (ms: number) => (ms / 1000).toFixed(1).replace(".", ",");

function ago(ms: number): string {
  if (ms < 120_000) return `${Math.round(ms / 1000)} с`;
  if (ms < 7_200_000) return `${Math.round(ms / 60_000)} мин`;
  return `${Math.round(ms / 3_600_000)} ч`;
}

/** Текст записи для журнала ошибок; null — запрос быстрый, писать нечего. */
export function describeSlowRequest(f: SlowRequestFacts): string | null {
  if (f.responseMs < RESPONSE_SLOW_MS) return null;
  const prev = f.sincePrevRequestMs === null ? "" : `, прошлый запрос ${ago(f.sincePrevRequestMs)} назад`;
  return `Медленный запрос ${f.method} ${f.path.split("?")[0]}: ответ ${sec(f.responseMs)} с. `
    + `Приложение открыто ${ago(f.sinceVisibleMs)} назад${prev}, сеть ${f.online ? "есть" : "нет"}`;
}

export interface RequestTimerDeps {
  now?: () => number;
  /** Подписка на «приложение снова на экране». */
  onVisible?: (cb: () => void) => void;
  online?: () => boolean;
}

export interface RequestTiming {
  /** Ответ пришёл: текст для журнала или null, если запрос быстрый. */
  done(): string | null;
}

export function createRequestTimer(deps: RequestTimerDeps = {}): (method: string, path: string) => RequestTiming {
  const now = deps.now ?? Date.now;
  const online = deps.online ?? (() => typeof navigator === "undefined" || navigator.onLine);
  let lastVisibleAt = now();
  let prevRequestAt: number | null = null;
  deps.onVisible?.(() => { lastVisibleAt = now(); });

  return (method, path) => {
    const startedAt = now();
    const sinceVisibleMs = startedAt - lastVisibleAt;
    const sincePrevRequestMs = prevRequestAt === null ? null : startedAt - prevRequestAt;
    prevRequestAt = startedAt;
    return {
      done: () => describeSlowRequest({
        method, path, responseMs: now() - startedAt, sinceVisibleMs, sincePrevRequestMs, online: online(),
      }),
    };
  };
}
