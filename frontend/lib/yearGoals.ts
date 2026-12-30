/**
 * Цели на год (раздел «Год»): подписи, форматы и «где я должен быть
 * сегодня» словами. Числа считает сервер (app/application/year_goals.py),
 * здесь — только как их показать.
 */
import type { Narrow, Schemas } from "@/types/contract";
import { formatRub, plural } from "@/lib/stats";

const NBSP = "\u00a0";

export type YearGoalKind = "capital" | "credit" | "weight" | "tasks" | "event";
export type YearGoalUnit = "rub" | "kg" | "times" | "tasks";
export type YearGoalStatus =
  | "not_started" | "no_data" | "ahead" | "on_track" | "behind" | "reached" | "missed" | "vector";
export type YearPhase = "past" | "current" | "future";

export type YearGoal = Narrow<Schemas["YearGoalOut"], {
  kind: YearGoalKind;
  unit: YearGoalUnit;
  status: YearGoalStatus;
}>;

export const KIND_META: Record<YearGoalKind, { label: string; hint: string; emoji: string }> = {
  capital: { label: "Капитал", hint: "Чистый капитал к 31 декабря — та же цифра, что на главной", emoji: "💰" },
  credit: { label: "Кредиты", hint: "Остаток по кредитным кошелькам к 31 декабря", emoji: "🏦" },
  weight: { label: "Вес", hint: "По замерам в трекере «Вес»", emoji: "⚖️" },
  tasks: { label: "Задачи", hint: "Большая цель: задачи Плана, которые в неё входят", emoji: "🎯" },
  event: { label: "Событие", hint: "Сколько раз пройдёт повторяющееся событие", emoji: "🔁" },
};

function kg(v: number): string {
  const r = Math.round(v * 10) / 10;
  return `${String(r).replace(".", ",")}${NBSP}кг`;
}

function count(n: number, one: string, few: string, many: string): string {
  return `${n}${NBSP}${plural(n, one, few, many)}`;
}

/** Значение в единицах цели: «1 500 000 ₽», «82,5 кг», «104 раза». */
export function formatGoalValue(unit: YearGoalUnit, v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  switch (unit) {
    case "rub": return formatRub(v);
    case "kg": return kg(v);
    case "times": return count(Math.round(v), "раз", "раза", "раз");
    case "tasks": return count(Math.round(v), "задача", "задачи", "задач");
  }
}

/** Отклонение от графика без знака: знак уже сказан словами «опережаете/отстаёте». */
export function formatGap(unit: YearGoalUnit, gap: number): string {
  return formatGoalValue(unit, Math.abs(gap));
}

export type Tone = "good" | "warn" | "bad" | "neutral";

const NO_DATA: Record<YearGoalKind, string> = {
  capital: "Нет данных",
  credit: "Нет данных",
  weight: "Нет замеров веса",
  tasks: "Нет данных",
  event: "Событие не найдено",
};

/** «Где я должен быть сегодня» словами. */
export function paceLabel(goal: YearGoal): { text: string; tone: Tone } | null {
  if (goal.kind === "tasks") {
    const total = goal.tasks_total ?? 0;
    const done = goal.tasks_done ?? 0;
    const overdue = goal.tasks_overdue ?? 0;
    if (total === 0) return { text: "Добавьте задачи", tone: "neutral" };
    if (overdue > 0) return { text: `Просрочено ${overdue} ${plural(overdue, "задача", "задачи", "задач")}`, tone: "bad" };
    if (done === total) return { text: "Все задачи выполнены", tone: "good" };
    return { text: "Без просрочек", tone: "good" };
  }
  switch (goal.status) {
    case "not_started": return { text: "Начнётся 1 января", tone: "neutral" };
    case "no_data": return { text: NO_DATA[goal.kind], tone: "neutral" };
    case "reached": return { text: "Достигнута", tone: "good" };
    case "missed": return { text: "Не достигнута", tone: "bad" };
    case "on_track": return { text: "В графике", tone: "good" };
    case "ahead": return { text: `Опережаете на ${formatGap(goal.unit, goal.gap ?? 0)}`, tone: "good" };
    case "behind": return { text: `Отстаёте на ${formatGap(goal.unit, goal.gap ?? 0)}`, tone: "warn" };
    default: return null;
  }
}

