import { describe, expect, it } from "vitest";
import { createRequestTimer, describeSlowRequest } from "@/lib/requestTiming";

/** Часы и «возврат на экран» под управлением теста. */
function harness(online = true) {
  let t = 1_000_000;
  let visible: () => void = () => {};
  const timer = createRequestTimer({
    now: () => t,
    onVisible: (cb) => { visible = cb; },
    online: () => online,
  });
  return {
    timer,
    advance: (ms: number) => { t += ms; },
    becomeVisible: () => visible(),
  };
}

describe("describeSlowRequest", () => {
  const base = {
    method: "GET", path: "/api/v2/transactions", responseMs: 200,
    sinceVisibleMs: 60_000, sincePrevRequestMs: 5_000, online: true,
  };

  it("быстрый запрос — не пишем", () => {
    expect(describeSlowRequest(base)).toBeNull();
  });

  it("долгий ответ сервера — пишем", () => {
    expect(describeSlowRequest({ ...base, responseMs: 6_000 })).toContain("ответ 6,0 с");
  });

  it("путь без параметров запроса", () => {
    const text = describeSlowRequest({ ...base, path: "/api/v2/transactions?wallet_id=3&per_page=30", responseMs: 9_000 });
    expect(text).toContain("GET /api/v2/transactions:");
    expect(text).not.toContain("wallet_id");
  });

  it("первый запрос — без «прошлый запрос»; без сети — так и пишем", () => {
    const text = describeSlowRequest({ ...base, responseMs: 7_000, sincePrevRequestMs: null, online: false });
    expect(text).not.toContain("прошлый запрос");
    expect(text).toContain("сеть нет");
  });
});

describe("createRequestTimer", () => {
  it("запрос после возврата в приложение: сколько ждали ответ и когда открыли", () => {
    const h = harness();
    const first = h.timer("GET", "/api/v2/dashboard");
    expect(first.done()).toBeNull();

    h.advance(2 * 3_600_000);        // телефон два часа лежал
    h.becomeVisible();
    h.advance(16_000);               // через 16 с после открытия жмёт «Сохранить»
    const save = h.timer("POST", "/api/v2/transactions");
    h.advance(6_200);
    expect(save.done()).toBe(
      "Медленный запрос POST /api/v2/transactions: ответ 6,2 с. "
      + "Приложение открыто 16 с назад, прошлый запрос 2 ч назад, сеть есть",
    );
  });

  it("быстрый ответ — ничего не пишем", () => {
    const h = harness();
    const r = h.timer("GET", "/api/v2/plan");
    h.advance(300);
    expect(r.done()).toBeNull();
  });
});
