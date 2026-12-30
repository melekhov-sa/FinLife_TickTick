"use client";

/**
 * Графики страницы «Статистика» и карточки капитала.
 *
 * Правила (навык dataviz): одна ось Y, тонкие столбики с радиусом 4px у
 * вершины, линии 2px, сетка — сплошная тонкая линия, подсказка при
 * наведении на каждую точку, сравнение с прошлым — серым, чтобы главная
 * серия читалась первой. Цвета — из chart-tokens и переменных темы.
 */

import { type ReactNode, useId } from "react";
import {
  Area,
  AreaChart,
  Bar,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  LineChart,
  ReferenceDot,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  CHART_AXIS,
  CHART_GOAL,
  CHART_PALETTE,
  CHART_TOOLTIP_STYLE,
} from "@/components/primitives/charts/chart-tokens";
import {
  axisWidth, extremeIndexes, formatRubShort, goalPlacement, labelAnchor, niceTicks, rubAxisFormatter, splitOffset,
} from "@/lib/stats";

/** Подписи оси: короткие рубли подбирают точность, чтобы деления не слились. */
export function axisText(ticks: number[], axisFormat: ((v: number) => string) | undefined, format: (v: number) => string) {
  if (axisFormat === formatRubShort) return rubAxisFormatter(ticks);
  return axisFormat ?? format;
}

export const SERIES_MAIN = CHART_PALETTE[0];
/** Прошлый период и фон — нейтральный серый. */
export const SERIES_PREV = "var(--t-faint)";

export const GRID = { stroke: "var(--app-border)", strokeOpacity: 0.7 } as const;
export const AXIS_TICK = { ...CHART_AXIS, fontSize: 10.5 } as const;

// ── Подсказка ────────────────────────────────────────────────────────────────

export interface TipRow {
  label: string;
  value: string;
  color?: string;
}

export function TipBox({ title, rows }: { title: ReactNode; rows: TipRow[] }) {
  return (
    <div style={{ ...CHART_TOOLTIP_STYLE, minWidth: 120 }}>
      <div style={{ fontSize: 11, fontWeight: 600, color: "var(--t-muted)", marginBottom: 4 }}>{title}</div>
      {rows.map((r) => (
        <div key={r.label} className="flex items-center justify-between gap-3" style={{ fontSize: 12 }}>
          <span className="flex items-center gap-1.5" style={{ color: "var(--t-muted)" }}>
            {r.color && (
              <span aria-hidden style={{ width: 8, height: 8, borderRadius: 2, background: r.color, display: "inline-block" }} />
            )}
            {r.label}
          </span>
          <span className="tabular-nums" style={{ fontWeight: 600, color: "var(--t-primary)" }}>{r.value}</span>
        </div>
      ))}
    </div>
  );
}

// ── Легенда ──────────────────────────────────────────────────────────────────

// Легенда живёт в StatsBlocks: там нет recharts, её берёт и карточка капитала.
export { Legend } from "./StatsBlocks";

// ── Столбики (одна серия, по желанию — линия второй серии) ──────────────────

export interface BarPoint {
  label: string;
  /** Подпись в подсказке (полная дата, «неделя с 2 дек»…). */
  title?: string;
  value: number | null;
  line?: number | null;
  /** Будущий столбик — бледнее. */
  future?: boolean;
}

export function BarsChart({
  data,
  format,
  axisFormat,
  valueLabel,
  lineLabel,
  color = SERIES_MAIN,
  lineColor = SERIES_PREV,
  height = 180,
  yMax,
  integer = false,
}: {
  data: BarPoint[];
  format: (v: number) => string;
  axisFormat?: (v: number) => string;
  valueLabel: string;
  lineLabel?: string;
  color?: string;
  lineColor?: string;
  height?: number;
  yMax?: number;
  /** Счётчики: деления оси целые. */
  integer?: boolean;
}) {
  const hasLine = data.some((d) => d.line !== undefined && d.line !== null);
  const dense = data.length > 16;
  const top = yMax ?? Math.max(0, ...data.map((d) => Math.max(d.value ?? 0, d.line ?? 0)));
  const ticks = niceTicks(0, top, 4, integer);
  const tickText = axisText(ticks, axisFormat, format);
  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ top: 6, right: 4, left: 0, bottom: 0 }} barCategoryGap={dense ? "18%" : "28%"}>
          <CartesianGrid {...GRID} vertical={false} />
          <XAxis
            dataKey="label"
            tick={AXIS_TICK}
            tickLine={false}
            axisLine={{ stroke: "var(--app-border)" }}
            interval={dense ? "preserveStartEnd" : 0}
            minTickGap={dense ? 6 : 2}
          />
          <YAxis
            tick={AXIS_TICK}
            tickLine={false}
            axisLine={false}
            width={axisWidth(ticks.map(tickText))}
            ticks={ticks}
            domain={[ticks[0], ticks[ticks.length - 1]]}
            interval={0}
            tickFormatter={(v) => tickText(Number(v))}
          />
          <Tooltip
            cursor={{ fill: "color-mix(in srgb, var(--app-accent) 7%, transparent)" }}
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null;
              const p = payload[0].payload as BarPoint;
              const rows: TipRow[] = [];
              if (p.value !== null) rows.push({ label: valueLabel, value: format(p.value), color });
              if (hasLine && p.line !== null && p.line !== undefined && lineLabel) {
                rows.push({ label: lineLabel, value: format(p.line), color: lineColor });
              }
              if (!rows.length) rows.push({ label: "Ещё впереди", value: "—" });
              return <TipBox title={p.title ?? p.label} rows={rows} />;
            }}
          />
          <Bar dataKey="value" radius={[4, 4, 0, 0]} maxBarSize={28} isAnimationActive={false}>
            {data.map((d, i) => (
              <Cell key={i} fill={color} fillOpacity={d.future ? 0.35 : 1} />
            ))}
          </Bar>
          {hasLine && (
            <Line
              dataKey="line"
              stroke={lineColor}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4, strokeWidth: 2, stroke: "var(--app-sheet-bg)" }}
              isAnimationActive={false}
              connectNulls={false}
            />
          )}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

