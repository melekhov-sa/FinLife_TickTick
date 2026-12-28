"use client";

import React, { useState, useRef, useCallback } from "react";
import { useQuery, useQueryClient, useMutation } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, ChevronDown, ChevronRight as ChevronRightSm, ChevronsDownUp, ChevronsUpDown, ArrowDown, GripVertical, EyeOff, Eye, Pencil, PiggyBank, Clock3, Columns2 } from "lucide-react";
import { clsx } from "clsx";
import Link from "next/link";
import { PageHeader } from "@/components/primitives/PageHeader";
import { getCategoryEmoji } from "@/lib/categoryEmoji";
import { api } from "@/lib/api";
import type { BudgetMatrix, BudgetCell, BudgetCategoryCell, BudgetRow, BudgetGoalRow, BudgetDebtRow, BudgetPeriod, BudgetSectionTotals } from "@/types/api";

/** Итоги раздела. У долгов среднего нет намеренно — поля может не быть. */
type SectionTotals = Pick<BudgetSectionTotals, "cells" | "total"> & { avg_total?: number | null };

const EMPTY_CATEGORY_CELL: BudgetCategoryCell = {
  plan: 0, fact: 0, deviation: 0, plan_manual: 0, plan_planned: 0,
  note: "", plan_unknown: false, is_computed: false, plan_part1: null,
  plan_part1_auto: false,
};
import { Checkbox } from "@/components/primitives/Checkbox";
import { Skeleton } from "@/components/primitives/Skeleton";
import { Tooltip } from "@/components/primitives/Tooltip";
import { useKeyboardInset } from "@/lib/useKeyboardInset";
import { PeriodPicker } from "@/components/budget/PeriodPicker";
import { GoalSavingPlanSheet } from "@/components/goals/GoalSavingPlanSheet";
import { GoalPlanCellSheet, type GoalPlanCellTarget } from "@/components/budget/GoalPlanCellSheet";
import { OtherPlanSheet, type OtherPlanTarget } from "@/components/budget/OtherPlanSheet";
import {
  fmt, fmtSigned, getPeriodKind, periodColCount, sectionTint, sectionEdge, sectionEmoji,
  periodShortLabel,
  InlineCellInput, PlanDot, setSingleMonthAsCurrent, avgHint, AVG_MONTHS,
  setHalvesTarget, isOpenKind, baseKind,
  type PlanEditTarget, type EditingProps,
  type FactDetailTarget, type HalvesSplitTarget,
} from "@/components/budget/matrixShared";
import {
  HalvesFreeRows, HalvesMonthTd, HalvesPartCells, MobileHalvesLine, MobileHalvesSummary,
  MobileUnsplitLine, PART_EDGE,
} from "@/components/budget/matrixHalves";
import { HalvesSplitSheet } from "@/components/budget/HalvesSplitSheet";
import { halvesSummary, halvesTargetIndex, inheritedRule, rowPartSums, splitCell, type HalfRule, type PartSums } from "@/lib/budgetHalves";
import type { Schemas } from "@/types/contract";
import { CellPlannedOps, CellPlannedOpsSheet, plannedTotal, useCellPlannedOps } from "@/components/budget/CellPlannedOps";
import { categoryRemainders, cellRemainder, hideCollapsedChildren, isFactAlarming, isPlanBelowUsual, monthState, type FactKind } from "@/lib/budgetMatrix";


// ── Plan Edit Modal ──────────────────────────────────────────────────────────

// ── Размер шрифта матрицы ─────────────────────────────────────────────────────
// Один множитель на весь экран: им растут и размеры текста, и ширины колонок,
// чтобы крупные цифры не упирались в края. Выбор хранится на устройстве —
// на телефоне и на ПК удобен разный.
type Density = "compact" | "normal" | "large";
const DENSITIES: Density[] = ["compact", "normal", "large"];
const DENSITY_SCALE: Record<Density, number> = { compact: 1, normal: 13 / 12, large: 5 / 4 };
const DENSITY_LABEL: Record<Density, string> = { compact: "Компактно", normal: "Обычно", large: "Крупно" };
const DENSITY_KEY = "bgt_density";
const COLLAPSED_KEY = "bgt_collapsed_groups";
const HALVES_KEY = "bgt_halves";
/** Колонка П/Ф на телефоне. */
const MOBILE_COL = "calc(60px * var(--bgt-scale, 1))";
/** Размеры текста этой страницы (классы text-[Npx]) — внутри .bgt-scale растут с множителем. */
const SCALED_TEXT_PX = [9, 10, 10.5, 11, 12, 12.5, 13, 14, 15];
const DENSITY_CSS = SCALED_TEXT_PX.map((px) => {
  const cls = `text-\\[${px}px\\]`.replace(".", "\\.");
  return `.bgt-scale .${cls} { font-size: calc(${px}px * var(--bgt-scale, 1)); }`;
}).join("\n");

function readDensity(): Density {
  try {
    const d = localStorage.getItem(DENSITY_KEY);
    return d === "compact" || d === "large" ? d : "normal";
  } catch {
    return "normal";
  }
}

