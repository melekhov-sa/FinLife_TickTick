"use client";

/**
 * Плановые операции в окне клетки бюджета: из чего сложился план месяца.
 * Каждый платёж открывается тем же окном, что из календаря, — своя сумма,
 * «этот и следующие», перенос. После сохранения список и матрица
 * обновляются (ключ "budget-planned-ops" и "budget-matrix").
 */

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronRight } from "lucide-react";
import { api } from "@/lib/api";
import { BottomSheet } from "@/components/ui/BottomSheet";
import { PlannedOccurrenceSheet, type PlannedOccurrenceEntry } from "@/components/plan/PlannedOccurrenceSheet";
import { shortDate } from "@/lib/stats";
import type { Schemas } from "@/types/contract";

export type BudgetPlannedOp = Schemas["BudgetPlannedOpOut"];

interface CellRef {
  categoryId: number;
  kind: string;
  rangeStart?: string;
  rangeEnd?: string;
  goalId?: number;
}

export function useCellPlannedOps(cell: CellRef) {
  const enabled = !cell.goalId && !!cell.categoryId && !!cell.rangeStart && !!cell.rangeEnd;
  return useQuery<BudgetPlannedOp[]>({
    queryKey: ["budget-planned-ops", cell.categoryId, cell.kind, cell.rangeStart, cell.rangeEnd],
    queryFn: () => api.get<BudgetPlannedOp[]>(
      `/api/v2/budget/planned-ops?category_id=${cell.categoryId}&kind=${encodeURIComponent(cell.kind)}` +
      `&start=${cell.rangeStart}&end=${cell.rangeEnd}`,
    ),
    enabled,
  });
}

export const plannedTotal = (items: BudgetPlannedOp[]) => items.reduce((s, op) => s + (op.amount ?? 0), 0);

function toEntry(op: BudgetPlannedOp): PlannedOccurrenceEntry {
  return {
    id: op.occurrence_id,
    title: op.title,
    date: op.date,
    is_done: op.status === "DONE",
    meta: {
      occurrence_id: op.occurrence_id,
      template_id: op.template_id,
      amount: op.amount,
      template_amount: op.template_amount,
      next_amount_change: op.next_amount_change,
      op_kind: op.op_kind,
      op_kind_label: op.op_kind_label,
      wallet_id: op.wallet_id,
      category_id: op.category_id,
    },
  };
}

const fmt = (n: number) => new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 }).format(n);

export function CellPlannedOps({ items, categoryTitle }: { items: BudgetPlannedOp[]; categoryTitle: string }) {
  const [open, setOpen] = useState<BudgetPlannedOp | null>(null);
  const total = plannedTotal(items);

  return (
    <>
      <div className="rounded-xl mb-3 overflow-hidden" style={{ background: "var(--app-accent-weak)", border: "1px solid var(--app-border)" }}>
        <div className="px-3 pt-2.5 pb-1.5 flex items-center justify-between">
          <span className="text-[12px]" style={{ color: "var(--t-secondary)" }}>Плановые операции</span>
          <span className="text-[13px] font-bold tabular-nums" style={{ color: "var(--t-primary)" }}>{fmt(total)} ₽</span>
        </div>
        <ul>
          {items.map((op) => {
            const done = op.status === "DONE";
            const sub = op.category_title && op.category_title !== categoryTitle ? op.category_title : null;
            return (
              <li key={op.occurrence_id}>
                <button
                  type="button"
                  onClick={() => setOpen(op)}
                  className="w-full flex items-center gap-2 px-3 py-2 text-left border-t transition-colors hover:bg-[var(--app-accent-light)]"
                  style={{ borderColor: "var(--app-border)" }}
                  aria-label={`${op.title}, ${shortDate(op.date)}: изменить`}
                >
                  <span className="text-[11px] tabular-nums w-12 shrink-0" style={{ color: "var(--t-faint)" }}>{shortDate(op.date)}</span>
                  <span className="flex-1 min-w-0">
                    <span className="block text-[13px] truncate" style={{ color: "var(--t-primary)" }}>{op.title}</span>
                    {(sub || done) && (
                      <span className="block text-[11px] truncate" style={{ color: "var(--t-faint)" }}>
                        {[sub, done ? "проведён" : null].filter(Boolean).join(" · ")}
                      </span>
                    )}
                  </span>
                  <span className="text-[13px] font-semibold tabular-nums shrink-0" style={{ color: op.amount != null ? "var(--t-primary)" : "var(--t-faint)" }}>
                    {op.amount != null ? `${fmt(op.amount)} ₽` : "без суммы"}
                  </span>
                  <ChevronRight size={14} className="shrink-0" style={{ color: "var(--t-faint)" }} aria-hidden />
                </button>
              </li>
            );
          })}
        </ul>
        <p className="px-3 py-1.5 text-[11px] border-t" style={{ color: "var(--t-faint)", borderColor: "var(--app-border)" }}>
          Нажмите на платёж — можно поменять сумму этого раза или с него и дальше.
        </p>
      </div>
      {open && <PlannedOccurrenceSheet entry={toEntry(open)} onClose={() => setOpen(null)} />}
    </>
  );
}

const NO_CELL: CellRef = { categoryId: 0, kind: "EXPENSE" };

/**
 * Группа с подстатьями: своего ручного плана у неё нет, поэтому вместо окна
 * плана — список плановых операций группы и её подстатей.
 */
export function CellPlannedOpsSheet({
  target,
  onClose,
}: {
  target: (CellRef & { categoryTitle: string; periodLabel: string }) | null;
  onClose: () => void;
}) {
  const { data, isLoading } = useCellPlannedOps(target ?? NO_CELL);
  return (
    <BottomSheet
      open={target !== null}
      onClose={onClose}
      title={target ? `${target.categoryTitle} · ${target.periodLabel}` : ""}
      detent="half"
    >
      {isLoading ? (
        <p className="text-[13px] py-4 text-center" style={{ color: "var(--t-faint)" }}>Загрузка…</p>
      ) : data && data.length > 0 ? (
        <CellPlannedOps items={data} categoryTitle={target?.categoryTitle ?? ""} />
      ) : (
        <p className="text-[13px] py-4 text-center" style={{ color: "var(--t-faint)" }}>
          Плановых операций в этом месяце нет. Ручной план задаётся в подстатьях.
        </p>
      )}
    </BottomSheet>
  );
}
