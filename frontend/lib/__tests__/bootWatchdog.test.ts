import vm from "node:vm";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RELOAD_AT_KEY } from "@/lib/chunkError";
import {
  BOOT_FAIL_KEY,
  BOOT_OVERLAY_ID,
  BOOT_TIMEOUT_MS,
  bootFailureReport,
  bootWatchdogScript,
  markBooted,
  type BootFailRecord,
  type BootReport,
} from "@/lib/bootWatchdog";

// Сторож запуска (встроенный скрипт в <head>) в песочнице с подставными
// window/document.
//
// Зачем он: после каждой выкладки телефон 20–30 минут показывал чёрный
// экран (29.12, и так «всегда»), а журнал ошибок молчал — код приложения
// не стартовал, и сообщать было некому. Сторож живёт в самой странице,
// ему не нужен бандл: не запустилось за 12 с — показывает, что именно не
// загрузилось, и сохраняет это до следующего удачного запуска.

const ORIGIN = "https://app.test";

type FakeEl = {
  tagName: string;
  id: string;
  textContent: string;
  style: Record<string, string>;
  children: FakeEl[];
  listeners: Record<string, () => void>;
  appendChild(c: FakeEl): FakeEl;
  addEventListener(t: string, f: () => void): void;
  setAttribute(k: string, v: string): void;
  remove(): void;
  parent?: FakeEl;
};

function el(tag: string): FakeEl {
  const e: FakeEl = {
    tagName: tag.toUpperCase(),
    id: "",
    textContent: "",
    style: {},
    children: [],
    listeners: {},
    appendChild(c) { c.parent = e; e.children.push(c); return c; },
    addEventListener(t, f) { e.listeners[t] = f; },
    setAttribute(k, v) { if (k === "id") e.id = v; },
    remove() { if (e.parent) e.parent.children = e.parent.children.filter((x) => x !== e); },
  };
  return e;
}

function allText(e: FakeEl): string {
  return [e.textContent, ...e.children.map(allText)].join(" ");
}

function setup(opts: {
  scripts: string[];
  loaded: string[];
  hidden?: boolean;
  sw?: boolean;
  /** Что отвечает сервер на перекачку упавшего файла. */
  fetchOk?: boolean;
  /** Время прошлой авто-перезагрузки (sessionStorage). */
  reloadedAt?: number;
}) {
  const listeners: Record<string, ((e: unknown) => void)[]> = {};
  const timers: { fn: () => void; ms: number }[] = [];
  const storage = new Map<string, string>();
  const session = new Map<string, string>();
  if (opts.reloadedAt) session.set(RELOAD_AT_KEY, String(opts.reloadedAt));
  const server = { ok: opts.fetchOk ?? true };
  const fetch = vi.fn(() => Promise.resolve({ ok: server.ok }));
  const reload = vi.fn();
  const body = el("body");
  const scripts = opts.scripts.map((src) => ({ tagName: "SCRIPT", src: ORIGIN + src }));
  const resources = opts.loaded.map((src) => ({
    name: ORIGIN + src, duration: 150, transferSize: 4000, initiatorType: "script",
  }));
  const nav = {
    type: "navigate", workerStart: opts.sw ? 5 : 0, responseStart: 80, responseEnd: 120, transferSize: 15000,
  };
  const find = (root: FakeEl, id: string): FakeEl | null => {
    if (root.id === id) return root;
    for (const c of root.children) { const f = find(c, id); if (f) return f; }
    return null;
  };
  const document = {
    readyState: "interactive",
    hidden: !!opts.hidden,
    body,
    createElement: el,
    getElementById: (id: string) => find(body, id),
    querySelectorAll: (sel: string) =>
      sel === "script[src]" ? scripts : sel === 'link[rel="stylesheet"]' ? [{ tagName: "LINK", href: ORIGIN + "/a.css" }] : [],
  };
  const ctx: Record<string, unknown> = {
    document,
    location: { origin: ORIGIN, pathname: "/dashboard", search: "", reload },
    fetch,
    sessionStorage: {
      getItem: (k: string) => session.get(k) ?? null,
      setItem: (k: string, v: string) => { session.set(k, String(v)); },
    },
    navigator: {
      onLine: true,
      userAgent: "TestPhone",
      serviceWorker: opts.sw ? { controller: { state: "activated" } } : { controller: null },
    },
    localStorage: {
      getItem: (k: string) => storage.get(k) ?? null,
      setItem: (k: string, v: string) => { storage.set(k, String(v)); },
      removeItem: (k: string) => { storage.delete(k); },
    },
    performance: {
      now: () => BOOT_TIMEOUT_MS,
      getEntriesByType: (t: string) => (t === "resource" ? resources : t === "navigation" ? [nav] : []),
    },
    matchMedia: () => ({ matches: true }),
    addEventListener: (t: string, f: (e: unknown) => void) => { (listeners[t] ??= []).push(f); },
    setTimeout: (fn: () => void, ms: number) => { timers.push({ fn, ms }); return timers.length; },
    Date,
    JSON,
    Promise,
  };
  ctx.window = ctx;
  vm.runInNewContext(bootWatchdogScript("v-page"), ctx);
  const fire = (type: string, e: unknown) => (listeners[type] ?? []).forEach((f) => f(e));
  /** Выполнить отложенные вызовы (только с задержкой ms, если она указана). */
  const runTimers = (ms?: number) => {
    const due = timers.filter((t) => ms === undefined || t.ms === ms);
    due.forEach((t) => timers.splice(timers.indexOf(t), 1));
    due.forEach((t) => t.fn());
    return due;
  };
  const record = () => {
    const raw = storage.get(BOOT_FAIL_KEY);
    return raw ? (JSON.parse(raw) as BootFailRecord) : null;
  };
  return { ctx, body, timers, fire, runTimers, record, document, fetch, reload, session, server };
}