// ── Накопленные расходы: этот период против прошлого ────────────────────────

export function CompareLines({
  current,
  previous,
  dayLabel,
  format,
  currentLabel = "Сейчас",
  previousLabel = "Прошлый период",
  height = 190,
}: {
  current: number[];
  previous: number[];
  /** Подпись дня по индексу (0 — первый день периода). */
  dayLabel: (i: number) => string;
  format: (v: number) => string;
  currentLabel?: string;
  previousLabel?: string;
  height?: number;
}) {
  const n = Math.max(current.length, previous.length);
  const ticks = niceTicks(0, Math.max(0, ...current, ...previous));
  const data = Array.from({ length: n }, (_, i) => ({
    i,
    cur: i < current.length ? current[i] : null,
    prev: i < previous.length ? previous[i] : null,
  }));
  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid {...GRID} vertical={false} />
          <XAxis
            dataKey="i"
            tick={AXIS_TICK}
            tickLine={false}
            axisLine={{ stroke: "var(--app-border)" }}
            tickFormatter={(i) => dayLabel(Number(i))}
            interval="preserveStartEnd"
            minTickGap={18}
          />
          <YAxis
            tick={AXIS_TICK}
            tickLine={false}
            axisLine={false}
            width={axisWidth(ticks.map(format))}
            ticks={ticks}
            domain={[ticks[0], ticks[ticks.length - 1]]}
            interval={0}
            tickFormatter={(v) => format(Number(v))}
          />
          <Tooltip
            cursor={{ stroke: "var(--t-faint)", strokeWidth: 1 }}
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null;
              const p = payload[0].payload as { i: number; cur: number | null; prev: number | null };
              const rows: TipRow[] = [];
              if (p.cur !== null) rows.push({ label: currentLabel, value: format(p.cur), color: SERIES_MAIN });
              if (p.prev !== null) rows.push({ label: previousLabel, value: format(p.prev), color: SERIES_PREV });
              return <TipBox title={`День ${p.i + 1}`} rows={rows} />;
            }}
          />
          <Line dataKey="prev" stroke={SERIES_PREV} strokeWidth={2} dot={false} isAnimationActive={false}
                activeDot={{ r: 4, strokeWidth: 2, stroke: "var(--app-sheet-bg)" }} />
          <Line dataKey="cur" stroke={SERIES_MAIN} strokeWidth={2} dot={false} isAnimationActive={false}
                activeDot={{ r: 4, strokeWidth: 2, stroke: "var(--app-sheet-bg)" }} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

// ── Капитал по дням ──────────────────────────────────────────────────────────

