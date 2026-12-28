// Бюджет по половинам месяца — расчёт без интерфейса.
// Описание: docs/superpowers/specs/2026-12-28-budget-halves-design.md.
// Тесты: lib/__tests__/budgetHalves.test.ts.
//
// Зарплата приходит два раза в месяц, и пользователь сам раскидывает план
// статьи на «1-ю часть» и «2-ю часть» (до второй зарплаты и после). Сервер
// хранит одно число — сумму 1-й части (plan_part1, null — не разбита); всё
// остальное считается здесь.

import { monthState } from "./budgetMatrix";

const cents = (x: number) => Math.round(x * 100) / 100;

type SplitInput = { plan: number; fact: number; plan_part1?: number | null };

/** План, факт и остаток каждой части. */
export interface HalfSplit {
  p1: number; f1: number; o1: number;
  p2: number; f2: number; o2: number;
}

/**
 * Ячейка статьи по частям; null — статья не разбита.
 *
 * Дат у частей нет, поэтому факт расходует их по порядку: сначала 1-ю, что
 * сверх неё — 2-ю. Подарки 5 000 + 0, потрачено 9 000 → в 1-й всё потрачено,
 * во 2-й перерасход 4 000 (остаток −4 000). Так видно, что деньги второй
 * половины уже ушли. 1-я часть больше плана (план потом урезали) —
 * показываем её равной плану.
 */
export function splitCell(cell: SplitInput | undefined): HalfSplit | null {
  if (!cell || cell.plan_part1 == null) return null;
  const plan = Math.max(cell.plan, 0);
  const p1 = cents(Math.min(Math.max(cell.plan_part1, 0), plan));
  const p2 = cents(plan - p1);
  const f1 = cents(Math.min(Math.max(cell.fact, 0), p1));
  const f2 = cents(cell.fact - f1);
  return { p1, f1, o1: cents(p1 - f1), p2, f2, o2: cents(p2 - f2) };
}

/** Суммы частей строки или раздела и то, что ещё не разбито. */
export interface PartSums extends HalfSplit {
  /** Ост 2-й части без минусов: перерасход одной статьи не гасит остаток
   *  другой — так же считается «Ост» групп и разделов в обычном виде. */
  o2Left: number;
  unsplitPlan: number;
  unsplitFact: number;
  /** Сколько статей внутри разбито — 0 значит «показывать одной ячейкой». */
  splitCount: number;
}

type HalvesRow = { category_id: number | null; parent_id: number | null; cells: SplitInput[] };

/** Своя часть строки: у статьи — она сама, у группы — то, что лежит прямо на ней. */
interface Unit {
  categoryId: number;
  split: HalfSplit | null;
  plan: number;
  fact: number;
}

function childrenOf(rows: HalvesRow[]): Map<number, HalvesRow[]> {
  const ids = new Set<number>();
  for (const r of rows) if (r.category_id != null) ids.add(r.category_id);
  const kids = new Map<number, HalvesRow[]>();
  for (const r of rows) {
    if (r.category_id == null || r.parent_id == null || !ids.has(r.parent_id)) continue;
    const list = kids.get(r.parent_id) ?? [];
    list.push(r);
    kids.set(r.parent_id, list);
  }
  return kids;
}

/**
 * Собственная часть строки. Ячейка группы с сервера — её план и факт плюс
 * подстатьи, поэтому своё у группы = ячейка − Σ подстатей. Сама группа не
 * делится: её собственный план (остался с тех пор, как подстатей не было)
 * считается не разбитым.
 */
function ownUnit(row: HalvesRow, kids: HalvesRow[], idx: number): Unit | null {
  if (row.category_id == null) return null;
  const cell = row.cells[idx];
  if (!cell) return null;
  if (kids.length === 0) {
    return { categoryId: row.category_id, split: splitCell(cell), plan: cell.plan, fact: cell.fact };
  }
  const plan = cents(cell.plan - kids.reduce((s, k) => s + (k.cells[idx]?.plan ?? 0), 0));
  const fact = cents(cell.fact - kids.reduce((s, k) => s + (k.cells[idx]?.fact ?? 0), 0));
  if (plan === 0 && fact === 0) return null;
  return { categoryId: row.category_id, split: null, plan, fact };
}

function emptySums(): PartSums {
  return { p1: 0, f1: 0, o1: 0, p2: 0, f2: 0, o2: 0, o2Left: 0, unsplitPlan: 0, unsplitFact: 0, splitCount: 0 };
}

function addUnit(sums: PartSums, u: Unit): void {
  if (u.split) {
    sums.p1 += u.split.p1; sums.f1 += u.split.f1; sums.o1 += u.split.o1;
    sums.p2 += u.split.p2; sums.f2 += u.split.f2; sums.o2 += u.split.o2;
    sums.o2Left += Math.max(0, u.split.o2);
    sums.splitCount += 1;
  } else {
    sums.unsplitPlan += u.plan;
    sums.unsplitFact += u.fact;
  }
}

function roundSums(s: PartSums): PartSums {
  return {
    p1: cents(s.p1), f1: cents(s.f1), o1: cents(s.o1),
    p2: cents(s.p2), f2: cents(s.f2), o2: cents(s.o2), o2Left: cents(s.o2Left),
    unsplitPlan: cents(s.unsplitPlan), unsplitFact: cents(s.unsplitFact),
    splitCount: s.splitCount,
  };
}

