import { describe, expect, it } from "vitest";
import { amountText, occurrencePatch } from "@/lib/plannedOccurrence";
import { addChange, amountOnDate, resolveChangeAmount } from "@/lib/amountSchedule";

const base = { amount: 10, templateAmount: 10, date: "2026-12-10" };
const form = (amount: string, date = "2026-12-10", scope: "this" | "following" = "this") => ({ amount, date, scope });

describe("occurrencePatch — что отправить при правке одного платежа", () => {
  it("ничего не поменяли — нечего отправлять", () => {
    expect(occurrencePatch(form("10"), base)).toEqual({ body: null });
    expect(occurrencePatch(form("10,00 ₽"), base)).toEqual({ body: null });
  });

  it("новая сумма — только она", () => {
    expect(occurrencePatch(form("15"), base)).toEqual({ body: { amount: "15" } });
    expect(occurrencePatch(form("1 500,50"), base)).toEqual({ body: { amount: "1500.5" } });
  });

  it("стёрли сумму — вернуть сумму шаблона (null)", () => {
    const changed = { ...base, amount: 15 };
    expect(occurrencePatch(form(""), changed)).toEqual({ body: { amount: null } });
  });

  it("новая дата — перенос", () => {
    expect(occurrencePatch(form("10", "2026-12-12"), base)).toEqual({ body: { scheduled_date: "2026-12-12" } });
  });

  it("кривая сумма или не больше нуля — понятная ошибка, без запроса", () => {
    expect(occurrencePatch(form("abc"), base).error).toMatch(/сумм/i);
    expect(occurrencePatch(form("0"), base).error).toMatch(/больше нуля/);
    expect(occurrencePatch(form("-5"), base).error).toMatch(/больше нуля/);
  });
});

describe("occurrencePatch — «этот и следующие»", () => {
  it("новая сумма уходит с apply_to: following", () => {
    expect(occurrencePatch(form("15", "2026-12-10", "following"), base))
      .toEqual({ body: { amount: "15", apply_to: "following" } });
  });

  it("у платежа своя сумма, её же ставят и следующим — тоже запрос", () => {
    const own = { ...base, amount: 15 };
    expect(occurrencePatch(form("15", "2026-12-10", "following"), own))
      .toEqual({ body: { amount: "15", apply_to: "following" } });
  });

  it("та же сумма, что у повторов, — нечего менять", () => {
    expect(occurrencePatch(form("10", "2026-12-10", "following"), base)).toEqual({ body: null });
  });

  it("пустое поле для следующих — ошибка: нужна сумма", () => {
    expect(occurrencePatch(form("", "2026-12-10", "following"), { ...base, amount: 15 }).error).toMatch(/сумм/i);
  });
});

describe("amountText — сумма в поле", () => {
  it("без лишних нулей, из числа или строки сервера", () => {
    expect(amountText(15)).toBe("15");
    expect(amountText("1500.50")).toBe("1500.5");
    expect(amountText(null)).toBe("");
  });
});

describe("график сумм шаблона", () => {
  const changes = [
    { effective_from: "2027-07-01", amount: "115" },
    { effective_from: "2027-01-01", amount: "105" },
  ];

  it("сумма на дату: до первого изменения — сумма шаблона", () => {
    expect(amountOnDate("100", changes, "2026-12-31")).toBe(100);
    expect(amountOnDate("100", changes, "2027-01-01")).toBe(105);
    expect(amountOnDate("100", changes, "2027-06-30")).toBe(105);
    expect(amountOnDate("100", changes, "2027-07-01")).toBe(115);
    expect(amountOnDate(null, [], "2027-07-01")).toBeNull();
  });

  it("«+5» и «−3» — к сумме, что действует до этой даты", () => {
    expect(resolveChangeAmount("+5", "100", [], "2027-01-01")).toEqual({ amount: 105 });
    expect(resolveChangeAmount("+10", "100", changes.slice(1), "2027-07-01")).toEqual({ amount: 115 });
    expect(resolveChangeAmount("−3", "100", [], "2027-01-01")).toEqual({ amount: 97 });
    expect(resolveChangeAmount("120", "100", [], "2027-01-01")).toEqual({ amount: 120 });
    expect(resolveChangeAmount("1 250,50", "100", [], "2027-01-01")).toEqual({ amount: 1250.5 });
  });

  it("кривой ввод — понятная ошибка", () => {
    expect(resolveChangeAmount("", "100", [], "2027-01-01").error).toMatch(/сумм/i);
    expect(resolveChangeAmount("abc", "100", [], "2027-01-01").error).toMatch(/сумм/i);
    expect(resolveChangeAmount("-200", "100", [], "2027-01-01").error).toMatch(/больше нуля/);
    expect(resolveChangeAmount("+5", null, [], "2027-01-01").error).toMatch(/целиком/);
  });

  it("добавить строку: по дате, та же дата — заменяется", () => {
    const list = addChange(changes, { effective_from: "2027-03-01", amount: "110" });
    expect(list.map((c) => c.effective_from)).toEqual(["2027-01-01", "2027-03-01", "2027-07-01"]);
    const replaced = addChange(list, { effective_from: "2027-03-01", amount: "111" });
    expect(replaced.filter((c) => c.effective_from === "2027-03-01")).toEqual([{ effective_from: "2027-03-01", amount: "111" }]);
  });
});
