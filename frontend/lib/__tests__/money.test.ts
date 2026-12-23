import { describe, expect, it } from "vitest";
import { fmt, fmtSigned, periodShortLabel, sectionEdge } from "@/components/budget/matrixShared";
import type { BudgetPeriod } from "@/types/api";

// ru-RU группирует разряды неразрывным пробелом — для сравнения сводим к обычному.
const plain = (s: string) => s.replace(/\s/g, " ");
const period = (year: number, month: number, short_label = "") =>
  ({ year, month, short_label }) as BudgetPeriod;

describe("fmt / fmtSigned — суммы в матрице бюджета", () => {
  it("округление до рубля и разряды", () => {
    expect(plain(fmt(1234567.6))).toBe("1 234 568");
    expect(plain(fmt(-1500.4))).toBe("-1 500");
    expect(fmt(0)).toBe("0");
  });
  it("знак: плюс у прихода, минус у расхода, у нуля без знака", () => {
    expect(plain(fmtSigned(1500))).toBe("+1 500");
    expect(plain(fmtSigned(-1500))).toBe("-1 500");
    expect(fmtSigned(0)).toBe("0");
  });
});

describe("periodShortLabel", () => {
  it("месяц и год один раз: «Дек '26», не «Дек 26 '26»", () => {
    expect(periodShortLabel(period(2026, 12, "Дек 26"))).toBe("Дек '26");
    expect(periodShortLabel(period(2027, 1, "Янв 27"))).toBe("Янв '27");
  });
  it("непонятный месяц — подпись бэкенда как есть", () => {
    expect(periodShortLabel(period(2026, 13, "???"))).toBe("???");
  });
});

describe("sectionEdge — цвет кромки раздела по смыслу", () => {
  it.each([
    ["Доходы", "pos"],
    ["Возвращение долгов", "pos"],
    ["Долги", "neg"],
    ["Расходы", "neg"],
    ["Взять из отложенного", "warn"],
    ["Накопления", "save"],
  ])("%s → %s", (label, kind) => {
    expect(sectionEdge(label)).toBe(`inset 3px 0 0 var(--bgt-sec-edge-${kind}, transparent)`);
  });
  it("прочие разделы без кромки", () => {
    expect(sectionEdge("Прочее")).toBe("none");
  });
});
