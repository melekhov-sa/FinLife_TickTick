import { describe, expect, it } from "vitest";
import { createRequestTimer, describeSlowRequest } from "@/lib/requestTiming";

/** Часы и «возврат на экран» под управлением теста. */
function harness() {
  let t = 1_000_000;
  let visible: () => void = () => {};
  const timer = createRequestTimer({
    now: () => t,
    onVisible: (cb) => { visible = cb; },
    online: () => true,
  });
  return {
    timer,
    advance: (ms: number) => { t += ms; },
    becomeVisible: () => visible(),
  };
}

describe("describeSlowRequest", () => {
  const base = {
    method: "GET", path: "/api/v2/transactions", authMs: 100, responseMs: 200,
    sinceVisibleMs: 60_000, sincePrevRequestMs: 5_000, tokenChanged: false, online: true,
  };

  it("быстрый запрос — не пишем", () => {
    expect(describeSlowRequest(base)).toBeNull();
  });

  it("долгое ожидание ответа сервера — пишем, даже если вход быстрый", () => {
    expect(describeSlowRequest({ ...base, responseMs: 6_000 })).toContain("ответ 6,0 с");
  });

  it("путь без параметров запроса", () => {
    const text = describeSlowRequest({ ...base, path: "/api/v2/transactions?wallet_id=3&per_page=30", authMs: 4_000 });
    expect(text).toContain("GET /api/v2/transactions:");
    expect(text).not.toContain("wallet_id");
  });
});

describe("createRequestTimer", () => {
  it("вход после возврата в приложение: сколько ждали, когда открыли, обновился ли токен", () => {
    const h = harness();
    const first = h.timer("GET", "/api/v2/dashboard");
    first.authDone("old-token");
    expect(first.responseDone()).toBeNull();

    h.advance(2 * 3_600_000);        // телефон два часа лежал
    h.becomeVisible();
    h.advance(16_000);               // через 16 с после открытия жмёт «Сохранить»
    const save = h.timer("POST", "/api/v2/transactions");
    h.advance(14_200);               // вход ждали 14,2 с
    save.authDone("new-token");
    h.advance(300);                  // сервер ответил за 0,3 с
    const text = save.responseDone();

    expect(text).toBe(
      "Медленный запрос POST /api/v2/transactions: вход 14,2 с, ответ 0,3 с. "
      + "Приложение открыто 16 с назад, прошлый запрос 2 ч назад, токен обновился, сеть есть",
    );
  });

  it("запросы, начатые до обновления токена, все видят, что он обновился", () => {
    const h = harness();
    const warmup = h.timer("GET", "/api/v2/me");
    warmup.authDone("old-token");

    const a = h.timer("GET", "/api/v2/transactions");
    const b = h.timer("GET", "/api/v2/wallets");
    h.advance(5_000);
    a.authDone("new-token");
    b.authDone("new-token");

    expect(a.responseDone()).toContain("токен обновился");
    expect(b.responseDone()).toContain("токен обновился");
  });

  it("токен не менялся — так и пишем (значит, ждали не обновления)", () => {
    const h = harness();
    h.timer("GET", "/api/v2/me").authDone("same-token");
    const req = h.timer("GET", "/api/v2/transactions");
    h.advance(4_000);
    req.authDone("same-token");
    expect(req.responseDone()).toContain("токен прежний");
  });

  it("самый первый запрос — сравнивать токен не с чем", () => {
    const h = harness();
    const req = h.timer("GET", "/api/v2/me");
    h.advance(4_000);
    req.authDone("token");
    const text = req.responseDone();
    expect(text).toContain("первый запрос");
    expect(text).not.toContain("прошлый запрос");
  });
});
