import { describe, expect, it } from "vitest";
import { niceTicks } from "@/lib/stats";
import {
  RATE_FLOOR, breakdownPath, cellAmount, daysBetween, foldSeries, intensityScale, monthGrid, monthsOf,
  operationsHref, rateScale, weekdayIndex,
} from "@/lib/moneyStats";

describe("календарь расходов", () => {
  it("неделя начинается с понедельника", () => {
    expect(weekdayIndex("2026-12-28")).toBe(0); // понедельник
    expect(weekdayIndex("2027-01-03")).toBe(6); // воскресенье
  });

  it("месяц — строки по семь дней с пустыми клетками по краям", () => {
    const rows = monthGrid("2026-12-01", "2026-12-31");
    expect(rows.every((r) => r.length === 7)).toBe(true);
    // 1 декабря 2026 — вторник: одна пустая клетка перед ним.
    expect(rows[0]).toEqual([null, "2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05", "2026-12-06"]);
    expect(rows.flat().filter(Boolean)).toHaveLength(31);
    // 31 декабря — четверг: после него три пустые клетки.
    expect(rows[rows.length - 1].slice(3)).toEqual(["2026-12-31", null, null, null]);
  });

  it("квартал — три месяца, год — двенадцать", () => {
    expect(monthsOf("2026-10-01", "2026-12-31")).toEqual([
      { first: "2026-10-01", last: "2026-10-31" },
      { first: "2026-11-01", last: "2026-11-30" },
      { first: "2026-12-01", last: "2026-12-31" },
    ]);
    expect(monthsOf("2027-01-01", "2027-12-31")).toHaveLength(12);
    expect(monthsOf("2028-02-01", "2028-02-29")).toEqual([{ first: "2028-02-01", last: "2028-02-29" }]);
  });

  it("дни периода — включая последний", () => {
    expect(daysBetween("2026-12-30", "2027-01-02")).toEqual(["2026-12-30", "2026-12-31", "2027-01-01", "2027-01-02"]);
  });

  it("интенсивность — по квартилям ненулевых дней, без трат — ноль", () => {
    const level = intensityScale([0, 100, 200, 300, 400, 100_000, null]);
    expect(level(0)).toBe(0);
    expect(level(null)).toBe(0);
    expect(level(100)).toBe(1);
    expect(level(100_000)).toBe(4);
    // Один огромный день не делает остальные одинаково бледными.
    expect(level(300)).toBeGreaterThan(level(100));
    expect(intensityScale([0, null])(500)).toBe(0);
  });

  it("сумма в клетке — коротко", () => {
    expect(cellAmount(850)).toBe("850");
    expect(cellAmount(1200)).toBe("1,2к");
    expect(cellAmount(3000)).toBe("3к");
    expect(cellAmount(12_400)).toBe("12к");
    expect(cellAmount(1_300_000)).toBe("1,3м");
  });
});

describe("серии графика", () => {
  it("до max — как есть", () => {
    const r = foldSeries(["A", "B"], [[1, 2]], 5);
    expect(r).toEqual({ titles: ["A", "B"], values: [[1, 2]], folded: false });
  });

  it("лишние — в «Остальные», порядок оставшихся не меняется", () => {
    const r = foldSeries(["A", "B", "C", "D"], [[5, 1, 9, 2], [5, 1, 9, 3]], 3);
    expect(r.titles).toEqual(["A", "C", "Остальные"]);
    expect(r.values).toEqual([[5, 9, 3], [5, 9, 4]]);
    expect(r.folded).toBe(true);
  });
});

describe("расшифровка", () => {
  it("ссылка в «Операции» несёт фильтры и даты бюджета", () => {
    expect(operationsHref({
      operation_type: "EXPENSE", category_id: 20, date_from: "2026-12-01", date_to: "2026-12-31", budget_dates: true,
    })).toBe("/money?src=stats&type=EXPENSE&category=20&from=2026-12-01&to=2026-12-31&budget=1");
    expect(operationsHref({ wallet_id: 7, date_from: "2026-12-05", date_to: "2026-12-05" }))
      .toBe("/money?src=stats&wallet=7&from=2026-12-05&to=2026-12-05");
    // Без дат флаг бюджета не нужен: без периода он ничего не значит.
    expect(operationsHref({ budget_dates: true })).toBe("/money?src=stats");
  });

  it("адрес ручки — с периодом и только заданными параметрами", () => {
    expect(breakdownPath({ metric: "category", key: "20", kind: "EXPENSE", own: true }, "month", -1))
      .toBe("/api/v2/stats/money/breakdown?metric=category&period=month&offset=-1&key=20&kind=EXPENSE&own=true");
    expect(breakdownPath({ metric: "income" }, "year", 0))
      .toBe("/api/v2/stats/money/breakdown?metric=income&period=year&offset=0");
  });
});

describe("шкала доли сбережений", () => {
  it("обычные значения — шкала как раньше, по данным, ничего не обрезано", () => {
    expect(rateScale([12, 30, -40, null])).toEqual({ ticks: niceTicks(-40, 30), floor: null });
  });

  it("первые дни месяца с −900 % не растягивают шкалу: низ — −100 %", () => {
    const s = rateScale([-900, -880, 80, 30, 25, 2]);
    expect(s.floor).toBe(RATE_FLOOR);
    expect(s.ticks[0]).toBe(-100);
    expect(s.ticks[s.ticks.length - 1]).toBe(100);
  });

  it("низ шкалы ровно на −100 %, даже если все значения отрицательные", () => {
    expect(rateScale([-250, -40]).ticks).toEqual([-100, -75, -50, -25, 0]);
  });

  it("ровно −100 % — ещё на шкале", () => {
    expect(rateScale([-100, 20]).floor).toBeNull();
  });
});