describe("сторож запуска", () => {
  it("ставит одну проверку на 12 с", () => {
    const env = setup({ scripts: [], loaded: [] });
    expect(env.timers).toHaveLength(1);
    expect(env.timers[0].ms).toBe(BOOT_TIMEOUT_MS);
  });

  it("приложение запустилось вовремя — ни экрана, ни записи", () => {
    const env = setup({ scripts: ["/_next/static/chunks/a.js"], loaded: [] });
    env.ctx.__flBooted = true;
    env.runTimers();
    expect(env.document.getElementById(BOOT_OVERLAY_ID)).toBeNull();
    expect(env.record()).toBeNull();
  });

  it("не запустилось — экран с подробностями и запись: что загрузилось, что упало, что ждёт", () => {
    const env = setup({
      scripts: ["/_next/static/chunks/a.js", "/_next/static/chunks/b.js", "/_next/static/chunks/c.js"],
      loaded: ["/_next/static/chunks/a.js"],
      sw: true,
    });
    env.fire("error", { target: { tagName: "SCRIPT", src: ORIGIN + "/_next/static/chunks/b.js" } });
    env.fire("error", { target: env.ctx, message: "TypeError: x is undefined" });
    env.runTimers();

    const overlay = env.document.getElementById(BOOT_OVERLAY_ID);
    expect(overlay).not.toBeNull();
    expect(allText(overlay!)).toContain("Приложение не запустилось");

    const rec = env.record()!;
    expect(rec.v).toBe("v-page");
    expect(rec.path).toBe("/dashboard");
    expect(rec.sw).toBe(true);
    expect(rec.nav.viaSw).toBe(true);
    expect(rec.scripts).toMatchObject({ total: 3, loaded: 1, failed: ["b.js"], pending: ["c.js"] });
    expect(rec.errors).toEqual(["TypeError: x is undefined"]);
    expect(rec.ua).toBe("TestPhone");
    expect(env.ctx.__flBootFailId).toBe(rec.id);
  });

  it("вкладка была скрыта — не считает это поломкой, проверяет снова позже", () => {
    const env = setup({ scripts: ["/_next/static/chunks/a.js"], loaded: [], hidden: true });
    env.runTimers();
    expect(env.record()).toBeNull();
    expect(env.timers).toHaveLength(1);   // перевзвёлся
  });

  it("запустилось позже — экран убирает сама оболочка (markBooted), а не сторож", () => {
    const env = setup({ scripts: ["/_next/static/chunks/a.js"], loaded: [] });
    env.runTimers();
    expect(env.document.getElementById(BOOT_OVERLAY_ID)).not.toBeNull();
  });
});

