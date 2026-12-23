import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// public/service-worker.js в песочнице с подставными caches/fetch.
//
// 23.12 после деплоя приложение не открывалось ни в PWA, ни в Safari
// (в частной вкладке — открывалось): при медленной сети service worker
// отдавал сохранённую страницу прошлой сборки, её файлов на сервере уже
// не было, приложение перезагружалось — и снова получало старую копию,
// а свежая не сохранялась (waitUntil после того, как ответ уже отдан).

const SW_SOURCE = readFileSync(
  fileURLToPath(new URL("../../public/service-worker.js", import.meta.url)),
  "utf8",
);
const ORIGIN = "https://app.test";
const VERSION = /var VERSION = '([^']+)'/.exec(SW_SOURCE)![1];
const PAGES = `finlife-pages-${VERSION}`;
const STATIC = `finlife-static-${VERSION}`;

type FakeResponse = { body: string; ok: boolean; type: string; redirected: boolean; clone(): FakeResponse };

function page(body: string): FakeResponse {
  return { body, ok: true, type: "basic", redirected: false, clone() { return page(body); } };
}

function fakeCaches() {
  const store = new Map<string, Map<string, FakeResponse>>();
  const keyOf = (req: { url: string } | string) => (typeof req === "string" ? req : req.url);
  const open = async (name: string) => {
    if (!store.has(name)) store.set(name, new Map());
    const m = store.get(name)!;
    return {
      match: async (req: { url: string }) => m.get(keyOf(req)),
      put: async (req: { url: string }, res: FakeResponse) => { m.set(keyOf(req), res); },
      keys: async () => [...m.keys()].map((url) => ({ url })),
      delete: async (req: { url: string }) => m.delete(keyOf(req)),
    };
  };
  return {
    store,
    api: {
      open,
      keys: async () => [...store.keys()],
      delete: async (name: string) => store.delete(name),
    },
  };
}

function loadWorker(fetchImpl: (req: unknown) => Promise<FakeResponse>, caches = fakeCaches()) {
  const listeners: Record<string, (event: unknown) => void> = {};
  const self = {
    addEventListener: (type: string, fn: (event: unknown) => void) => { listeners[type] = fn; },
    skipWaiting: () => Promise.resolve(),
    location: { origin: ORIGIN },
    clients: { claim: () => Promise.resolve() },
    registration: { showNotification: () => Promise.resolve() },
  };
  vm.runInNewContext(SW_SOURCE, {
    self,
    caches: caches.api,
    fetch: fetchImpl,
    URL,
    Response: { error: () => ({ body: "<network error>", ok: false, type: "error" }) },
    setTimeout: (fn: () => void, ms: number) => setTimeout(fn, ms),
    clearTimeout: (id: ReturnType<typeof setTimeout>) => clearTimeout(id),
    clients: { matchAll: () => Promise.resolve([]), openWindow: () => Promise.resolve() },
    console,
  });
  return { listeners, caches };
}

/**
 * Событие fetch, как в браузере: waitUntil после окончания обработчика
 * разрешён, только пока не завершены уже выданные обещания (respondWith,
 * прошлые waitUntil). Иначе — InvalidStateError.
 */
function dispatchFetch(listeners: Record<string, (event: unknown) => void>, path: string, mode = "navigate") {
  let pending = 0;
  let dispatching = true;
  let response: Promise<FakeResponse> | undefined;
  let late = false; // waitUntil, когда событие уже завершено: работу браузер может оборвать
  const extend = (p: Promise<unknown>) => {
    pending++;
    p.finally(() => queueMicrotask(() => { pending--; })).catch(() => {});
  };
  const event = {
    request: { url: ORIGIN + path, method: "GET", mode, headers: { has: () => false, get: () => null } },
    respondWith(p: Promise<FakeResponse>) { response = Promise.resolve(p); extend(response); },
    waitUntil(p: Promise<unknown>) {
      if (!dispatching && pending === 0) {
        late = true;
        throw new Error("InvalidStateError: событие уже завершено");
      }
      extend(Promise.resolve(p));
    },
  };
  listeners.fetch(event);
  dispatching = false;
  return {
    response: () => response!,
    lateWaitUntil: () => late,
    settled: async () => { while (pending > 0) await new Promise((r) => setTimeout(r, 0)); },
  };
}