/** Все собственные части раздела — каждая статья и каждая группа ровно по разу. */
function unitsOf(rows: HalvesRow[], idx: number): Unit[] {
  const kids = childrenOf(rows);
  const out: Unit[] = [];
  for (const r of rows) {
    if (r.category_id == null) continue;
    const u = ownUnit(r, kids.get(r.category_id) ?? [], idx);
    if (u) out.push(u);
  }
  return out;
}

/** Части строки: у статьи — её разбивка, у группы — она сама и все подстатьи. */
export function rowPartSums(row: HalvesRow, rows: HalvesRow[], idx: number): PartSums {
  const kids = childrenOf(rows);
  const sums = emptySums();
  const visit = (r: HalvesRow, seen: Set<number>) => {
    if (r.category_id == null || seen.has(r.category_id)) return;
    seen.add(r.category_id);
    const own = ownUnit(r, kids.get(r.category_id) ?? [], idx);
    if (own) addUnit(sums, own);
    for (const k of kids.get(r.category_id) ?? []) visit(k, seen);
  };
  visit(row, new Set());
  return roundSums(sums);
}

export interface HalvesSummary {
  income: PartSums;
  expense: PartSums;
  /** Доходы 1-й части минус её расходы. */
  free1: number;
  /** То же для 2-й части плюс остаток 1-й (он переходит, плюс или минус). */
  free2: number;
}

/**
 * Итоги частей и «Свободно».
 *
 * Берутся только разбитые статьи: не разбитые пользователь ещё не решил,
 * куда отнести, — они в строке «Не разбито». Расход части — её план, а во
 * 2-й части больше, если факт его перерос: перерасход уменьшает «Свободно»
 * (потратил на подарки → на подписки не хватит). Доход — так же: что пришло
 * сверх плана, добавляет. Закрытая на месяц статья берётся по факту —
 * больше по ней не тратят и не ждут.
 */
export function halvesSummary(
  incomeRows: HalvesRow[],
  expenseRows: HalvesRow[],
  idx: number,
  isClosed: (categoryId: number) => boolean,
): HalvesSummary {
  const income = emptySums();
  const expense = emptySums();
  let in1 = 0, in2 = 0, out1 = 0, out2 = 0;

  for (const u of unitsOf(incomeRows, idx)) {
    addUnit(income, u);
    if (!u.split) continue;
    const closed = isClosed(u.categoryId);
    in1 += closed ? u.split.f1 : u.split.p1;
    in2 += closed ? u.split.f2 : Math.max(u.split.p2, u.split.f2);
  }
  for (const u of unitsOf(expenseRows, idx)) {
    addUnit(expense, u);
    if (!u.split) continue;
    const closed = isClosed(u.categoryId);
    out1 += closed ? u.split.f1 : u.split.p1;
    out2 += closed ? u.split.f2 : Math.max(u.split.p2, u.split.f2);
  }

  const free1 = cents(in1 - out1);
  return {
    income: roundSums(income),
    expense: roundSums(expense),
    free1,
    free2: cents(free1 + in2 - out2),
  };
}

/**
 * Какой месяц делится по кнопке «По половинам»: на экране один месяц — он
 * (любой, выбранный стрелками); несколько — только текущий календарный.
 * −1 — ничего не делится (кнопка выключена или текущего месяца нет на экране).
 */
export function halvesTargetIndex(
  periods: { year: number; month: number }[],
  on: boolean,
  now: Date = new Date(),
): number {
  if (!on || periods.length === 0) return -1;
  if (periods.length === 1) return 0;
  return periods.findIndex((p) => monthState(p, now) === "now");
}

/** Окно разбивки: ввели одну часть — вторая получает остаток месяца. */
export function otherPart(total: number, part: number): number {
  return cents(total - Math.min(Math.max(part, 0), total));
}

/** «Поровну» — до рубля; нечётный рубль уходит в 1-ю часть. */
export function halfOf(total: number): number {
  return Math.round(total / 2);
}

/** Часть месяца по умолчанию у статьи (categories.half_default). */
export type HalfRule = "FIRST" | "SECOND" | "EQUAL";

export const HALF_RULE_LABEL: Record<HalfRule, string> = {
  FIRST: "1-я часть",
  SECOND: "2-я часть",
  EQUAL: "Поровну",
};

/** Сумма 1-й части по правилу статьи — так же считает сервер. */
export function ruleFirst(total: number, rule: HalfRule): number {
  const t = Math.max(total, 0);
  if (rule === "FIRST") return cents(t);
  if (rule === "SECOND") return 0;
  return halfOf(t);
}

/**
 * Что отправить в plan-split. Части совпали с правилом статьи — null: месяц
 * живёт по правилу и сам пересчитается, если поменяют план.
 */
export function partForSave(total: number, first: number, rule: HalfRule | null): number | null {
  if (rule && Math.abs(ruleFirst(total, rule) - first) < 0.005) return null;
  return first;
}

/** Правило группы, которое статья наследует: есть, только когда своего нет. */
export function inheritedRule(own: HalfRule | null, effective: HalfRule | null): HalfRule | null {
  return own ? null : effective;
}
