"use client";

// Общее для матрицы бюджета: форматирование, типы, мелкие помощники и
// переиспользуемые ячейки. Вынесено из page.tsx — тот разросся до 3000+ строк,
// и любая правка в нём становилась рискованной.

import React from "react";
import type { BudgetPeriod, BudgetRow } from "@/types/api";
import { periodKind, type PeriodKind } from "@/lib/budgetMatrix";
import type { HalfRule } from "@/lib/budgetHalves";

// ── Helpers ──────────────────────────────────────────────────────────────────

export function fmt(n: number): string {
  if (n === 0) return "0";
  return Math.round(n).toLocaleString("ru-RU");
}

export function fmtSigned(n: number): string {
  if (n === 0) return "0";
  const s = Math.round(n).toLocaleString("ru-RU");
  return n > 0 ? `+${s}` : s;
}

export type { PeriodKind };

/** Вид периода в таблице: к обычным трём — «по половинам» (одна колонка
 *  месяца, разбитая на 1-ю и 2-ю части; lib/budgetHalves.ts). */
export type MatrixKind = PeriodKind | "halves";

// Когда на экране ровно один месяц (любой — прошлый/текущий/будущий), трактуем
// его как текущий: колонки П/Ф/Ост, чтобы заранее внесённые операции сразу
// были видны в бюджете. Флаг выставляется в основном компоненте до рендера
// таблицы (рендер синхронный, матрица на экране одна).
// Флаг «на экране один месяц» — его выставляет страница перед отрисовкой.
// Модульное состояние, которое меняют во время рендера, — так исторически
// сложилось; трогать это здесь не стали, чтобы не переписывать 26 мест вызова
// getPeriodKind. Между модулями присвоить импортированную переменную нельзя,
// поэтому доступ через функцию.
let _singleMonthAsCurrent = false;

export function setSingleMonthAsCurrent(v: boolean): void {
  _singleMonthAsCurrent = v;
}

// Месяц, разбитый на половины («По половинам»), — тем же приёмом: страница
// ставит его перед отрисовкой, null — ничего не разбито.
let _halvesKey: string | null = null;

export function setHalvesTarget(p: { year: number; month: number } | null | undefined): void {
  _halvesKey = p ? `${p.year}-${p.month}` : null;
}

export function getPeriodKind(p: BudgetPeriod): MatrixKind {
  if (_halvesKey !== null && `${p.year}-${p.month}` === _halvesKey) return "halves";
  if (_singleMonthAsCurrent) return "current";
  // Три колонки — у текущего месяца и у следующего, если в нём уже есть
  // факт; дальше — только план (lib/budgetMatrix.ts, periodKind).
  return periodKind(p);
}

// Columns per period kind:
// past: Ф, Δ (2)  |  current: П, Ф, Ост (3)  |  future: П (1)
// halves: 1-я часть П, Ф, Ост + 2-я часть П, Ф, Ост (6)
export function periodColCount(kind: MatrixKind): number {
  return kind === "halves" ? 6 : kind === "current" ? 3 : kind === "past" ? 2 : 1;
}

/** Текущий или разбитый на половины — месяц, по которому ещё ждут денег. */
export function isOpenKind(kind: MatrixKind): boolean {
  return kind === "current" || kind === "halves";
}

/** Вид для помесячных расчётов (остаток, прогноз, CSV): половины — это текущий месяц. */
export function baseKind(kind: MatrixKind): PeriodKind {
  return kind === "halves" ? "current" : kind;
}

// Топ-10 расходных статей периода выделяются типографикой (жирнее/темнее) —
// вес читается одинаково на любом экране, в отличие от прозрачной заливки.

// ── Editing state types ───────────────────────────────────────────────────────

export interface PlanEditTarget {
  categoryId: number;
  kind: string;
  year: number;
  month: number;
  periodLabel: string;
  categoryTitle: string;
  currentAmount: number;   // ручная строка бюджета (без плановых операций)
  plannedAmount?: number;  // сумма плановых операций периода (только категории)
  factAmount?: number;     // факт периода — для оценки точности прямо в окне
  rangeStart?: string;     // границы периода (конец не включая) — список плановых операций клетки
  rangeEnd?: string;
  currentNote: string;
  goalId?: number;        // set for goal/withdrawal rows
  goalPlanType?: string;  // "goal" or "withdrawal"
}