export function CapitalChart({
  points,
  format,
  axisFormat,
  dateLabel,
  height = 180,
  compact = false,
  goal = null,
  extremes = false,
}: {
  points: { date: string; value: number }[];
  format: (v: number) => string;
  axisFormat?: (v: number) => string;
  dateLabel: (iso: string) => string;
  /** Пиксели или "100%" — тогда высоту задаёт обёртка. */
  height?: number | string;
  /** Без осей — спарклайн для карточки. */
  compact?: boolean;
  /**
   * Цель по капиталу: линия зелёная выше цели и красная ниже, пунктир на
   * уровне цели (если не слишком далеко — тогда заливка от линии до него),
   * «выше/ниже цели на» в подсказке.
   */
  goal?: number | null;
  /** Отметить максимум и минимум точками с суммами. */
  extremes?: boolean;
}) {
  const gid = useId().replace(/:/g, "");
  const values = points.map((p) => p.value);
  const dataMax = Math.max(...values);
  const dataMin = Math.min(...values);
  const showGoal = goal != null && goalPlacement(values, goal) === "in";
  const min = Math.min(dataMin, ...(showGoal ? [goal] : []));
  const max = Math.max(dataMax, ...(showGoal ? [goal] : []));
  // В карточке осей нет, и ноль рядом с пунктиром цели читался бы как вторая цель.
  const crossesZero = min < 0 && max > 0 && !(compact && showGoal);
  const ticks = niceTicks(min, max);
  const tickText = axisText(ticks, axisFormat, format);
  const colorFor = (v: number) => (goal == null ? SERIES_MAIN : v >= goal ? CHART_GOAL.above : CHART_GOAL.below);

  // Цвет линии по цели — градиент с резкой границей на её уровне. Градиент
  // меряется по рамке самой линии (от максимума до минимума), отсюда доля.
  // Если вся линия по одну сторону — сплошной цвет: у ровной линии рамка
  // нулевой высоты, и градиент по ней не рисуется вовсе.
  const lineSplit = goal == null ? null : splitOffset(dataMax, dataMin, goal);
  const lineSolid = lineSplit === null || lineSplit === 0 || lineSplit === 1;
  const stroke = goal == null ? SERIES_MAIN
    : lineSolid ? (lineSplit === 1 ? CHART_GOAL.above : CHART_GOAL.below)
    : `url(#cap-line-${gid})`;
  // Заливка при видимой цели — от линии до пунктира: рамка тогда от
  // max(данные, цель) до min(данные, цель).
  const fillSplit = showGoal ? splitOffset(max, min, goal) : null;
  const fillColor = lineSolid ? stroke : SERIES_MAIN;
  const ext = extremes ? extremeIndexes(values) : null;
  // С подписями максимума и минимума — место сверху, иначе сумма у вершины обрезается.
  const margin = compact
    ? ext ? { top: 18, right: 2, left: 2, bottom: 18 } : { top: 4, right: 2, left: 2, bottom: 2 }
    : { top: ext ? 20 : 8, right: 8, left: 0, bottom: 0 };

  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={points} margin={margin}>
          <defs>
            {lineSplit !== null && !lineSolid && (
              <linearGradient id={`cap-line-${gid}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset={lineSplit} stopColor={CHART_GOAL.above} />
                <stop offset={lineSplit} stopColor={CHART_GOAL.below} />
              </linearGradient>
            )}
            {fillSplit !== null ? (
              // Ярче всего — дальше всего от цели, у самой цели почти прозрачно.
              <linearGradient id={`cap-${gid}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset={0} stopColor={CHART_GOAL.above} stopOpacity={0.26} />
                <stop offset={fillSplit} stopColor={CHART_GOAL.above} stopOpacity={0.04} />
                <stop offset={fillSplit} stopColor={CHART_GOAL.below} stopOpacity={0.04} />
                <stop offset={1} stopColor={CHART_GOAL.below} stopOpacity={0.26} />
              </linearGradient>
            ) : (
              <linearGradient id={`cap-${gid}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={fillColor} stopOpacity={0.22} />
                <stop offset="100%" stopColor={fillColor} stopOpacity={0} />
              </linearGradient>
            )}
          </defs>
          {!compact && <CartesianGrid {...GRID} vertical={false} />}
          <XAxis
            dataKey="date"
            hide={compact}
            tick={AXIS_TICK}
            tickLine={false}
            axisLine={{ stroke: "var(--app-border)" }}
            tickFormatter={(d) => dateLabel(String(d))}
            interval="preserveStartEnd"
            minTickGap={24}
          />
          <YAxis
            hide={compact}
            tick={AXIS_TICK}
            tickLine={false}
            axisLine={false}
            width={compact ? 0 : axisWidth(ticks.map(tickText))}
            ticks={ticks}
            interval={0}
            domain={[ticks[0], ticks[ticks.length - 1]]}
            tickFormatter={(v) => tickText(Number(v))}
          />
          {crossesZero && <ReferenceLine y={0} stroke="var(--t-faint)" strokeOpacity={0.6} />}
          {showGoal && (
            <ReferenceLine y={goal} stroke="var(--t-muted)" strokeWidth={1.5} strokeDasharray="5 4" />
          )}
          <Tooltip
            cursor={{ stroke: "var(--t-faint)", strokeWidth: 1 }}
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null;
              const p = payload[0].payload as { date: string; value: number };
              const rows: TipRow[] = [{ label: "Капитал", value: format(p.value), color: colorFor(p.value) }];
              if (goal != null) {
                const diff = p.value - goal;
                rows.push({ label: diff >= 0 ? "Выше цели на" : "Ниже цели на", value: format(Math.abs(diff)) });
              }
              return <TipBox title={dateLabel(p.date)} rows={rows} />;
            }}
          />
          <Area
            dataKey="value"
            type="monotone"
            stroke={stroke}
            strokeWidth={2}
            fill={`url(#cap-${gid})`}
            baseValue={showGoal ? goal : undefined}
            isAnimationActive={false}
            activeDot={(d) => (
              <circle cx={d.cx} cy={d.cy} r={4} fill={colorFor(Number(d.value))} stroke="var(--app-sheet-bg)" strokeWidth={2} />
            )}
          />
          {ext && ([["max", ext.max], ["min", ext.min]] as const).map(([kind, i]) => (
            <ReferenceDot
              key={kind}
              x={points[i].date}
              y={points[i].value}
              ifOverflow="visible"
              shape={(d) => (
                <ExtremeMark
                  cx={Number(d.cx)}
                  cy={Number(d.cy)}
                  color={colorFor(points[i].value)}
                  text={format(points[i].value)}
                  above={kind === "max"}
                  anchor={labelAnchor(i, points.length)}
                />
              )}
            />
          ))}
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Точка максимума/минимума и сумма над ней (под ней — у минимума). */
function ExtremeMark({ cx, cy, color, text, above, anchor }: {
  cx: number; cy: number; color: string; text: string; above: boolean; anchor: "start" | "middle" | "end";
}) {
  const dx = anchor === "start" ? -3 : anchor === "end" ? 3 : 0;
  return (
    <g>
      <circle cx={cx} cy={cy} r={3.5} fill={color} stroke="var(--app-sheet-bg)" strokeWidth={1.5} />
      <text
        x={cx + dx}
        y={above ? cy - 7 : cy + 14}
        textAnchor={anchor}
        fontSize={10.5}
        fontWeight={600}
        fill="var(--t-muted)"
        style={{ fontVariantNumeric: "tabular-nums" }}
      >
        {text}
      </text>
    </g>
  );
}

// ── Рейтинг: горизонтальные полосы ───────────────────────────────────────────

export interface RankedRow {
  key: string | number;
  label: string;
  emoji?: string | null;
  value: number;
  valueLabel: string;
  /** Подпись справа под суммой: «+12 %», «было 3 000 ₽». */
  note?: ReactNode;
}

export function RankedBars({ rows, color = SERIES_MAIN }: { rows: RankedRow[]; color?: string }) {
  const max = Math.max(...rows.map((r) => r.value), 0);
  return (
    <ul className="space-y-2.5">
      {rows.map((r) => (
        <li key={r.key}>
          <div className="flex items-baseline justify-between gap-2 mb-1">
            <span className="truncate text-[13px]" style={{ color: "var(--t-secondary)" }}>
              {r.emoji && <span className="mr-1">{r.emoji}</span>}
              {r.label}
            </span>
            <span className="shrink-0 text-[13px] font-semibold tabular-nums" style={{ color: "var(--t-primary)" }}>
              {r.valueLabel}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <div className="flex-1 h-1.5 rounded-full overflow-hidden" style={{ background: "var(--app-border)" }}>
              <div
                className="h-full rounded-full"
                style={{ width: `${max > 0 ? Math.max(2, (r.value / max) * 100) : 0}%`, background: color }}
              />
            </div>
            {r.note && <span className="shrink-0 text-[11px] tabular-nums">{r.note}</span>}
          </div>
        </li>
      ))}
    </ul>
  );
}

// ── Таблица под графиком (то же, что на графике, — для точных чисел) ────────

export function ChartTable({
  head,
  rows,
}: {
  head: string[];
  rows: (string | number)[][];
}) {
  return (
    <details className="mt-2 group">
      <summary
        className="cursor-pointer select-none text-[11.5px] list-none inline-flex items-center gap-1"
        style={{ color: "var(--t-faint)" }}
      >
        <span className="group-open:hidden">Показать числами</span>
        <span className="hidden group-open:inline">Скрыть числа</span>
      </summary>
      <div className="mt-2 max-h-64 overflow-auto">
        <table className="w-full text-[12px] tabular-nums">
          <thead>
            <tr>
              {head.map((h, i) => (
                <th key={h} className={i ? "text-right font-medium pb-1" : "text-left font-medium pb-1"}
                    style={{ color: "var(--t-faint)" }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r, ri) => (
              <tr key={ri} style={{ borderTop: "1px solid var(--app-border)" }}>
                {r.map((c, ci) => (
                  <td key={ci} className={ci ? "text-right py-1" : "text-left py-1"}
                      style={{ color: ci ? "var(--t-primary)" : "var(--t-muted)" }}>{c}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}
