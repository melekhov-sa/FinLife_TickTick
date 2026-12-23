import { afterEach, describe, expect, it, vi } from "vitest";
import {
  BUDGET_MONTH_BACK, BUDGET_MONTH_FORWARD,
  budgetMonthDiffers, budgetMonthLabel, budgetMonthOptions, budgetMonthShort, shiftMonth,
} from "@/lib/budgetMonth";

afterEach(() => vi.useRealTimers());

describe("shiftMonth", () => {
  it("31 января + месяц — февраль, а не март", () => {
    expect(shiftMonth("2026-01-31", 1)).toBe("2026-02-01");
  });
  it("переход через год в обе стороны", () => {
    expect(shiftMonth("2026-12-15", 1)).toBe("2027-01-01");
    expect(shiftMonth("2026-03-10", -3)).toBe("2025-12-01");
  });
  it("время операции в начале суток по Москве — свой месяц", () => {
    expect(shiftMonth("2026-03-01T00:30:00+03:00", 0)).toBe("2026-03-01");
  });
  it("пустая или битая дата — текущий месяц", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-23T12:00:00+03:00"));
    expect(shiftMonth(null, 0)).toBe("2026-12-01");
    expect(shiftMonth("не дата", 1)).toBe("2027-01-01");
  });
});

describe("подписи", () => {
  it("полная и короткая", () => {
    expect(budgetMonthLabel("2026-02-01")).toBe("февраль 2026");
    expect(budgetMonthShort("2026-12-01")).toBe("дек");
  });
});

describe("budgetMonthDiffers", () => {
  it("без переопределения — не отличается", () => {
    expect(budgetMonthDiffers(null, "2026-01-31T10:00:00")).toBe(false);
  });
  it("зарплата 31 января в февральский бюджет — отличается", () => {
    expect(budgetMonthDiffers("2026-02-01", "2026-01-31T10:00:00")).toBe(true);
    expect(budgetMonthDiffers("2026-01-01", "2026-01-31T10:00:00")).toBe(false);
  });
  it("месяц операции — по Москве: 00:30 1 января (21:30 UTC 31.12) — это январь", () => {
    // Сервер отдаёт время в UTC; первые 7 символов строки — месяц по UTC.
    expect(budgetMonthDiffers("2027-01-01", "2026-12-31T21:30:00+00:00")).toBe(false);
    expect(budgetMonthDiffers("2026-12-01", "2026-12-31T21:30:00+00:00")).toBe(true);
  });
});

describe("budgetMonthOptions", () => {
  const opts = budgetMonthOptions("2026-01-31", null);

  it("сверху: по дате операции, следующий, предыдущий", () => {
    expect(opts.slice(0, 3).map((o) => o.value)).toEqual(["", "2026-02-01", "2025-12-01"]);
  });
  it("собственный месяц не дублируется, окно — от −3 до +24 месяцев", () => {
    const values = opts.map((o) => o.value);
    expect(values).not.toContain("2026-01-01");
    expect(new Set(values).size).toBe(values.length);
    expect(values).toContain(shiftMonth("2026-01-31", -BUDGET_MONTH_BACK));
    expect(values).toContain(shiftMonth("2026-01-31", BUDGET_MONTH_FORWARD));
    expect(opts).toHaveLength(1 + BUDGET_MONTH_BACK + BUDGET_MONTH_FORWARD);
  });
  it("сохранённый месяц за пределами окна не теряется", () => {
    const far = budgetMonthOptions("2026-01-31", "2030-06-01");
    expect(far.at(-1)).toEqual({ value: "2030-06-01", label: "июнь 2030" });
  });
});
