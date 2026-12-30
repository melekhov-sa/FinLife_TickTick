"use client";

import { useState, type ReactNode } from "react";
import { ArrowDownRight, ArrowUpRight, Info, Minus, TrendingDown, TrendingUp } from "lucide-react";
import { changeTone, pctChange, type Tone } from "@/lib/stats";
import type { Insight } from "@/hooks/useStats";

/** Цвет текста по смыслу: хорошо / плохо / нейтрально. */
export function toneColor(tone: Tone): string {
  if (tone === "good") return "var(--c-success-fg)";
  if (tone === "bad") return "var(--c-danger-fg)";
  return "var(--t-muted)";
}

/** Карточка раздела с заголовком. */
export function Section({
  title,
  hint,
  aside,
  children,
  className = "",
}: {
  title: ReactNode;
  hint?: ReactNode;
  aside?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`dash-card p-3.5 md:p-5 min-w-0 ${className}`}>
      <div className="flex items-start justify-between gap-2 mb-3">
        <div className="min-w-0">
          <h2 className="text-[14px] md:text-[15px] font-semibold" style={{ color: "var(--t-primary)", letterSpacing: "-0.01em" }}>
            {title}
          </h2>
          {hint && <p className="text-[11.5px] mt-0.5" style={{ color: "var(--t-faint)" }}>{hint}</p>}
        </div>
        {aside && <div className="shrink-0">{aside}</div>}
      </div>
      {children}
    </section>
  );
}

/** Изменение к прошлому: стрелка + подпись, цвет по смыслу (не только цвет). */
export function DeltaChip({ text, tone, direction }: { text: string; tone: Tone; direction: "up" | "down" | "flat" }) {
  const Icon = direction === "up" ? ArrowUpRight : direction === "down" ? ArrowDownRight : Minus;
  return (
    <span className="inline-flex items-center gap-0.5 text-[11.5px] font-medium tabular-nums" style={{ color: toneColor(tone) }}>
      <Icon size={13} strokeWidth={2.2} aria-hidden />
      {text}
    </span>
  );
}

/** Плитка показателя: подпись, крупное число, изменение и пояснение. */
export function StatTile({
  label,
  value,
  delta,
  foot,
}: {
  label: string;
  value: ReactNode;
  delta?: ReactNode;
  foot?: ReactNode;
}) {
  return (
    <div className="dash-card p-3 md:p-4 min-w-0">
      <div className="text-[11.5px] md:text-[12px] mb-1 truncate" style={{ color: "var(--t-muted)" }}>{label}</div>
      <div className="text-[19px] md:text-[22px] font-bold leading-tight truncate" style={{ color: "var(--t-primary)", letterSpacing: "-0.02em" }}>
        {value}
      </div>
      {delta && <div className="mt-1">{delta}</div>}
      {foot && <div className="mt-0.5 text-[11px] truncate" style={{ color: "var(--t-faint)" }}>{foot}</div>}
    </div>
  );
}

const TONE_ICON = { good: TrendingUp, bad: TrendingDown, neutral: Info } as const;

/**
 * «Главное» — короткие наблюдения от сервера. limit — сколько видно сразу,
 * остальные — по кнопке «Все наблюдения» (СТ-05).
 */
export function InsightsCard({
  items,
  empty,
  title = "Главное",
  limit,
}: {
  items: Insight[];
  empty: string;
  title?: string;
  limit?: number;
}) {
  const [all, setAll] = useState(false);
  const shown = limit && !all ? items.slice(0, limit) : items;
  return (
    <section className="dash-card p-3.5 md:p-5">
      <h2 className="text-[14px] md:text-[15px] font-semibold mb-2.5" style={{ color: "var(--t-primary)", letterSpacing: "-0.01em" }}>
        {title}
      </h2>
      {items.length === 0 ? (
        <p className="text-[13px]" style={{ color: "var(--t-faint)" }}>{empty}</p>
      ) : (
        <ul className="space-y-2">
          {shown.map((it) => {
            const Icon = TONE_ICON[it.tone];
            return (
              <li key={it.text} className="flex items-start gap-2 text-[13px] leading-snug" style={{ color: "var(--t-secondary)" }}>
                <span
                  className="mt-[1px] shrink-0 inline-flex items-center justify-center rounded-md"
                  style={{
                    width: 20,
                    height: 20,
                    color: toneColor(it.tone),
                    background: it.tone === "good" ? "var(--c-success-bg)" : it.tone === "bad" ? "var(--c-danger-bg)" : "var(--c-neutral-bg, rgba(100,116,139,.1))",
                  }}
                >
                  <Icon size={12} strokeWidth={2.2} aria-hidden />
                </span>
                <span>{it.text}</span>
              </li>
            );
          })}
        </ul>
      )}
      {limit !== undefined && items.length > limit && (
        <button
          type="button"
          onClick={() => setAll((v) => !v)}
          className="mt-3 text-[12.5px] font-medium"
          style={{ color: "var(--app-accent)" }}
        >
          {all ? "Свернуть" : `Все наблюдения (${items.length})`}
        </button>
      )}
    </section>
  );
}

/** Подпись «нет данных» внутри карточки. */
export function Quiet({ children }: { children: ReactNode }) {
  return <p className="text-[12.5px] py-2" style={{ color: "var(--t-faint)" }}>{children}</p>;
}

/** Изменение числа к прошлому в виде чипа. goodWhen — что считается хорошим. */
export function changeChip(
  cur: number,
  prev: number | null | undefined,
  goodWhen: "up" | "down",
  format: (pct: number) => string,
): ReactNode {
  const pct = pctChange(cur, prev);
  if (pct === null || !Number.isFinite(pct)) return null;
  const tone = changeTone(pct, goodWhen, 1);
  const direction = Math.abs(pct) < 1 ? "flat" : pct > 0 ? "up" : "down";
  return <DeltaChip text={format(pct)} tone={tone} direction={direction} />;
}

// ── Легенда графика (без recharts: её грузит и главная) ────────────────────

/**
 * line — значок-линия (серия-линия рядом со столбиками), dashed — пунктир
 * (линия цели), dotted — точки (средний темп).
 */
export function Legend({ items }: { items: { label: string; color: string; line?: boolean; dashed?: boolean; dotted?: boolean }[] }) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1" style={{ fontSize: 11.5, color: "var(--t-muted)" }}>
      {items.map((it) => {
        const asLine = it.line || it.dashed || it.dotted;
        return (
          <span key={it.label} className="inline-flex items-center gap-1.5">
            <span
              aria-hidden
              style={{
                width: it.dashed || it.dotted ? 14 : 12,
                height: asLine ? 0 : 8,
                borderRadius: asLine ? 0 : 2,
                background: asLine ? "transparent" : it.color,
                borderTop: asLine ? `2px ${it.dashed ? "dashed" : it.dotted ? "dotted" : "solid"} ${it.color}` : undefined,
                display: "inline-block",
              }}
            />
            {it.label}
          </span>
        );
      })}
    </div>
  );
}
