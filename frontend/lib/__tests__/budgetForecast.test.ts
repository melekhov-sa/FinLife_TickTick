import { describe, expect, it } from "vitest";
import { forecastHint, forecastSteps } from "../budgetForecast";

// toLocaleString ставит неразрывный пробел между разрядами.
const plain = (s: string) => s.replace(/[\u00a0\u202f]/g, " ");

// Декабрь (текущий) и январь — как на скриншоте юзера 28.12.
const rem = {
  income: [30000, 156272],
  expense: [71921, 141114],
  withdrawal: [0, 5000],
  goal: [0, 33841],
};

describe("forecastSteps — остаток на конец месяца", () => {
  it("месяц за месяцем от сегодняшнего баланса", () => {
    const steps = forecastSteps(98033, 0, 2, rem);
    expect(steps[0]).toEqual({ start: 98033, income: 30000, expense: 71921, withdrawal: 0, goal: 0, end: 56112 });
    expect(steps[1]?.start).toBe(56112);
    expect(steps[1]?.end).toBe(42429);
  });

  it("прошлые месяцы без прогноза", () => {
    const steps = forecastSteps(1000, 1, 2, {
      income: [500, 200], expense: [0, 100], withdrawal: [0, 0], goal: [0, 0],
    });
    expect(steps[0]).toBeNull();
    expect(steps[1]).toEqual({ start: 1000, income: 200, expense: 100, withdrawal: 0, goal: 0, end: 1100 });
  });

  it("пустые остатки — ноль, а не NaN", () => {
    const steps = forecastSteps(500, 0, 1, { income: [], expense: [], withdrawal: [], goal: [] });
    expect(steps[0]?.end).toBe(500);
  });
});

describe("forecastHint — расшифровка в подсказке", () => {
  it("первый месяц — от денег на счетах, нули не показываем", () => {
    const [first] = forecastSteps(98033, 0, 1, rem);
    expect(plain(forecastHint(first!, true))).toBe(
      "Сейчас на счетах 98 033\n+ ещё придёт 30 000\n− ещё уйдёт 71 921\n= 56 112",
    );
  });

  it("следующий — от остатка прошлого месяца", () => {
    const second = forecastSteps(98033, 0, 2, rem)[1]!;
    expect(plain(forecastHint(second, false))).toBe(
      "С прошлого месяца 56 112\n+ ещё придёт 156 272\n− ещё уйдёт 141 114\n+ взять из отложенного 5 000\n− отложить 33 841\n= 42 429",
    );
  });
});
