import { QueryClient, dehydrate } from "@tanstack/react-query";
import { describe, expect, it } from "vitest";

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