/** Главная строка карточки. */
export function goalHeadline(goal: YearGoal): string {
  const v = (x: number | null | undefined) => formatGoalValue(goal.unit, x);
  switch (goal.kind) {
    case "capital": return `${v(goal.current_value)} из ${v(goal.target_value)}`;
    case "credit": return `Долг ${v(goal.current_value)} · цель не больше ${v(goal.target_value)}`;
    case "weight": return `${v(goal.current_value)} → ${v(goal.target_value)}`;
    case "tasks": return `Выполнено ${goal.tasks_done ?? 0} из ${goal.tasks_total ?? 0}`;
    case "event":
      // Событие удалено — считать нечего, показываем только цель.
      if (goal.event_max === null || goal.event_max === undefined) return `Цель ${v(goal.target_value)}`;
      return `${goal.event_done ?? 0} из ${Math.round(goal.target_value ?? 0)}`;
  }
}

/** Факты события для строки карточки: «пропущено 3 · максимум 104». */
export function eventFacts(goal: YearGoal): string | null {
  if (goal.kind !== "event" || goal.event_max === null || goal.event_max === undefined) return null;
  const parts: string[] = [];
  if (goal.event_skipped) parts.push(`пропущено ${goal.event_skipped}`);
  parts.push(`максимум ${goal.event_max}`);
  return parts.join(" · ");
}

/** Событие в списке выбора: «Бег · 104 раза в 2027». */
export function eventOptionLabel(title: string, maxCount: number, year: number): string {
  return maxCount > 0
    ? `${title} · ${formatGoalValue("times", maxCount)} в ${year}`
    : `${title} · в ${year} дат нет`;
}

/** Доля пути в процентах (может быть < 0 и > 100); нет прогресса — null. */
export function progressPercent(goal: YearGoal): number | null {
  return goal.progress === null || goal.progress === undefined ? null : goal.progress * 100;
}

export const TONE_COLOR: Record<Tone, string> = {
  good: "var(--c-success-fg)",
  warn: "var(--c-warning-fg)",
  bad: "var(--c-danger-fg)",
  neutral: "var(--t-muted)",
};

/** Отметка итога: ✓ достигнута, ✗ нет; у остальных — ничего. */
export function statusMark(status: YearGoalStatus): "✓" | "✗" | null {
  if (status === "reached") return "✓";
  if (status === "missed") return "✗";
  return null;
}

/** Итог прошедшего года: «Достигнуто 2 из 3»; итога нет (одни задачи) — null. */
export function summaryLine(reached: number, total: number): string | null {
  return total > 0 ? `Достигнуто ${reached} из ${total}` : null;
}

/**
 * Предлагать ли перенос в следующий год: у прошедшего года — всегда, у
 * текущего — в декабре (год кончается, пора ставить цели на новый).
 * «Сегодня» — с сервера (по Москве), не часы телефона.
 */
export function offerCarryOver(d: { phase: YearPhase; today: string; can_carry_over: boolean }): boolean {
  if (!d.can_carry_over) return false;
  if (d.phase === "past") return true;
  return d.phase === "current" && d.today.slice(5, 7) === "12";
}

/** Типы целей в порядке выбора в форме. */
/**
 * Номер цели года, в которую входит дело, или null. Цель бывает только у
 * обычной задачи (не у вхождения повторяющейся): такие задачи подсвечиваем
 * золотом — они ведут к цели.
 */
export function yearGoalIdOf(kind: string, meta: Record<string, unknown> | null | undefined): number | null {
  if (kind !== "task" || !meta) return null;
  const id = meta.year_goal_id;
  return typeof id === "number" && id > 0 ? id : null;
}

export const ENABLED_KINDS: YearGoalKind[] = ["capital", "credit", "weight", "tasks", "event"];

/** Число из поля: «82,5», «1 000 000», «−100 000» → число; мусор или пусто — null. */
export function parseGoalNumber(raw: string): number | null {
  const s = raw.replace(/[\s\u00a0₽]/g, "").replace(/кг$/i, "").replace(/[\u2212\u2013]/g, "-").replace(",", ".");
  if (!/^-?\d+(\.\d+)?$/.test(s)) return null;
  return Number(s);
}
