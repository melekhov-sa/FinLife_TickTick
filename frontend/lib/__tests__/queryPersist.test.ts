import { QueryClient, dehydrate } from "@tanstack/react-query";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it, vi } from "vitest";

import { PERSIST_MAX_AGE_MS, shouldPersistQuery } from "@/lib/queryPersist";

// Кэш запросов сохраняется в localStorage и восстанавливается при запуске.
// 23.12 «Настройки» не открывались: в сохранённом кэше с ноября лежал ответ
// /system/errors старого формата (без by_source). Приложение каждый день
// восстанавливало кэш и тут же сохраняло его обратно — давно не обновлённые
// данные не устаревали никогда.

const HOUR = 60 * 60 * 1000;

function persistedKeys(client: QueryClient): string[] {
  return dehydrate(client, { shouldDehydrateQuery: (q) => shouldPersistQuery(q) })
    .queries.map((q) => String(q.queryKey[0]))
    .sort();
}

describe("shouldPersistQuery", () => {
  it("свежие данные сохраняются", () => {
    const client = new QueryClient();
    client.setQueryData(["dashboard"], { ok: 1 });

    expect(persistedKeys(client)).toEqual(["dashboard"]);
  });

  it("данные, не обновлявшиеся дольше срока, не сохраняются — старый формат не живёт вечно", () => {
    const client = new QueryClient();
    client.setQueryData(["system-errors"], { count_24h: 0, recent: [] }, {
      updatedAt: Date.now() - PERSIST_MAX_AGE_MS - HOUR,
    });
    client.setQueryData(["dashboard"], { ok: 1 }, { updatedAt: Date.now() - 2 * HOUR });

    expect(persistedKeys(client)).toEqual(["dashboard"]);
  });

  it("запрос с ошибкой не сохраняется", async () => {
    const client = new QueryClient();
    await client.prefetchQuery({
      queryKey: ["broken"],
      queryFn: () => Promise.reject(new Error("500")),
      retry: false,
    });

    expect(persistedKeys(client)).toEqual([]);
  });
});

// 31.12 «Деньги» падали на data.series_summary.surplus: в сохранённом кэше
// лежал ответ /stats/money до правки модели, а ручную метку не сменили.
describe("метка кэша следует за контрактом API", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.resetModules();
  });

  it("сборка отдаёт отпечаток schemas/openapi.json", async () => {
    const { default: config } = await import("../../next.config");
    const schema = readFileSync("schemas/openapi.json", "utf8").replace(/\r\n/g, "\n");
    const hash = createHash("sha256").update(schema).digest("hex").slice(0, 12);

    expect(config.env?.NEXT_PUBLIC_API_SCHEMA_HASH).toBe(hash);
  });

  it("отпечаток входит в метку: другой контракт — другая метка", async () => {
    vi.stubEnv("NEXT_PUBLIC_API_SCHEMA_HASH", "aaaaaaaaaaaa");
    const first = (await import("@/lib/queryPersist")).QUERY_CACHE_BUSTER;
    vi.resetModules();
    vi.stubEnv("NEXT_PUBLIC_API_SCHEMA_HASH", "bbbbbbbbbbbb");
    const second = (await import("@/lib/queryPersist")).QUERY_CACHE_BUSTER;

    expect(first).toContain("aaaaaaaaaaaa");
    expect(second).not.toBe(first);
  });
});
