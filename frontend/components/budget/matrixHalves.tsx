"use client";

// Бюджет по половинам месяца — клетки и строки таблицы. Расчёт —
// lib/budgetHalves.ts; здесь только то, как это выглядит.

import React from "react";
import { clsx } from "clsx";
import type { BudgetPeriod } from "@/types/api";
import type { HalfSplit, HalvesSummary } from "@/lib/budgetHalves";
import { fmt, fmtSigned, getPeriodKind, periodColCount } from "./matrixShared";

const td = "tabular-nums text-right px-2 py-1.5 text-[12px]";
/** Граница месяца — как у остальных периодов. */
const PERIOD_EDGE: React.CSSProperties = { borderLeft: "2px solid var(--bgt-cell-border-strong)" };
/** Граница между частями — пунктиром: это одна колонка месяца, а не два месяца. */
export const PART_EDGE: React.CSSProperties = {
  borderLeft: "2px dashed color-mix(in srgb, var(--app-accent) 40%, transparent)",
};

const GOOD = "var(--c-success-ink)";
const BAD = "var(--c-danger-ink)";

/** Шесть клеток месяца: П · Ф · Ост 1-й части и 2-й. */
export function HalvesPartCells({
  s,
  kind,
  left,
  bold,
  closed,
  onPlanClick,
  onFactClick,
  title,
}: {
  s: HalfSplit & { o2Left?: number };
  kind: "income" | "expense";
  /** Группа или раздел: Ост 2-й части без минусов (как «Ост» групп в обычном виде). */
  left?: boolean;
  bold?: boolean;
  /** Статья закрыта на месяц — в остатке галочка. */
  closed?: boolean;
  onPlanClick?: () => void;
  onFactClick?: () => void;
  title?: string;
}) {
  const weight = bold ? "font-semibold" : undefined;

  const plan = (v: number, edge: React.CSSProperties, part: string) => (
    <td
      className={clsx(td, weight, onPlanClick && "cursor-pointer hover:text-[var(--app-accent)]")}
      style={{ color: v ? "var(--t-primary)" : "var(--bgt-dash)", ...edge }}
      onClick={onPlanClick}
      title={title ?? (onPlanClick ? `${part} — нажмите, чтобы раскинуть` : undefined)}
    >
      {v ? fmt(v) : "—"}
    </td>
  );

  const fact = (v: number, over: boolean) => (
    <td className={clsx(td, weight)} style={{ color: v ? (over ? BAD : "var(--t-primary)") : "var(--bgt-dash)" }}>
      {v && onFactClick
        ? <span onClick={onFactClick} className="cursor-pointer hover:underline hover:text-[var(--app-accent)]">{fmt(v)}</span>
        : v ? fmt(v) : "—"}
    </td>
  );

  const rest = (v: number, p: number, f: number) => {
    const empty = !p && !f;
    const color = closed ? GOOD
      : empty ? "var(--bgt-dash)"
      : v > 0 ? "var(--t-primary)"
      : v === 0 ? "var(--t-muted)"
      : BAD;
    return (
      <td className={clsx(td, weight, "bg-[var(--app-accent-light)]")} style={{ color }}>
        {closed ? "✓" : empty ? "—" : fmt(v)}
      </td>
    );
  };

  const o2 = left ? (s.o2Left ?? Math.max(0, s.o2)) : s.o2;
  return (
    <>
      {plan(s.p1, PERIOD_EDGE, "1-я часть")}
      {fact(s.f1, false)}
      {rest(s.o1, s.p1, s.f1)}
      {plan(s.p2, PART_EDGE, "2-я часть")}
      {fact(s.f2, kind === "expense" && s.f2 > s.p2)}
      {rest(o2, s.p2, s.f2)}
    </>
  );
}

/** «П 30 000 · Ф 12 000 · Ост 18 000» — месяц одной строкой; нулевые части не пишем. */
function MonthLine({ plan, fact, rest }: { plan: number; fact: number; rest?: number }) {
  const parts: [string, number][] = [["П", plan], ["Ф", fact]];
  if (rest !== undefined) parts.push(["Ост", rest]);
  const shown = parts.filter(([, v]) => v !== 0);
  if (shown.length === 0) return <span style={{ color: "var(--bgt-dash)" }}>—</span>;
  return (
    <>
      {shown.map(([label, v], i) => (
        <React.Fragment key={label}>
          {i > 0 && <span style={{ color: "var(--t-faint)" }}> · </span>}
          <span style={{ color: "var(--t-faint)" }}>{label} </span>
          <span style={{ color: "var(--t-secondary)" }}>{fmt(v)}</span>
        </React.Fragment>
      ))}
    </>
  );
}

