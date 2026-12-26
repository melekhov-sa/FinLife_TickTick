/**
 * Замер медленных запросов к API — чтобы увидеть, где застревает сохранение.
 *
 * 26.12 операция на iPhone сохранялась очень долго, а диагностика списка
 * последних операций показала «вход (Supabase) не отвечает». Каждый запрос
 * сначала ждёт supabase.auth.getSession(); при истёкшем токене тот идёт на
 * supabase.co за новым под своим замком, и все запросы ждут этот ответ.
 * Версия — обновление токена сразу после возврата в приложение (телефон
 * проснулся, VPN ещё переподключается). Её надо проверить, а не угадать:
 * медленный запрос уходит в журнал ошибок с тем, сколько ждали вход и ответ
 * сервера, давно ли открыли приложение и обновился ли токен.
 */

export const AUTH_SLOW_MS = 3_000;
export const RESPONSE_SLOW_MS = 5_000;

export interface SlowRequestFacts {
  method: string;
  path: string;
  /** Ожидание токена входа до отправки запроса. */
  authMs: number;
  /** Ожидание ответа сервера после отправки. */
  responseMs: number;
  /** Сколько прошло с возврата приложения на экран до начала запроса. */
  sinceVisibleMs: number;
  /** Сколько прошло с начала прошлого запроса (null — запрос первый). */
  sincePrevRequestMs: number | null;
  /** Токен отличается от прошлого (null — сравнивать не с чем). */
  tokenChanged: boolean | null;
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
  if (f.authMs < AUTH_SLOW_MS && f.responseMs < RESPONSE_SLOW_MS) return null;
  const token = f.tokenChanged === null ? "первый запрос" : f.tokenChanged ? "токен обновился" : "токен прежний";
  const prev = f.sincePrevRequestMs === null ? "" : `, прошлый запрос ${ago(f.sincePrevRequestMs)} назад`;
  return `Медленный запрос ${f.method} ${f.path.split("?")[0]}: вход ${sec(f.authMs)} с, ответ ${sec(f.responseMs)} с. `
    + `Приложение открыто ${ago(f.sinceVisibleMs)} назад${prev}, ${token}, сеть ${f.online ? "есть" : "нет"}`;
}

export interface RequestTimerDeps {
  now?: () => number;
  /** Подписка на «приложение снова на экране». */
  onVisible?: (cb: () => void) => void;
  online?: () => boolean;
}

export interface RequestTiming {
  /** Токен получен — дальше идёт сам запрос. */
  authDone(token: string | null): void;
  /** Ответ пришёл: текст для журнала или null, если запрос быстрый. */
  responseDone(): string | null;
}

export function createRequestTimer(deps: RequestTimerDeps = {}): (method: string, path: string) => RequestTiming {
  const now = deps.now ?? Date.now;
  const online = deps.online ?? (() => typeof navigator === "undefined" || navigator.onLine);
  let lastVisibleAt = now();
  let prevRequestAt: number | null = null;
  let lastToken: string | null | undefined;   // undefined — токена ещё не видели
  deps.onVisible?.(() => { lastVisibleAt = now(); });

  return (method, path) => {
    const startedAt = now();
    const sinceVisibleMs = startedAt - lastVisibleAt;
    const sincePrevRequestMs = prevRequestAt === null ? null : startedAt - prevRequestAt;
    prevRequestAt = startedAt;
    // Токен на момент начала: параллельные запросы, начатые до обновления,
    // все должны увидеть, что он сменился, а не только первый закончивший.
    const tokenBefore = lastToken;
    let authDoneAt = startedAt;
    let tokenChanged: boolean | null = null;

    return {
      authDone(token) {
        authDoneAt = now();
        tokenChanged = tokenBefore === undefined ? null : token !== tokenBefore;
        lastToken = token;
      },
      responseDone() {
        return describeSlowRequest({
          method,
          path,
          authMs: authDoneAt - startedAt,
          responseMs: now() - authDoneAt,
          sinceVisibleMs,
          sincePrevRequestMs,
          tokenChanged,
          online: online(),
        });
      },
    };
  };
}
