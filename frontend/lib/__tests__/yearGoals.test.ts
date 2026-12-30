import { describe, expect, it } from "vitest";
import {
  eventFacts, eventOptionLabel, formatGap, formatGoalValue, goalHeadline, offerCarryOver, paceLabel,
  progressPercent, statusMark, summaryLine, yearGoalIdOf, type YearGoal,
} from "@/lib/yearGoals";

const NB = "\u00a0";

function goal(p: Partial<YearGoal>): YearGoal {
  return {
    id: 1, year: 2027, kind: "capital", title: "Капитал", unit: "rub",
    target_value: null, start_value: null, current_value: null, expected_value: null,
    gap: null, progress: null, status: "no_data",
    tasks_total: null, tasks_done: null, tasks_overdue: null,
    event_id: null, event_title: null, event_done: null, event_skipped: null, event_max: null,
    ...p,
  };
}

describe("formatGoalValue", () => {
  it("рубли, килограммы, разы, задачи", () => {
    expect(formatGoalValue("rub", 1_500_000)).toBe(`1${NB}500${NB}000${NB}₽`);
    expect(formatGoalValue("kg", 82.45)).toBe(`82,5${NB}кг`);
    expect(formatGoalValue("kg", 80)).toBe(`80${NB}кг`);
    expect(formatGoalValue("times", 104)).toBe(`104${NB}раза`);
    expect(formatGoalValue("times", 5)).toBe(`5${NB}раз`);
    expect(formatGoalValue("tasks", 3)).toBe(`3${NB}задачи`);
  });

  it("нет значения — тире", () => {
    expect(formatGoalValue("rub", null)).toBe("—");
  });
});

describe("formatGap — отклонение без знака", () => {
  it("знак говорит статус, не число", () => {
    expect(formatGap("rub", -40_000)).toBe(`40${NB}000${NB}₽`);
    expect(formatGap("kg", -1.24)).toBe(`1,2${NB}кг`);
    expect(formatGap("times", -3)).toBe(`3${NB}раза`);
  });
});

describe("paceLabel — «где я должен быть сегодня»", () => {
  it("опережаем, в графике, отстаём", () => {
    expect(paceLabel(goal({ status: "ahead", gap: 12_000 }))).toEqual({ text: `Опережаете на 12${NB}000${NB}₽`, tone: "good" });
    expect(paceLabel(goal({ status: "on_track", gap: -100 }))).toEqual({ text: "В графике", tone: "good" });
    expect(paceLabel(goal({ status: "behind", gap: -40_000 }))).toEqual({ text: `Отстаёте на 40${NB}000${NB}₽`, tone: "warn" });
  });

  it("событие: отставание в разах", () => {
    const g = goal({ kind: "event", unit: "times", status: "behind", gap: -2 });
    expect(paceLabel(g)?.text).toBe(`Отстаёте на 2${NB}раза`);
  });

  it("итоги и будущий год", () => {
    expect(paceLabel(goal({ status: "reached" }))).toEqual({ text: "Достигнута", tone: "good" });
    expect(paceLabel(goal({ status: "missed" }))).toEqual({ text: "Не достигнута", tone: "bad" });
    expect(paceLabel(goal({ status: "not_started" }))).toEqual({ text: "Начнётся 1 января", tone: "neutral" });
  });

  it("нет данных — своими словами для типа", () => {
    expect(paceLabel(goal({ kind: "weight", unit: "kg", status: "no_data" }))?.text).toBe("Нет замеров веса");
    expect(paceLabel(goal({ kind: "event", unit: "times", status: "no_data" }))?.text).toBe("Событие не найдено");
  });

  it("задачи: график задают сроки — говорим о просрочке", () => {
    const t = (done: number, total: number, overdue: number) =>
      paceLabel(goal({ kind: "tasks", unit: "tasks", status: "vector", tasks_done: done, tasks_total: total, tasks_overdue: overdue }));
    expect(t(1, 5, 2)).toEqual({ text: "Просрочено 2 задачи", tone: "bad" });
    expect(t(1, 5, 0)).toEqual({ text: "Без просрочек", tone: "good" });
    expect(t(5, 5, 0)).toEqual({ text: "Все задачи выполнены", tone: "good" });
    expect(t(0, 0, 0)).toEqual({ text: "Добавьте задачи", tone: "neutral" });
  });
});

