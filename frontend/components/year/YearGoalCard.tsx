"use client";

import { ChevronRight } from "lucide-react";
import {
  KIND_META, TONE_COLOR, eventFacts, formatGoalValue, goalHeadline, paceLabel, progressPercent, statusMark,
  type YearGoal,
} from "@/lib/yearGoals";

/** Цвет полосы прогресса по темпу: отстаём — предупреждение, итог «нет» — красный. */
function barColor(goal: YearGoal): string {
  switch (goal.status) {
    case "behind": return "var(--c-warning-ink)";
    case "missed": return "var(--c-danger-ink)";
    case "reached": return "var(--c-success-ink)";
    default: return "var(--app-accent)";
  }
}

export function YearGoalCard({ goal, onOpen }: { goal: YearGoal; onOpen: () => void }) {
  const meta = KIND_META[goal.kind];
  const pace = paceLabel(goal);
  const pct = progressPercent(goal);
  const width = pct === null ? 0 : Math.max(0, Math.min(100, pct));
  // «По графику» нужен, пока цель в пути; у достигнутой он только шумит.
  const showExpected = goal.expected_value !== null && goal.kind !== "tasks" && goal.status !== "reached";
  const facts = eventFacts(goal);

  return (
    <button
      type="button"
      onClick={onOpen}
      className="w-full text-left rounded-2xl border p-3.5 md:p-4 transition-colors hover:border-[var(--app-accent)]"
      style={{ background: "var(--app-card-bg)", borderColor: "var(--app-card-border, var(--app-border))" }}
    >
      <div className="flex items-center gap-2">
        <span className="text-[17px] leading-none shrink-0" aria-hidden>{meta.emoji}</span>
        <span className="flex-1 min-w-0 text-[14.5px] font-semibold truncate" style={{ color: "var(--t-primary)" }}>
          {goal.title}
        </span>
        {pct !== null && (
          <span className="shrink-0 text-[13px] font-semibold tabular-nums" style={{ color: "var(--t-primary)" }}>
            {Math.round(pct)}%
          </span>
        )}
        <ChevronRight size={15} className="shrink-0" style={{ color: "var(--t-faint)" }} aria-hidden />
      </div>

      <p className="mt-1.5 text-[13px] tabular-nums" style={{ color: "var(--t-secondary)" }}>
        {goalHeadline(goal)}
        {facts && <span style={{ color: "var(--t-muted)" }}> · {facts}</span>}
      </p>

      <div
        className="mt-2 h-1.5 rounded-full overflow-hidden"
        style={{ background: "var(--app-border)" }}
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(width)}
        aria-label={`Прогресс цели «${goal.title}»`}
      >
        <div className="h-full rounded-full transition-all duration-500" style={{ width: `${width}%`, background: barColor(goal) }} />
      </div>

      <div className="mt-1.5 flex items-center justify-between gap-2 text-[11.5px]">
        {pace ? (
          <span className="font-medium" style={{ color: TONE_COLOR[pace.tone] }}>
            {statusMark(goal.status) && <span aria-hidden className="mr-1">{statusMark(goal.status)}</span>}
            {pace.text}
          </span>
        ) : <span />}
        {showExpected && (
          <span className="tabular-nums" style={{ color: "var(--t-faint)" }}>
            по графику {formatGoalValue(goal.unit, goal.expected_value)}
          </span>
        )}
      </div>
    </button>
  );
}
