import { afterEach, describe, expect, it, vi } from "vitest";
import { addDaysISO, dateToISO, localDayOf, pluralizeYears, todayISO, utcDateToISO } from "@/lib/utils";

afterEach(() => vi.useRealTimers());

describe("todayISO / dateToISO", () => {
  it("после полуночи по Москве — уже сегодняшняя дата, а не вчерашняя (UTC)", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-22T21:30:00Z")); // 00:30 23.12 по Москве
    expect(todayISO()).toBe("2026-12-23");
    expect(utcDateToISO(new Date())).toBe("2026-12-22"); // дата по UTC — ловушка, от которой ушли
  });

  it("местная полночь не съезжает на сутки назад", () => {
    expect(dateToISO(new Date(2026, 0, 1, 0, 0))).toBe("2026-01-01");
    expect(dateToISO(new Date(2026, 11, 31, 23, 59))).toBe("2026-12-31");
  });

  it("utcDateToISO читает UTC-поля", () => {
    expect(utcDateToISO(new Date(Date.UTC(2026, 1, 28)))).toBe("2026-02-28");
  });
});

describe("localDayOf", () => {
  it("момент из базы (UTC) → день по Москве: 00:22 23.12 — это 23-е, а не 22-е", () => {
    expect(localDayOf("2026-12-22T21:22:22.237740+00:00")).toBe("2026-12-23");
    expect(localDayOf("2026-12-22T20:59:00+00:00")).toBe("2026-12-22"); // 23:59 22.12
  });

  it("время с московским поясом и одна дата — как есть", () => {
    expect(localDayOf("2026-12-23T10:00:00+03:00")).toBe("2026-12-23");
    expect(localDayOf("2026-12-23")).toBe("2026-12-23");
  });
});

describe("addDaysISO", () => {
  it("следующий день — через месяц и год", () => {
    expect(addDaysISO("2026-12-31", 1)).toBe("2027-01-01");
    expect(addDaysISO("2026-02-28", 1)).toBe("2026-03-01");
    expect(addDaysISO("2027-01-01", -1)).toBe("2026-12-31");
  });
});

describe("pluralizeYears", () => {
  it.each([
    [0, "лет"], [1, "год"], [2, "года"], [4, "года"], [5, "лет"],
    [11, "лет"], [14, "лет"], [21, "год"], [22, "года"], [111, "лет"], [-1, "год"],
  ])("%i → %s", (n, word) => {
    expect(pluralizeYears(n)).toBe(word);
  });
});
