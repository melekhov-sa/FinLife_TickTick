"use client";

/**
 * Мелкие детали вкладки «Деньги»: подсказка «i» (СТ-06), нажимаемые
 * плитки, строки и числа (СТ-04 — интерактивное видно сразу), полоса
 * долей, заголовок тематического раздела (Д-14).
 */

import type { ReactNode } from "react";
import { ChevronRight, Info } from "lucide-react";
import { Popover } from "@/components/primitives/Popover";
import { DeltaChip } from "@/components/stats/StatsBlocks";
import { formatPct, formatRub, type Tone } from "@/lib/stats";

/** Подсказка к сложному показателю: смысл, формула, источник, ограничения. */
export function InfoHint({ label, children }: { label: string; children: ReactNode }) {
  return (
    <Popover
      side="bottom"
      align="start"
      className="w-[300px] p-3 bg-[var(--app-sheet-bg)] dark:bg-[var(--app-sheet-bg)] border-[var(--app-border)] dark:border-[var(--app-border)]"
      trigger={
        <button
          type="button"
          aria-label={`Как считается: ${label}`}
          className="inline-flex items-center justify-center w-5 h-5 -my-1 rounded-full align-middle transition-colors hover:bg-[var(--app-accent-weak)]"
          style={{ color: "var(--t-faint)" }}
        >
          <Info size={13} strokeWidth={2.2} aria-hidden />
        </button>
      }
    >
      <div className="text-[12px] leading-relaxed space-y-1.5 font-normal" style={{ color: "var(--t-secondary)", letterSpacing: 0 }}>
        {children}
      </div>
    </Popover>
  );
}

/** Заголовок с подсказкой — для Section title. */
export function TitleWithHint({ title, hint, children }: { title: string; hint?: string; children?: ReactNode }) {
  return (
    <span className="inline-flex items-center gap-1">
      {title}
      {children && <InfoHint label={hint ?? title}>{children}</InfoHint>}
    </span>
  );
}

/** Тематический раздел страницы: подпись и блоки под ней. */
export function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="space-y-3 md:space-y-4">
      <h2
        className="px-1 pt-3 md:pt-4 text-[11.5px] font-semibold uppercase"
        style={{ color: "var(--t-faint)", letterSpacing: "0.07em" }}
      >
        {title}
      </h2>
      {children}
    </section>
  );
}

/**
 * Карточка-колонка: последний блок (обёрнутый в BOTTOM) прижат к низу.
 * Сетка тянет соседние карточки до одной высоты, и «Показать числами»
 * или ряд итогов у них стоят на одной линии.
 */
export const PINNED = "flex flex-col";
export const BOTTOM = "mt-auto";

/** Плитка, которая открывает расшифровку: стрелка в углу — знак «нажми». */
export function TapTile({
  label,
  value,
  delta,
  foot,
  onClick,
}: {
  label: string;
  value: ReactNode;
  delta?: ReactNode;
  foot?: ReactNode;
  onClick?: () => void;
}) {
  const body = (
    <>
      <div className="flex items-center justify-between gap-1 mb-1">
        <span className="text-[11.5px] md:text-[12px] truncate" style={{ color: "var(--t-muted)" }}>{label}</span>
        {onClick && <ChevronRight size={14} aria-hidden className="shrink-0 opacity-60" style={{ color: "var(--t-faint)" }} />}
      </div>
      <div className="text-[19px] md:text-[22px] font-bold leading-tight truncate tabular-nums" style={{ color: "var(--t-primary)", letterSpacing: "-0.02em" }}>
        {value}
      </div>
      {delta && <div className="mt-1 truncate">{delta}</div>}
      {foot && <div className="mt-0.5 text-[11px] truncate" style={{ color: "var(--t-faint)" }}>{foot}</div>}
    </>
  );
  if (!onClick) return <div className="dash-card p-3 md:p-4 min-w-0">{body}</div>;
  return (
    <button
      type="button"
      onClick={onClick}
      className="dash-card p-3 md:p-4 min-w-0 text-left transition-transform active:scale-[0.985] hover:brightness-[1.03]"
    >
      {body}
    </button>
  );
}

/** Строка списка, которая открывает расшифровку. */
export function TapRow({
  onClick,
  children,
  label,
  className = "",
}: {
  onClick: () => void;
  children: ReactNode;
  label?: string;
  className?: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      className={`group w-full flex items-center gap-1.5 text-left rounded-lg -mx-1.5 px-1.5 py-1 transition-colors hover:bg-[var(--app-accent-weak)] ${className}`}
    >
      <span className="min-w-0 flex-1">{children}</span>
      <ChevronRight size={14} aria-hidden className="shrink-0 opacity-50 group-hover:opacity-90" style={{ color: "var(--t-faint)" }} />
    </button>
  );
}