/**
 * Месяц одной клеткой на обе части: статья не разбита или строка
 * помесячная (цели, долги, «Прочие»). `unsplit` — подпись «не разбит»,
 * `onClick` — раскинуть.
 */
export function HalvesMonthTd({
  plan,
  fact,
  rest,
  bold,
  unsplit,
  onClick,
  title,
  children,
}: {
  plan?: number;
  fact?: number;
  rest?: number;
  bold?: boolean;
  /** Статья, которую можно раскинуть, но ещё не раскинули. */
  unsplit?: boolean;
  onClick?: () => void;
  title?: string;
  children?: React.ReactNode;
}) {
  return (
    <td
      colSpan={6}
      className={clsx(td, "whitespace-nowrap", bold && "font-semibold", onClick && "cursor-pointer group")}
      style={PERIOD_EDGE}
      onClick={onClick}
      title={title ?? (onClick ? "Нажмите, чтобы раскинуть по частям" : undefined)}
    >
      {children ?? <MonthLine plan={plan ?? 0} fact={fact ?? 0} rest={rest} />}
      {unsplit && (
        <span
          className={clsx("ml-2 text-[10.5px] px-1.5 py-0.5 rounded", onClick && "group-hover:text-[var(--app-accent)]")}
          style={{ color: "var(--t-faint)", border: "1px dashed var(--app-border)" }}
        >
          не разбит
        </span>
      )}
    </td>
  );
}

function emptyCells(p: BudgetPeriod, key: number, style?: React.CSSProperties) {
  return Array.from({ length: periodColCount(getPeriodKind(p)) }).map((_, j) => <td key={`${key}-${j}`} style={style} />);
}

const labelCls = "text-[11px] px-3 py-1.5 sticky left-0 z-10";
const stickyBorder = "2px solid var(--bgt-sticky-border)";

/**
 * «Свободно» по частям и «Не разбито» — под таблицей статей. Строки есть
 * у всех периодов (иначе таблица разъедется), числа — только у месяца,
 * разбитого на половины.
 */
export function HalvesFreeRows({
  periods,
  periodCount,
  idx,
  summary,
}: {
  periods: BudgetPeriod[];
  periodCount: number;
  idx: number;
  summary: HalvesSummary;
}) {
  const shown = periods.slice(0, periodCount);
  const unsplitIn = summary.income.unsplitPlan;
  const unsplitOut = summary.expense.unsplitPlan;
  const freeColor = (v: number) => (v >= 0 ? GOOD : BAD);
  const borderTop = "2px solid var(--bgt-cell-border-strong)";

  return (
    <>
      <tr>
        <td
          className="text-[12px] font-bold px-3 py-2 sticky left-0 z-10"
          style={{ color: "var(--t-primary)", background: "var(--bgt-row-bg)", borderRight: stickyBorder, borderTop }}
          title="Доходы части минус её расходы. Остаток 1-й части переходит во 2-ю. Перерасход статьи уменьшает 2-ю часть. Не разбитые статьи не входят."
        >
          Свободно по частям
        </td>
        {shown.map((p, i) => i === idx ? (
          <React.Fragment key={i}>
            <td colSpan={3} className="tabular-nums text-right px-2 py-2 text-[12px] font-bold" style={{ ...PERIOD_EDGE, borderTop, color: freeColor(summary.free1) }}>
              {fmtSigned(summary.free1)}
              <span className="block text-[10px] font-normal" style={{ color: "var(--t-faint)" }}>
                {summary.free1 >= 0 ? "переходит во 2-ю" : "не хватает в 1-й"}
              </span>
            </td>
            <td colSpan={3} className="tabular-nums text-right px-2 py-2 text-[12px] font-bold" style={{ ...PART_EDGE, borderTop, color: freeColor(summary.free2) }}>
              {fmtSigned(summary.free2)}
              <span className="block text-[10px] font-normal" style={{ color: "var(--t-faint)" }}>
                {summary.free2 >= 0 ? "останется к концу месяца" : "не хватает"}
              </span>
            </td>
          </React.Fragment>
        ) : (
          <React.Fragment key={i}>{emptyCells(p, i, { borderTop })}</React.Fragment>
        ))}
        <td className="bgt-tc-plan" style={{ background: "var(--app-sidebar-bg)", borderTop }} />
        <td className="bgt-tc-fact" style={{ background: "var(--app-sidebar-bg)", borderTop }} />
      </tr>
      <tr>
        <td className={labelCls} style={{ color: "var(--t-secondary)", background: "var(--bgt-row-bg)", borderRight: stickyBorder }}>
          Не разбито
        </td>
        {shown.map((p, i) => i === idx ? (
          <td key={i} colSpan={6} className={td} style={{ ...PERIOD_EDGE, color: "var(--t-secondary)" }}>
            {unsplitIn === 0 && unsplitOut === 0 ? (
              <span style={{ color: "var(--t-faint)" }}>всё разбито</span>
            ) : (
              <>
                {unsplitIn !== 0 && <>доходы {fmt(unsplitIn)}</>}
                {unsplitIn !== 0 && unsplitOut !== 0 && <span style={{ color: "var(--t-faint)" }}> · </span>}
                {unsplitOut !== 0 && <>расходы {fmt(unsplitOut)}</>}
              </>
            )}
          </td>
        ) : (
          <React.Fragment key={i}>{emptyCells(p, i)}</React.Fragment>
        ))}
        <td className="bgt-tc-plan" style={{ background: "var(--app-sidebar-bg)" }} />
        <td className="bgt-tc-fact" style={{ background: "var(--app-sidebar-bg)" }} />
      </tr>
    </>
  );
}

