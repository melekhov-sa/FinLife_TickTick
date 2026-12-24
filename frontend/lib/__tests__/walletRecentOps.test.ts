import { describe, expect, it } from "vitest";
import { directionFor, findDuplicate, groupByDay, sameAmount, signedAmountText, withTimeout, type RecentTx } from "@/lib/walletRecentOps";

const tx = (over: Partial<RecentTx>): RecentTx => ({
  transaction_id: 1,
  operation_type: "EXPENSE",
  amount: "100.00",
  currency: "RUB",
  wallet_id: 7,
  from_wallet_id: null,
  to_wallet_id: null,
  category_title: null,
  description: "",
  occurred_at: "2026-12-24T10:00:00+00:00",
  ...over,
});

describe("directionFor — знак операции для выбранного кошелька", () => {
  it("расход уменьшает, доход увеличивает", () => {
    expect(directionFor(tx({ operation_type: "EXPENSE" }), 7)).toBe(-1);
    expect(directionFor(tx({ operation_type: "INCOME" }), 7)).toBe(1);
  });

  it("перевод: отсюда — минус, сюда — плюс", () => {
    const t = tx({ operation_type: "TRANSFER", wallet_id: null, from_wallet_id: 7, to_wallet_id: 9 });
    expect(directionFor(t, 7)).toBe(-1);
    expect(directionFor(t, 9)).toBe(1);
  });
});

describe("groupByDay — дни как в выписке банка", () => {
  it("день — по Москве, новые сверху, подписи «Сегодня» и «Вчера»", () => {
    const items = [
      tx({ transaction_id: 1, occurred_at: "2026-12-24T09:00:00+00:00" }),
      // 22:30 UTC 23-го — это уже 01:30 24-го по Москве
      tx({ transaction_id: 2, occurred_at: "2026-12-23T22:30:00+00:00" }),
      tx({ transaction_id: 3, occurred_at: "2026-12-23T08:00:00+00:00" }),
      tx({ transaction_id: 4, occurred_at: "2026-12-20T08:00:00+00:00" }),
    ];
    const groups = groupByDay(items, "2026-12-24");
    expect(groups.map((g) => g.label)).toEqual(["Сегодня", "Вчера", "20 декабря"]);
    expect(groups[0].items.map((t) => t.transaction_id)).toEqual([1, 2]);
    expect(groups[1].items.map((t) => t.transaction_id)).toEqual([3]);
  });

  it("прошлый год — с годом", () => {
    const groups = groupByDay([tx({ occurred_at: "2025-12-30T08:00:00+00:00" })], "2026-01-05");
    expect(groups[0].label).toBe("30 декабря 2025");
  });
});

describe("sameAmount — сумма из базы против набранной", () => {
  it("1500.00 и 1500, 1500.5 и 1500,50", () => {
    expect(sameAmount("1500.00", "1500")).toBe(true);
    expect(sameAmount("1500.50", "1500,5")).toBe(true);
    expect(sameAmount("1500.00", "150")).toBe(false);
  });

  it("пустой и нулевой ввод ни с чем не совпадает", () => {
    expect(sameAmount("0.00", "")).toBe(false);
    expect(sameAmount("0.00", "0")).toBe(false);
  });
});

describe("findDuplicate — та же сумма в тот же день", () => {
  const items = [
    tx({ transaction_id: 1, amount: "250.00", occurred_at: "2026-12-24T07:00:00+00:00" }),
    tx({ transaction_id: 2, amount: "990.00", occurred_at: "2026-12-23T07:00:00+00:00" }),
  ];

  it("находит операцию на эту сумму в выбранный день", () => {
    expect(findDuplicate(items, "250", "2026-12-24")?.transaction_id).toBe(1);
  });

  it("та же сумма в другой день — не повтор", () => {
    expect(findDuplicate(items, "990", "2026-12-24")).toBeNull();
    expect(findDuplicate(items, "990", "2026-12-23")?.transaction_id).toBe(2);
  });

  it("без суммы — ничего", () => {
    expect(findDuplicate(items, "", "2026-12-24")).toBeNull();
  });
});

describe("signedAmountText — сумма со знаком для кошелька", () => {
  const plain = (s: string) => s.replace(/[\u00a0\u202f]/g, " ");
  it("расход с минусом, доход с плюсом, копейки только если есть", () => {
    expect(plain(signedAmountText(tx({ amount: "1250.00" }), 7))).toBe("\u22121 250 ₽");
    expect(plain(signedAmountText(tx({ operation_type: "INCOME", amount: "99.50", currency: "USD" }), 7))).toBe("+99,5 $");
  });
});

describe("withTimeout — список не крутится бесконечно", () => {
  it("успел — отдаёт результат", async () => {
    await expect(withTimeout(Promise.resolve(5), 50, async () => "долго")).resolves.toBe(5);
  });

  it("не успел — ошибка с причиной", async () => {
    const never = new Promise<number>(() => {});
    await expect(withTimeout(never, 20, async () => "сервер не ответил")).rejects.toThrow("сервер не ответил");
  });

  it("ошибка самого запроса проходит как есть", async () => {
    await expect(withTimeout(Promise.reject(new Error("API error 500")), 50, async () => "x")).rejects.toThrow("API error 500");
  });
});