/** Число или подпись, которые открывают расшифровку: пунктир снизу. */
export function TapText({ onClick, children, label }: { onClick: () => void; children: ReactNode; label?: string }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      className="inline underline decoration-dotted underline-offset-[3px] decoration-[1.5px] hover:decoration-solid"
      style={{ textDecorationColor: "var(--t-faint)" }}
    >
      {children}
    </button>
  );
}

/** Показатель в сетке: подпись, значение, сравнение. */
export function Metric({
  label,
  value,
  sub,
  onClick,
}: {
  label: ReactNode;
  value: ReactNode;
  sub?: ReactNode;
  onClick?: () => void;
}) {
  const inner = (
    <>
      <div className="text-[11px] leading-tight" style={{ color: "var(--t-faint)" }}>{label}</div>
      <div className="mt-0.5 text-[15px] font-bold tabular-nums leading-tight" style={{ color: "var(--t-primary)" }}>
        {onClick ? (
          <span className="underline decoration-dotted underline-offset-[3px] decoration-[1.5px]" style={{ textDecorationColor: "var(--t-faint)" }}>
            {value}
          </span>
        ) : value}
      </div>
      {sub && <div className="mt-0.5 text-[11px] leading-tight" style={{ color: "var(--t-faint)" }}>{sub}</div>}
    </>
  );
  const cls = "rounded-xl px-2.5 py-2 min-w-0 text-left";
  const style = { background: "color-mix(in srgb, var(--t-primary) 4%, transparent)" };
  if (!onClick) return <div className={cls} style={style}>{inner}</div>;
  return (
    <button type="button" onClick={onClick} className={`${cls} transition-colors hover:bg-[var(--app-accent-weak)]`} style={style}>
      {inner}
    </button>
  );
}

/** Изменение со знаком и цветом по смыслу. */
export function signedChip(change: number | null | undefined, tone: Tone, format: (v: number) => string = (v) => formatRub(v, { sign: true })) {
  if (change === null || change === undefined) return null;
  const direction = change > 0 ? "up" : change < 0 ? "down" : "flat";
  return <DeltaChip text={format(change)} tone={change === 0 ? "neutral" : tone} direction={direction} />;
}

/** Рост — хорошо (капитал, сбережения, доходы). */
export const upIsGood = (v: number | null | undefined): Tone => (!v ? "neutral" : v > 0 ? "good" : "bad");
/** Снижение — хорошо (кредитный долг). */
export const downIsGood = (v: number | null | undefined): Tone => (!v ? "neutral" : v < 0 ? "good" : "bad");

/** «было 12 000 ₽ · +3 000 ₽ (+25 %)» — сравнение без оценки цветом. */
export function compareText(cur: number, prev: number, pct: number | null | undefined): string {
  if (!prev && !cur) return "";
  if (!prev) return "в прошлом периоде не было";
  const diff = cur - prev;
  const p = pct ?? (prev ? (diff / Math.abs(prev)) * 100 : null);
  return `было ${formatRub(prev)} · ${formatRub(diff, { sign: true })}${p !== null ? ` (${formatPct(p, { sign: true, digits: 0 })})` : ""}`;
}

export interface SplitPart {
  key: string;
  label: string;
  value: number;
  color: string;
}

/**
 * Полоса долей: сегменты с зазором 2 px (навык dataviz), подписи — в
 * легенде под полосой, у каждой — сумма и доля.
 */
export function SplitBar({ parts, height = 10 }: { parts: SplitPart[]; height?: number }) {
  const total = parts.reduce((s, p) => s + Math.max(0, p.value), 0);
  if (total <= 0) return null;
  const shown = parts.filter((p) => p.value > 0);
  return (
    <div className="flex w-full overflow-hidden rounded-full" style={{ height, gap: 2 }} role="img"
         aria-label={shown.map((p) => `${p.label} ${formatPct((p.value / total) * 100, { digits: 0 })}`).join(", ")}>
      {shown.map((p) => (
        <div key={p.key} style={{ width: `${(p.value / total) * 100}%`, minWidth: 3, background: p.color }} />
      ))}
    </div>
  );
}

/** Цветной квадратик легенды; null — пустая рамка (строки нет на графике). */
export function Swatch({ color }: { color: string | null }) {
  return (
    <span
      aria-hidden
      className="inline-block shrink-0 rounded-[3px]"
      style={{ width: 9, height: 9, background: color ?? "transparent", border: color ? undefined : "1px solid var(--app-border)" }}
    />
  );
}