// ── Телефон ───────────────────────────────────────────────────────────────────

/** Строка под статьёй: план и остаток каждой части. */
export function MobileHalvesLine({
  s,
  left,
  onClick,
}: {
  s: HalfSplit & { o2Left?: number };
  left?: boolean;
  onClick?: () => void;
}) {
  const o2 = left ? (s.o2Left ?? Math.max(0, s.o2)) : s.o2;
  const part = (label: string, plan: number, rest: number, fact: number) => (
    <span className="whitespace-nowrap">
      <span style={{ color: "var(--t-faint)" }}>{label} </span>
      <span style={{ color: plan ? "var(--t-secondary)" : "var(--bgt-dash)" }}>{plan ? fmt(plan) : "—"}</span>
      {(plan !== 0 || fact !== 0) && (
        <span style={{ color: rest < 0 ? BAD : "var(--t-faint)" }}> · ост {fmt(rest)}</span>
      )}
    </span>
  );
  return (
    <div
      className={clsx("text-[10.5px] leading-tight mt-1 flex flex-wrap gap-x-3 gap-y-0.5 tabular-nums", onClick && "cursor-pointer")}
      onClick={onClick}
      role={onClick ? "button" : undefined}
    >
      {part("1-я", s.p1, s.o1, s.f1)}
      {part("2-я", s.p2, o2, s.f2)}
    </div>
  );
}

/** Под не разбитой статьёй — приглашение раскинуть. */
export function MobileUnsplitLine({ onClick }: { onClick?: () => void }) {
  return (
    <div
      className="text-[10.5px] leading-tight mt-1"
      style={{ color: onClick ? "var(--app-accent)" : "var(--t-faint)" }}
      onClick={onClick}
      role={onClick ? "button" : undefined}
    >
      не разбит{onClick ? " · раскинуть" : ""}
    </div>
  );
}

/** «Свободно» по частям — блоком в итогах, над «Свободно» за месяц. */
export function MobileHalvesSummary({ summary }: { summary: HalvesSummary }) {
  const unsplitIn = summary.income.unsplitPlan;
  const unsplitOut = summary.expense.unsplitPlan;
  const line = (label: string, v: number, hint: string) => (
    <div className="flex items-baseline justify-between gap-3">
      <span className="text-[13px]" style={{ color: "var(--t-secondary)" }}>{label}</span>
      <span className="text-right">
        <span className="tabular-nums text-[14px] font-bold" style={{ color: v >= 0 ? GOOD : BAD }}>{fmtSigned(v)}</span>
        <span className="block text-[10.5px]" style={{ color: "var(--t-faint)" }}>{hint}</span>
      </span>
    </div>
  );
  return (
    <div className="px-4 py-3 border-b space-y-2" style={{ borderColor: "var(--app-border)", background: "var(--bgt-row-bg)" }}>
      <div className="text-[10px] font-bold uppercase tracking-wider" style={{ color: "var(--t-faint)" }}>
        Свободно по частям
      </div>
      {line("1-я часть", summary.free1, summary.free1 >= 0 ? "переходит во 2-ю" : "не хватает в 1-й")}
      {line("2-я часть", summary.free2, summary.free2 >= 0 ? "останется к концу месяца" : "не хватает")}
      <div className="text-[11.5px]" style={{ color: "var(--t-muted)" }}>
        {unsplitIn === 0 && unsplitOut === 0
          ? "Все статьи разбиты."
          : `Не разбито: ${[
              unsplitIn !== 0 ? `доходы ${fmt(unsplitIn)}` : null,
              unsplitOut !== 0 ? `расходы ${fmt(unsplitOut)}` : null,
            ].filter(Boolean).join(" · ")} — в «Свободно» не входит.`}
      </div>
    </div>
  );
}