/** Окно разбивки плана статьи на 1-ю и 2-ю части (HalvesSplitSheet). */
export interface HalvesSplitTarget {
  categoryId: number;
  kind: "INCOME" | "EXPENSE";
  title: string;
  periodLabel: string;
  year: number;
  month: number;
  /** Весь план клетки: руками + плановые операции. */
  plan: number;
  planPlanned: number;
  note: string;
  /** Сумма 1-й части; null — не разбита. */
  part1: number | null;
  /** 1-я часть посчитана по настройке статьи, а не раскидана руками. */
  auto: boolean;
  /** Своя настройка статьи «часть месяца»; null — не задана. */
  halfOwn: HalfRule | null;
  /** Настройка группы: действует, если своей нет. */
  halfInherited: HalfRule | null;
}

export interface FactDetailTarget {
  categoryId: number;
  categoryTitle: string;
  kind: string;
  periodLabel: string;
  dateFrom: string;
  dateTo: string;
  factAmount: number;
  excludeCategoryIds?: number[];
}

export interface EditingProps {
  /** category_id → кастомный эмодзи из справочника (null = авто по названию) */
  catVisual?: Record<number, string | null>;
  /** Ключи закрытых статей/целей: "type:id:year:month" */
  closures?: Set<string>;
  openPlanEdit: (target: PlanEditTarget) => void;  // shift+click → copy-forward modal
  /** Группа с подстатьями: список её плановых операций (ручного плана у группы нет). */
  openPlannedOps?: (target: PlanEditTarget) => void;
  openFactDetail: (target: FactDetailTarget) => void;
  dragHandlers: DragHandlers;
  toggleVisibility?: (catId: number) => void;
  hiddenCatIds?: Set<number>;
  showHidden?: boolean;
  // Inline editing
  activeEditKey: string | null;
  inlineValue: string;
  onInlineStart: (key: string, currentValue: number, initialStr?: string) => void;
  onInlineChange: (value: string) => void;
  onInlineSave: (target: PlanEditTarget) => void;
  onInlineCancel: () => void;
  onTabNav: (dir: "next" | "prev", fromKey: string, savedTarget: PlanEditTarget) => void;
  /** Бюджет по половинам: строки разделов (суммы групп) и окно разбивки. */
  halves?: {
    rows: { INCOME: BudgetRow[]; EXPENSE: BudgetRow[] };
    openSplit: (target: HalvesSplitTarget) => void;
  };
}

export interface DragHandlers {
  onDragStart: (e: React.DragEvent, catId: number, parentId: number | null) => void;
  onDragOver: (e: React.DragEvent, catId: number, parentId: number | null) => void;
  onDragLeave: (e: React.DragEvent) => void;
  onDragEnd: (e: React.DragEvent) => void;
  dragOver: { id: number; pos: "before" | "after" | "invalid" | "end" } | null;
}

// ── Inline cell input ────────────────────────────────────────────────────────

export function InlineCellInput({
  value,
  onChange,
  onSave,
  onCancel,
  onTabNext,
  onTabPrev,
}: {
  value: string;
  onChange: (v: string) => void;
  onSave: () => void;
  onCancel: () => void;
  onTabNext?: () => void;
  onTabPrev?: () => void;
}) {
  const cancelledRef = React.useRef(false);
  const tabbedRef = React.useRef(false);
  return (
    <input
      autoFocus
      type="text"
      inputMode="decimal"
      value={value}
      onChange={(e) => onChange(e.target.value.replace(/[^0-9.,\-]/g, ""))}
      onKeyDown={(e) => {
        if (e.key === "Enter") (e.target as HTMLInputElement).blur();
        if (e.key === "Escape") { cancelledRef.current = true; (e.target as HTMLInputElement).blur(); }
        if (e.key === "Tab") {
          e.preventDefault();
          tabbedRef.current = true;
          (e.target as HTMLInputElement).blur();
          if (e.shiftKey) onTabPrev?.();
          else onTabNext?.();
        }
      }}
      onBlur={() => {
        if (cancelledRef.current) { cancelledRef.current = false; onCancel(); return; }
        if (tabbedRef.current) { tabbedRef.current = false; return; }
        onSave();
      }}
      className="w-full min-w-[40px] text-right bg-transparent outline-none tabular-nums text-[12px] px-2 py-1.5"
      style={{ color: "var(--app-accent-ink)" }}
    />
  );
}