describe("service worker: страницы", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("медленная сеть — ждём свежую страницу, а не отдаём старую копию прошлой сборки", async () => {
    const caches = fakeCaches();
    await (await caches.api.open(PAGES)).put({ url: ORIGIN + "/dashboard" }, page("старая сборка"));
    const slow = () => new Promise<FakeResponse>((r) => setTimeout(() => r(page("новая сборка")), 5000));
    const { listeners } = loadWorker(slow, caches);

    const { response } = dispatchFetch(listeners, "/dashboard");
    await vi.advanceTimersByTimeAsync(5000);

    expect((await response()).body).toBe("новая сборка");
  });

  it("свежая страница заменяет старую копию, даже если сеть ответила не сразу", async () => {
    const caches = fakeCaches();
    await (await caches.api.open(PAGES)).put({ url: ORIGIN + "/dashboard" }, page("старая сборка"));
    const slow = () => new Promise<FakeResponse>((r) => setTimeout(() => r(page("новая сборка")), 5000));
    const { listeners } = loadWorker(slow, caches);

    const { response, settled, lateWaitUntil } = dispatchFetch(listeners, "/dashboard");
    await vi.advanceTimersByTimeAsync(5000);
    await response();
    vi.useRealTimers();
    await settled();

    // Сохранение — в жизни события: иначе браузер вправе остановить
    // service worker раньше, и свежая копия так и не запишется.
    expect(lateWaitUntil()).toBe(false);

    const saved = await (await caches.api.open(PAGES)).match({ url: ORIGIN + "/dashboard" });
    expect(saved?.body).toBe("новая сборка");
  });

  it("сети нет — сохранённая копия; нет и копии — ошибка сети", async () => {
    const caches = fakeCaches();
    await (await caches.api.open(PAGES)).put({ url: ORIGIN + "/dashboard" }, page("копия"));
    const offline = () => Promise.reject(new TypeError("Failed to fetch"));
    const { listeners } = loadWorker(offline, caches);

    expect((await dispatchFetch(listeners, "/dashboard").response()).body).toBe("копия");
    expect((await dispatchFetch(listeners, "/plan").response()).type).toBe("error");
  });

  it("перенаправление (на вход) не сохраняется", async () => {
    const caches = fakeCaches();
    const redirected = () => Promise.resolve({ ...page("вход"), redirected: true });
    const { listeners } = loadWorker(redirected, caches);

    vi.useRealTimers();
    const { response, settled } = dispatchFetch(listeners, "/dashboard");
    await response();
    await settled();

    expect(await (await caches.api.open(PAGES)).match({ url: ORIGIN + "/dashboard" })).toBeUndefined();
  });
});

describe("service worker: обновление", () => {
  it("при активации удаляются кэши прошлых версий — в т.ч. v2 с устаревшими страницами", async () => {
    const caches = fakeCaches();
    for (const name of ["finlife-pages-v2", "finlife-static-v2", PAGES, STATIC, "чужой-кэш"]) await caches.api.open(name);
    const { listeners } = loadWorker(() => Promise.reject(new Error("no fetch")), caches);

    let done: Promise<unknown> = Promise.resolve();
    listeners.activate({ waitUntil: (p: Promise<unknown>) => { done = p; } });
    await done;

    const left = [...caches.store.keys()];
    expect(left).not.toContain("finlife-pages-v2");
    expect(left).not.toContain("finlife-static-v2");
    expect(left.sort()).toEqual([PAGES, STATIC, "чужой-кэш"].sort());
  });
});
