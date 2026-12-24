import { describe, expect, it } from "vitest";
import { amountText, occurrencePatch } from "@/lib/plannedOccurrence";

const base = { amount: 10, templateAmount: 10, date: "2026-12-10" };

describe("occurrencePatch — что отправить при правке одного платежа", () => {
  it("ничего не поменяли — нечего отправлять", () => {
    expect(occurrencePatch({ amount: "10", date: "2026-12-10" }, base)).toEqual({ body: null });
    expect(occurrencePatch({ amount: "10,00 ₽", date: "2026-12-10" }, base)).toEqual({ body: null });
  });

  it("новая сумма — только она", () => {
    expect(occurrencePatch({ amount: "15", date: "2026-12-10" }, base)).toEqual({ body: { amount: "15" } });
    expect(occurrencePatch({ amount: "1 500,50", date: "2026-12-10" }, base)).toEqual({ body: { amount: "1500.5" } });
  });

  it("стёрли сумму — вернуть сумму шаблона (null)", () => {
    const changed = { ...base, amount: 15 };
    expect(occurrencePatch({ amount: "", date: "2026-12-10" }, changed)).toEqual({ body: { amount: null } });
  });

  it("новая дата — перенос", () => {
    expect(occurrencePatch({ amount: "10", date: "2026-12-12" }, base)).toEqual({ body: { scheduled_date: "2026-12-12" } });
  });

  it("кривая сумма или не больше нуля — понятная ошибка, без запроса", () => {
    expect(occurrencePatch({ amount: "abc", date: "2026-12-10" }, base).error).toMatch(/сумм/i);
    expect(occurrencePatch({ amount: "0", date: "2026-12-10" }, base).error).toMatch(/больше нуля/);
    expect(occurrencePatch({ amount: "-5", date: "2026-12-10" }, base).error).toMatch(/больше нуля/);
  });
});

describe("amountText — сумма в поле", () => {
  it("без лишних нулей, из числа или строки сервера", () => {
    expect(amountText(15)).toBe("15");
    expect(amountText("1500.50")).toBe("1500.5");
    expect(amountText(null)).toBe("");
  });
});