// Точка «плановая операция без суммы»: по статье движение ожидается, сумма пока не задана
export function PlanDot() {
  return (
    <span
      title="Плановая операция без суммы — движение ожидается, сумма пока не задана"
      aria-label="плановая операция без суммы"
      style={{ color: "var(--app-accent)", fontSize: 16, lineHeight: 1, fontWeight: 700 }}
    >
      •
    </span>
  );
}

/** Сколько месяцев берём в среднее. Текущий не в счёт — он не закончился. */
export const AVG_MONTHS = 3;

/**
 * Подпись «сколько уходило в среднем» — чтобы было с чем сверить план.
 * Пусто, если по статье за эти месяцы не было ничего: нуль в подсказке
 * ничего не сообщает, только шумит.
 */
export function avgHint(avgFact?: number, monthsUsed?: number): string | null {
  const avg = Math.round(avgFact ?? 0);
  if (avg <= 0) return null;
  const used = monthsUsed ?? 0;
  const base = `В среднем ${fmt(avg)} ₽/мес за ${AVG_MONTHS} мес`;
  // Статья, по которой тратили раз в три месяца, без этой оговорки
  // читалась бы как «обычно столько и уходит».
  return used > 0 && used < AVG_MONTHS
    ? `${base} (траты были в ${used} из ${AVG_MONTHS})`
    : base;
}

type SectionKind = "pos" | "neg" | "warn" | "save" | "plain";

function sectionKind(label: string): SectionKind {
  const l = label.toLowerCase();
  // Долги раньше были одним блоком, и по строке нельзя было понять, это
  // я должен или мне должны. Теперь их два, и цвет говорит направление.
  if (l.includes("возвращение долг")) return "pos";
  if (l.includes("долг")) return "neg";
  if (l.includes("доход")) return "pos";
  if (l.includes("расход")) return "neg";
  if (l.includes("отложен") || l.includes("взять")) return "warn";
  if (l.includes("накоплен") || l.includes("цел")) return "save";
  return "plain";
}

// Подложка раздела. Тема может задать свою через --bgt-sec-*: в Emerald
// полупрозрачные красный и янтарный поверх зелёного фона давали грязные
// коричневый и оливковый, там подложка ровная, а цвет — в кромке слева.
const SECTION_TINT: Record<SectionKind, string> = {
  pos:   "var(--bgt-sec-pos, color-mix(in srgb, var(--c-success-ink) 9%, var(--bgt-section-bg)))",
  neg:   "var(--bgt-sec-neg, color-mix(in srgb, var(--c-danger-ink) 7%, var(--bgt-section-bg)))",
  warn:  "var(--bgt-sec-warn, color-mix(in srgb, var(--c-warning-ink) 9%, var(--bgt-section-bg)))",
  save:  "var(--bgt-sec-save, color-mix(in srgb, var(--app-accent) 10%, var(--bgt-section-bg)))",
  plain: "var(--bgt-section-bg)",
};

export function sectionTint(label: string): string {
  return SECTION_TINT[sectionKind(label)];
}

/** Цветная кромка слева у заголовка раздела (inset-тень). По умолчанию её
 *  нет — тема включает её переменными --bgt-sec-edge-*. */
export function sectionEdge(label: string): string {
  const k = sectionKind(label);
  if (k === "plain") return "none";
  return `inset 3px 0 0 var(--bgt-sec-edge-${k}, transparent)`;
}

const SHORT_MONTHS = ["Янв", "Фев", "Мар", "Апр", "Май", "Июн", "Июл", "Авг", "Сен", "Окт", "Ноя", "Дек"];

/** Подпись месяца в матрице: «Дек '26». Раньше к подписи бэкенда, где год
 *  уже есть («Дек 26»), при диапазоне через Новый год дописывался ещё один —
 *  выходило «Дек 26 '26». */
export function periodShortLabel(p: BudgetPeriod): string {
  const m = SHORT_MONTHS[p.month - 1];
  if (!m) return p.short_label;
  return `${m} '${String(p.year).slice(2)}`;
}

export function sectionEmoji(label: string): string {
  const l = label.toLowerCase();
  if (l.includes("возвращение долг")) return "🤝";
  if (l.includes("долг")) return "🧾";
  if (l.includes("доход")) return "💰";
  if (l.includes("расход")) return "💸";
  if (l.includes("отложен") || l.includes("взять")) return "🏧";
  if (l.includes("накоплен") || l.includes("цел")) return "🐷";
  return "📊";
}