describe("goalHeadline — главная строка карточки", () => {
  it("капитал и вес: факт и цель", () => {
    expect(goalHeadline(goal({ current_value: 1_200_000, target_value: 2_000_000 })))
      .toBe(`1${NB}200${NB}000${NB}₽ из 2${NB}000${NB}000${NB}₽`);
    expect(goalHeadline(goal({ kind: "weight", unit: "kg", current_value: 84, target_value: 78 })))
      .toBe(`84${NB}кг → 78${NB}кг`);
  });

  it("кредиты: остаток и потолок", () => {
    expect(goalHeadline(goal({ kind: "credit", current_value: 300_000, target_value: 100_000 })))
      .toBe(`Долг 300${NB}000${NB}₽ · цель не больше 100${NB}000${NB}₽`);
  });

  it("задачи и событие: счёт", () => {
    expect(goalHeadline(goal({ kind: "tasks", unit: "tasks", tasks_done: 7, tasks_total: 12 }))).toBe("Выполнено 7 из 12");
    expect(goalHeadline(goal({ kind: "event", unit: "times", event_done: 38, target_value: 90, event_max: 104 }))).toBe("38 из 90");
  });
});

describe("progressPercent", () => {
  it("доля пути в процентах; нет прогресса — null", () => {
    expect(progressPercent(goal({ progress: 0.256 }))).toBeCloseTo(25.6);
    expect(progressPercent(goal({ progress: null }))).toBeNull();
  });
});

describe("parseGoalNumber", () => {
  it("суммы и килограммы из поля", async () => {
    const { parseGoalNumber } = await import("@/lib/yearGoals");
    expect(parseGoalNumber("1 000 000")).toBe(1_000_000);
    expect(parseGoalNumber("82,5")).toBe(82.5);
    expect(parseGoalNumber("78 кг")).toBe(78);
    expect(parseGoalNumber("−100 000 ₽")).toBe(-100_000);
    expect(parseGoalNumber("")).toBeNull();
    expect(parseGoalNumber("много")).toBeNull();
  });
});

describe("событие: факты и выбор", () => {
  it("пропуски — только если были", () => {
    const ev = (p: Partial<YearGoal>) => goal({ kind: "event", unit: "times", ...p });
    expect(eventFacts(ev({ event_skipped: 3, event_max: 104 }))).toBe("пропущено 3 · максимум 104");
    expect(eventFacts(ev({ event_skipped: 0, event_max: 104 }))).toBe("максимум 104");
    expect(eventFacts(ev({ event_max: null }))).toBeNull();
    expect(eventFacts(goal({ kind: "capital" }))).toBeNull();
  });

  it("удалённое событие — только цель", () => {
    expect(goalHeadline(goal({ kind: "event", unit: "times", target_value: 40, event_max: null }))).toBe(`Цель 40${NB}раз`);
    expect(goalHeadline(goal({ kind: "event", unit: "times", target_value: 90, event_done: 38, event_max: 104 }))).toBe("38 из 90");
  });

  it("подпись события в списке", () => {
    expect(eventOptionLabel("Бег", 104, 2027)).toBe(`Бег · 104${NB}раза в 2027`);
    expect(eventOptionLabel("Бег", 0, 2027)).toBe("Бег · в 2027 дат нет");
  });
});

describe("итоги и перенос", () => {
  it("отметка и строка итога", () => {
    expect(statusMark("reached")).toBe("✓");
    expect(statusMark("missed")).toBe("✗");
    expect(statusMark("behind")).toBeNull();
    expect(summaryLine(2, 3)).toBe("Достигнуто 2 из 3");
    expect(summaryLine(0, 0)).toBeNull();
  });

  it("перенос: прошедший год — всегда, текущий — в декабре", () => {
    const d = (phase: "past" | "current" | "future", today: string, can = true) => ({ phase, today, can_carry_over: can });
    expect(offerCarryOver(d("past", "2027-03-01"))).toBe(true);
    expect(offerCarryOver(d("current", "2026-12-30"))).toBe(true);
    expect(offerCarryOver(d("current", "2026-11-30"))).toBe(false);
    expect(offerCarryOver(d("future", "2026-12-30"))).toBe(false);
    expect(offerCarryOver(d("past", "2027-03-01", false))).toBe(false);
  });
});

describe("yearGoalIdOf — золотая подсветка задач цели", () => {
  it("обычная задача с целью — номер цели", () => {
    expect(yearGoalIdOf("task", { task_id: 5, year_goal_id: 3 })).toBe(3);
  });
  it("без цели, вхождение, привычка, пустой meta — null", () => {
    expect(yearGoalIdOf("task", { task_id: 5, year_goal_id: null })).toBeNull();
    expect(yearGoalIdOf("task", { task_id: 5 })).toBeNull();
    expect(yearGoalIdOf("task_occ", { year_goal_id: 3 })).toBeNull();
    expect(yearGoalIdOf("habit", { year_goal_id: 3 })).toBeNull();
    expect(yearGoalIdOf("task", null)).toBeNull();
    expect(yearGoalIdOf("task", undefined)).toBeNull();
  });
});
