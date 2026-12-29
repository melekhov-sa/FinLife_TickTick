import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RELOAD_AT_KEY, chunkAssetUrls, recoverFromChunkError } from "@/lib/chunkError";

// Протухший или недогруженный чанк лечится перезагрузкой — но в WebKit
// (iPhone) простая перезагрузка не запрашивает упавший файл заново, а
// подставляет из памяти тот же сбой (29.12: чёрный экран по 20–30 минут
// после каждой выкладки). Поэтому файл сначала перекачивается с
// cache: "reload", и только потом страница перезагружается.

describe("адреса файлов из ошибки загрузки чанка", () => {
  it("Turbopack: путь от корня", () => {
    expect(chunkAssetUrls(new Error("Failed to load chunk /_next/static/chunks/0g19wlm5t9e6-.js from module 4242")))
      .toEqual(["/_next/static/chunks/0g19wlm5t9e6-.js"]);
  });

  it("путь без /_next — дописывает", () => {
    expect(chunkAssetUrls("Failed to load chunk static/chunks/abc.js from module 1")).toEqual(["/_next/static/chunks/abc.js"]);
  });

  it("полный адрес и CSS", () => {
    expect(chunkAssetUrls("Loading CSS chunk failed (https://app.test/_next/static/chunks/x1.css)"))
      .toEqual(["https://app.test/_next/static/chunks/x1.css"]);
  });

  it("сообщения без адреса (webpack, Safari) — пусто", () => {
    expect(chunkAssetUrls(new Error("Loading chunk 42 failed."))).toEqual([]);
    expect(chunkAssetUrls(new TypeError("Importing a module script failed."))).toEqual([]);
    expect(chunkAssetUrls(undefined)).toEqual([]);
  });
});

describe("recoverFromChunkError", () => {
  const session = new Map<string, string>();
  const reload = vi.fn();
  const fetchMock = vi.fn(() => Promise.resolve({ ok: true }));
  const flush = () => new Promise((r) => setTimeout(r, 0));

  beforeEach(() => {
    session.clear();
    reload.mockClear();
    fetchMock.mockClear();
    vi.stubGlobal("window", {
      sessionStorage: {
        getItem: (k: string) => session.get(k) ?? null,
        setItem: (k: string, v: string) => { session.set(k, v); },
      },
      location: { reload },
      fetch: fetchMock,
    });
  });
  afterEach(() => vi.unstubAllGlobals());

  it("перекачивает упавший файл мимо кэша и только потом перезагружает", async () => {
    expect(recoverFromChunkError(["/_next/static/chunks/a.js"])).toBe(true);
    expect(fetchMock).toHaveBeenCalledWith("/_next/static/chunks/a.js", { cache: "reload", credentials: "same-origin" });
    expect(reload).not.toHaveBeenCalled();
    await flush();
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it("файл так и не отдаётся (старая сборка после выкладки) — всё равно перезагружает: новая страница его не просит", async () => {
    fetchMock.mockImplementationOnce(() => Promise.reject(new Error("404")));
    recoverFromChunkError(["/_next/static/chunks/old.js"]);
    await flush();
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it("без адреса — просто перезагрузка", async () => {
    recoverFromChunkError();
    expect(fetchMock).not.toHaveBeenCalled();
    await flush();
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it("перезагружались только что — не зацикливается", async () => {
    session.set(RELOAD_AT_KEY, String(Date.now() - 1000));
    expect(recoverFromChunkError(["/_next/static/chunks/a.js"])).toBe(false);
    await flush();
    expect(fetchMock).not.toHaveBeenCalled();
    expect(reload).not.toHaveBeenCalled();
  });
});