function PlanEditModal({
  target,
  onSave,
  onClose,
}: {
  target: PlanEditTarget;
  onSave: (amount: string, note: string, copyForward: boolean, forwardMonths: number) => Promise<void>;
  onClose: () => void;
}) {
  const { inset: kbInset } = useKeyboardInset();
  const [amount, setAmount] = useState(target.currentAmount ? String(Math.round(target.currentAmount)) : "");
  const [note, setNote] = useState(target.currentNote);
  const [copyForward, setCopyForward] = useState(false);
  const [copyN, setCopyN] = useState(false);
  const [copyCount, setCopyCount] = useState("3");
  const [saving, setSaving] = useState(false);
  const overlayRef = useRef<HTMLDivElement>(null);

  const remainingMonths = 12 - target.month;
  const forwardMonths = copyN ? Math.max(0, Math.min(36, parseInt(copyCount) || 0)) : 0;

  // ── Оценка точности плана прямо в окне (для расходной статьи) ──────────────
  const vqc = useQueryClient();
  // Плановые операции клетки списком (каждую можно открыть и поправить);
  // пока список грузится — сумма из матрицы.
  const { data: cellOps } = useCellPlannedOps(target);
  const plannedSum = cellOps ? plannedTotal(cellOps) : (target.plannedAmount ?? 0);
  const nowD = new Date();
  const totalPlan = target.currentAmount + plannedSum;
  const fact = target.factAmount ?? 0;
  const isCurrentMonth = target.year === nowD.getFullYear() && target.month === nowD.getMonth() + 1;
  const isFutureMonth = target.year > nowD.getFullYear() || (target.year === nowD.getFullYear() && target.month > nowD.getMonth() + 1);
  const isClosedMonth = !isCurrentMonth && !isFutureMonth;
  const showAccuracy = target.kind === "EXPENSE" && !target.goalId && totalPlan > 0;
  const CORRIDOR = 0.15;
  const under = fact < totalPlan * (1 - CORRIDOR);
  const over = fact > totalPlan * (1 + CORRIDOR);
  const inCorridor = !under && !over;

  const { data: verdictData } = useQuery<{ verdict: "FIT" | "MISS" | null }>({
    queryKey: ["plan-verdict", target.year, target.month, target.categoryId],
    queryFn: () => api.get(`/api/v2/plan-accuracy/verdict?year=${target.year}&month=${target.month}&category_id=${target.categoryId}`),
    enabled: showAccuracy && isClosedMonth && under,
  });
  const verdict = verdictData?.verdict ?? null;
  const verdictMut = useMutation({
    mutationFn: (v: "FIT" | "MISS" | null) =>
      api.post("/api/v2/plan-accuracy/verdict", { year: target.year, month: target.month, category_id: target.categoryId, verdict: v }),
    onSuccess: () => {
      vqc.invalidateQueries({ queryKey: ["plan-verdict", target.year, target.month, target.categoryId] });
      vqc.invalidateQueries({ queryKey: ["analytics", "budget-stats"] });
    },
  });

  // ── Закрытие статьи/цели на период ────────────────────────────────────────
  const closureType = target.goalId
    ? (target.goalPlanType === "withdrawal" ? "withdrawal" : "goal")
    : "category";
  const closureId = target.goalId ?? target.categoryId;
  const showClose = !isFutureMonth && (totalPlan > 0 || fact > 0);
  const { data: closureData } = useQuery<{ closed: boolean }>({
    queryKey: ["budget-closure", closureType, closureId, target.year, target.month],
    queryFn: async () => {
      const all = await api.get<Schemas["BudgetClosureOut"][]>("/api/v2/budget/closures");
      return { closed: all.some((c) => c.entity_type === closureType && c.entity_id === closureId && c.year === target.year && c.month === target.month) };
    },
    enabled: showClose,
  });
  const isClosed = !!closureData?.closed;
  const closureMut = useMutation({
    mutationFn: (closed: boolean) =>
      api.post("/api/v2/budget/closures/toggle", { entity_type: closureType, entity_id: closureId, year: target.year, month: target.month, closed }),
    onSuccess: () => {
      vqc.invalidateQueries({ queryKey: ["budget-closure"] });
      vqc.invalidateQueries({ queryKey: ["budget-closures"] });
      vqc.invalidateQueries({ queryKey: ["budget-matrix"] });
      vqc.invalidateQueries({ queryKey: ["analytics", "budget-stats"] });
    },
  });

  // ── Подсказка плана: типичная сумма по истории (вес по похожести) ──────────
  const { data: suggestData } = useQuery<Schemas["PlanSuggestionOut"]>({
    queryKey: ["plan-suggestion", target.categoryId, target.kind],
    queryFn: () => api.get(`/api/v2/budget/plan-suggestion?category_id=${target.categoryId}&kind=${target.kind}`),
    enabled: !target.goalId && (target.kind === "EXPENSE" || target.kind === "INCOME"),
    staleTime: 5 * 60_000,
  });
  const suggestion = suggestData?.suggestion ?? null;
  function applySuggestion() {
    if (suggestion == null) return;
    // ставим ручную строку так, чтобы итог плана ≈ подсказке (минус плановые операции)
    const manual = Math.max(0, suggestion - plannedSum);
    setAmount(String(manual));
  }

  async function handleSave() {
    setSaving(true);
    try {
      await onSave(amount, note, copyForward, forwardMonths);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div
      ref={overlayRef}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm"
      style={{ paddingBottom: kbInset }}
      onClick={(e) => { if (e.target === overlayRef.current) onClose(); }}
    >
      <div className="w-full max-w-sm mx-4 bg-white dark:bg-[#1a1d23] border border-slate-200 dark:border-white/[0.09] rounded-2xl shadow-2xl p-5 max-h-[calc(100dvh-48px)] overflow-y-auto overscroll-contain">
        <h3 className="text-[14px] font-semibold mb-0.5" style={{ color: "var(--t-primary)" }}>
          {target.categoryTitle}
        </h3>
        <p className="text-[12px] mb-4" style={{ color: "var(--t-faint)" }}>
          План на {target.periodLabel}
        </p>

        {cellOps && cellOps.length > 0 ? (
          <CellPlannedOps items={cellOps} categoryTitle={target.categoryTitle} />
        ) : plannedSum > 0 && (
          <div
            className="rounded-xl px-3 py-2.5 mb-3 flex items-center justify-between"
            style={{ background: "var(--app-accent-weak)", border: "1px solid var(--app-border)" }}
          >
            <span className="text-[12px]" style={{ color: "var(--t-secondary)" }}>
              Плановые операции
            </span>
            <span className="text-[13px] font-bold tabular-nums" style={{ color: "var(--t-primary)" }}>
              {fmt(plannedSum)} ₽
            </span>
          </div>
        )}

        <label className="block text-[11px] font-medium uppercase tracking-wider mb-1" style={{ color: "var(--t-faint)" }}>
          {plannedSum > 0 ? "Ручной план (сверх операций)" : "Сумма"}
        </label>
        <input
          type="text"
          inputMode="decimal"
          autoFocus
          value={amount}
          onChange={(e) => setAmount(e.target.value.replace(/[^0-9.,\-]/g, ""))}
          onKeyDown={(e) => { if (e.key === "Enter") handleSave(); }}
          placeholder="0"
          className="w-full px-3 h-10 text-base rounded-xl focus:outline-none focus:ring-2 focus:ring-[var(--app-accent)] transition-colors tabular-nums"
          style={{ background: "var(--app-card-bg)", border: "1px solid var(--app-border)", color: "var(--t-primary)" }}
        />
        {plannedSum > 0 && (
          <p className="text-[11px] mt-1.5 tabular-nums" style={{ color: "var(--t-faint)" }}>
            Итог план месяца: {fmt(plannedSum + (parseFloat(amount.replace(",", ".")) || 0))} ₽
            {" "}(операции + ручной план). Если статья закрывается операциями целиком — оставь 0.
          </p>
        )}
        {suggestion != null && suggestion > 0 && (
          <button
            type="button"
            onClick={applySuggestion}
            className="mt-1.5 inline-flex items-center gap-1 text-[11px] font-medium px-2 py-1 rounded-md transition-colors"
            style={{ background: "var(--app-accent-weak)", color: "var(--app-accent)" }}
            title={`Типичная сумма за ${suggestData?.months ?? 0} мес (устойчиво к разовым скачкам)`}
          >
            Обычно ~{fmt(suggestion)} ₽ · поставить
          </button>
        )}

        {/* Оценка точности плана */}
        {showAccuracy && (
          <div className="mt-3 rounded-xl p-3" style={{ background: "var(--app-sidebar-bg)", border: "1px solid var(--app-border)" }}>
            <p className="text-[11px] font-semibold uppercase tracking-wider mb-1.5" style={{ color: "var(--t-faint)" }}>
              Точность плана
            </p>
            {isCurrentMonth ? (
              <p className="text-[12px]" style={{ color: "var(--t-muted)" }}>
                ⏳ Рассчитывается — итог 1-го числа следующего месяца.
              </p>
            ) : isFutureMonth ? (
              <p className="text-[12px]" style={{ color: "var(--t-faint)" }}>
                Будущий месяц — оценим, когда закроется.
              </p>
            ) : inCorridor ? (
              <p className="text-[12px] font-medium" style={{ color: "var(--c-success-ink)" }}>
                ✓ В коридоре ±15% — точно ({fmt(fact)} из {fmt(Math.round(totalPlan))} ₽)
              </p>
            ) : over ? (
              <p className="text-[12px] font-medium" style={{ color: "var(--c-danger-ink)" }}>
                Перерасход (+{Math.round((fact - totalPlan) / totalPlan * 100)}%) — мимо плана.
              </p>
            ) : isClosed && verdict !== "MISS" ? (
              <p className="text-[12px] font-medium" style={{ color: "var(--c-success-ink)" }}>
                ✓ Закрыто → зачтётся как «вписался» ({fmt(fact)} из {fmt(Math.round(totalPlan))} ₽)
              </p>
            ) : (
              <>
                <p className="text-[12px] mb-2" style={{ color: "var(--t-muted)" }}>
                  Недорасход ({Math.round((fact - totalPlan) / totalPlan * 100)}%): {fmt(fact)} из {fmt(Math.round(totalPlan))} ₽. Как оценишь?
                </p>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => verdictMut.mutate(verdict === "FIT" ? null : "FIT")}
                    className="flex-1 h-9 rounded-lg text-[12.5px] font-semibold transition-all active:scale-[0.97]"
                    style={verdict === "FIT" ? { background: "var(--c-success-ink)", color: "#fff" } : { background: "var(--c-success-bg)", color: "var(--c-success-ink)" }}
                  >
                    ✓ Вписался
                  </button>
                  <button
                    type="button"
                    onClick={() => verdictMut.mutate(verdict === "MISS" ? null : "MISS")}
                    className="flex-1 h-9 rounded-lg text-[12.5px] font-semibold transition-all active:scale-[0.97]"
                    style={verdict === "MISS" ? { background: "var(--c-danger-ink)", color: "#fff" } : { background: "var(--c-danger-bg)", color: "var(--c-danger-ink)" }}
                  >
                    ✗ Не вписался
                  </button>
                </div>
              </>
            )}
          </div>
        )}

        {/* Закрыть статью/цель на этот месяц */}
        {showClose && (
          <button
            type="button"
            onClick={() => closureMut.mutate(!isClosed)}
            className="mt-3 w-full flex items-center justify-between rounded-xl px-3 py-2.5 transition-colors"
            style={{
              background: isClosed ? "var(--c-success-bg)" : "var(--app-sidebar-bg)",
              border: `1px solid ${isClosed ? "var(--c-success-ink)" : "var(--app-border)"}`,
            }}
          >
            <span className="text-[13px] font-medium text-left" style={{ color: isClosed ? "var(--c-success-ink)" : "var(--t-primary)" }}>
              {isClosed ? "✓ Закрыто на этот месяц" : "Закрыть на этот месяц"}
              <span className="block text-[11px] font-normal" style={{ color: "var(--t-faint)" }}>
                {isClosed ? "остаток не ждём, из прогноза убран" : "больше сюда не потрачу — убрать остаток"}
              </span>
            </span>
            <span
              className="w-10 h-6 rounded-full relative shrink-0 transition-colors"
              style={{ background: isClosed ? "var(--c-success-ink)" : "var(--app-border)" }}
            >
              <span
                className="absolute top-0.5 w-5 h-5 rounded-full bg-white transition-all"
                style={{ left: isClosed ? "18px" : "2px" }}
              />
            </span>
          </button>
        )}

        <label className="block text-[11px] font-medium uppercase tracking-wider mb-1 mt-3" style={{ color: "var(--t-faint)" }}>
          Комментарий
        </label>
        <textarea
          value={note}
          onChange={(e) => setNote(e.target.value)}
          placeholder="Необязательно"
          rows={2}
          className="w-full px-3 py-2 text-sm rounded-xl focus:outline-none focus:ring-2 focus:ring-[var(--app-accent)] transition-colors resize-none"
          style={{ background: "var(--app-card-bg)", border: "1px solid var(--app-border)", color: "var(--t-primary)" }}
        />

        <div className="mt-3 py-1.5 space-y-2">
          {remainingMonths > 0 && (
            <Checkbox
              checked={copyForward}
              onChange={(e) => { setCopyForward(e.target.checked); if (e.target.checked) setCopyN(false); }}
              label={
                <span className="text-[13px]" style={{ color: "var(--t-secondary)" }}>
                  Копировать до конца года
                  <span className="ml-1 text-[11px]" style={{ color: "var(--t-faint)" }}>
                    (+{remainingMonths} мес.)
                  </span>
                </span>
              }
            />
          )}
          <div className="flex items-center gap-2">
            <Checkbox
              checked={copyN}
              onChange={(e) => { setCopyN(e.target.checked); if (e.target.checked) setCopyForward(false); }}
              label={
                <span className="text-[13px]" style={{ color: "var(--t-secondary)" }}>
                  Копировать на
                </span>
              }
            />
            <input
              type="text"
              inputMode="numeric"
              value={copyCount}
              onChange={(e) => { setCopyCount(e.target.value.replace(/[^0-9]/g, "")); }}
              onFocus={() => { setCopyN(true); setCopyForward(false); }}
              className="w-14 px-2 h-8 text-[13px] text-center rounded-lg focus:outline-none focus:ring-2 focus:ring-[var(--app-accent)] tabular-nums"
              style={{ background: "var(--app-card-bg)", border: "1px solid var(--app-border)", color: "var(--t-primary)" }}
            />
            <span className="text-[13px]" style={{ color: "var(--t-secondary)" }}>мес. вперёд</span>
          </div>
          {copyN && forwardMonths > 0 && (
            <p className="text-[11px]" style={{ color: "var(--t-faint)" }}>
              Сумма запишется в {forwardMonths + 1} мес.: с текущего по{" "}
              {(() => {
                const d = new Date(target.year, target.month - 1 + forwardMonths, 1);
                return d.toLocaleDateString("ru-RU", { month: "long", year: "numeric" });
              })()}
              {target.year + Math.floor((target.month - 1 + forwardMonths) / 12) > target.year ? " (с переходом через год)" : ""}
            </p>
          )}
        </div>

        <div className="flex gap-2 mt-4">
          <button
            onClick={handleSave}
            disabled={saving}
            className="flex-1 py-2.5 text-sm font-medium rounded-xl bg-[var(--app-accent)] hover:brightness-110 text-[#fff] disabled:opacity-50 transition-colors"
          >
            {saving ? "Сохраняем…" : "Сохранить"}
          </button>
          <button
            onClick={onClose}
            className="px-4 py-2.5 text-sm font-medium rounded-xl transition-colors"
            style={{ border: "1px solid var(--app-border)", color: "var(--t-muted)", background: "var(--app-card-bg)" }}
          >
            Отмена
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Fact Detail Modal ────────────────────────────────────────────────────────



function FactDetailModal({ target, onClose }: { target: FactDetailTarget; onClose: () => void }) {
  const { inset: kbInset } = useKeyboardInset();
  const overlayRef = useRef<HTMLDivElement>(null);
  const { data, isPending } = useQuery<Schemas["TransactionsPage"]>({
    queryKey: ["budget-fact-detail", target.categoryId, target.dateFrom, target.dateTo, target.kind, target.excludeCategoryIds?.join(",")],
    queryFn: () => {
      const excl = target.excludeCategoryIds;
      const filterParam = excl && excl.length > 0
        ? `exclude_category_ids=${excl.join(",")}`
        : `category_id=${target.categoryId}`;
      return api.get(`/api/v2/transactions?${filterParam}&operation_type=${target.kind}&date_from=${target.dateFrom}&date_to=${target.dateTo}&budget_dates=true&per_page=100`);
    },
    staleTime: 30_000,
  });

  const items = data?.items ?? [];

  return (
    <div
      ref={overlayRef}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm"
      style={{ paddingBottom: kbInset }}
      onClick={(e) => { if (e.target === overlayRef.current) onClose(); }}
    >
      <div className="w-full max-w-md mx-4 bg-white dark:bg-[#1a1d23] border border-slate-200 dark:border-white/[0.09] rounded-2xl shadow-2xl flex flex-col" style={{ maxHeight: "80vh" }}>
        {/* Header */}
        <div className="p-5 pb-3 border-b border-slate-200 dark:border-white/[0.06] shrink-0">
          <h3 className="text-[15px] font-semibold" style={{ color: "var(--t-primary)" }}>
            {target.categoryTitle}
          </h3>
          <p className="text-[12px] mt-0.5" style={{ color: "var(--t-faint)" }}>
            Факт за {target.periodLabel} · {fmt(target.factAmount)} ₽
          </p>
        </div>

        {/* List */}
        <div className="flex-1 overflow-y-auto px-5 pb-4">
          {isPending && (
            <div className="space-y-2">
              {[...Array(6)].map((_, i) => (
                <Skeleton key={i} variant="rect" className="h-10 rounded-xl" />
              ))}
            </div>
          )}
          {!isPending && items.length === 0 && (
            <p className="text-[13px] py-8 text-center" style={{ color: "var(--t-faint)" }}>Нет операций за этот период</p>
          )}
          {items.map((tx) => (
            <div key={tx.transaction_id} className="flex items-center justify-between py-2.5 border-b border-slate-100 dark:border-white/[0.05] last:border-0">
              <div className="min-w-0 flex-1">
                <p className="text-[13px] font-medium truncate" style={{ color: "var(--t-primary)" }}>
                  {tx.description || "Без описания"}
                </p>
                <p className="text-[11px] mt-0.5" style={{ color: "var(--t-faint)" }}>
                  {new Date(tx.occurred_at).toLocaleDateString("ru-RU")}
                </p>
              </div>
              <span className={clsx("text-[14px] font-semibold tabular-nums shrink-0 ml-3",
                target.kind === "INCOME" ? "text-emerald-600" : "text-red-600"
              )}>
                {target.kind === "INCOME" ? "+" : "−"}{parseFloat(tx.amount).toLocaleString("ru-RU")} ₽
              </span>
            </div>
          ))}
        </div>

        {/* Footer */}
        <div className="p-4 pt-3 border-t border-slate-200 dark:border-white/[0.06] shrink-0 flex items-center justify-between">
          <span className="text-[13px] font-semibold" style={{ color: "var(--t-primary)" }}>
            Итого: {fmt(target.factAmount)} ₽ ({items.length} оп.)
          </span>
          <button
            onClick={onClose}
            className="px-4 py-2 text-sm font-medium rounded-xl border border-slate-200 dark:border-white/[0.08] text-slate-600 dark:text-white/60 hover:bg-slate-50 dark:hover:bg-white/[0.08] transition-colors"
          >
            Закрыть
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Cell rendering ────────────────────────────────────────────────────────────

/** План расхода в текущем или будущем месяце заметно ниже того, что обычно уходит. */
/**
 * Настройки «часть месяца» для окна разбивки: своя у статьи и группы. Группу
 * берём из строк раздела — если своя задана, сервер отдаёт только её.
 */
function halfRules(row: BudgetRow, rows: BudgetRow[] | undefined): { halfOwn: HalfRule | null; halfInherited: HalfRule | null } {
  const own = row.half_default ?? null;
  const parent = row.parent_id != null ? rows?.find((r) => r.category_id === row.parent_id) : undefined;
  return {
    halfOwn: own,
    halfInherited: inheritedRule(own, row.half_default_effective ?? null) ?? parent?.half_default ?? null,
  };
}

function planBelowUsual(row: BudgetRow, cell: { plan: number }, period: BudgetPeriod | undefined): boolean {
  return row.kind === "EXPENSE" && !!period && monthState(period) !== "over"
    && isPlanBelowUsual(cell.plan, row.avg_fact, row.avg_months_used, AVG_MONTHS);
}

function belowUsualText(row: BudgetRow): string {
  return `План ниже обычного: в среднем уходит ${fmt(Math.round(row.avg_fact ?? 0))} ₽/мес`;
}

/** Стрелка вниз у суммы плана. Цвет предупреждения — не красный: это подсказка, не ошибка. */
function BelowUsualMark() {
  return <ArrowDown size={9} strokeWidth={2.5} className="inline-block mr-0.5 align-[-1px]" style={{ color: "var(--c-warning-ink)" }} aria-hidden />;
}

// Non-editable plan <td> (used in totals, goal rows, result row)

function PlanTd({ cell, isMuted, extraStyle, totalCol }: { cell: BudgetCell; isMuted?: boolean; extraStyle?: React.CSSProperties; totalCol?: boolean }) {
  const hasFact = cell.fact !== 0;
  const hasPlan = cell.plan !== 0;
  const cls = clsx("tabular-nums text-right px-2 py-1.5 text-[12px]", totalCol && "bgt-tc-plan");
  if (!hasPlan && !hasFact) {
    return <td className={cls} style={{ color: "var(--bgt-dash)", ...extraStyle }}>—</td>;
  }
  return (
    <td className={cls} style={{ color: isMuted ? "var(--t-secondary)" : "var(--t-primary)", ...extraStyle }}>
      {hasPlan ? fmt(cell.plan) : "—"}
    </td>
  );
}

// Editable plan <td> — click = inline edit, Shift+click = modal (copy-forward)
function EditablePlanTd({
  cell,
  period,
  row,
  editing,
  emphasize,
  extraStyle,
  blank,
}: {
  cell: BudgetCategoryCell;
  period: BudgetPeriod;
  row: BudgetRow;
  editing: EditingProps;
  /** Топ-10 расходов периода: сумма плана жирнее и темнее. */
  emphasize?: boolean;
  extraStyle?: React.CSSProperties;
  /** Месяц ещё не наступил: пустая клетка — пустая, без прочерка. */
  blank?: boolean;
}) {
  const canEdit = period.has_manual_plan && !!row.category_id && !row.is_group;
  const key = `cat:${row.category_id}:${row.kind}:${period.year}:${period.month}`;
  const isEditing = editing.activeEditKey === key;
  const hasFact = cell.fact !== 0;
  const hasPlan = cell.plan !== 0;
  const hasNote = !!cell.note;
  const belowUsual = planBelowUsual(row, cell, period);

  const target: PlanEditTarget = {
    categoryId: row.category_id!,
    kind: row.kind,
    year: period.year,
    month: period.month,
    periodLabel: period.label,
    categoryTitle: row.title,
    currentAmount: cell.plan_manual,
    plannedAmount: cell.plan_planned,
    factAmount: cell.fact,
    rangeStart: period.range_start,
    rangeEnd: period.range_end,
    currentNote: cell.note ?? "",
  };

  if (isEditing) {
    return (
      <td className="tabular-nums p-0 text-[12px]" style={{ background: "var(--app-accent-weak)", ...extraStyle }}>
        <InlineCellInput
          value={editing.inlineValue}
          onChange={editing.onInlineChange}
          onSave={() => editing.onInlineSave(target)}
          onCancel={editing.onInlineCancel}
          onTabNext={() => { editing.onInlineSave(target); editing.onTabNav("next", key, target); }}
          onTabPrev={() => { editing.onInlineSave(target); editing.onTabNav("prev", key, target); }}
        />
      </td>
    );
  }

  if (!hasPlan && !hasFact && !canEdit) {
    return <td className="tabular-nums text-right px-2 py-1.5 text-[12px]" style={{ color: "var(--bgt-dash)", ...extraStyle }}>{cell.plan_unknown ? <PlanDot /> : blank ? null : "—"}</td>;
  }

  // У группы ручного плана нет, но плановые операции её и подстатей можно открыть.
  const opensOps = !canEdit && !!row.is_group && !!row.category_id && cell.plan_planned !== 0 && !!editing.openPlannedOps;

  return (
    <td
      className={clsx("tabular-nums text-right px-2 py-1.5 text-[12px] relative group outline-none", (canEdit || opensOps) && "cursor-pointer")}
      tabIndex={canEdit || opensOps ? 0 : undefined}
      style={{ color: "var(--t-primary)", fontWeight: emphasize ? 700 : undefined, ...extraStyle }}
      // Инлайн правит ручную строку; плановые операции добавляются сверху.
      // Клик — по всей клетке: у пустой клетки будущего месяца нет текста, в который целиться.
      onClick={canEdit ? () => editing.onInlineStart(key, cell.plan_manual) : opensOps ? () => editing.openPlannedOps!(target) : undefined}
      onKeyDown={opensOps ? (e) => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); editing.openPlannedOps!(target); }
      } : canEdit ? (e) => {
        if (/^[0-9]$/.test(e.key)) { e.preventDefault(); editing.onInlineStart(key, 0, e.key); }
        else if (e.key === "Enter" || e.key === " ") { e.preventDefault(); editing.onInlineStart(key, cell.plan_manual); }
        else if (e.key === "n") { e.preventDefault(); editing.openPlanEdit(target); }
      } : undefined}
    >
      {canEdit && (
        <button
          type="button"
          className="absolute left-0.5 top-1/2 -translate-y-1/2 opacity-0 group-hover:opacity-100 transition-opacity hover:text-[var(--app-accent)]"
          style={{ color: "var(--t-faint)", padding: 2 }}
          title="Изменить с комментарием"
          onClick={(e) => { e.stopPropagation(); editing.openPlanEdit(target); }}
        >
          <Pencil size={9} />
        </button>
      )}
      <span
        className={clsx(
          (canEdit || opensOps) && "group-hover:text-[var(--app-accent)] transition-colors",
          hasNote && "border-b border-dotted border-amber-400/60"
        )}
        title={[
          belowUsual ? belowUsualText(row) : null,
          cell.plan_planned > 0
            ? `план. операции ${fmt(cell.plan_planned)}${cell.plan_manual > 0 ? ` + ручной ${fmt(cell.plan_manual)}` : ""}${cell.note ? ` · 📝 ${cell.note}` : ""}`
            : cell.note ? `📝 ${cell.note}` : (canEdit ? "Клик — изменить · N — с комментарием" : null),
          opensOps ? "нажмите — список" : null,
        ].filter(Boolean).join(" · ") || undefined}
      >
        {belowUsual && <BelowUsualMark />}
        {hasPlan ? fmt(cell.plan) : cell.plan_unknown ? <PlanDot /> : canEdit
          ? <span className={blank ? "opacity-0 group-hover:opacity-30" : "opacity-30"}>—</span>
          : (blank ? null : "—")}
        {hasNote && (
          <span
            className="text-[9px] text-amber-400 ml-0.5 align-super font-bold drop-shadow-[0_0_3px_rgba(251,191,36,0.6)] cursor-pointer"
            title={`📝 ${cell.note} — нажмите чтобы изменить`}
            onClick={(e) => { e.stopPropagation(); editing.openPlanEdit(target); }}
          >●</span>
        )}
      </span>
    </td>
  );
}

function FactCell({
  cell,
  kind,
  monthOver,
  blank,
  isBold,
  onClick,
  extraStyle,
  totalCol,
}: {
  cell: BudgetCell;
  kind: FactKind;
  /** Месяц (для колонки итога — весь период) закончился: только тогда «доход меньше плана» — красный. */
  monthOver?: boolean;
  /** Месяц ещё не наступил: пустая клетка без прочерка. */
  blank?: boolean;
  isBold?: boolean;
  onClick?: () => void;
  extraStyle?: React.CSSProperties;
  totalCol?: boolean;
}) {
  const hasFact = cell.fact !== 0;
  const hasPlan = cell.plan !== 0;
  const color = isFactAlarming(kind, cell.fact, cell.plan, !!monthOver) ? "var(--c-danger-ink)" : "var(--t-primary)";

  if (!hasFact && !hasPlan) {
    return <td className={clsx("tabular-nums text-right px-2 py-1.5 text-[12px]", totalCol && "bgt-tc-fact")} style={{ color: "var(--bgt-dash)", ...extraStyle }}>{blank ? null : "—"}</td>;
  }

  // Часть суммы могла быть переведена заранее — в прошлом месяце на этот.
  // Без пометки это выглядит как «уже потрачено», хотя месяц ещё не начался.
  const prepaid = cell.fact_prepaid ?? 0;

  return (
    <td
      className={clsx("tabular-nums text-right px-2 py-1.5 text-[13px]", isBold && "font-semibold", totalCol && "bgt-tc-fact")}
      style={{ color: hasFact ? color : "var(--bgt-dash)", ...extraStyle }}
      title={prepaid > 0 ? `Внесено заранее: ${fmt(prepaid)}` : undefined}
    >
      {prepaid > 0 && (
        <Clock3 size={9} className="inline-block mr-0.5 align-[-1px] opacity-60" />
      )}
      {hasFact && onClick ? (
        <span onClick={onClick} className="cursor-pointer hover:underline hover:text-[var(--app-accent)]">
          {fmt(cell.fact)}
        </span>
      ) : (
        hasFact ? fmt(cell.fact) : "—"
      )}
    </td>
  );
}

// ── Period pair headers ───────────────────────────────────────────────────────

function PeriodHeaders({ periods }: { periods: BudgetMatrix["periods"] }) {
  const totHdrStyle = { color: "var(--t-muted)", background: "var(--bgt-head-bg)", border: "1px solid var(--bgt-cell-border-strong)" };
  return (
    <>
      {periods.map((p) => {
        const kind = getPeriodKind(p);
        const label = periodShortLabel(p);
        if (kind === "halves") {
          const halfStyle: React.CSSProperties = {
            color: "var(--app-accent)",
            background: "color-mix(in srgb, var(--app-accent) 16%, var(--bgt-head-bg))",
            border: "1px solid var(--bgt-cell-border-strong)",
            boxShadow: "inset 0 3px 0 var(--app-accent)",
          };
          return (
            <React.Fragment key={p.index}>
              <th colSpan={3} className="text-[11px] font-bold uppercase tracking-wider px-2 py-2 text-center whitespace-nowrap" style={halfStyle}>
                {label} · 1-я часть
              </th>
              <th colSpan={3} className="text-[11px] font-bold uppercase tracking-wider px-2 py-2 text-center whitespace-nowrap" style={{ ...halfStyle, ...PART_EDGE }}>
                2-я часть
              </th>
            </React.Fragment>
          );
        }
        return (
          <th
            key={p.index}
            colSpan={periodColCount(kind)}
            className="text-[11px] font-bold uppercase tracking-wider px-2 py-2 text-center"
            style={{
              color: kind === "current" ? "var(--app-accent)" : "var(--t-muted)",
              background: kind === "current"
                ? "color-mix(in srgb, var(--app-accent) 16%, var(--bgt-head-bg))"
                : "var(--bgt-head-bg)",
              border: "1px solid var(--bgt-cell-border-strong)",
              boxShadow: kind === "current" ? "inset 0 3px 0 var(--app-accent)" : undefined,
            }}
          >
            {label}
          </th>
        );
      })}
      <th className="text-[11px] font-bold uppercase tracking-wider px-2 py-2 text-center bgt-th-plan" style={totHdrStyle}>П</th>
      <th className="text-[11px] font-bold uppercase tracking-wider px-2 py-2 text-center bgt-th-fact" style={totHdrStyle}>Ф</th>
    </>
  );
}

const subHdrCls = "text-[10px] font-bold px-2 py-1 text-right";
const subHdrStyle: React.CSSProperties = { color: "var(--t-label)", border: "1px solid var(--bgt-cell-border-strong)", background: "var(--bgt-subhead-bg)" };

function SubHeaders({ periods }: { periods: BudgetPeriod[] }) {
  return (
    <>
      {periods.map((p) => {
        const kind = getPeriodKind(p);
        if (kind === "past") return (
          <React.Fragment key={p.index}>
            <th className={subHdrCls} style={subHdrStyle}>Ф</th>
            <th className={subHdrCls} style={subHdrStyle}>Δ</th>
          </React.Fragment>
        );
        if (kind === "current") return (
          <React.Fragment key={p.index}>
            {["П", "Ф", "Ост"].map((t) => (
              <th key={t} className={subHdrCls} style={{ ...subHdrStyle, color: "var(--app-accent)", background: "color-mix(in srgb, var(--app-accent) 12%, var(--bgt-subhead-bg))" }}>{t}</th>
            ))}
          </React.Fragment>
        );
        if (kind === "halves") return (
          <React.Fragment key={p.index}>
            {["П", "Ф", "Ост", "П", "Ф", "Ост"].map((t, j) => (
              <th key={j} className={subHdrCls} style={{ ...subHdrStyle, color: "var(--app-accent)", background: "color-mix(in srgb, var(--app-accent) 12%, var(--bgt-subhead-bg))", ...(j === 3 ? PART_EDGE : null) }}>{t}</th>
            ))}
          </React.Fragment>
        );
        // future
        return <th key={p.index} className={subHdrCls} style={subHdrStyle}>П</th>;
      })}
      {/* Итого: П + Ф */}
      <th className={clsx(subHdrCls, "bgt-th-plan")} style={subHdrStyle}>П</th>
      <th className={clsx(subHdrCls, "bgt-th-fact")} style={subHdrStyle}>Ф</th>
    </>
  );
}

// ── Section header row ────────────────────────────────────────────────────────

function SectionHeaderRow({
  label,
  colSpan,
  expanded,
  onToggle,
  action,
  hint,
}: {
  label: string;
  colSpan: number;
  expanded: boolean;
  onToggle: () => void;
  action?: React.ReactNode;
  /** Подпись рядом с названием: у долгов она снимает вопрос
   *  «это я должен или мне должны». */
  hint?: string;
}) {
  return (
    <tr
      className="cursor-pointer select-none transition-colors"
      onClick={onToggle}
      style={{ background: sectionTint(label) }}
    >
      <td className="px-3 py-2" colSpan={1} style={{ border: "1px solid var(--bgt-cell-border-strong)", background: sectionTint(label), boxShadow: sectionEdge(label) }}>
        <div className="flex items-center gap-1.5">
          {expanded
            ? <ChevronDown size={12} style={{ color: "var(--t-muted)" }} />
            : <ChevronRightSm size={12} style={{ color: "var(--t-muted)" }} />
          }
          <span className="text-[12px] leading-none">{sectionEmoji(label)}</span>
          <span className="text-[11px] font-extrabold uppercase tracking-wider" style={{ color: "var(--t-muted)" }}>
            {label}
          </span>
          {hint && (
            <span className="text-[10.5px] lowercase tracking-normal" style={{ color: "var(--t-faint)" }}>
              · {hint}
            </span>
          )}
          {action && <span className="ml-auto" onClick={(e) => e.stopPropagation()}>{action}</span>}
        </div>
      </td>
      <td colSpan={colSpan - 1} style={{ border: "1px solid var(--bgt-cell-border-strong)", background: sectionTint(label) }} />
    </tr>
  );
}

/**
 * Средний факт по статье или цели за последние месяцы — столбиком
 * справа от названия.
 *
 * Живёт внутри закреплённой ячейки, а не отдельной колонкой таблицы: так
 * цифра едет вместе с названием при горизонтальной прокрутке, и не нужно
 * добавлять ячейку в каждую из полутора десятков строк — промах в одной
 * сдвинул бы всю таблицу.
 *
 * Прочерк значит «трат по статье не было», а не «мало»: ноль тут
 * осмысленная величина, и выглядеть он должен иначе, чем сумма.
 */
function AvgFact({ value, monthsUsed, bold }: { value?: number | null; monthsUsed?: number | null; bold?: boolean }) {
  const avg = Math.round(value ?? 0);
  if (avg <= 0) {
    return <span className="bgt-avg shrink-0" style={{ color: "var(--t-faint)" }}>—</span>;
  }
  return (
    <span
      className={clsx("bgt-avg shrink-0", bold && "font-bold")}
      /* В строке «Итого» фон акцентный — на нём faint уже не читается. */
      style={{ color: bold ? "var(--t-muted)" : "var(--t-faint)" }}
      /* Подробности — в подсказке: в строке нет места сказать, что траты
         были не во всех месяцах, а на среднее это влияет. */
      title={avgHint(value ?? undefined, monthsUsed ?? undefined) ?? undefined}
    >
      {fmt(avg)}
    </span>
  );
}

// ── Totals row ────────────────────────────────────────────────────────────────

function TotalsRow({
  label,
  totals,
  kind,
  periodCount,
  periods,
  remaining,
  neutralFact,
  halvesSums,
}: {
  label: string;
  totals: SectionTotals;
  kind: "income" | "expense" | "neutral";
  periodCount: number;
  periods?: BudgetPeriod[];
  /** «Ост» раздела = Σ положительных остатков листовых статей (без минусов). */
  remaining?: number[];
  /** Накопления, «взять из отложенного», долги: факт без оценки цветом. */
  neutralFact?: boolean;
  /** Доходы и расходы в месяце по половинам: суммы разбитых статей. */
  halvesSums?: PartSums;
}) {
  const factKind: FactKind = neutralFact ? "neutral" : kind;
  const shown = (periods ?? []).slice(0, periodCount);
  const rangeOver = shown.length > 0 && shown.every((p) => monthState(p) === "over");
  return (
    <tr style={{ background: "var(--bgt-totals-bg)", borderTop: "2px solid var(--app-accent)", borderBottom: "2px solid var(--app-accent)" }}>
      <td
        className="text-[12px] font-extrabold px-3 py-2 sticky left-0 z-10"
        style={{ color: "var(--app-accent-ink)", background: "var(--bgt-totals-bg)", border: "1px solid var(--bgt-cell-border-strong)" }}
      >
        <div className="flex items-center justify-between gap-2">
          <span className="truncate">{label}</span>
          {/* Среднее есть у доходов, расходов и накоплений. У долгов его
              нет намеренно: там «в среднем в месяц» ничего не значит —
              долг отдают разово, а прочерк читался бы как «ноль». */}
          {totals.avg_total != null && <AvgFact value={totals.avg_total} bold />}
        </div>
      </td>
      {totals.cells.slice(0, periodCount).map((cell, i) => {
        const pk = periods?.[i] ? getPeriodKind(periods[i]) : "current";
        const over = periods?.[i] ? monthState(periods[i]) === "over" : false;
        if (pk === "past") return (
          <React.Fragment key={i}>
            <FactCell cell={cell} kind={factKind} monthOver isBold />
            <DeviationCell cell={cell} kind={kind} />
          </React.Fragment>
        );
        if (pk === "halves") {
          // Ничего не разбито — показывать по частям нечего, месяц одной клеткой.
          if (halvesSums && halvesSums.splitCount > 0 && kind !== "neutral") return (
            <HalvesPartCells
              key={i}
              s={halvesSums}
              kind={kind}
              left
              bold
              title={halvesSums.unsplitPlan ? `Только разбитые статьи. Не разбито ещё ${fmt(halvesSums.unsplitPlan)}` : undefined}
            />
          );
          return <HalvesMonthTd key={i} bold plan={cell.plan} fact={cell.fact} rest={remaining?.[i] ?? 0} />;
        }
        if (pk === "current") {
          const r = remaining?.[i] ?? 0;
          return (
            <React.Fragment key={i}>
              <PlanTd cell={cell} isMuted />
              <FactCell cell={cell} kind={factKind} monthOver={over} isBold />
              <td className="tabular-nums text-right px-2 py-2 text-[12px] font-semibold bg-[var(--app-accent-light)]" style={{ color: cell.plan ? "var(--t-secondary)" : "var(--bgt-dash)" }}>
                {cell.plan ? fmt(r) : "—"}
              </td>
            </React.Fragment>
          );
        }
        // future
        return <PlanTd key={i} cell={cell} isMuted />;
      })}
      <PlanTd cell={totals.total} isMuted extraStyle={{ background: "var(--bgt-totals-bg)" }} totalCol />
      <FactCell cell={totals.total} kind={factKind} monthOver={rangeOver} isBold extraStyle={{ background: "var(--bgt-totals-bg)" }} totalCol />
    </tr>
  );
}

function DeviationCell({ cell, kind }: { cell: BudgetCell; kind: "income" | "expense" | "neutral" }) {
  if (!cell.plan && !cell.fact) {
    return <td className="tabular-nums text-right px-2 py-1.5 text-[12px]" style={{ color: "var(--bgt-dash)" }}>—</td>;
  }
  const dev = cell.deviation;
  let color = "var(--t-faint)";
  if (dev !== 0 && cell.plan) {
    const isGood = (kind === "income" && dev >= 0) || (kind === "expense" && dev <= 0);
    color = isGood ? "rgb(52 211 153)" : "rgb(248 113 113)";
  }
  return (
    <td className="tabular-nums text-right px-2 py-1.5 text-[12px]" style={{ color }}>
      {dev !== 0 ? fmtSigned(dev) : "0"}
    </td>
  );
}

// ── Category row ──────────────────────────────────────────────────────────────

function CategoryDataRow({
  row,
  periodCount,
  periods,
  editing,
  onDrop,
  topExpenseByPeriod,
  topIncomeByPeriod,
  remainderOverride,
  collapsed,
  onToggleCollapse,
}: {
  row: BudgetRow;
  periodCount: number;
  periods: BudgetPeriod[];
  editing: EditingProps;
  onDrop?: (e: React.DragEvent, catId: number) => void;
  topExpenseByPeriod?: Set<number>[];
  topIncomeByPeriod?: Set<number>[];
  /** Для групп: остаток = Σ положительных остатков детей (иначе считаем по ячейке). */
  remainderOverride?: number[];
  /** Группа свёрнута — подстатьи скрыты, в её строке их итог. */
  collapsed?: boolean;
  onToggleCollapse?: (categoryId: number) => void;
}) {
  const shown = periods.slice(0, periodCount);
  const rangeOver = shown.length > 0 && shown.every((p) => monthState(p) === "over");
  const kind: "income" | "expense" | "neutral" =
    row.kind === "INCOME" ? "income" : "expense";
  const isTopLevel = row.is_group || row.parent_id === null;
  // pr-3 — чтобы столбик среднего не прилипал к границе колонки.
  // На ПК отступ клетки задаёт стиль таблицы, подстатьям — класс bgt-child.
  const indent = row.depth > 0 ? "pl-8 pr-3 bgt-child" : "pl-3 pr-3";
  const { dragHandlers } = editing;
  const canDrag = !!row.category_id; // groups AND children can be dragged
  const canReceiveDrop = !!row.category_id;
  const dragOverState = dragHandlers.dragOver?.id === row.category_id ? dragHandlers.dragOver : null;

  return (
    <tr
      className={clsx(
        "bgt-row transition-colors",
        dragOverState?.pos === "invalid" && "!bg-red-50 dark:!bg-red-500/[0.06]",
      )}
      style={
        dragOverState?.pos === "before"
          ? { boxShadow: "inset 0 3px 0 var(--app-accent)" }
          : dragOverState?.pos === "after"
          ? { boxShadow: "inset 0 -3px 0 var(--app-accent)" }
          : undefined
      }
      onDragOver={canReceiveDrop ? (e) => dragHandlers.onDragOver(e, row.category_id!, row.parent_id) : undefined}
      onDragLeave={dragHandlers.onDragLeave}
      onDragEnd={dragHandlers.onDragEnd}
      onDrop={canReceiveDrop && onDrop ? (e) => onDrop(e, row.category_id!) : undefined}
    >
      <td
        className={clsx(
          "text-[12px] py-1.5 sticky left-0 z-10",
          indent,
          isTopLevel ? "font-bold" : "font-normal"
        )}
        style={{
          color: "var(--t-primary)",
          background: isTopLevel ? "var(--bgt-row-group)" : "var(--bgt-row-bg)",
          borderRight: "2px solid var(--bgt-sticky-border)",
        }}
        title={row.title}
      >
      <div className="flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1 group/cat min-w-0">
          {canDrag && (
            <span
              draggable
              onDragStart={(e) => dragHandlers.onDragStart(e, row.category_id!, row.parent_id)}
              className="cursor-grab"
              style={{ lineHeight: 0 }}
            >
              <GripVertical size={12} className="text-slate-300 shrink-0 pointer-events-none" />
            </span>
          )}
          {row.is_group && row.category_id != null && onToggleCollapse ? (
            <button
              type="button"
              onClick={(e) => { e.stopPropagation(); onToggleCollapse(row.category_id!); }}
              className="shrink-0 rounded hover:text-[var(--app-accent)] transition-colors"
              style={{ color: "var(--t-muted)", lineHeight: 0 }}
              aria-expanded={!collapsed}
              title={collapsed ? "Показать подстатьи" : "Скрыть подстатьи"}
            >
              {collapsed ? <ChevronRightSm size={12} /> : <ChevronDown size={12} />}
            </button>
          ) : row.depth === 0 && onToggleCollapse ? (
            // Место под стрелку — чтобы названия статей без подстатей стояли ровно с группами
            <span className="w-3 shrink-0" aria-hidden />
          ) : null}
          {row.depth > 0 && <span className="text-slate-300 text-[10px] mr-0.5">└</span>}
          {(() => {
            const e = (row.category_id != null ? editing.catVisual?.[row.category_id] : null) ?? getCategoryEmoji(row.title);
            return e ? <span className="text-[12px] leading-none shrink-0">{e}</span> : null;
          })()}
          <span
            className={clsx("bgt-name", row.is_group && onToggleCollapse && "cursor-pointer", editing.hiddenCatIds?.has(row.category_id!) && "opacity-40 line-through")}
            onClick={row.is_group && row.category_id != null && onToggleCollapse ? () => onToggleCollapse(row.category_id!) : undefined}
          >
            {row.title}
          </span>
          {editing.showHidden && editing.toggleVisibility && row.category_id && (
            <Tooltip content={editing.hiddenCatIds?.has(row.category_id) ? "Показать в бюджете" : "Скрыть из бюджета"}>
              <button
                onClick={(e) => { e.stopPropagation(); editing.toggleVisibility!(row.category_id!); }}
                className="opacity-0 group-hover/cat:opacity-100 ml-1 shrink-0 transition-opacity"
              >
                {editing.hiddenCatIds?.has(row.category_id) ? (
                  <EyeOff size={11} className="text-red-400" />
                ) : (
                  <Eye size={11} className="text-slate-400 hover:text-slate-600" />
                )}
              </button>
            </Tooltip>
          )}
        </span>
        <AvgFact value={row.avg_fact} monthsUsed={row.avg_months_used} />
      </div>
      </td>
      {row.cells.slice(0, periodCount).map((cell, i) => {
        const p = periods[i];
        const pk = getPeriodKind(p);
        const ms = monthState(p);
        const upcoming = ms === "upcoming";
        const canClickFact = !!row.category_id && cell.fact !== 0;
        const topSet = row.kind === "EXPENSE" ? topExpenseByPeriod?.[i] : topIncomeByPeriod?.[i];
        const emphasize = !!row.category_id && !!topSet?.has(row.category_id);
        const factClick = canClickFact ? () => editing.openFactDetail({
          categoryId: row.category_id!,
          categoryTitle: row.title,
          kind: row.kind,
          periodLabel: p.label,
          dateFrom: p.range_start,
          dateTo: p.range_end,
          factAmount: cell.fact,
        }) : undefined;

        const periodBorder = { borderLeft: "2px solid var(--bgt-cell-border-strong)" } as React.CSSProperties;

        if (pk === "past") {
          return (
            <React.Fragment key={i}>
              <FactCell cell={cell} kind={kind} monthOver onClick={factClick} extraStyle={periodBorder} />
              <DeviationCell cell={cell} kind={kind} />
            </React.Fragment>
          );
        }
        if (pk === "halves") {
          const closed = !!row.category_id && !!editing.closures?.has(`category:${row.category_id}:${p.year}:${p.month}`);
          const rowKind = row.kind === "INCOME" ? "INCOME" : "EXPENSE";
          const partKind = rowKind === "INCOME" ? "income" : "expense";
          const canSplit = p.has_manual_plan && !!row.category_id && !row.is_group && !!editing.halves;
          const openSplit = canSplit ? () => editing.halves!.openSplit({
            categoryId: row.category_id!,
            kind: rowKind,
            title: row.title,
            periodLabel: p.label,
            year: p.year,
            month: p.month,
            plan: cell.plan,
            planPlanned: cell.plan_planned,
            note: cell.note ?? "",
            part1: cell.plan_part1 ?? null,
            auto: cell.plan_part1_auto,
            ...halfRules(row, editing.halves?.rows[rowKind]),
          }) : undefined;
          if (row.is_group) {
            // Группа сама не делится — в её строке суммы подстатей.
            const sums = rowPartSums(row, editing.halves?.rows[rowKind] ?? [row], i);
            if (sums.splitCount === 0) {
              return <HalvesMonthTd key={i} plan={cell.plan} fact={cell.fact} rest={remainderOverride?.[i] ?? 0} />;
            }
            return (
              <HalvesPartCells
                key={i}
                s={sums}
                kind={partKind}
                left
                onFactClick={factClick}
                title={sums.unsplitPlan ? `Разбитые подстатьи. Не разбито ещё ${fmt(sums.unsplitPlan)}` : undefined}
              />
            );
          }
          const split = splitCell(cell);
          if (!split) {
            return (
              <HalvesMonthTd
                key={i}
                plan={cell.plan}
                fact={cell.fact}
                rest={cell.plan - cell.fact}
                unsplit={canSplit && (cell.plan !== 0 || cell.fact !== 0)}
                onClick={openSplit}
              />
            );
          }
          return (
            <HalvesPartCells key={i} s={split} kind={partKind} closed={closed} onPlanClick={openSplit} onFactClick={factClick} />
          );
        }
        if (pk === "current") {
          const closed = !!row.category_id && !!editing.closures?.has(`category:${row.category_id}:${p.year}:${p.month}`);
          const isGroup = row.is_group;
          // Группа: остаток = Σ положительных остатков детей (не минусует).
          // Лист: остаток = план − факт (перерасход виден минусом в красном).
          const remainder = isGroup ? (remainderOverride?.[i] ?? 0) : cell.plan - cell.fact;
          const showDash = isGroup ? remainder <= 0 : !cell.plan;
          const color = closed
            ? "var(--c-success-ink)"
            : showDash
            ? "var(--bgt-dash)"
            : isGroup || remainder > 0
            ? "var(--t-primary)"
            : remainder === 0
            ? "var(--t-muted)"
            : "var(--c-danger-ink)";
          return (
            <React.Fragment key={i}>
              <EditablePlanTd cell={cell} period={p} row={row} editing={editing} emphasize={emphasize} extraStyle={periodBorder} blank={upcoming} />
              <FactCell cell={cell} kind={kind} monthOver={ms === "over"} blank={upcoming} onClick={factClick} />
              <td
                className="tabular-nums text-right px-2 py-1.5 text-[12px] bg-[var(--app-accent-light)]"
                style={{ color }}
                title={closed ? "Статья закрыта на этот месяц" : undefined}
              >
                {closed ? "✓" : showDash ? (upcoming ? null : "—") : fmt(remainder)}
              </td>
            </React.Fragment>
          );
        }
        // Future: П only
        return (
          <React.Fragment key={i}>
            <EditablePlanTd cell={cell} period={p} row={row} editing={editing} emphasize={emphasize} extraStyle={periodBorder} blank={upcoming} />
          </React.Fragment>
        );
      })}
      <PlanTd cell={row.total} extraStyle={{ borderLeft: "2px solid var(--bgt-sticky-border)", background: "var(--bgt-row-bg)" }} totalCol />
      <FactCell cell={row.total} kind={kind} monthOver={rangeOver} extraStyle={{ background: "var(--bgt-row-bg)" }} totalCol />
    </tr>
  );
}

// ── Goal row ──────────────────────────────────────────────────────────────────

function GoalDataRow({
  topByPeriod,
  row,
  periodCount,
  kind,
  periods,
  editing,
  goalPlanType,
  isHidden,
  onToggleVisibility,
  onOpenSavingPlan,
  onOpenCell,
  onDragStart,
  onDragOver,
  onDragLeave,
  onDragEnd,
  onDrop,
  dragOverPos,
}: {
  row: BudgetGoalRow;
  periodCount: number;
  kind: "income" | "expense" | "neutral";
  periods?: BudgetPeriod[];
  editing?: EditingProps;
  goalPlanType?: string;
  topByPeriod?: Set<number>[];
  isHidden?: boolean;
  onToggleVisibility?: () => void;
  onOpenSavingPlan?: () => void;
  /** Клик по плановой сумме: разбивка месяца вместо правки на месте. */
  onOpenCell?: (year: number, month: number, periodLabel: string) => void;
  onDragStart?: (e: React.DragEvent) => void;
  onDragOver?: (e: React.DragEvent) => void;
  onDragLeave?: (e: React.DragEvent) => void;
  onDragEnd?: (e: React.DragEvent) => void;
  onDrop?: (e: React.DragEvent) => void;
  dragOverPos?: "before" | "after" | null;
}) {
  return (
    <tr
      className="bgt-row transition-colors"
      style={
        dragOverPos === "before"
          ? { boxShadow: "inset 0 3px 0 var(--app-accent)" }
          : dragOverPos === "after"
          ? { boxShadow: "inset 0 -3px 0 var(--app-accent)" }
          : undefined
      }
      onDragOver={onDragOver}
      onDragLeave={onDragLeave}
      onDragEnd={onDragEnd}
      onDrop={onDrop}
    >
      <td
        className="text-[12px] py-1.5 px-3 sticky left-0 z-10 font-normal"
        style={{ color: "var(--t-secondary)", background: "var(--bgt-row-bg)", borderRight: "2px solid var(--bgt-sticky-border)" }}
        title={row.title}
      >
      <div className="flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1 group/goal min-w-0">
          <span
            draggable={!!onDragStart}
            onDragStart={onDragStart}
            className={onDragStart ? "cursor-grab" : ""}
            style={{ lineHeight: 0 }}
          >
            <GripVertical size={12} className="text-slate-300 shrink-0 pointer-events-none" />
          </span>
          {(() => { const e = getCategoryEmoji(row.title); return e ? <span className="text-[12px] leading-none shrink-0 mr-1">{e}</span> : null; })()}
          <span className={clsx("bgt-name", isHidden && "opacity-40 line-through")}>{row.title}</span>
          {onToggleVisibility && (
            <Tooltip content={isHidden ? "Показать в бюджете" : "Скрыть из бюджета"}>
              <button
                onClick={(e) => { e.stopPropagation(); onToggleVisibility(); }}
                className="opacity-0 group-hover/goal:opacity-100 ml-1 shrink-0 transition-opacity"
              >
                {isHidden ? <EyeOff size={11} className="text-red-400" /> : <Eye size={11} className="text-slate-400 hover:text-slate-600" />}
              </button>
            </Tooltip>
          )}
          {/* Накопительный план прямо отсюда: по строке и так видно, что
              откладывается по месяцам, — логично тут же это и задавать. */}
          {onOpenSavingPlan && (
            <Tooltip content="Накопительный план">
              <button
                onClick={(e) => { e.stopPropagation(); onOpenSavingPlan(); }}
                className="opacity-0 group-hover/goal:opacity-100 ml-1 shrink-0 transition-opacity hover:text-[var(--app-accent)]"
                style={{ color: "var(--t-faint)" }}
              >
                <PiggyBank size={12} />
              </button>
            </Tooltip>
          )}
        </span>
        <AvgFact value={row.avg_fact} monthsUsed={row.avg_months_used} />
      </div>
      </td>
      {row.cells.slice(0, periodCount).map((cell, i) => {
        const p = periods?.[i];
        const pk = p ? getPeriodKind(p) : "current";
        const upcoming = !!p && monthState(p) === "upcoming";
        const canEdit = !!p?.has_manual_plan && !!editing;
        const key = `goal:${row.goal_id}:${goalPlanType ?? "goal"}:${p?.year}:${p?.month}`;
        const isInlineEditing = canEdit && editing?.activeEditKey === key;

        const target: PlanEditTarget | undefined = p ? {
          categoryId: 0,
          kind: kind === "income" ? "INCOME" : "EXPENSE",
          year: p.year,
          month: p.month,
          periodLabel: p.label,
          categoryTitle: row.title,
          currentAmount: cell.plan,
          currentNote: cell.note ?? "",
          goalId: row.goal_id,
          goalPlanType: goalPlanType || "goal",
        } : undefined;

        const pBorder = { borderLeft: "2px solid var(--bgt-cell-border-strong)" } as React.CSSProperties;

        if (pk === "past") return (
          <React.Fragment key={i}>
            <FactCell cell={cell} kind="neutral" extraStyle={pBorder} />
            <DeviationCell cell={cell} kind={kind} />
          </React.Fragment>
        );

        const planTd = isInlineEditing && editing && target ? (
          <td className="tabular-nums p-0 text-[12px]" style={{ background: "var(--app-accent-weak)", ...pBorder }}>
            <InlineCellInput
              value={editing.inlineValue}
              onChange={editing.onInlineChange}
              onSave={() => editing.onInlineSave(target)}
              onCancel={editing.onInlineCancel}
              onTabNext={() => { editing.onInlineSave(target); editing.onTabNav("next", key, target); }}
              onTabPrev={() => { editing.onInlineSave(target); editing.onTabNav("prev", key, target); }}
            />
          </td>
        ) : (
          <td className="tabular-nums text-right px-2 py-1.5 text-[12px] relative group" style={{ color: "var(--t-primary)", fontWeight: topByPeriod?.[i]?.has(row.goal_id) ? 700 : undefined, ...pBorder }}>
            {canEdit && editing && target && (
              <button
                type="button"
                className="absolute left-0.5 top-1/2 -translate-y-1/2 opacity-0 group-hover:opacity-100 transition-opacity hover:text-[var(--app-accent)]"
                style={{ color: "var(--t-faint)", padding: 2 }}
                title="Изменить с комментарием"
                onClick={(e) => { e.stopPropagation(); editing.openPlanEdit(target); }}
              >
                <Pencil size={9} />
              </button>
            )}
            <span
              onClick={() => {
                if (!canEdit || !editing || !target) return;
                // У накоплений за числом стоит несколько планов —
                // показываем разбивку, а не поле ввода.
                if (onOpenCell && p) {
                  onOpenCell(p.year, p.month, p.label);
                  return;
                }
                editing.onInlineStart(key, cell.plan);
              }}
              className={canEdit ? "cursor-pointer hover:text-[var(--app-accent)] transition-colors" : ""}
              /* Расчётное по накопительному плану — пунктиром и акцентом:
                 клик по клетке превращает его в обычный ручной план. */
              style={cell.is_computed ? {
                color: "var(--app-accent)",
                borderBottom: "1px dashed var(--app-accent)",
              } : undefined}
              title={cell.is_computed ? "Посчитано по накопительному плану цели" : undefined}
            >
              {cell.plan ? fmt(cell.plan) : canEdit
                ? <span className={upcoming ? "opacity-0 group-hover:opacity-30" : "opacity-30"}>—</span>
                : (upcoming ? null : "—")}
              {cell.note && (
                <span
                  className="text-[9px] text-amber-400 ml-0.5 align-super font-bold cursor-pointer"
                  title={`📝 ${cell.note}`}
                  onClick={(e) => { e.stopPropagation(); editing?.openPlanEdit(target!); }}
                >●</span>
              )}
            </span>
          </td>
        );

        if (pk === "halves") {
          // Цели и «взять из отложенного» помесячные: по частям не делятся.
          const openGoal = canEdit && editing && target && p
            ? () => (onOpenCell ? onOpenCell(p.year, p.month, p.label) : editing.openPlanEdit(target))
            : undefined;
          return (
            <HalvesMonthTd
              key={i}
              plan={cell.plan}
              fact={cell.fact}
              rest={cell.plan - cell.fact}
              onClick={openGoal}
              title={openGoal ? "Помесячно — нажмите, чтобы изменить план" : "Помесячно"}
            />
          );
        }
        if (pk === "current") {
          const remainder = cell.plan - cell.fact;
          const closed = !!row.goal_id && !!editing?.closures?.has(`${goalPlanType === "withdrawal" ? "withdrawal" : "goal"}:${row.goal_id}:${p?.year}:${p?.month}`);
          return (
            <React.Fragment key={i}>
              {planTd}
              <FactCell cell={cell} kind="neutral" blank={upcoming} />
              <td
                className="tabular-nums text-right px-2 py-1.5 text-[12px]"
                style={{ color: closed ? "var(--c-success-ink)" : !cell.plan ? "var(--bgt-dash)" : remainder > 0 ? "var(--t-primary)" : remainder === 0 ? "var(--t-muted)" : "var(--c-danger-ink)" }}
                title={closed ? "Закрыто на этот месяц" : undefined}
              >
                {closed ? "✓" : cell.plan ? fmt(remainder) : (upcoming ? null : "—")}
              </td>
            </React.Fragment>
          );
        }
        // future
        return <React.Fragment key={i}>{planTd}</React.Fragment>;
      })}
      <PlanTd cell={row.total} extraStyle={{ borderLeft: "2px solid var(--bgt-sticky-border)", background: "var(--bgt-row-bg)" }} totalCol />
      <FactCell cell={row.total} kind="neutral" extraStyle={{ background: "var(--bgt-row-bg)" }} totalCol />
    </tr>
  );
}

// ── Result row ────────────────────────────────────────────────────────────────

function ResultRow({
  result,
  periodCount,
  periods,
}: {
  result: BudgetMatrix["result"];
  periodCount: number;
  periods?: BudgetPeriod[];
}) {
  return (
    <tr className="border-t-2" style={{ borderColor: "var(--bgt-cell-border-strong)" }}>
      <td
        className="text-[11px] font-bold px-3 py-2.5 uppercase tracking-wider sticky left-0 z-10"
        style={{ color: "var(--t-primary)", background: "var(--app-sidebar-bg)" }}
      >
        Результат
      </td>
      {result.cells.slice(0, periodCount).map((cell, i) => {
        const pk = periods?.[i] ? getPeriodKind(periods[i]) : "current";
        const planColor = cell.plan >= 0 ? "rgb(52 211 153)" : "rgb(248 113 113)";
        const factColor = cell.fact >= 0 ? "rgb(52 211 153)" : "rgb(248 113 113)";
        const tdCls = "tabular-nums text-right px-2 py-2 text-[12px] font-semibold";

        const dev = cell.fact - cell.plan;
        if (pk === "past") return (
          <React.Fragment key={i}>
            <td className={tdCls} style={{ color: factColor }}>{fmtSigned(cell.fact)}</td>
            <td className={tdCls} style={{ color: dev >= 0 ? "rgb(52 211 153)" : "rgb(248 113 113)" }}>{fmtSigned(dev)}</td>
          </React.Fragment>
        );
        if (pk === "halves") return (
          <HalvesMonthTd key={i} bold>
            <span style={{ color: "var(--t-faint)" }}>П </span>
            <span style={{ color: planColor }}>{fmtSigned(cell.plan)}</span>
            <span style={{ color: "var(--t-faint)" }}> · Ф </span>
            <span style={{ color: factColor }}>{fmtSigned(cell.fact)}</span>
          </HalvesMonthTd>
        );
        if (pk === "current") return (
          <React.Fragment key={i}>
            <td className={tdCls} style={{ color: planColor }}>{fmtSigned(cell.plan)}</td>
            <td className={tdCls} style={{ color: factColor }}>{fmtSigned(cell.fact)}</td>
            <td className={clsx(tdCls, "bg-[var(--app-accent-light)]")} style={{ color: (cell.plan - cell.fact) >= 0 ? "var(--t-secondary)" : "rgb(248 113 113)" }}>{fmtSigned(cell.plan - cell.fact)}</td>
          </React.Fragment>
        );
        // future
        return <td key={i} className={tdCls} style={{ color: planColor }}>{fmtSigned(cell.plan)}</td>;
      })}
      <td className="tabular-nums text-right px-2 py-2 text-[12px] font-semibold bgt-tc-plan" style={{ color: result.total.plan >= 0 ? "rgb(52 211 153)" : "rgb(248 113 113)", background: "var(--app-sidebar-bg)" }}>
        {fmtSigned(result.total.plan)}
      </td>
      <td className="tabular-nums text-right px-2 py-2 text-[12px] font-semibold bgt-tc-fact" style={{ color: result.total.fact >= 0 ? "rgb(52 211 153)" : "rgb(248 113 113)", background: "var(--app-sidebar-bg)" }}>
        {fmtSigned(result.total.fact)}
      </td>
    </tr>
  );
}

// ── Balance forecast row ──────────────────────────────────────────────────────

function ForecastRow({
  walletBalance,
  periodCount,
  periods,
  sectionRemaining,
}: {
  walletBalance: number;
  periodCount: number;
  periods: BudgetPeriod[];
  /** «Ост» по разделам = Σ положительных остатков листьев (без минусов). */
  sectionRemaining: { income: number[]; expense: number[]; goal: number[]; withdrawal: number[] };
}) {
  const currentIdx = periods.findIndex((p) => getPeriodKind(p) !== "past");
  const startIdx = currentIdx < 0 ? periodCount : currentIdx;

  // Прогноз: баланс уже включает весь факт, добавляем только ещё ожидаемое —
  // положительные остатки планов. Перевыполнил доход → остатка 0 (не «раззаработать»),
  // перерасход → остатка 0 (не «раз-потратить»). Никаких минусов в прогнозе.
  const projected: (number | null)[] = [];
  let running = walletBalance;
  for (let i = 0; i < periodCount; i++) {
    if (i < startIdx) { projected.push(null); continue; }
    running += (sectionRemaining.income[i] ?? 0)
             - (sectionRemaining.expense[i] ?? 0)
             + (sectionRemaining.withdrawal[i] ?? 0)
             - (sectionRemaining.goal[i] ?? 0);
    projected.push(running);
  }

  const tdVal = "tabular-nums text-right px-2 py-1.5 text-[12px]";
  const tdBold = "tabular-nums text-right px-2 py-2 text-[12px] font-bold";
  const labelCls = "text-[11px] px-3 py-1.5 sticky left-0 z-10";
  const rowBg = "var(--bgt-row-bg)";
  const stickyBorder = "2px solid var(--bgt-sticky-border)";

  // Renders one period's cells for a "plan-only" row (no colSpan — matches TotalsRow structure)
  function periodCells(i: number, val: number | null, color: string) {
    const pk = periods[i] ? getPeriodKind(periods[i]) : "current";
    const show = val !== null;
    const cell = show
      ? <span style={{ color }}>{fmt(val as number)}</span>
      : null;
    if (pk === "past") return (
      <React.Fragment key={i}>
        <td className={tdVal}>{cell}</td>
        <td />
      </React.Fragment>
    );
    if (pk === "halves") return <td key={i} colSpan={6} className={tdVal}>{cell}</td>;
    if (pk === "current") return (
      <React.Fragment key={i}>
        <td className={tdVal}>{cell}</td>
        <td />
        <td />
      </React.Fragment>
    );
    return <td key={i} className={tdVal}>{cell}</td>;
  }

  // Renders one complete "remaining plan per period" row.
  // remArr[i] — уже посчитанный положительный остаток раздела за период i.
  function planRow(label: string, remArr: number[], color: string) {
    // Total = sum of remaining values across current+future periods
    const totalRemaining = remArr.slice(startIdx, periodCount).reduce((s, v) => s + (v ?? 0), 0);
    return (
      <tr>
        <td className={labelCls} style={{ color: "var(--t-secondary)", background: rowBg, borderRight: stickyBorder }}>
          {label}
        </td>
        {Array.from({ length: periodCount }).map((_, i) =>
          periodCells(i, i >= startIdx ? (remArr[i] ?? 0) : null, color)
        )}
        <td className={clsx(tdVal, "bgt-tc-plan")} style={{ color, background: "var(--app-sidebar-bg)" }}>
          {fmt(totalRemaining)}
        </td>
        <td className="bgt-tc-fact" style={{ background: "var(--app-sidebar-bg)" }} />
      </tr>
    );
  }

  return (
    <>
      {/* Top separator */}
      <tr>
        <td className="sticky left-0 z-10" style={{ background: "var(--app-sidebar-bg)", borderTop: "2px solid var(--bgt-cell-border-strong)" }} />
        {periods.slice(0, periodCount).map((p, i) => {
          const pk = getPeriodKind(p);
          if (pk === "past") return <React.Fragment key={i}><td style={{ borderTop: "2px solid var(--bgt-cell-border-strong)" }} /><td style={{ borderTop: "2px solid var(--bgt-cell-border-strong)" }} /></React.Fragment>;
          if (pk === "halves") return <td key={i} colSpan={6} style={{ borderTop: "2px solid var(--bgt-cell-border-strong)" }} />;
          if (pk === "current") return <React.Fragment key={i}><td style={{ borderTop: "2px solid var(--bgt-cell-border-strong)" }} /><td style={{ borderTop: "2px solid var(--bgt-cell-border-strong)" }} /><td style={{ borderTop: "2px solid var(--bgt-cell-border-strong)" }} /></React.Fragment>;
          return <td key={i} style={{ borderTop: "2px solid var(--bgt-cell-border-strong)" }} />;
        })}
        <td className="bgt-tc-plan" style={{ background: "var(--app-sidebar-bg)", borderTop: "2px solid var(--bgt-cell-border-strong)" }} />
        <td className="bgt-tc-fact" style={{ background: "var(--app-sidebar-bg)", borderTop: "2px solid var(--bgt-cell-border-strong)" }} />
      </tr>

      {/* Баланс сейчас — shown only in the current period's plan cell */}
      <tr>
        <td className={labelCls} style={{ color: "var(--t-secondary)", background: rowBg, borderRight: stickyBorder }}>
          Баланс сейчас
        </td>
        {periods.slice(0, periodCount).map((p, i) => {
          const pk = getPeriodKind(p);
          const show = i === startIdx;
          if (pk === "past") return <React.Fragment key={i}><td /><td /></React.Fragment>;
          if (pk === "halves") return (
            <td key={i} colSpan={6} className={tdVal} style={{ color: show ? "var(--t-primary)" : undefined }}>
              {show ? fmt(walletBalance) : null}
            </td>
          );
          if (pk === "current") return (
            <React.Fragment key={i}>
              <td className={tdVal} style={{ color: show ? "var(--t-primary)" : undefined }}>{show ? fmt(walletBalance) : null}</td>
              <td />
              <td />
            </React.Fragment>
          );
          return <td key={i} />;
        })}
        <td className={clsx(tdVal, "bgt-tc-plan")} style={{ color: "var(--t-primary)", background: "var(--app-sidebar-bg)" }}>{fmt(walletBalance)}</td>
        <td className="bgt-tc-fact" style={{ background: "var(--app-sidebar-bg)" }} />
      </tr>

      {planRow("Доходы", sectionRemaining.income, "rgb(52 211 153)")}
      {planRow("Расходы", sectionRemaining.expense, "rgb(248 113 113)")}
      {planRow("Взять из отложенного", sectionRemaining.withdrawal, "rgb(96 165 250)")}
      {planRow("Отложить", sectionRemaining.goal, "rgb(167 139 250)")}

      {/* Остаток на конец — cumulative projected balance */}
      <tr>
        <td className="text-[12px] font-bold px-3 py-2 sticky left-0 z-10"
          style={{ color: "var(--t-primary)", background: "var(--app-sidebar-bg)", borderRight: stickyBorder, borderTop: "1px solid var(--bgt-cell-border-strong)" }}>
          Остаток на конец
        </td>
        {periods.slice(0, periodCount).map((p, i) => {
          const pk = getPeriodKind(p);
          const val = projected[i];
          const color = val != null && val >= 0 ? "rgb(52 211 153)" : "rgb(248 113 113)";
          const borderTop = "1px solid var(--bgt-cell-border-strong)";
          if (pk === "past") return <React.Fragment key={i}><td style={{ borderTop }} /><td style={{ borderTop }} /></React.Fragment>;
          if (pk === "halves") return (
            <td key={i} colSpan={6} className={tdBold} style={{ color: val != null ? color : undefined, borderTop }}>
              {val != null ? fmt(val) : null}
            </td>
          );
          if (pk === "current") return (
            <React.Fragment key={i}>
              <td className={tdBold} style={{ color: val != null ? color : undefined, borderTop }}>{val != null ? fmt(val) : null}</td>
              <td style={{ borderTop }} />
              <td style={{ borderTop }} />
            </React.Fragment>
          );
          return <td key={i} className={tdBold} style={{ color: val != null ? color : undefined, borderTop }}>{val != null ? fmt(val) : null}</td>;
        })}
        <td className="bgt-tc-plan" style={{ background: "var(--app-sidebar-bg)", borderTop: "1px solid var(--bgt-cell-border-strong)" }} />
        <td className="bgt-tc-fact" style={{ background: "var(--app-sidebar-bg)", borderTop: "1px solid var(--bgt-cell-border-strong)" }} />
      </tr>
    </>
  );
}


// ── "Прочие" row (income / expense uncategorised) ────────────────────────────

// ── Долги со сроком ───────────────────────────────────────────────────
// Строка только для чтения: план ставится в месяц срока, факт — платежи
// того месяца. Колонки обязаны повторять periodColCount, иначе таблица
// разъедется — поэтому разметка та же, что у «Прочих».

function DebtDataRow({
  row,
  periods,
  rangeCount,
}: {
  row: BudgetDebtRow;
  periods: BudgetPeriod[];
  rangeCount: number;
}) {
  const cells = row.cells.slice(0, rangeCount);
  return (
    <tr className="bgt-row transition-colors">
      <td
        className="text-[12px] py-1.5 px-3 sticky left-0 z-10 font-normal"
        style={{ color: "var(--t-secondary)", background: "var(--bgt-row-bg)", borderRight: "2px solid var(--bgt-sticky-border)" }}
        title={row.title}
      >
        <span className={clsx("bgt-name", row.is_closed && "opacity-50 line-through")}>{row.title}</span>
      </td>
      {cells.map((cell, i) => {
        const pk = getPeriodKind(periods[i]);
        const upcoming = monthState(periods[i]) === "upcoming";
        const pBorder = { borderLeft: "2px solid var(--bgt-cell-border-strong)" } as React.CSSProperties;
        const dash = upcoming ? null : <span style={{ color: "var(--bgt-dash)" }}>—</span>;
        const planEl = cell.plan
          ? <span style={{ color: "var(--t-muted)" }}>{fmt(cell.plan)}</span>
          : dash;
        // Факт долга — обычным цветом: куда идут деньги, видно по разделу
        const factEl = cell.fact
          ? <span style={{ color: "var(--t-primary)" }}>{fmt(cell.fact)}</span>
          : dash;

        if (pk === "past") return (
          <React.Fragment key={i}>
            <td className="tabular-nums text-right px-2 py-1.5 text-[12px]" style={pBorder}>{factEl}</td>
            <td className="tabular-nums text-right px-2 py-1.5 text-[12px]" style={{ color: "var(--bgt-dash)" }}>—</td>
          </React.Fragment>
        );
        if (pk === "halves") {
          return <HalvesMonthTd key={i} plan={cell.plan} fact={cell.fact} rest={cell.plan > 0 ? Math.max(0, cell.plan - cell.fact) : 0} />;
        }
        if (pk === "current") {
          const rem = cell.plan > 0 ? Math.max(0, cell.plan - cell.fact) : 0;
          return (
            <React.Fragment key={i}>
              <td className="tabular-nums text-right px-2 py-1.5 text-[12px]" style={pBorder}>{planEl}</td>
              <td className="tabular-nums text-right px-2 py-1.5 text-[12px]">{factEl}</td>
              <td className="tabular-nums text-right px-2 py-1.5 text-[12px]" style={{ color: rem > 0 ? "var(--t-secondary)" : "var(--bgt-dash)" }}>{rem > 0 ? fmt(rem) : (upcoming ? null : "—")}</td>
            </React.Fragment>
          );
        }
        return <td key={i} className="tabular-nums text-right px-2 py-1.5 text-[12px]" style={pBorder}>{planEl}</td>;
      })}
      <td className="tabular-nums text-right px-2 py-1.5 text-[12px] bgt-tc-plan" style={{ color: row.total.plan ? "var(--t-muted)" : "var(--bgt-dash)", borderLeft: "2px solid var(--bgt-sticky-border)", background: "var(--bgt-row-bg)" }}>{row.total.plan ? fmt(row.total.plan) : "—"}</td>
      <td className="tabular-nums text-right px-2 py-1.5 text-[12px] bgt-tc-fact" style={{ color: row.total.fact ? "var(--t-primary)" : "var(--bgt-dash)", background: "var(--bgt-row-bg)" }}>{row.total.fact ? fmt(row.total.fact) : "—"}</td>
    </tr>
  );
}

function MobileDebtRow({ row, focusIdx }: {
  row: BudgetDebtRow;
  focusIdx: number;
}) {
  const cell = row.cells[focusIdx] ?? ({ plan: 0, fact: 0, deviation: 0 } as BudgetCell);
  // Факт долга — обычным цветом: куда идут деньги, видно по разделу
  const factColor = cell.fact ? "var(--t-primary)" : "var(--bgt-dash)";
  return (
    <div
      className="flex items-center gap-3 pl-4 pr-4 py-2.5 border-b"
      style={{ borderColor: "var(--app-border)", background: "var(--bgt-row-bg)" }}
    >
      <span className={clsx("flex-1 min-w-0 line-clamp-2 break-words text-[13px] font-normal", row.is_closed && "opacity-50 line-through")} style={{ color: "var(--t-secondary)" }}>
        {row.title}
      </span>
      <div className="tabular-nums text-right text-[12px] shrink-0" style={{ width: MOBILE_COL, color: cell.plan ? "var(--t-muted)" : "var(--bgt-dash)" }}>
        {cell.plan ? fmt(cell.plan) : "—"}
      </div>
      <div className="tabular-nums text-right text-[13px] font-medium shrink-0" style={{ width: MOBILE_COL, color: factColor }}>
        {cell.fact ? fmt(cell.fact) : "—"}
      </div>
    </div>
  );
}

function OtherRow({
  label,
  kind,
  cells,
  total,
  periods,
  rangeCount,
  onFactClick,
  onPlanClick,
  shownCategoryIds,
}: {
  label: string;
  kind: "INCOME" | "EXPENSE";
  cells?: BudgetCell[];
  total?: BudgetCell | null;
  periods: BudgetPeriod[];
  rangeCount: number;
  onFactClick: (target: FactDetailTarget) => void;
  /** Клик по плану: показать, из каких статей он собран. */
  onPlanClick?: (target: OtherPlanTarget) => void;
  shownCategoryIds?: number[];
}) {
  // Без оценки цветом: план «Прочих» собран из других статей, сравнивать
  // с ним факт нельзя (поэтому и остаток ниже считает бэкенд).
  const factColor = "var(--t-secondary)";
  const displayCells = (cells ?? periods.map(() => ({ plan: 0, fact: 0, deviation: 0 } as BudgetCell))).slice(0, rangeCount);

  return (
    <tr>
      <td
        className="text-[12px] py-1.5 pl-3 italic"
        style={{ color: "var(--t-faint)", background: "var(--bgt-row-bg)", borderRight: "2px solid var(--bgt-sticky-border)" }}
      >
        {label}
      </td>
      {displayCells.map((cell, i) => {
        const pk = getPeriodKind(periods[i]);
        const p = periods[i];
        const upcoming = monthState(p) === "upcoming";
        const pBorder = { borderLeft: "2px solid var(--bgt-cell-border-strong)" } as React.CSSProperties;
        const factEl = cell.fact
          ? <span onClick={() => onFactClick({ categoryId: -1, categoryTitle: label, kind, periodLabel: p.label, dateFrom: p.range_start, dateTo: p.range_end, factAmount: cell.fact, excludeCategoryIds: shownCategoryIds })} className="cursor-pointer hover:underline hover:text-[var(--app-accent)]" style={{ color: factColor }}>{fmt(cell.fact)}</span>
          : upcoming ? null : <span style={{ color: "var(--bgt-dash)" }}>—</span>;
        // У «Прочих» тоже есть план — агрегат плановых операций скрытых/некатегоризованных статей
        // План «Прочих» — сумма нескольких статей без своей строки.
        // По клику показываем, каких именно.
        const planEl = cell.plan
          ? (
            <span
              onClick={onPlanClick ? () => onPlanClick({
                kind, label, year: p.year, month: p.month, periodLabel: p.label,
              }) : undefined}
              className={onPlanClick ? "cursor-pointer hover:underline hover:text-[var(--app-accent)]" : undefined}
              style={{ color: "var(--t-muted)" }}
            >
              {fmt(cell.plan)}
            </span>
          )
          : cell.plan_unknown ? <PlanDot /> : upcoming ? null : <span style={{ color: "var(--bgt-dash)" }}>—</span>;

        if (pk === "past") return (
          <React.Fragment key={i}>
            <td className="tabular-nums text-right px-2 py-1.5 text-[12px]" style={pBorder}>{factEl}</td>
            <td className="tabular-nums text-right px-2 py-1.5 text-[12px]" style={{ color: "var(--bgt-dash)" }}>—</td>
          </React.Fragment>
        );
        if (pk === "halves") {
          const rem = cell.plan_rest ?? (cell.plan > 0 ? Math.max(0, cell.plan - cell.fact) : 0);
          return (
            <HalvesMonthTd
              key={i}
              plan={cell.plan}
              fact={cell.fact}
              rest={rem}
              onClick={onPlanClick && cell.plan ? () => onPlanClick({ kind, label, year: p.year, month: p.month, periodLabel: p.label }) : undefined}
              title="Помесячно — нажмите, чтобы увидеть, из чего собраны «Прочие»"
            />
          );
        }
        if (pk === "current") {
          // Остаток считает бэкенд — по каждой статье внутри «Прочих»
          // отдельно. План − факт здесь врал: неоплаченная плановая
          // операция «съедалась» фактом по совсем другим статьям.
          const rem = cell.plan_rest ?? (cell.plan > 0 ? Math.max(0, cell.plan - cell.fact) : 0);
          return (
            <React.Fragment key={i}>
              <td className="tabular-nums text-right px-2 py-1.5 text-[12px]" style={pBorder}>{planEl}</td>
              <td className="tabular-nums text-right px-2 py-1.5 text-[12px]">{factEl}</td>
              <td className="tabular-nums text-right px-2 py-1.5 text-[12px]" style={{ color: rem > 0 ? "var(--t-secondary)" : "var(--bgt-dash)" }}>{rem > 0 ? fmt(rem) : (upcoming ? null : "—")}</td>
            </React.Fragment>
          );
        }
        return <td key={i} className="tabular-nums text-right px-2 py-1.5 text-[12px]" style={pBorder}>{planEl}</td>;
      })}
      <td className="tabular-nums text-right px-2 py-1.5 text-[12px] bgt-tc-plan" style={{ color: total?.plan ? "var(--t-muted)" : "var(--bgt-dash)", borderLeft: "2px solid var(--bgt-sticky-border)", background: "var(--bgt-row-bg)" }}>{total?.plan ? fmt(total.plan) : "—"}</td>
      <td className="tabular-nums text-right px-2 py-1.5 text-[12px] bgt-tc-fact" style={{ color: total?.fact ? factColor : "var(--bgt-dash)", background: "var(--bgt-row-bg)" }}>
        {total?.fact ? fmt(total.fact) : "—"}
      </td>
    </tr>
  );
}

// ── Mobile view components ───────────────────────────────────────────────────

function MobileSecHead({ label, expanded, onToggle, action, hint }: {
  label: string; expanded: boolean; onToggle: () => void; action?: React.ReactNode;
  /** Подпись рядом с названием — у долгов снимает вопрос о направлении. */
  hint?: string;
}) {
  return (
    <div
      className="flex items-center gap-1.5 px-4 py-2.5 cursor-pointer select-none border-b"
      onClick={onToggle}
      style={{ background: sectionTint(label), borderColor: "var(--app-border)", boxShadow: sectionEdge(label) }}
    >
      {expanded
        ? <ChevronDown size={12} style={{ color: "var(--t-muted)" }} />
        : <ChevronRightSm size={12} style={{ color: "var(--t-muted)" }} />}
      <span className="text-[12px] leading-none">{sectionEmoji(label)}</span>
      <span className="text-[11px] font-extrabold uppercase tracking-wider" style={{ color: "var(--t-muted)" }}>{label}</span>
      {hint && <span className="text-[10.5px]" style={{ color: "var(--t-faint)" }}>· {hint}</span>}
      {action && <span className="ml-auto" onClick={(e) => e.stopPropagation()}>{action}</span>}
    </div>
  );
}

function MobileCatRow({ row, focusPeriod, focusIdx, editing, kind, collapsed, onToggleCollapse }: {
  row: BudgetRow;
  focusPeriod: BudgetPeriod | undefined;
  focusIdx: number;
  editing: EditingProps;
  kind: "income" | "expense";
  collapsed?: boolean;
  onToggleCollapse?: (categoryId: number) => void;
}) {
  const cell = row.cells[focusIdx] ?? EMPTY_CATEGORY_CELL;
  const canEdit = !!focusPeriod?.has_manual_plan && !!row.category_id && !row.is_group;
  const key = `cat:${row.category_id}:${row.kind}:${focusPeriod?.year}:${focusPeriod?.month}`;
  const isEditing = editing.activeEditKey === key;
  const isGroup = row.is_group || row.parent_id === null;
  const hasPlan = cell.plan !== 0;
  const hasFact = cell.fact !== 0;
  const pk = focusPeriod ? getPeriodKind(focusPeriod) : "current";

  const monthOver = !!focusPeriod && monthState(focusPeriod) === "over";
  const factColor = isFactAlarming(kind, cell.fact, cell.plan, monthOver) ? "var(--c-danger-ink)" : "var(--t-primary)";

  const pct = hasPlan && pk !== "future" ? cell.fact / cell.plan : null;
  const barColor = kind === "expense"
    ? (pct !== null && pct > 1 ? "var(--c-danger-ink)" : pct !== null && pct > 0.85 ? "var(--c-warning-ink)" : "var(--app-accent)")
    : "var(--c-success-ink)";

  const planTarget: PlanEditTarget = {
    categoryId: row.category_id!,
    kind: row.kind,
    year: focusPeriod?.year ?? 0,
    month: focusPeriod?.month ?? 0,
    periodLabel: focusPeriod?.label ?? "",
    categoryTitle: row.title,
    currentAmount: cell.plan_manual,
    plannedAmount: cell.plan_planned,
    factAmount: cell.fact,
    rangeStart: focusPeriod?.range_start,
    rangeEnd: focusPeriod?.range_end,
    currentNote: cell.note ?? "",
  };

  // Группа: ручного плана нет, по нажатию на сумму — её плановые операции.
  const opensOps = !canEdit && !!row.is_group && !!row.category_id && cell.plan_planned !== 0 && !!editing.openPlannedOps;

  // Короткая форма: в строке телефона полная подпись не поместится
  const avgRub = Math.round(row.avg_fact ?? 0);
  const avgLine = avgRub > 0 ? `ср. ${fmt(avgRub)} ₽/мес` : null;

  // По половинам: под статьёй — план и остаток каждой части.
  const halvesKind = row.kind === "INCOME" ? "INCOME" : "EXPENSE";
  const openSplit = pk === "halves" && canEdit && !!editing.halves && focusPeriod ? () => editing.halves!.openSplit({
    categoryId: row.category_id!,
    kind: halvesKind,
    title: row.title,
    periodLabel: focusPeriod.label,
    year: focusPeriod.year,
    month: focusPeriod.month,
    plan: cell.plan,
    planPlanned: cell.plan_planned,
    note: cell.note ?? "",
    part1: cell.plan_part1 ?? null,
    auto: cell.plan_part1_auto,
    ...halfRules(row, editing.halves?.rows[halvesKind]),
  }) : undefined;
  let halvesLine: React.ReactNode = null;
  if (pk === "halves") {
    if (row.is_group) {
      const sums = rowPartSums(row, editing.halves?.rows[halvesKind] ?? [row], focusIdx);
      if (sums.splitCount > 0) halvesLine = <MobileHalvesLine s={sums} left />;
    } else {
      // Пустая статья (ни плана, ни факта) — без строки частей, даже если
      // она делится по настройке: иначе под каждой висело бы «— · —».
      const split = splitCell(cell);
      if (split && (hasPlan || hasFact)) halvesLine = <MobileHalvesLine s={split} onClick={openSplit} />;
      else if (!split && (hasPlan || hasFact)) halvesLine = <MobileUnsplitLine onClick={openSplit} />;
    }
  }

  return (
    <div
      className={clsx("flex items-center gap-3 border-b", row.depth > 0 ? "pl-8" : "pl-4", "pr-4 py-2.5")}
      style={{ borderColor: "var(--app-border)", background: isGroup ? "var(--bgt-row-group)" : "var(--bgt-row-bg)" }}
    >
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-1 min-w-0">
          {row.is_group && row.category_id != null && onToggleCollapse && (
            <button
              type="button"
              onClick={() => onToggleCollapse(row.category_id!)}
              className="shrink-0 -my-2 -ml-2 p-2"
              style={{ color: "var(--t-muted)", lineHeight: 0 }}
              aria-expanded={!collapsed}
              aria-label={collapsed ? `Показать подстатьи «${row.title}»` : `Скрыть подстатьи «${row.title}»`}
            >
              {collapsed ? <ChevronRightSm size={14} /> : <ChevronDown size={14} />}
            </button>
          )}
          {row.depth > 0 && <span className="text-[10px] shrink-0" style={{ color: "var(--t-faint)" }}>└</span>}
          <span
            onClick={row.is_group && row.category_id != null && onToggleCollapse ? () => onToggleCollapse(row.category_id!) : undefined}
            className={clsx(
              "text-[13px] min-w-0 line-clamp-2 break-words",
              isGroup ? "font-bold" : "font-normal",
              editing.hiddenCatIds?.has(row.category_id!) ? "opacity-40 line-through" : ""
            )}
            style={{ color: "var(--t-primary)" }}
          >
            {(() => {
              const e = (row.category_id != null ? editing.catVisual?.[row.category_id] : null) ?? getCategoryEmoji(row.title);
              return e ? <span className="mr-1">{e}</span> : null;
            })()}
            {row.title}
          </span>
          {!!cell.note && (
            <span
              className="text-amber-400 text-[9px] ml-0.5 font-bold shrink-0 cursor-pointer"
              title={`📝 ${cell.note}`}
              onClick={(e) => { e.stopPropagation(); editing.openPlanEdit(planTarget); }}
            >●</span>
          )}
        </div>
        {/* На телефоне наведения нет, поэтому среднее — подписью. */}
        {avgLine && (
          <div className="text-[10.5px] leading-tight mt-0.5 truncate" style={{ color: "var(--t-faint)" }}>
            {avgLine}
          </div>
        )}
        {halvesLine}
        {pct !== null && (
          <div className="mt-1.5 h-[3px] rounded-full overflow-hidden" style={{ background: "var(--app-border)" }}>
            <div className="h-full rounded-full" style={{ width: `${Math.min(pct * 100, 100)}%`, background: barColor }} />
          </div>
        )}
      </div>
      <div className="flex items-center justify-end gap-1 shrink-0" style={{ width: MOBILE_COL }}>
        {canEdit && (
          <button
            type="button"
            className="opacity-40 hover:opacity-100 transition-opacity hover:text-[var(--app-accent)] shrink-0"
            style={{ color: "var(--t-faint)", visibility: isEditing ? "hidden" : "visible" }}
            title="С комментарием"
            onClick={(e) => { e.stopPropagation(); editing.openPlanEdit(planTarget); }}
          >
            <Pencil size={10} />
          </button>
        )}
        <div
          className="tabular-nums text-right text-[12px]"
          style={{ color: "var(--t-primary)", cursor: canEdit || opensOps ? "pointer" : "default" }}
          onClick={canEdit && !isEditing ? () => editing.onInlineStart(key, cell.plan_manual) : opensOps ? () => editing.openPlannedOps!(planTarget) : undefined}
          role={opensOps ? "button" : undefined}
          aria-label={opensOps
            ? `Плановые операции «${row.title}»: ${fmt(cell.plan)}`
            : !isEditing && planBelowUsual(row, cell, focusPeriod) ? `${fmt(cell.plan)} — ${belowUsualText(row)}` : undefined}
        >
          {isEditing ? (
            <InlineCellInput
              value={editing.inlineValue}
              onChange={editing.onInlineChange}
              onSave={() => editing.onInlineSave(planTarget)}
              onCancel={editing.onInlineCancel}
            />
          ) : (
            <>
              {planBelowUsual(row, cell, focusPeriod) && <BelowUsualMark />}
              {hasPlan ? fmt(cell.plan) : cell.plan_unknown ? <PlanDot /> : (canEdit ? <span style={{ opacity: 0.3 }}>—</span> : "—")}
            </>
          )}
        </div>
      </div>
      <div
        className="tabular-nums text-right text-[13px] font-medium shrink-0"
        style={{ width: MOBILE_COL, color: hasFact ? factColor : "var(--bgt-dash)", cursor: hasFact && row.category_id ? "pointer" : "default" }}
        onClick={hasFact && row.category_id && focusPeriod ? () => editing.openFactDetail({
          categoryId: row.category_id!,
          categoryTitle: row.title,
          kind: row.kind,
          periodLabel: focusPeriod.label,
          dateFrom: focusPeriod.range_start,
          dateTo: focusPeriod.range_end,
          factAmount: cell.fact,
        }) : undefined}
      >
        {hasFact ? fmt(cell.fact) : "—"}
      </div>
    </div>
  );
}

function MobileGoalRow({ row, focusPeriod, focusIdx, editing, kind, goalPlanType, topSet, onOpenCell }: {
  row: BudgetGoalRow;
  focusPeriod: BudgetPeriod | undefined;
  focusIdx: number;
  editing: EditingProps;
  kind: "income" | "expense";
  goalPlanType: string;
  topSet?: Set<number>;
  onOpenCell?: (year: number, month: number, periodLabel: string) => void;
}) {
  const cell = row.cells[focusIdx] ?? { plan: 0, fact: 0, deviation: 0, note: null };
  const canEdit = !!focusPeriod?.has_manual_plan;
  const key = `goal:${row.goal_id}:${goalPlanType}:${focusPeriod?.year}:${focusPeriod?.month}`;
  const isEditing = editing.activeEditKey === key;
  const pk = focusPeriod ? getPeriodKind(focusPeriod) : "current";
  const hasPlan = cell.plan !== 0;
  const hasFact = cell.fact !== 0;

  // Накопления и «взять из отложенного»: больше или меньше плана — не «плохо», цветом не оцениваем
  const factColor = "var(--t-primary)";

  const pct = hasPlan && pk !== "future" ? cell.fact / cell.plan : null;
  const barColor = kind === "expense"
    ? (pct !== null && pct > 1 ? "var(--c-danger-ink)" : pct !== null && pct > 0.85 ? "var(--c-warning-ink)" : "var(--app-accent)")
    : "var(--c-success-ink)";

  const target: PlanEditTarget = {
    categoryId: 0,
    kind: kind === "income" ? "INCOME" : "EXPENSE",
    year: focusPeriod?.year ?? 0,
    month: focusPeriod?.month ?? 0,
    periodLabel: focusPeriod?.label ?? "",
    categoryTitle: row.title,
    currentAmount: cell.plan,
    currentNote: cell.note ?? "",
    goalId: row.goal_id,
    goalPlanType,
  };

  const avgRub = Math.round(row.avg_fact ?? 0);
  const avgLine = avgRub > 0 ? `ср. ${fmt(avgRub)} ₽/мес` : null;

  return (
    <div
      className="flex items-center gap-3 pl-4 pr-4 py-2.5 border-b"
      style={{ borderColor: "var(--app-border)", background: "var(--bgt-row-bg)" }}
    >
      <div className="flex-1 min-w-0">
        <span className="text-[13px] line-clamp-2 break-words font-normal" style={{ color: "var(--t-secondary)" }}>
          {(() => { const e = getCategoryEmoji(row.title); return e ? <span className="mr-1">{e}</span> : null; })()}
          {row.title}
        </span>
        {/* Как у статей: на телефоне наведения нет, среднее — подписью. */}
        {avgLine && (
          <div className="text-[10.5px] leading-tight mt-0.5 truncate" style={{ color: "var(--t-faint)" }}>
            {avgLine}
          </div>
        )}
        {pct !== null && (
          <div className="mt-1.5 h-[3px] rounded-full overflow-hidden" style={{ background: "var(--app-border)" }}>
            <div className="h-full rounded-full" style={{ width: `${Math.min(pct * 100, 100)}%`, background: barColor }} />
          </div>
        )}
      </div>
      <div className="flex items-center justify-end gap-1 shrink-0" style={{ width: MOBILE_COL }}>
        {canEdit && (
          <button
            type="button"
            className="opacity-40 hover:opacity-100 transition-opacity hover:text-[var(--app-accent)] shrink-0"
            style={{ color: "var(--t-faint)", visibility: isEditing ? "hidden" : "visible" }}
            title="С комментарием"
            onClick={(e) => { e.stopPropagation(); editing.openPlanEdit(target); }}
          >
            <Pencil size={10} />
          </button>
        )}
        <div
          className="tabular-nums text-right text-[12px]"
          /* Расчётное по накопительному плану — акцентом и пунктиром,
             как в табличном виде. */
          style={{
            color: cell.is_computed ? "var(--app-accent)" : "var(--t-primary)",
            borderBottom: cell.is_computed ? "1px dashed var(--app-accent)" : undefined,
            fontWeight: topSet?.has(row.goal_id) ? 700 : undefined,
            cursor: canEdit ? "pointer" : "default",
          }}
          title={cell.is_computed ? "Посчитано по накопительному плану цели" : undefined}
          onClick={
            canEdit && !isEditing
              ? () => {
                  if (onOpenCell && focusPeriod) {
                    onOpenCell(focusPeriod.year, focusPeriod.month, focusPeriod.label);
                    return;
                  }
                  editing.onInlineStart(key, cell.plan);
                }
              : undefined
          }
        >
          {isEditing ? (
            <InlineCellInput
              value={editing.inlineValue}
              onChange={editing.onInlineChange}
              onSave={() => editing.onInlineSave(target)}
              onCancel={editing.onInlineCancel}
            />
          ) : (
            hasPlan ? fmt(cell.plan) : (canEdit ? <span style={{ opacity: 0.3 }}>—</span> : "—")
          )}
        </div>
      </div>
      <div
        className="tabular-nums text-right text-[13px] font-medium shrink-0"
        style={{ width: MOBILE_COL, color: hasFact ? factColor : "var(--bgt-dash)" }}
        title={(cell.fact_prepaid ?? 0) > 0 ? `Внесено заранее: ${fmt(cell.fact_prepaid!)}` : undefined}
      >
        {(cell.fact_prepaid ?? 0) > 0 && (
          <Clock3 size={9} className="inline-block mr-0.5 align-[-1px] opacity-60" />
        )}
        {hasFact ? fmt(cell.fact) : "—"}
      </div>
    </div>
  );
}

function MobileTotRow({ label, totals, kind, monthOver, neutralFact }: {
  label: string;
  totals: SectionTotals;
  kind: "income" | "expense" | "neutral";
  monthOver?: boolean;
  /** Накопления, «взять из отложенного», долги: факт без оценки цветом. */
  neutralFact?: boolean;
}) {
  const total = totals.total;
  const hasFact = total.fact !== 0;
  const hasPlan = total.plan !== 0;
  const factColor = isFactAlarming(neutralFact ? "neutral" : kind, total.fact, total.plan, !!monthOver)
    ? "var(--c-danger-ink)" : "var(--t-primary)";

  return (
    <div
      className="flex items-center gap-3 px-4 py-2.5 border-b"
      style={{ borderColor: "var(--app-border)", borderTop: "2px solid var(--app-accent)", background: "var(--bgt-totals-bg)" }}
    >
      <div className="flex-1 text-[12px] font-extrabold" style={{ color: "var(--app-accent-ink)" }}>{label}</div>
      <div className="tabular-nums text-right text-[12px] font-semibold shrink-0" style={{ width: MOBILE_COL, color: "var(--t-secondary)" }}>
        {hasPlan ? fmt(total.plan) : "—"}
      </div>
      <div className="tabular-nums text-right text-[13px] font-bold shrink-0" style={{ width: MOBILE_COL, color: hasFact ? factColor : "var(--bgt-dash)" }}>
        {hasFact ? fmt(total.fact) : "—"}
      </div>
    </div>
  );
}

function MobileOtherRow({ label, kind, cells, focusPeriod, focusIdx, onFactClick, onPlanClick, shownCategoryIds }: {
  label: string;
  kind: "INCOME" | "EXPENSE";
  cells?: BudgetCell[];
  focusPeriod: BudgetPeriod | undefined;
  focusIdx: number;
  onFactClick: (target: FactDetailTarget) => void;
  onPlanClick?: (target: OtherPlanTarget) => void;
  shownCategoryIds?: number[];
}) {
  const cell = cells?.[focusIdx] ?? ({ plan: 0, fact: 0, deviation: 0 } as BudgetCell);
  // Без оценки цветом: план «Прочих» собран из других статей
  const factColor = "var(--t-secondary)";
  const hasFact = cell.fact !== 0;

  return (
    <div
      className="flex items-center gap-3 pl-4 pr-4 py-2.5 border-b italic"
      style={{ borderColor: "var(--app-border)", background: "var(--bgt-row-bg)" }}
    >
      <div className="flex-1 text-[13px] truncate" style={{ color: "var(--t-faint)" }}>{label}</div>
      <div
        className="tabular-nums text-right text-[12px] shrink-0"
        style={{ width: MOBILE_COL, color: cell.plan ? "var(--t-muted)" : "var(--bgt-dash)" }}
        onClick={cell.plan && onPlanClick && focusPeriod ? () => onPlanClick({
          kind, label, year: focusPeriod.year, month: focusPeriod.month,
          periodLabel: focusPeriod.label,
        }) : undefined}
      >
        {cell.plan ? fmt(cell.plan) : cell.plan_unknown ? <PlanDot /> : "—"}
      </div>
      <div
        className="tabular-nums text-right text-[13px] font-medium shrink-0"
        style={{ width: MOBILE_COL, color: hasFact ? factColor : "var(--bgt-dash)", cursor: hasFact ? "pointer" : "default" }}
        onClick={hasFact && focusPeriod ? () => onFactClick({
          categoryId: -1,
          categoryTitle: label,
          kind,
          periodLabel: focusPeriod.label,
          dateFrom: focusPeriod.range_start,
          dateTo: focusPeriod.range_end,
          factAmount: cell.fact,
          excludeCategoryIds: shownCategoryIds,
        }) : undefined}
      >
        {hasFact ? fmt(cell.fact) : "—"}
      </div>
    </div>
  );
}

function MobileResultRow({ result }: { result: BudgetMatrix["result"] }) {
  const total = result.total;
  const planColor = total.plan >= 0 ? "rgb(52 211 153)" : "rgb(248 113 113)";
  const factColor = total.fact >= 0 ? "rgb(52 211 153)" : "rgb(248 113 113)";

  return (
    <div
      className="flex items-center gap-3 px-4 py-3"
      style={{ background: "var(--app-sidebar-bg)", borderTop: "2px solid var(--app-border)" }}
    >
      <div className="flex-1 text-[11px] font-bold uppercase tracking-wider" style={{ color: "var(--t-primary)" }}>
        Результат
      </div>
      <div className="tabular-nums text-right text-[13px] font-semibold shrink-0" style={{ width: MOBILE_COL, color: planColor }}>
        {fmtSigned(total.plan)}
      </div>
      <div className="tabular-nums text-right text-[13px] font-semibold shrink-0" style={{ width: MOBILE_COL, color: factColor }}>
        {fmtSigned(total.fact)}
      </div>
    </div>
  );
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function BudgetMatrixPage() {
  const today = new Date();
  const [year, setYear] = useState(today.getFullYear());
  const [month, setMonth] = useState(today.getMonth() + 1);
  // По умолчанию: телефон — 1 месяц всегда (полные колонки П/Ф/Ост), ПК — 6 месяцев.
  // На мобиле выбор периода скрыт, так что rangeCount там остаётся 1.
  const [rangeCount, setRangeCount] = useState(() =>
    typeof window !== "undefined" && window.innerWidth < 768 ? 1 : 6
  );

  // Section collapse — persisted in localStorage
  // Долги свёрнуты по умолчанию: это справка, а не то, что правят каждый
  // день. Ключи новые (debtInOpen/debtOutOpen) — чтобы у тех, у кого в
  // localStorage лежит старый debtsOpen: true, блоки тоже были закрыты.
  const [sections, setSectionsState] = useState<{ incomeOpen: boolean; expenseOpen: boolean; goalsOpen: boolean; withdrawOpen: boolean; debtInOpen: boolean; debtOutOpen: boolean }>(() => {
    try {
      const s = JSON.parse(localStorage.getItem("bgt_sections") || "{}");
      // Доходы при каждом открытии свёрнуты (просьба юзера 24.12): их правят
      // редко, а итог виден и у свёрнутого блока. Раскрыли — до ухода с экрана.
      return { incomeOpen: false, expenseOpen: s.expenseOpen ?? true, goalsOpen: s.goalsOpen ?? true, withdrawOpen: s.withdrawOpen ?? true, debtInOpen: s.debtInOpen ?? false, debtOutOpen: s.debtOutOpen ?? false };
    } catch { return { incomeOpen: false, expenseOpen: true, goalsOpen: true, withdrawOpen: true, debtInOpen: false, debtOutOpen: false }; }
  });

  function setSections(updater: (prev: typeof sections) => typeof sections) {
    setSectionsState(prev => {
      const next = updater(prev);
      try { localStorage.setItem("bgt_sections", JSON.stringify(next)); } catch {}
      return next;
    });
  }

  const { incomeOpen, expenseOpen, goalsOpen, withdrawOpen, debtInOpen, debtOutOpen } = sections;
  const setIncomeOpen  = (v: boolean) => setSections(p => ({ ...p, incomeOpen: v }));
  const setExpenseOpen = (v: boolean) => setSections(p => ({ ...p, expenseOpen: v }));
  const setGoalsOpen   = (v: boolean) => setSections(p => ({ ...p, goalsOpen: v }));
  const setWithdrawOpen= (v: boolean) => setSections(p => ({ ...p, withdrawOpen: v }));
  const setDebtInOpen  = (v: boolean) => setSections(p => ({ ...p, debtInOpen: v }));
  const setDebtOutOpen = (v: boolean) => setSections(p => ({ ...p, debtOutOpen: v }));

  const [planEditTarget, setPlanEditTarget] = useState<PlanEditTarget | null>(null);
  const [factDetailTarget, setFactDetailTarget] = useState<FactDetailTarget | null>(null);
  const [showHidden, setShowHidden] = useState(false);
  // «По половинам» — помнит устройство (страница рисуется только в браузере).
  const [halvesOn, setHalvesOn] = useState<boolean>(() => {
    try { return localStorage.getItem(HALVES_KEY) === "1"; } catch { return false; }
  });
  function toggleHalves() {
    const next = !halvesOn;
    setHalvesOn(next);
    try { localStorage.setItem(HALVES_KEY, next ? "1" : "0"); } catch { /* приватный режим */ }
  }
  const [splitTarget, setSplitTarget] = useState<HalvesSplitTarget | null>(null);
  const [density, setDensityState] = useState<Density>(readDensity);
  // Свёрнутые группы статей (Квартира, Подписки…) — на устройстве, как и разделы
  const [collapsedGroups, setCollapsedGroups] = useState<Set<number>>(() => {
    try {
      const ids: unknown = JSON.parse(localStorage.getItem(COLLAPSED_KEY) || "[]");
      return new Set(Array.isArray(ids) ? ids.filter((x): x is number => typeof x === "number") : []);
    } catch { return new Set(); }
  });
  function setAllGroups(collapse: boolean, ids: number[]) {
    const next = collapse ? new Set(ids) : new Set<number>();
    setCollapsedGroups(next);
    try { localStorage.setItem(COLLAPSED_KEY, JSON.stringify([...next])); } catch {}
  }
  function toggleGroup(categoryId: number) {
    setCollapsedGroups((prev) => {
      const next = new Set(prev);
      if (next.has(categoryId)) next.delete(categoryId); else next.add(categoryId);
      try { localStorage.setItem(COLLAPSED_KEY, JSON.stringify([...next])); } catch {}
      return next;
    });
  }
  function setDensity(d: Density) {
    setDensityState(d);
    try { localStorage.setItem(DENSITY_KEY, d); } catch {}
  }

  // Inline editing
  const [activeEditKey, setActiveEditKey] = useState<string | null>(null);
  const [inlineValue, setInlineValue] = useState("");

  function handleInlineStart(key: string, currentValue: number, initialStr?: string) {
    setActiveEditKey(key);
    setInlineValue(initialStr !== undefined ? initialStr : (currentValue ? String(Math.round(currentValue)) : ""));
  }

  async function handleInlineSave(target: PlanEditTarget) {
    const val = inlineValue;
    setActiveEditKey(null);
    setInlineValue("");
    await savePlan(target, val, target.currentNote, false);
  }

  function handleInlineCancel() {
    setActiveEditKey(null);
    setInlineValue("");
  }

  // ── Drag-and-drop reorder state ──
  const dragSrc = useRef<{ catId: number; parentId: number | null } | null>(null);
  const [dragOver, setDragOver] = useState<{ id: number; pos: "before" | "after" | "invalid" | "end" } | null>(null);

  const onDragStart = useCallback((e: React.DragEvent, catId: number, parentId: number | null) => {
    dragSrc.current = { catId, parentId };
    e.dataTransfer.effectAllowed = "move";
  }, []);

  const onDragOver = useCallback((e: React.DragEvent, catId: number, parentId: number | null) => {
    if (!dragSrc.current || dragSrc.current.catId === catId) return;
    e.preventDefault();
    if (dragSrc.current.parentId !== parentId) {
      e.dataTransfer.dropEffect = "none";
      setDragOver({ id: catId, pos: "invalid" });
      return;
    }
    e.dataTransfer.dropEffect = "move";
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    const pos = e.clientY < r.top + r.height / 2 ? "before" : "after";
    setDragOver({ id: catId, pos });
  }, []);

  const onDragLeave = useCallback((e: React.DragEvent) => {
    if (!e.currentTarget.contains(e.relatedTarget as Node)) {
      setDragOver(null);
    }
  }, []);

  const onDragEnd = useCallback((_e: React.DragEvent) => {
    setDragOver(null);
    dragSrc.current = null;
  }, []);

  async function handleDrop(e: React.DragEvent, targetCatId: number, rows: BudgetRow[]) {
    e.preventDefault();
    const pos = dragOver?.pos;
    setDragOver(null);
    if (!dragSrc.current || dragSrc.current.catId === targetCatId) return;
    if (pos === "invalid") { dragSrc.current = null; return; }

    const srcId = dragSrc.current.catId;
    const srcParentId = dragSrc.current.parentId;
    dragSrc.current = null;

    const tgtRow = rows.find(r => r.category_id === targetCatId);
    if (!tgtRow || tgtRow.parent_id !== srcParentId) return;

    const siblings = rows.filter(r => r.category_id && r.parent_id === srcParentId);
    const ids = siblings.map(r => r.category_id!);
    const srcIdx = ids.indexOf(srcId);
    if (srcIdx < 0) return;

    ids.splice(srcIdx, 1);
    let insertIdx = ids.indexOf(targetCatId);
    if (insertIdx < 0) return;
    if (pos === "after") insertIdx += 1;
    ids.splice(insertIdx, 0, srcId);

    const items = ids.map((id, i) => ({ category_id: id, sort_order: i }));
    await api.post("/api/v2/categories/reorder", { items });
    qc.invalidateQueries({ queryKey: ["budget-matrix"] });
  }

  async function handleDropEnd(rows: BudgetRow[]) {
    setDragOver(null);
    if (!dragSrc.current) return;
    const srcId = dragSrc.current.catId;
    const parentId = dragSrc.current.parentId;
    dragSrc.current = null;

    const siblings = rows.filter(r => r.category_id && r.parent_id === parentId);
    const ids = siblings.map(r => r.category_id!);
    const srcIdx = ids.indexOf(srcId);
    if (srcIdx < 0) return;

    ids.splice(srcIdx, 1);
    ids.push(srcId);

    const items = ids.map((id, i) => ({ category_id: id, sort_order: i }));
    await api.post("/api/v2/categories/reorder", { items });
    qc.invalidateQueries({ queryKey: ["budget-matrix"] });
  }

  const qc = useQueryClient();

  // ── Goal drag-and-drop (withdrawal + savings sections) ──
  const dragSrcGoal = useRef<number | null>(null);
  const [dragOverGoal, setDragOverGoal] = useState<{ id: number; pos: "before" | "after" } | null>(null);

  const onGoalDragStart = useCallback((e: React.DragEvent, goalId: number) => {
    dragSrcGoal.current = goalId;
    e.dataTransfer.effectAllowed = "move";
  }, []);

  const onGoalDragOver = useCallback((e: React.DragEvent, goalId: number) => {
    if (!dragSrcGoal.current || dragSrcGoal.current === goalId) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = "move";
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    const pos = e.clientY < r.top + r.height / 2 ? "before" : "after";
    setDragOverGoal({ id: goalId, pos });
  }, []);

  const onGoalDragLeave = useCallback((e: React.DragEvent) => {
    if (!e.currentTarget.contains(e.relatedTarget as Node)) setDragOverGoal(null);
  }, []);

  const onGoalDragEnd = useCallback((_e: React.DragEvent) => {
    setDragOverGoal(null);
    dragSrcGoal.current = null;
  }, []);

  async function handleGoalDrop(e: React.DragEvent, targetGoalId: number, rows: BudgetGoalRow[]) {
    e.preventDefault();
    const pos = dragOverGoal?.pos;
    setDragOverGoal(null);
    if (!dragSrcGoal.current || dragSrcGoal.current === targetGoalId) return;
    const srcId = dragSrcGoal.current;
    dragSrcGoal.current = null;

    const ids = rows.map(r => r.goal_id);
    const srcIdx = ids.indexOf(srcId);
    if (srcIdx < 0) return;
    ids.splice(srcIdx, 1);
    let insertIdx = ids.indexOf(targetGoalId);
    if (insertIdx < 0) return;
    if (pos === "after") insertIdx += 1;
    ids.splice(insertIdx, 0, srcId);

    const items = ids.map((id, i) => ({ goal_id: id, sort_order: i }));
    await api.patch("/api/v2/goals/reorder", items);
    qc.invalidateQueries({ queryKey: ["budget-matrix"] });
  }

  async function handleGoalDropEnd(rows: BudgetGoalRow[]) {
    setDragOverGoal(null);
    if (!dragSrcGoal.current) return;
    const srcId = dragSrcGoal.current;
    dragSrcGoal.current = null;
    const ids = rows.map(r => r.goal_id);
    const srcIdx = ids.indexOf(srcId);
    if (srcIdx < 0) return;
    ids.splice(srcIdx, 1);
    ids.push(srcId);
    const items = ids.map((id, i) => ({ goal_id: id, sort_order: i }));
    await api.patch("/api/v2/goals/reorder", items);
    qc.invalidateQueries({ queryKey: ["budget-matrix"] });
  }

  async function savePlan(
    target: PlanEditTarget, amount: string, note: string,
    copyForward: boolean, forwardMonths = 0,
  ) {
    // Список (год, месяц): «до конца года» либо «на N месяцев вперёд» (через границу года)
    const months: { y: number; m: number }[] = [{ y: target.year, m: target.month }];
    if (copyForward) {
      for (let m = target.month + 1; m <= 12; m++) months.push({ y: target.year, m });
    } else if (forwardMonths > 0) {
      let y = target.year, m = target.month;
      for (let i = 0; i < forwardMonths; i++) {
        m++;
        if (m > 12) { m = 1; y++; }
        months.push({ y, m });
      }
    }

    if (target.goalId) {
      // Goal/withdrawal plan
      for (const p of months) {
        await api.post("/api/v2/budget/goal-plan", {
          year: p.y, month: p.m,
          lines: [{ goal_id: target.goalId, plan_amount: amount || "0", note: note || null }],
          plan_type: target.goalPlanType || "goal",
        });
      }
    } else {
      // Category plan
      const line = { category_id: target.categoryId, kind: target.kind, plan_amount: amount || "0", note: note || null };
      for (const p of months) {
        await api.post("/api/v2/budget/plan", { year: p.y, month: p.m, lines: [line] });
      }
    }
    qc.invalidateQueries({ queryKey: ["budget-matrix"] });
  }

  const { data, isPending, isError } = useQuery<BudgetMatrix>({
    queryKey: ["budget-matrix", year, month, rangeCount, showHidden],
    queryFn: () =>
      api.get<BudgetMatrix>(
        `/api/v2/budget/matrix?year=${year}&month=${month}&range_count=${rangeCount}`
        + `&show_hidden=${showHidden}&avg_months=${AVG_MONTHS}`
      ),
    staleTime: 30_000,
  });

  function goBack() {
    let m = month - rangeCount;
    let y = year;
    while (m < 1) { m += 12; y--; }
    setMonth(m); setYear(y);
  }
  function goForward() {
    let m = month + rangeCount;
    let y = year;
    while (m > 12) { m -= 12; y++; }
    setMonth(m); setYear(y);
  }

  const hiddenCatIds = new Set(data?.hidden_category_ids ?? []);
  const hiddenGoalIds = new Set(data?.hidden_goal_ids ?? []);
  const hiddenWGoalIds = new Set(data?.hidden_withdrawal_goal_ids ?? []);

  async function toggleGoalVisibility(goalId: number, section: "goal" | "withdrawal") {
    const ids = section === "withdrawal" ? hiddenWGoalIds : hiddenGoalIds;
    const isHidden = ids.has(goalId);
    await api.post("/api/v2/budget/toggle-goal-visibility", {
      goal_id: goalId,
      hidden: !isHidden,
      section,
    });
    qc.invalidateQueries({ queryKey: ["budget-matrix"] });
  }

  async function toggleVisibility(categoryId: number) {
    const isHidden = hiddenCatIds.has(categoryId);
    await api.post("/api/v2/budget/toggle-visibility", {
      category_id: categoryId,
      hidden: !isHidden,
    });
    qc.invalidateQueries({ queryKey: ["budget-matrix"] });
  }

  // ── CSV export ──

  function downloadCSV() {
    if (!data) return;
    const ps = periods;
    const hdr = ["Категория", ...ps.flatMap(p => {
      const k = baseKind(getPeriodKind(p));
      const lbl = periodShortLabel(p);
      if (k === "past") return [`${lbl} Ф`, `${lbl} Δ`];
      if (k === "current") return [`${lbl} П`, `${lbl} Ф`, `${lbl} Ост`];
      return [`${lbl} П`];
    }), "Итого П", "Итого Ф"];

    const rowToCsv = (title: string, cells: BudgetCell[], total: BudgetCell) =>
      [title, ...cells.slice(0, rangeCount).flatMap((c, i) => {
        const k = baseKind(getPeriodKind(ps[i]));
        if (k === "past") return [fmt(c.fact), fmtSigned(c.deviation)];
        if (k === "current") return [fmt(c.plan), fmt(c.fact), fmt(c.plan - c.fact)];
        return [fmt(c.plan)];
      }), fmt(total.plan), fmt(total.fact)];

    const rows: string[][] = [hdr];
    rows.push(["ДОХОДЫ"]);
    data.income_rows.forEach(r => rows.push(rowToCsv(r.title, r.cells, r.total)));
    rows.push(["ВЗЯТЬ ИЗ ОТЛОЖЕННОГО"]);
    data.withdrawal_rows.forEach(r => rows.push(rowToCsv(r.title, r.cells, r.total)));
    rows.push(["РАСХОДЫ"]);
    data.expense_rows.forEach(r => rows.push(rowToCsv(r.title, r.cells, r.total)));
    rows.push(["ОТЛОЖИТЬ"]);
    data.goal_rows.forEach(r => rows.push(rowToCsv(r.title, r.cells, r.total)));

    const csv = rows.map(r => r.map(c => `"${String(c).replace(/"/g, '""')}"`).join(",")).join("\r\n");
    const blob = new Blob(["﻿" + csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = `budget_${year}_${String(month).padStart(2,"0")}_${rangeCount}m.csv`;
    a.click(); URL.revokeObjectURL(url);
  }

  // ── Tab navigation (needs data) ──

  const editableKeys = React.useMemo(() => {
    if (!data) return [];
    const ps = data.periods;
    const keys: string[] = [];
    if (incomeOpen) {
      for (const row of data.income_rows) {
        if (!row.category_id || row.is_group) continue;
        ps.forEach(p => { if (p.has_manual_plan) keys.push(`cat:${row.category_id}:${row.kind}:${p.year}:${p.month}`); });
      }
    }
    if (withdrawOpen) {
      for (const row of data.withdrawal_rows) {
        ps.forEach(p => { if (p.has_manual_plan) keys.push(`goal:${row.goal_id}:withdrawal:${p.year}:${p.month}`); });
      }
    }
    if (expenseOpen) {
      for (const row of data.expense_rows) {
        if (!row.category_id || row.is_group) continue;
        ps.forEach(p => { if (p.has_manual_plan) keys.push(`cat:${row.category_id}:${row.kind}:${p.year}:${p.month}`); });
      }
    }
    if (goalsOpen) {
      for (const row of data.goal_rows) {
        ps.forEach(p => { if (p.has_manual_plan) keys.push(`goal:${row.goal_id}:goal:${p.year}:${p.month}`); });
      }
    }
    return keys;
  }, [data, incomeOpen, expenseOpen, goalsOpen, withdrawOpen]);

  function getEditableValue(key: string): string {
    if (!data) return "";
    const parts = key.split(":");
    let plan = 0;
    if (parts[0] === "cat") {
      const catId = parseInt(parts[1]);
      const kind = parts[2];
      const yr = parseInt(parts[3]);
      const mo = parseInt(parts[4]);
      for (const rows of [data.income_rows, data.expense_rows]) {
        const row = rows.find(r => r.category_id === catId && r.kind === kind);
        if (row) {
          const pi = data.periods.findIndex(p => p.year === yr && p.month === mo);
          // Редактируется ручная строка (плановые операции идут сверху)
          if (pi >= 0) plan = row.cells[pi]?.plan_manual ?? 0;
          break;
        }
      }
    } else {
      const goalId = parseInt(parts[1]);
      const yr = parseInt(parts[3]);
      const mo = parseInt(parts[4]);
      for (const row of [...data.goal_rows, ...data.withdrawal_rows]) {
        if (row.goal_id === goalId) {
          const pi = data.periods.findIndex(p => p.year === yr && p.month === mo);
          if (pi >= 0) plan = row.cells[pi]?.plan ?? 0;
          break;
        }
      }
    }
    return plan ? String(Math.round(plan)) : "";
  }

  function handleTabNav(dir: "next" | "prev", fromKey: string, savedTarget: PlanEditTarget) {
    const val = inlineValue;
    setActiveEditKey(null);
    setInlineValue("");
    savePlan(savedTarget, val, savedTarget.currentNote, false);
    const idx = editableKeys.indexOf(fromKey);
    if (idx < 0) return;
    const nextIdx = dir === "next" ? idx + 1 : idx - 1;
    if (nextIdx < 0 || nextIdx >= editableKeys.length) return;
    const nextKey = editableKeys[nextIdx];
    setActiveEditKey(nextKey);
    setInlineValue(getEditableValue(nextKey));
  }

  // В useMemo, иначе новый массив на каждый рендер ломает мемоизацию
  // всего, что ниже по дереву зависит от periods.
  const periods = React.useMemo(() => data?.periods ?? [], [data]);
  // Один месяц на экране → показываем его колонками текущего месяца (П/Ф/Ост).
  // Ставим до любых вызовов getPeriodKind ниже (мемо/JSX/дочерние компоненты).
  setSingleMonthAsCurrent(periods.length === 1);
  // По половинам: один месяц на экране — он, несколько — только текущий.
  const halvesIdx = halvesTargetIndex(periods, halvesOn);
  setHalvesTarget(halvesIdx >= 0 ? periods[halvesIdx] : null);

  // Закрытые статьи/цели на период — «больше сюда не потрачу/не отложу»
  const { data: closuresData } = useQuery<Schemas["BudgetClosureOut"][]>({
    queryKey: ["budget-closures"],
    queryFn: () => api.get("/api/v2/budget/closures"),
    staleTime: 30_000,
  });
  const closureSet = React.useMemo(
    () => new Set((closuresData ?? []).map((c) => `${c.entity_type}:${c.entity_id}:${c.year}:${c.month}`)),
    [closuresData],
  );

  // «Свободно» по частям и итоги разделов месяца, разбитого на половины.
  const halvesSum = React.useMemo(() => {
    const p = periods[halvesIdx];
    if (!data || !p) return null;
    return halvesSummary(
      data.income_rows, data.expense_rows, halvesIdx,
      (id) => closureSet.has(`category:${id}:${p.year}:${p.month}`),
    );
  }, [data, periods, halvesIdx, closureSet]);

  // Остаток («Ост») = сумма ПОЛОЖИТЕЛЬНЫХ остатков по листовым статьям.
  // Перевыполнил план (заработал/потратил/отложил больше) → статья даёт 0,
  // а не минус: перевыполнение не уходит в общий итог. Закрыл статью → 0
  // (больше сюда не жду). Прошлые периоды остатка не имеют.
  // Группа = остаток собственной части (план/факт прямо на группе) + Σ остатков
  // подстатей (Вариант A). Раздел = Σ всех частей по разу + «Прочие».
  const rem = React.useMemo(() => {
    const n = periods.length;
    const zeros = () => new Array(n).fill(0);
    // План − факт и у будущих месяцев: у дальнего месяца факт не показан,
    // но доход, полученный заранее, не должен попасть в прогноз второй раз.
    const clamp = cellRemainder;
    const closed = (type: string, id: number, p: BudgetPeriod) =>
      closureSet.has(`${type}:${id}:${p.year}:${p.month}`);

    const catRem: Record<number, number[]> = {};
    const goalRem: Record<number, number[]> = {};
    const wdRem: Record<number, number[]> = {};
    const section = {
      income: zeros(), expense: zeros(), goal: zeros(), withdrawal: zeros(),
      // Долги считаются отдельно и в income/expense не входят: платёж по
      // долгу уже учтён операцией в строке статьи, и сложение задвоило бы.
      debtIn: zeros(), debtOut: zeros(),
    };

    const cats = (rows: BudgetRow[] | undefined, sec: "income" | "expense") => {
      const r = categoryRemainders(
        rows ?? [], n,
        (cell, i) => clamp(cell, baseKind(getPeriodKind(periods[i]))),
        (id, i) => closed("category", id, periods[i]),
      );
      Object.assign(catRem, r.byCategory);
      for (let i = 0; i < n; i++) section[sec][i] += r.section[i];
    };
    cats(data?.income_rows, "income");
    cats(data?.expense_rows, "expense");

    // «Прочие» — мешок из нескольких статей, его остаток посчитан
    // постатейно на бэкенде; общий clamp тут занижал бы итог раздела.
    const other = (o: { cells: BudgetCell[] } | undefined, sec: "income" | "expense") => {
      for (let i = 0; i < n; i++) {
        const cell = o?.cells?.[i];
        const pk = getPeriodKind(periods[i]);
        if (!cell || pk === "past") continue;
        section[sec][i] += cell.plan_rest ?? Math.max(0, cell.plan - cell.fact);
      }
    };
    other(data?.other_income, "income");
    other(data?.other_expense, "expense");

    const goals = (rows: BudgetGoalRow[] | undefined, type: string, sec: "goal" | "withdrawal", map: Record<number, number[]>) => {
      for (const row of rows ?? []) {
        const arr = zeros();
        for (let i = 0; i < n; i++) {
          const p = periods[i];
          arr[i] = closed(type, row.goal_id, p) ? 0 : clamp(row.cells[i], baseKind(getPeriodKind(p)));
          section[sec][i] += arr[i];
        }
        map[row.goal_id] = arr;
      }
    };
    goals(data?.goal_rows, "goal", "goal", goalRem);
    goals(data?.withdrawal_rows, "withdrawal", "withdrawal", wdRem);

    const debts = (rows: BudgetDebtRow[] | undefined, sec: "debtIn" | "debtOut") => {
      for (const row of rows ?? []) {
        for (let i = 0; i < n; i++) {
          section[sec][i] += clamp(row.cells[i], baseKind(getPeriodKind(periods[i])));
        }
      }
    };
    debts(data?.debt_lent?.rows, "debtIn");
    debts(data?.debt_borrowed?.rows, "debtOut");

    return { section, catRem, goalRem, wdRem };
  }, [data, periods, closureSet]);

  // Focus period for mobile view: prefer current, then last past, then first period
  const focusIdx = React.useMemo(() => {
    const ci = periods.findIndex(p => isOpenKind(getPeriodKind(p)));
    if (ci >= 0) return ci;
    for (let i = periods.length - 1; i >= 0; i--) {
      if (getPeriodKind(periods[i]) === "past") return i;
    }
    return 0;
  }, [periods]);
  const focusPeriod = periods[focusIdx];
  // Группы статей на экране — для «свернуть все / развернуть все»
  const groupIds = React.useMemo(
    () => [...(data?.income_rows ?? []), ...(data?.expense_rows ?? [])]
      .filter((r) => r.is_group && r.category_id != null)
      .map((r) => r.category_id as number),
    [data],
  );
  const allGroupsCollapsed = groupIds.length > 0 && groupIds.every((id) => collapsedGroups.has(id));
  const toggleAllGroups = () => setAllGroups(!allGroupsCollapsed, groupIds);
  const allGroupsLabel = allGroupsCollapsed ? "Развернуть все группы" : "Свернуть все группы";
  const focusOver = !!focusPeriod && monthState(focusPeriod) === "over";

  const fmtPeriodLabel = periodShortLabel;
  const periodLabel = periods.length > 0
    ? `${fmtPeriodLabel(periods[0])} — ${fmtPeriodLabel(periods[periods.length - 1])}`
    : `${month}/${year}`;

  // Dynamic column count based on period kind
  const periodCols = periods.reduce((sum, p) => sum + periodColCount(getPeriodKind(p)), 0);
  const totalCols = 1 + periodCols + 2; // category + period cols + итого (П+Ф)

  // Compute max plan per period for heatmap
  // Крупняк периода выделяется жирным: топ-10 расходов и топ-3 доходов
  // (группы не считаем — они агрегируют детей и задвоили бы список)
  const topByPeriod = (rows: BudgetRow[] | undefined, pi: number, n: number): Set<number> => {
    const candidates = (rows ?? [])
      .filter((r) => r.category_id != null && !r.is_group && Math.abs(r.cells[pi]?.plan ?? 0) > 0)
      .sort((a, b) => Math.abs(b.cells[pi].plan) - Math.abs(a.cells[pi].plan))
      .slice(0, n);
    return new Set(candidates.map((r) => r.category_id!));
  };
  const topExpenseByPeriod: Set<number>[] = periods.map((_, pi) => topByPeriod(data?.expense_rows, pi, 10));
  const topIncomeByPeriod: Set<number>[] = periods.map((_, pi) => topByPeriod(data?.income_rows, pi, 3));
  const topGoalsByPeriod = (rows: { goal_id: number; cells: BudgetCell[] }[] | undefined, n: number): Set<number>[] =>
    periods.map((_, pi) => {
      const top = (rows ?? [])
        .filter((r) => Math.abs(r.cells[pi]?.plan ?? 0) > 0)
        .sort((a, b) => Math.abs(b.cells[pi].plan) - Math.abs(a.cells[pi].plan))
        .slice(0, n);
      return new Set(top.map((r) => r.goal_id));
    });
  const topGoalByPeriod: Set<number>[] = topGoalsByPeriod(data?.goal_rows, 3);
  const [planGoal, setPlanGoal] = useState<{ id: number; title: string } | null>(null);
  const [plansOpen, setPlansOpen] = useState(false);
  const [cellTarget, setCellTarget] = useState<GoalPlanCellTarget | null>(null);
  const [otherPlanTarget, setOtherPlanTarget] = useState<OtherPlanTarget | null>(null);
  const [opsTarget, setOpsTarget] = useState<PlanEditTarget | null>(null);
  const topWithdrawByPeriod: Set<number>[] = topGoalsByPeriod(data?.withdrawal_rows, 3);

  const { data: finCatsAll } = useQuery<{ category_id: number; title: string; emoji?: string | null }[]>({
    queryKey: ["fin-categories"],
    queryFn: () => api.get("/api/v2/fin-categories"),
    staleTime: 300_000,
  });
  const catVisual = React.useMemo(() => {
    const m: Record<number, string | null> = {};
    for (const c of finCatsAll ?? []) m[c.category_id] = getCategoryEmoji(c.title, c.emoji);
    return m;
  }, [finCatsAll]);

  const editingProps: EditingProps = {
    catVisual,
    closures: closureSet,
    openPlanEdit: setPlanEditTarget,
    openPlannedOps: setOpsTarget,
    openFactDetail: setFactDetailTarget,
    dragHandlers: { onDragStart, onDragOver, onDragLeave, onDragEnd, dragOver },
    toggleVisibility: showHidden ? toggleVisibility : undefined,
    hiddenCatIds: showHidden ? hiddenCatIds : undefined,
    showHidden,
    activeEditKey,
    inlineValue,
    onInlineStart: handleInlineStart,
    onInlineChange: setInlineValue,
    onInlineSave: handleInlineSave,
    onInlineCancel: handleInlineCancel,
    onTabNav: handleTabNav,
    halves: data ? {
      rows: { INCOME: data.income_rows, EXPENSE: data.expense_rows },
      openSplit: setSplitTarget,
    } : undefined,
  };

  return (
    <>
      {factDetailTarget && (
        <FactDetailModal target={factDetailTarget} onClose={() => setFactDetailTarget(null)} />
      )}
      <GoalPlanCellSheet target={cellTarget} onClose={() => setCellTarget(null)} />
      <OtherPlanSheet target={otherPlanTarget} onClose={() => setOtherPlanTarget(null)} />
      <CellPlannedOpsSheet target={opsTarget} onClose={() => setOpsTarget(null)} />
      <HalvesSplitSheet target={splitTarget} onClose={() => setSplitTarget(null)} />
      <GoalSavingPlanSheet
        open={plansOpen || planGoal !== null}
        goalId={planGoal?.id}
        goalTitle={planGoal?.title}
        onClose={() => { setPlanGoal(null); setPlansOpen(false); }}
      />
      {planEditTarget && (
        <PlanEditModal
          target={planEditTarget}
          onSave={async (amount, note, copyForward, forwardMonths) => {
            await savePlan(planEditTarget, amount, note, copyForward, forwardMonths);
            setPlanEditTarget(null);
          }}
          onClose={() => setPlanEditTarget(null)}
        />
      )}
      <PageHeader
        title="Расширенный бюджет"
        density="compact"
        sticky
        period={
          <div className="flex items-center gap-1">
            <Tooltip content="Назад">
              <button
                onClick={goBack}
                className="w-7 h-7 rounded-lg flex items-center justify-center hover:bg-slate-100 dark:hover:bg-white/[0.06] transition-colors"
                style={{ color: "var(--t-secondary)" }}
              >
                <ChevronLeft size={16} />
              </button>
            </Tooltip>
            {/* ПК — полный выбор периода; телефон — только месяц (стрелками) */}
            <div className="hidden md:block">
              <PeriodPicker
                value={{ year, month, rangeCount }}
                onChange={({ year: y, month: m, rangeCount: rc }) => { setYear(y); setMonth(m); setRangeCount(rc); }}
                label={periodLabel}
              />
            </div>
            <span className="md:hidden text-[13px] font-semibold px-2 whitespace-nowrap" style={{ color: "var(--t-primary)" }}>
              {periods[0]?.label ?? periodLabel}
            </span>
            <Tooltip content="Вперёд">
              <button
                onClick={goForward}
                className="w-7 h-7 rounded-lg flex items-center justify-center hover:bg-slate-100 dark:hover:bg-white/[0.06] transition-colors"
                style={{ color: "var(--t-secondary)" }}
              >
                <ChevronRight size={16} />
              </button>
            </Tooltip>
          </div>
        }
        actions={
          <div className="flex items-center gap-2">
            <div
              role="group"
              aria-label="Размер шрифта"
              className="hidden md:flex items-center rounded-lg border border-slate-200 overflow-hidden"
            >
              {DENSITIES.map((d, i) => (
                <button
                  key={d}
                  type="button"
                  onClick={() => setDensity(d)}
                  aria-pressed={density === d}
                  title={DENSITY_LABEL[d]}
                  className={clsx(
                    "w-7 h-7 flex items-center justify-center font-semibold leading-none transition-colors",
                    density === d
                      ? "bg-[var(--app-accent-weak)] text-[var(--app-accent-ink)]"
                      : "text-slate-500 hover:bg-slate-50"
                  )}
                  style={{ fontSize: 11 + i * 2 }}
                >
                  A
                </button>
              ))}
            </div>
            {/* На телефоне заголовку не хватало места — от «Расширенный бюджет»
                оставалось «Р.». CSV с телефона не нужен, у «скрытых» — иконка. */}
            <button
              type="button"
              onClick={toggleHalves}
              aria-pressed={halvesOn}
              aria-label="По половинам"
              title={halvesOn && halvesIdx < 0
                ? "Делится текущий месяц — его нет на экране"
                : "Разделить месяц на 1-ю и 2-ю части"}
              className={clsx(
                "text-[11px] font-medium px-3 py-1.5 rounded-lg border transition-colors flex items-center gap-1.5",
                halvesOn
                  ? "bg-[var(--app-accent-weak)] border-[var(--app-accent)] text-[var(--app-accent-ink)]"
                  : "border-slate-200 text-slate-500 hover:bg-slate-50"
              )}
            >
              <Columns2 size={12} className="hidden md:block" />
              <span className="md:hidden font-semibold">½</span>
              <span className="hidden md:inline">По половинам</span>
            </button>
            <button
              onClick={downloadCSV}
              className="hidden md:flex text-[11px] font-medium px-3 py-1.5 rounded-lg border transition-colors items-center gap-1.5 border-slate-200 text-slate-500 hover:bg-slate-50"
            >
              CSV
            </button>
            <button
              onClick={() => setShowHidden(v => !v)}
              aria-label={showHidden ? "Скрытые видны" : "Показать скрытые"}
              title={showHidden ? "Скрытые видны" : "Показать скрытые"}
              className={clsx(
                "text-[11px] font-medium px-3 py-1.5 rounded-lg border transition-colors flex items-center gap-1.5",
                showHidden
                  ? "bg-[var(--app-accent-weak)] border-[var(--app-accent)] text-[var(--app-accent-ink)]"
                  : "border-slate-200 text-slate-500 hover:bg-slate-50"
              )}
            >
              {showHidden ? <Eye size={12} /> : <EyeOff size={12} />}
              <span className="hidden md:inline">{showHidden ? "Скрытые видны" : "Показать скрытые"}</span>
            </button>
            <Link
              href="/budget"
              className="text-[11px] font-medium px-3 py-1.5 rounded-lg border border-slate-200 text-slate-500 hover:bg-slate-50 transition-colors"
            >
              Простой вид
            </Link>
          </div>
        }
      />

      <style>{DENSITY_CSS}</style>
      <main
        className="bgt-scale flex-1 flex flex-col overflow-hidden"
        style={{ "--bgt-scale": DENSITY_SCALE[density] } as React.CSSProperties}
      >

        {/* ── MOBILE VIEW ── */}
        <div className="md:hidden flex-1 min-h-0 overflow-auto" style={{ background: "var(--app-bg)" }}>
          {isPending && (
            <div className="p-4 space-y-2">
              {[...Array(8)].map((_, i) => (
                <Skeleton key={i} variant="rect" height={48} className="rounded-xl" />
              ))}
            </div>
          )}
          {isError && (
            <p className="text-red-400/70 text-sm text-center py-16">
              Не удалось загрузить матрицу бюджета
            </p>
          )}
          {data && (
            <>
              {/* Column header bar */}
              <div
                className="flex items-center gap-3 px-4 py-2 border-b sticky top-0 z-20"
                style={{ background: "var(--bgt-head-bg)", borderColor: "var(--app-border)" }}
              >
                <div className="flex-1 text-[10px] font-bold uppercase tracking-wider" style={{ color: "var(--t-faint)" }}>
                  {focusPeriod ? fmtPeriodLabel(focusPeriod) : ""}
                </div>
                {groupIds.length > 0 && (
                  <button
                    type="button"
                    onClick={toggleAllGroups}
                    aria-label={allGroupsLabel}
                    className="shrink-0 p-1.5 -my-1 rounded-md"
                    style={{ color: "var(--t-muted)", border: "1px solid var(--app-border)", lineHeight: 0 }}
                  >
                    {allGroupsCollapsed ? <ChevronsUpDown size={14} /> : <ChevronsDownUp size={14} />}
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setDensity(DENSITIES[(DENSITIES.indexOf(density) + 1) % DENSITIES.length])}
                  aria-label={`Размер шрифта: ${DENSITY_LABEL[density]}`}
                  className="shrink-0 px-2 py-0.5 rounded-md font-semibold leading-tight"
                  style={{ fontSize: 12, color: "var(--t-muted)", border: "1px solid var(--app-border)" }}
                >
                  Aa · {DENSITY_LABEL[density]}
                </button>
                <div className="text-[10px] font-bold uppercase text-right shrink-0" style={{ width: MOBILE_COL, color: "var(--t-faint)" }}>П</div>
                <div className="text-[10px] font-bold uppercase text-right shrink-0" style={{ width: MOBILE_COL, color: "var(--t-faint)" }}>Ф</div>
              </div>

              {/* ДОХОДЫ */}
              <MobileSecHead label="Доходы" expanded={incomeOpen} onToggle={() => setIncomeOpen(!incomeOpen)} />
              {incomeOpen && <>
                {hideCollapsedChildren(data.income_rows, collapsedGroups).map((row, i) => (
                  <MobileCatRow
                    key={row.category_id ?? `m-inc-${i}`}
                    collapsed={row.category_id != null && collapsedGroups.has(row.category_id)}
                    onToggleCollapse={toggleGroup}
                    row={row}
                    focusPeriod={focusPeriod}
                    focusIdx={focusIdx}
                    editing={editingProps}
                    kind="income"
                  />
                ))}
                <MobileOtherRow
                  label="Прочие доходы"
                  kind="INCOME"
                  cells={data.other_income?.cells as BudgetCell[] | undefined}
                  focusPeriod={focusPeriod}
                  focusIdx={focusIdx}
                  onFactClick={setFactDetailTarget}
                  onPlanClick={setOtherPlanTarget}
                  shownCategoryIds={data.income_rows.map((r) => r.category_id).filter((id): id is number => id != null)}
                />
              </>}
              <MobileTotRow label="Итого доходы" totals={data.income_totals} kind="income" monthOver={focusOver} />

              {/* ВЗЯТЬ ИЗ ОТЛОЖЕННОГО */}
              {data.withdrawal_rows.length > 0 && <>
                <MobileSecHead label="Взять из отложенного" expanded={withdrawOpen} onToggle={() => setWithdrawOpen(!withdrawOpen)} />
                {withdrawOpen && data.withdrawal_rows.map((row, i) => (
                  <MobileGoalRow
                    key={row.goal_id ?? `m-wd-${i}`}
                    row={row}
                    focusPeriod={focusPeriod}
                    focusIdx={focusIdx}
                    editing={editingProps}
                    kind="income"
                    goalPlanType="withdrawal"
                    topSet={topWithdrawByPeriod[focusIdx]}
                  />
                ))}
                <MobileTotRow neutralFact label="Итого взять" totals={data.withdrawal_totals} kind="income" />
              </>}

              {/* РАСХОДЫ */}
              <MobileSecHead label="Расходы" expanded={expenseOpen} onToggle={() => setExpenseOpen(!expenseOpen)} />
              {expenseOpen && <>
                {hideCollapsedChildren(data.expense_rows, collapsedGroups).map((row, i) => (
                  <MobileCatRow
                    key={row.category_id ?? `m-exp-${i}`}
                    collapsed={row.category_id != null && collapsedGroups.has(row.category_id)}
                    onToggleCollapse={toggleGroup}
                    row={row}
                    focusPeriod={focusPeriod}
                    focusIdx={focusIdx}
                    editing={editingProps}
                    kind="expense"
                  />
                ))}
                <MobileOtherRow
                  label="Прочие расходы"
                  kind="EXPENSE"
                  cells={data.other_expense?.cells as BudgetCell[] | undefined}
                  focusPeriod={focusPeriod}
                  focusIdx={focusIdx}
                  onFactClick={setFactDetailTarget}
                  onPlanClick={setOtherPlanTarget}
                  shownCategoryIds={data.expense_rows.map((r) => r.category_id).filter((id): id is number => id != null)}
                />
              </>}
              <MobileTotRow label="Итого расходы" totals={data.expense_totals} kind="expense" monthOver={focusOver} />
              {halvesSum && focusIdx === halvesIdx && <MobileHalvesSummary summary={halvesSum} />}

              {/* ОТЛОЖИТЬ */}
              {data.goal_rows.length > 0 && <>
                <MobileSecHead
                  label="Отложить"
                  expanded={goalsOpen}
                  onToggle={() => setGoalsOpen(!goalsOpen)}
                  action={
                  <button
                    type="button"
                    onClick={() => setPlansOpen(true)}
                    className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[10.5px] font-semibold"
                    style={{ background: "var(--app-accent-weak)", color: "var(--app-accent)" }}
                  >
                    <PiggyBank size={11} />
                    Планы
                  </button>
                }
                />
                {goalsOpen && data.goal_rows.map((row, i) => (
                  <MobileGoalRow
                    key={row.goal_id ?? `m-goal-${i}`}
                    row={row}
                    focusPeriod={focusPeriod}
                    focusIdx={focusIdx}
                    editing={editingProps}
                    kind="expense"
                    goalPlanType="goal"
                    topSet={topGoalByPeriod[focusIdx]}
                    onOpenCell={(y, m, label) => setCellTarget({
                      goalId: row.goal_id, goalTitle: row.title,
                      year: y, month: m, periodLabel: label,
                    })}
                  />
                ))}
                <MobileTotRow neutralFact label="Итого отложить" totals={data.goal_totals} kind="expense" />
              </>}

              {/* РЕЗУЛЬТАТ */}
              <MobileResultRow result={data.result} />

              {/* ВОЗВРАЩЕНИЕ ДОЛГОВ (мне должны) */}
              {data.debt_lent?.rows.length ? <>
                <MobileSecHead label="Возвращение долгов" hint="мне вернут" expanded={debtInOpen} onToggle={() => setDebtInOpen(!debtInOpen)} />
                {debtInOpen && data.debt_lent.rows.map((row) => (
                  <MobileDebtRow key={`m-dl-${row.debt_id}`} row={row} focusIdx={focusIdx} />
                ))}
                <MobileTotRow neutralFact label="Итого вернут" totals={data.debt_lent} kind="income" />
              </> : null}

              {/* ДОЛГИ (я должен) */}
              {data.debt_borrowed?.rows.length ? <>
                <MobileSecHead label="Долги" hint="я отдам" expanded={debtOutOpen} onToggle={() => setDebtOutOpen(!debtOutOpen)} />
                {debtOutOpen && data.debt_borrowed.rows.map((row) => (
                  <MobileDebtRow key={`m-db-${row.debt_id}`} row={row} focusIdx={focusIdx} />
                ))}
                <MobileTotRow neutralFact label="Итого отдать" totals={data.debt_borrowed} kind="expense" />
              </> : null}
            </>
          )}
        </div>

        {/* ── DESKTOP TABLE ── */}
        <div className="hidden md:flex flex-1 flex-col overflow-hidden">

        {/* Table area — this div is the scroll container, sticky works inside it */}
        <div className="flex-1 overflow-auto relative">
          {isPending && (
            <div className="p-6 space-y-2">
              {[...Array(6)].map((_, i) => (
                <Skeleton key={i} variant="rect" height={32} className="rounded" />
              ))}
            </div>
          )}

          {isError && (
            <p className="text-red-400/70 text-sm text-center py-16">
              Не удалось загрузить матрицу бюджета
            </p>
          )}

          {data && (
            <div className="min-w-max">
              <style>{`
                .bgt-matrix { border-spacing: 0; --bgt-zebra: color-mix(in srgb, var(--t-primary) 4%, transparent); }
                /* Зебра: каждая вторая строка статей чуть темнее — глаз не теряет
                   строку на 15+ колонках. Слоем поверх фона (background-image),
                   чтобы не спорить с заливкой текущего месяца и закреплённых колонок. */
                .bgt-matrix tr.bgt-row:nth-child(even of .bgt-row) > td { background-image: linear-gradient(var(--bgt-zebra), var(--bgt-zebra)) !important; }
                .bgt-matrix td, .bgt-matrix th { border: 1px solid var(--bgt-cell-border); }
                .bgt-matrix td { font-size: calc(13px * var(--bgt-scale, 1)); padding: 3px 7px; color: var(--t-primary); }
                .bgt-matrix td:first-child { border-right: 2px solid var(--bgt-sticky-border) !important; background: var(--bgt-row-bg); position: sticky; left: 0; z-index: 5; font-size: calc(12px * var(--bgt-scale, 1)); }
                .bgt-matrix tr:hover td { background-color: var(--bgt-hover-bg) !important; }
                .bgt-matrix thead { position: sticky; top: 0; z-index: 20; }
                .bgt-matrix thead th { background: var(--bgt-head-bg); }
                .bgt-matrix tr[data-drag-over="true"] td:first-child { border-top: 3px solid var(--app-accent) !important; }
                .bgt-matrix .bgt-tc-plan { position: sticky; right: calc(80px * var(--bgt-scale, 1)); z-index: 6; min-width: calc(80px * var(--bgt-scale, 1)); }
                .bgt-matrix .bgt-tc-fact { position: sticky; right: 0; z-index: 6; min-width: calc(80px * var(--bgt-scale, 1)); }
                .bgt-matrix .bgt-th-plan { position: sticky; right: calc(80px * var(--bgt-scale, 1)); z-index: 25; min-width: calc(80px * var(--bgt-scale, 1)); background: var(--bgt-head-bg); }
                .bgt-matrix .bgt-th-fact { position: sticky; right: 0; z-index: 25; min-width: calc(80px * var(--bgt-scale, 1)); background: var(--bgt-head-bg); }
                .bgt-matrix tr:hover .bgt-tc-plan, .bgt-matrix tr:hover .bgt-tc-fact { background-color: var(--bgt-hover-bg) !important; }
                /* Закреплённая колонка держит название и столбик «Ср. 3 мес».
                   Название всегда в одну строку (перенос сбивает глаз со строки):
                   колонка растёт под самое длинное, а совсем длинное режется
                   многоточием — целиком оно во всплывающей подсказке. */
                .bgt-matrix th:first-child, .bgt-matrix td:first-child { width: 1px; min-width: calc(240px * var(--bgt-scale, 1)); }
                /* Подстатьи правее группы: у статей верхнего уровня перед
                   названием место под стрелку, без сдвига подстатьи стояли бы
                   вровень с группой или левее. */
                .bgt-matrix td.bgt-child { padding-left: calc(27px * var(--bgt-scale, 1)); }
                .bgt-matrix .bgt-name { display: block; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: calc(320px * var(--bgt-scale, 1)); }
                /* Узкая и приглушённая: справка, а не второй план. */
                .bgt-matrix .bgt-avg { width: calc(56px * var(--bgt-scale, 1)); min-width: calc(56px * var(--bgt-scale, 1)); flex-shrink: 0; text-align: right; font-size: calc(11px * var(--bgt-scale, 1)); font-variant-numeric: tabular-nums; }
              `}</style>
              <table className="bgt-matrix w-full text-left" style={{ border: "1px solid var(--bgt-cell-border-strong)", borderCollapse: "separate", borderSpacing: 0 }}>
                {/* Колонки текущего периода тонируются целиком (видно на любом экране) */}
                <colgroup>
                  <col />
                  {periods.map((p) => {
                    const k = getPeriodKind(p);
                    return Array.from({ length: periodColCount(k) }).map((_, j) => (
                      <col
                        key={`${p.index}-${j}`}
                        style={isOpenKind(k) ? { background: "color-mix(in srgb, var(--app-accent) 7%, transparent)" } : undefined}
                      />
                    ));
                  })}
                  <col />
                  <col />
                </colgroup>
                <thead>
                  {/* Period headers */}
                  <tr style={{ background: "var(--bgt-head-bg)" }}>
                    <th
                      className="text-[11px] font-bold uppercase tracking-wider px-3 py-2 sticky left-0 z-30 min-w-[180px]"
                      style={{ background: "var(--bgt-head-bg)", color: "var(--t-muted)", border: "1px solid var(--bgt-cell-border-strong)" }}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span>Категория</span>
                        <span
                          className="bgt-avg whitespace-nowrap normal-case tracking-normal text-[10px] font-normal"
                          style={{ color: "var(--t-faint)" }}
                          title={`Средний факт за ${AVG_MONTHS} закрытых месяца`}
                        >
                          Ср. {AVG_MONTHS} мес
                        </span>
                      </div>
                    </th>
                    <PeriodHeaders periods={periods} />
                  </tr>
                  {/* P / F sub-headers */}
                  <tr style={{ background: "var(--bgt-subhead-bg)" }}>
                    <th
                      className="sticky left-0 z-30 px-3 py-1 text-left"
                      style={{ background: "var(--bgt-head-bg)", border: "1px solid var(--bgt-cell-border-strong)" }}
                    >
                      {groupIds.length > 0 && (
                        <button
                          type="button"
                          onClick={toggleAllGroups}
                          className="inline-flex items-center gap-1 text-[10px] font-medium rounded hover:text-[var(--app-accent)] transition-colors"
                          style={{ color: "var(--t-faint)" }}
                        >
                          {allGroupsCollapsed ? <ChevronsUpDown size={11} /> : <ChevronsDownUp size={11} />}
                          {allGroupsLabel}
                        </button>
                      )}
                    </th>
                    <SubHeaders periods={periods} />
                  </tr>
                </thead>

                <tbody>

                  {/* ── ДОХОДЫ ── */}
                  <SectionHeaderRow
                    label="Доходы"
                    colSpan={totalCols}
                    expanded={incomeOpen}
                    onToggle={() => setIncomeOpen(!incomeOpen)}
                  />
                  {incomeOpen && hideCollapsedChildren(data.income_rows, collapsedGroups).map((row, i) => (
                    <CategoryDataRow
                      key={row.category_id ?? `inc-${i}`}
                      collapsed={row.category_id != null && collapsedGroups.has(row.category_id)}
                      onToggleCollapse={toggleGroup}
                      row={row}
                      periodCount={rangeCount}
                      periods={periods}
                      editing={editingProps}
                      topExpenseByPeriod={topExpenseByPeriod} topIncomeByPeriod={topIncomeByPeriod}
                      remainderOverride={row.is_group && row.category_id != null ? rem.catRem[row.category_id] : undefined}
                      onDrop={(e, catId) => handleDrop(e, catId, data.income_rows)}
                    />
                  ))}
                  {incomeOpen && (
                    <tr
                      onDragOver={(e) => { if (!dragSrc.current) return; e.preventDefault(); setDragOver({ id: -1, pos: "end" }); }}
                      onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node)) setDragOver(null); }}
                      onDrop={(e) => { e.preventDefault(); handleDropEnd(data.income_rows); }}
                    >
                      <td colSpan={totalCols} style={{ height: 10, background: dragOver?.id === -1 ? "color-mix(in srgb, var(--app-accent) 15%, transparent)" : undefined, transition: "background 0.15s" }} />
                    </tr>
                  )}
                  {/* Прочие доходы — always visible */}
                  {incomeOpen && (
                    <OtherRow
                      label="Прочие доходы"
                      kind="INCOME"
                      cells={data.other_income?.cells as BudgetCell[] | undefined}
                      total={data.other_income?.total as BudgetCell | undefined}
                      periods={periods}
                      rangeCount={rangeCount}
                      onFactClick={setFactDetailTarget}
                  onPlanClick={setOtherPlanTarget}
                      shownCategoryIds={data.income_rows.map((r) => r.category_id).filter((id): id is number => id != null)}
                    />
                  )}
                  <TotalsRow
                    label="Итого доходы"
                    totals={data.income_totals}
                    halvesSums={halvesSum?.income}
                    kind="income"
                    periodCount={rangeCount}
                    periods={periods}
                    remaining={rem.section.income}
                  />

                  {/* ── ВЗЯТЬ ИЗ ОТЛОЖЕННОГО ── */}
                  {data.withdrawal_rows.length > 0 && (
                    <>
                      <SectionHeaderRow
                        label="Взять из отложенного"
                        colSpan={totalCols}
                        expanded={withdrawOpen}
                        onToggle={() => setWithdrawOpen(!withdrawOpen)}
                      />
                      {withdrawOpen && data.withdrawal_rows.map((row, i) => (
                        <GoalDataRow
                          key={row.goal_id ?? `wd-${i}`}
                          row={row}
                          periodCount={rangeCount}
                          kind="income"
                          periods={periods}
                          editing={editingProps}
                          goalPlanType="withdrawal"
                          topByPeriod={topWithdrawByPeriod}
                          isHidden={showHidden && hiddenWGoalIds.has(row.goal_id)}
                          onToggleVisibility={showHidden && row.goal_id ? () => toggleGoalVisibility(row.goal_id, "withdrawal") : undefined}
                          onDragStart={(e) => onGoalDragStart(e, row.goal_id)}
                          onDragOver={(e) => onGoalDragOver(e, row.goal_id)}
                          onDragLeave={onGoalDragLeave}
                          onDragEnd={onGoalDragEnd}
                          onDrop={(e) => handleGoalDrop(e, row.goal_id, data.withdrawal_rows)}
                          dragOverPos={dragOverGoal?.id === row.goal_id ? dragOverGoal.pos : null}
                        />
                      ))}
                      {withdrawOpen && (
                        <tr
                          onDragOver={(e) => { if (!dragSrcGoal.current) return; e.preventDefault(); setDragOverGoal({ id: -1, pos: "after" }); }}
                          onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node)) setDragOverGoal(null); }}
                          onDrop={(e) => { e.preventDefault(); handleGoalDropEnd(data.withdrawal_rows); }}
                        >
                          <td colSpan={totalCols} style={{ height: 10, background: dragOverGoal?.id === -1 ? "color-mix(in srgb, var(--app-accent) 15%, transparent)" : undefined, transition: "background 0.15s" }} />
                        </tr>
                      )}
                      <TotalsRow
                        label="Итого взять"
                        totals={data.withdrawal_totals}
                        kind="income"
                        periodCount={rangeCount}
                        periods={periods}
                        neutralFact
                        remaining={rem.section.withdrawal}
                      />
                    </>
                  )}

                  {/* ── РАСХОДЫ ── */}
                  <SectionHeaderRow
                    label="Расходы"
                    colSpan={totalCols}
                    expanded={expenseOpen}
                    onToggle={() => setExpenseOpen(!expenseOpen)}
                  />
                  {expenseOpen && hideCollapsedChildren(data.expense_rows, collapsedGroups).map((row, i) => (
                    <CategoryDataRow
                      key={row.category_id ?? `exp-${i}`}
                      collapsed={row.category_id != null && collapsedGroups.has(row.category_id)}
                      onToggleCollapse={toggleGroup}
                      row={row}
                      periodCount={rangeCount}
                      periods={periods}
                      editing={editingProps}
                      topExpenseByPeriod={topExpenseByPeriod} topIncomeByPeriod={topIncomeByPeriod}
                      remainderOverride={row.is_group && row.category_id != null ? rem.catRem[row.category_id] : undefined}
                      onDrop={(e, catId) => handleDrop(e, catId, data.expense_rows)}
                    />
                  ))}
                  {expenseOpen && (
                    <tr
                      onDragOver={(e) => { if (!dragSrc.current) return; e.preventDefault(); setDragOver({ id: -1, pos: "end" }); }}
                      onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node)) setDragOver(null); }}
                      onDrop={(e) => { e.preventDefault(); handleDropEnd(data.expense_rows); }}
                    >
                      <td colSpan={totalCols} style={{ height: 10, background: dragOver?.id === -1 ? "color-mix(in srgb, var(--app-accent) 15%, transparent)" : undefined, transition: "background 0.15s" }} />
                    </tr>
                  )}
                  {/* Прочие расходы — always visible, clickable */}
                  {expenseOpen && (
                    <OtherRow
                      label="Прочие расходы"
                      kind="EXPENSE"
                      cells={data.other_expense?.cells as BudgetCell[] | undefined}
                      total={data.other_expense?.total as BudgetCell | undefined}
                      periods={periods}
                      rangeCount={rangeCount}
                      onFactClick={setFactDetailTarget}
                  onPlanClick={setOtherPlanTarget}
                      shownCategoryIds={data.expense_rows.map((r) => r.category_id).filter((id): id is number => id != null)}
                    />
                  )}
                  <TotalsRow
                    label="Итого расходы"
                    totals={data.expense_totals}
                    halvesSums={halvesSum?.expense}
                    kind="expense"
                    periodCount={rangeCount}
                    periods={periods}
                    remaining={rem.section.expense}
                  />

                  {/* ── ОТЛОЖИТЬ ── */}
                  {data.goal_rows.length > 0 && (
                    <>
                      <SectionHeaderRow
                        label="Отложить"
                        colSpan={totalCols}
                        expanded={goalsOpen}
                        onToggle={() => setGoalsOpen(!goalsOpen)}
                        action={
                  <button
                    type="button"
                    onClick={() => setPlansOpen(true)}
                    className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[10.5px] font-semibold"
                    style={{ background: "var(--app-accent-weak)", color: "var(--app-accent)" }}
                  >
                    <PiggyBank size={11} />
                    Планы
                  </button>
                }
                      />
                      {goalsOpen && data.goal_rows.map((row, i) => (
                        <GoalDataRow
                          key={row.goal_id ?? `goal-${i}`}
                          row={row}
                          periodCount={rangeCount}
                          kind="expense"
                          periods={periods}
                          editing={editingProps}
                          goalPlanType="goal"
                          topByPeriod={topGoalByPeriod}
                          isHidden={showHidden && hiddenGoalIds.has(row.goal_id)}
                          onToggleVisibility={showHidden && row.goal_id ? () => toggleGoalVisibility(row.goal_id, "goal") : undefined}
                          onOpenSavingPlan={row.goal_id ? () => setPlanGoal({ id: row.goal_id, title: row.title }) : undefined}
                          onOpenCell={(y, m, label) => setCellTarget({
                            goalId: row.goal_id, goalTitle: row.title,
                            year: y, month: m, periodLabel: label,
                          })}
                          onDragStart={(e) => onGoalDragStart(e, row.goal_id)}
                          onDragOver={(e) => onGoalDragOver(e, row.goal_id)}
                          onDragLeave={onGoalDragLeave}
                          onDragEnd={onGoalDragEnd}
                          onDrop={(e) => handleGoalDrop(e, row.goal_id, data.goal_rows)}
                          dragOverPos={dragOverGoal?.id === row.goal_id ? dragOverGoal.pos : null}
                        />
                      ))}
                      {goalsOpen && (
                        <tr
                          onDragOver={(e) => { if (!dragSrcGoal.current) return; e.preventDefault(); setDragOverGoal({ id: -2, pos: "after" }); }}
                          onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node)) setDragOverGoal(null); }}
                          onDrop={(e) => { e.preventDefault(); handleGoalDropEnd(data.goal_rows); }}
                        >
                          <td colSpan={totalCols} style={{ height: 10, background: dragOverGoal?.id === -2 ? "color-mix(in srgb, var(--app-accent) 15%, transparent)" : undefined, transition: "background 0.15s" }} />
                        </tr>
                      )}
                      <TotalsRow
                        label="Итого отложить"
                        totals={data.goal_totals}
                        kind="expense"
                        periodCount={rangeCount}
                        periods={periods}
                        neutralFact
                        remaining={rem.section.goal}
                      />
                    </>
                  )}

                  {/* ── СВОБОДНО ПО ЧАСТЯМ (месяц по половинам) ── */}
                  {halvesSum && halvesIdx >= 0 && (
                    <HalvesFreeRows periods={periods} periodCount={rangeCount} idx={halvesIdx} summary={halvesSum} />
                  )}

                  {/* ── РЕЗУЛЬТАТ ── */}
                  <ResultRow result={data.result} periodCount={rangeCount} periods={periods} />

                  {/* ── ПРОГНОЗ ОСТАТКА ── */}
                  <ForecastRow
                    walletBalance={data.wallet_balance}
                    periodCount={rangeCount}
                    periods={periods}
                    sectionRemaining={rem.section}
                  />

                  {/* Долги — внизу: в «Результат» они не входят, это справка. */}
                  {/* ── ВОЗВРАЩЕНИЕ ДОЛГОВ (мне должны) ── */}
                  {data.debt_lent?.rows.length ? (
                    <>
                      <SectionHeaderRow
                        label="Возвращение долгов"
                        hint="мне вернут"
                        colSpan={totalCols}
                        expanded={debtInOpen}
                        onToggle={() => setDebtInOpen(!debtInOpen)}
                      />
                      {debtInOpen && data.debt_lent.rows.map((row) => (
                        <DebtDataRow
                          key={`dl-${row.debt_id}`}
                          row={row}
                          periods={periods}
                          rangeCount={rangeCount}
                        />
                      ))}
                      {/* Итог виден и у свёрнутого блока — как у доходов
                          и расходов. Блок закрыт по умолчанию, и прятать
                          вместе с ним сумму значило бы не показать ничего. */}
                      <TotalsRow
                        label="Итого вернут"
                        totals={data.debt_lent}
                        kind="income"
                        periodCount={rangeCount}
                        periods={periods}
                        neutralFact
                        remaining={rem.section.debtIn}
                      />
                    </>
                  ) : null}

                  {/* ── ДОЛГИ (я должен) ── */}
                  {data.debt_borrowed?.rows.length ? (
                    <>
                      <SectionHeaderRow
                        label="Долги"
                        hint="я отдам"
                        colSpan={totalCols}
                        expanded={debtOutOpen}
                        onToggle={() => setDebtOutOpen(!debtOutOpen)}
                      />
                      {debtOutOpen && data.debt_borrowed.rows.map((row) => (
                        <DebtDataRow
                          key={`db-${row.debt_id}`}
                          row={row}
                          periods={periods}
                          rangeCount={rangeCount}
                        />
                      ))}
                      <TotalsRow
                        label="Итого отдать"
                        totals={data.debt_borrowed}
                        kind="expense"
                        periodCount={rangeCount}
                        periods={periods}
                        neutralFact
                        remaining={rem.section.debtOut}
                      />
                    </>
                  ) : null}

                </tbody>
              </table>
            </div>
          )}
        </div>
        </div>{/* end desktop wrapper */}
      </main>
    </>
  );
}