describe("отчёт о незапуске", () => {
  const base: BootFailRecord = {
    id: 1_000_000,
    v: "old1234",
    path: "/dashboard",
    waitedMs: 12000,
    ready: "interactive",
    online: true,
    standalone: true,
    sw: true,
    swState: "activated",
    nav: { type: "navigate", viaSw: true, ttfbMs: 80, doneMs: 120, bytes: 15000 },
    scripts: { total: 3, loaded: 1, failed: ["b.js"], pending: ["c.js"], slowestMs: 150, bytes: 4000 },
    css: { total: 2, failed: [] },
    errors: [],
    reset: false,
    auto: 0,
    ua: "TestPhone",
  };

  it("прошлый запуск не удался — сообщение, через сколько ожило и что было", () => {
    const r = bootFailureReport(base, { sameLoad: false, now: base.id + 25 * 60_000, version: "new5678" });
    expect(r.message).toContain("не запустилось");
    expect(r.message).toContain("25 мин");
    expect(r.url).toBe("/dashboard");
    expect(r.version).toBe("new5678");
    expect(r.stack).toContain("old1234");
    expect(r.stack).toContain("new5678");
    expect(r.stack).toContain("b.js");
    expect(r.stack).toContain("c.js");
  });

  it("сторож сам перекачал файл и перезагрузил — какой файл и с какой попытки", () => {
    const r = bootFailureReport({ ...base, auto: 2 }, { sameLoad: false, now: base.id + 5_000, version: "v" });
    expect(r.message).toContain("b.js");
    expect(r.message).toContain("перекачал");
    expect(r.message).toContain("попытка 2");
  });

  it("после сброса кэша — так и пишет", () => {
    const r = bootFailureReport({ ...base, reset: true }, { sameLoad: false, now: base.id + 60_000, version: "v" });
    expect(r.message).toContain("сброс");
  });

  it("тот же запуск, просто долгий — медленный запуск, а не поломка", () => {
    const r = bootFailureReport(base, { sameLoad: true, now: base.id, version: "v", bootedAfterMs: 15500 });
    expect(r.message).toContain("Медленный запуск");
    expect(r.message).toContain("15,5 с");
  });

  it("укладывается в лимиты журнала", () => {
    const many = Array.from({ length: 200 }, (_, i) => `chunk-${i}-xxxxxxxxxxxx.js`);
    const r = bootFailureReport(
      { ...base, scripts: { ...base.scripts, pending: many }, errors: ["e".repeat(5000)] },
      { sameLoad: false, now: base.id, version: "v" },
    );
    expect(r.message.length).toBeLessThanOrEqual(1000);
    expect(r.stack.length).toBeLessThanOrEqual(2500);
  });
});

const flush = () => new Promise((r) => setTimeout(r, 0));
const scriptError = (src: string) => ({ target: { tagName: "SCRIPT", src: ORIGIN + src } });

// Чем лечится чёрный экран. WebKit (iPhone) после неудачной загрузки файла
// сборки не запрашивает его снова ни при перезагрузке, ни при переходе в
// той же вкладке — подставляет из памяти тот же сбой, хотя ответ был
// no-store. Вкладка «отравлена», пока iOS не выгрузит её процесс (у PWA —
// те самые 20–30 минут). Chrome перезапрашивает — поэтому на компьютере
// всё работало. Выход — перекачать файл с cache: "reload" и только потом
// перезагрузить страницу (проверено на WebKit, 29.12).
describe("сторож запуска: восстановление после сбоя файла", () => {
  const B = "/_next/static/chunks/b.js";

  it("файл сборки не загрузился — перекачивает его мимо кэша и перезагружает", async () => {
    const env = setup({ scripts: ["/_next/static/chunks/a.js", B], loaded: ["/_next/static/chunks/a.js"] });
    env.fire("error", scriptError(B));
    env.runTimers(1000);
    await flush();
    expect(env.fetch).toHaveBeenCalledWith(ORIGIN + B, { cache: "reload", credentials: "same-origin" });
    expect(env.reload).toHaveBeenCalledTimes(1);
    expect(env.session.get(RELOAD_AT_KEY)).toBeTruthy();
    // что упало — сохранено до перезагрузки: уйдёт в журнал при запуске
    expect(env.record()).toMatchObject({ auto: 1, scripts: { failed: ["b.js"] } });
  });

  it("сервер ещё не отдаёт файл (поднимается после выкладки) — повторяет, а не перезагружает впустую", async () => {
    const env = setup({ scripts: [B], loaded: [], fetchOk: false });
    env.fire("error", scriptError(B));
    env.runTimers(1000);
    await flush();
    expect(env.reload).not.toHaveBeenCalled();
    expect(env.timers.some((t) => t.ms === 2000)).toBe(true);

    env.server.ok = true;
    env.runTimers(2000);
    await flush();
    expect(env.fetch).toHaveBeenCalledTimes(2);
    expect(env.reload).toHaveBeenCalledTimes(1);
  });

  it("два упавших файла — перезагрузка, только когда отдаются оба", async () => {
    const C = "/_next/static/chunks/c.js";
    const env = setup({ scripts: [B, C], loaded: [] });
    env.fire("error", scriptError(B));
    env.fire("error", scriptError(C));
    env.runTimers(1000);
    await flush();
    expect(env.fetch).toHaveBeenCalledTimes(2);
    expect(env.timers.filter((t) => t.ms === 1000)).toHaveLength(0);   // одна попытка на оба
    expect(env.reload).toHaveBeenCalledTimes(1);
  });

  it("только что уже перезагружались — не зацикливается", () => {
    const env = setup({ scripts: [B], loaded: [], reloadedAt: Date.now() - 5_000 });
    env.fire("error", scriptError(B));
    expect(env.timers.some((t) => t.ms === 1000)).toBe(false);
    expect(env.fetch).not.toHaveBeenCalled();
  });

  it("приложение уже запущено — сбой лениво грузимого файла лечит оболочка, не сторож", () => {
    const env = setup({ scripts: [B], loaded: [] });
    env.ctx.__flBooted = true;
    env.fire("error", scriptError(B));
    expect(env.timers.some((t) => t.ms === 1000)).toBe(false);
  });

  it("не файл сборки (картинка, чужой скрипт) — не повод перезагружаться", () => {
    const env = setup({ scripts: [], loaded: [] });
    env.fire("error", { target: { tagName: "IMG", src: ORIGIN + "/icon-192.png" } });
    env.fire("error", { target: { tagName: "SCRIPT", src: "https://other.test/_next/static/x.js" } });
    expect(env.timers.some((t) => t.ms === 1000)).toBe(false);
  });

  it("кнопка «Перезагрузить» на экране тоже сначала перекачивает упавшие файлы", async () => {
    const env = setup({ scripts: [B], loaded: [], reloadedAt: Date.now() - 5_000 });
    env.fire("error", scriptError(B));
    env.runTimers(BOOT_TIMEOUT_MS);
    const overlay = env.document.getElementById(BOOT_OVERLAY_ID)!;
    const button = overlay.children.find((c) => c.textContent === "Перезагрузить")!;
    button.listeners.click();
    await flush();
    expect(env.fetch).toHaveBeenCalledWith(ORIGIN + B, { cache: "reload", credentials: "same-origin" });
    expect(env.reload).toHaveBeenCalledTimes(1);
  });
});

describe("markBooted: оболочка запустилась", () => {
  const store = new Map<string, string>();
  const removeOverlay = vi.fn();
  const rec = { id: 1_000, v: "old", path: "/dashboard", waitedMs: 12000, ready: "complete", online: true,
    standalone: true, sw: true, swState: "activated",
    nav: { type: "navigate", viaSw: true, ttfbMs: 1, doneMs: 2, bytes: 3 },
    scripts: { total: 2, loaded: 1, failed: ["b.js"], pending: [], slowestMs: 1, bytes: 1 },
    css: { total: 1, failed: [] }, errors: [], reset: false, auto: 0, ua: "UA" } satisfies BootFailRecord;
  const win: Record<string, unknown> = {};

  beforeEach(() => {
    store.clear();
    removeOverlay.mockClear();
    for (const k of Object.keys(win)) delete win[k];
    vi.stubGlobal("window", win);
    vi.stubGlobal("document", { getElementById: (id: string) => (id === BOOT_OVERLAY_ID ? { remove: removeOverlay } : null) });
    vi.stubGlobal("localStorage", {
      getItem: (k: string) => store.get(k) ?? null,
      removeItem: (k: string) => { store.delete(k); },
    });
  });
  afterEach(() => vi.unstubAllGlobals());

  it("снимает экран сторожа и ставит отметку", () => {
    markBooted("new", vi.fn());
    expect(win.__flBooted).toBe(true);
    expect(removeOverlay).toHaveBeenCalled();
  });

  it("записи нет — ничего не отправляет", () => {
    const send = vi.fn();
    markBooted("new", send);
    expect(send).not.toHaveBeenCalled();
  });

  it("отправил запись о прошлом незапуске — стирает её", async () => {
    store.set(BOOT_FAIL_KEY, JSON.stringify(rec));
    const send = vi.fn<(r: BootReport) => Promise<boolean>>(() => Promise.resolve(true));
    markBooted("new", send);
    expect(send).toHaveBeenCalledWith(expect.objectContaining({ version: "new", url: "/dashboard" }));
    expect(send.mock.calls[0][0].message).toContain("не запустилось");
    await flush();
    expect(store.has(BOOT_FAIL_KEY)).toBe(false);
  });

  it("отправить не вышло (нет сети, страница входа) — запись остаётся до следующего раза", async () => {
    store.set(BOOT_FAIL_KEY, JSON.stringify(rec));
    markBooted("new", () => Promise.resolve(false));
    await flush();
    expect(store.has(BOOT_FAIL_KEY)).toBe(true);
  });

  it("тот же запуск, просто долгий — отчёт о медленном запуске", () => {
    store.set(BOOT_FAIL_KEY, JSON.stringify(rec));
    win.__flBootFailId = rec.id;
    vi.stubGlobal("performance", { now: () => 15_000 });
    const send = vi.fn<(r: BootReport) => Promise<boolean>>(() => Promise.resolve(true));
    markBooted("new", send);
    expect(send.mock.calls[0][0].message).toContain("Медленный запуск");
  });
});
