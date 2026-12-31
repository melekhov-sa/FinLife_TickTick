"use client";

/**
 * Графики вкладки «Деньги» поверх правил StatsCharts (навык dataviz):
 * одна ось Y, тонкие столбики со скруглением 4 px у края данных, линии
 * 2 px, подсказка на каждой точке, легенда — у самого блока.
 */

import {
  Area,
  AreaChart,
  Bar,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { CHART_GOAL } from "@/components/primitives/charts/chart-tokens";
import { AXIS_TICK, GRID, SERIES_MAIN, SERIES_PREV, TipBox, axisText, type TipRow } from "@/components/stats/StatsCharts";
import { rateScale } from "@/lib/moneyStats";
import { axisWidth, formatPct, formatRub, formatRubShort, niceTicks } from "@/lib/stats";

export const INCOME = "var(--color-income)";
export const EXPENSE = "var(--color-expense)";
/** Линия результата — цветом текста: она не доход и не расход. */
export const NET = "var(--t-primary)";
/** Бюджетный план — пунктир, как линия цели у капитала. */
export const BUDGET = "var(--t-muted)";
/** Средний темп — точки цвета прошлого: опора, а не главная серия. */
export const AVERAGE = "var(--t-faint)";

const ACTIVE_DOT = { r: 4, strokeWidth: 2, stroke: "var(--app-sheet-bg)" } as const;

// ── Доходы и расходы: доходы вверх, расходы вниз, линия результата ─────────

export interface FlowPoint {
  label: string;
  title: string;
  income: number | null;
  expense: number | null;
  net: number | null;
}

export function FlowChart({
  data,
  onPick,
  height = 210,
}: {
  data: FlowPoint[];
  onPick?: (index: number) => void;
  height?: number;
}) {
  const rows = data.map((d) => ({
    ...d,
    inc: d.income,
    exp: d.expense === null ? null : -d.expense,
    future: d.income === null && d.expense === null,
  }));
  const top = Math.max(0, ...data.map((d) => d.income ?? 0));
  const bottom = Math.min(0, ...data.map((d) => -(d.expense ?? 0)), ...data.map((d) => d.net ?? 0));
  // Ось идёт в обе стороны от нуля: шесть делений вместо четырёх, иначе шаг
  // огрубляется и половина графика пустует (у года выходило ±400 тыс при ±210).
  const ticks = niceTicks(bottom, Math.max(top, ...data.map((d) => d.net ?? 0)), 6);
  const tickText = axisText(ticks, formatRubShort, formatRub);
  const dense = data.length > 16;
  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart
          data={rows}
          stackOffset="sign"
          margin={{ top: 6, right: 4, left: 0, bottom: 0 }}
          barCategoryGap={dense ? "14%" : "26%"}
          onClick={(e) => {
            const i = (e as { activeTooltipIndex?: number | string } | null)?.activeTooltipIndex;
            if (onPick && i !== undefined && i !== null && rows[Number(i)] && !rows[Number(i)].future) onPick(Number(i));
          }}
          style={{ cursor: onPick ? "pointer" : undefined }}
        >
          <CartesianGrid {...GRID} vertical={false} />
          {/* Больше недели столбиков — подписи прореживаются: у года «май июн июл» слипались. */}
          <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={false}
                 interval={data.length > 7 ? "preserveStartEnd" : 0} minTickGap={dense ? 6 : 4} />
          <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={axisWidth(ticks.map(tickText))}
                 ticks={ticks} domain={[ticks[0], ticks[ticks.length - 1]]} interval={0}
                 tickFormatter={(v) => tickText(Number(v))} />
          <ReferenceLine y={0} stroke="var(--t-faint)" strokeOpacity={0.7} />
          <Tooltip
            cursor={{ fill: "color-mix(in srgb, var(--app-accent) 7%, transparent)" }}
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null;
              const p = payload[0].payload as (typeof rows)[number];
              if (p.future) return <TipBox title={p.title} rows={[{ label: "Ещё впереди", value: "—" }]} />;
              const tip: TipRow[] = [
                { label: "Доходы", value: formatRub(p.income ?? 0), color: INCOME },
                { label: "Расходы", value: formatRub(p.expense ?? 0), color: EXPENSE },
                { label: "Результат", value: formatRub(p.net ?? 0, { sign: true }), color: NET },
              ];
              return <TipBox title={p.title} rows={tip} />;
            }}
          />
          <Bar dataKey="inc" stackId="flow" fill={INCOME} radius={[4, 4, 0, 0]} maxBarSize={26} isAnimationActive={false} />
          <Bar dataKey="exp" stackId="flow" fill={EXPENSE} radius={[0, 0, 4, 4]} maxBarSize={26} isAnimationActive={false} />
          <Line dataKey="net" stroke={NET} strokeOpacity={0.85} strokeWidth={2} isAnimationActive={false}
                dot={data.length <= 16 ? { r: 2.5, strokeWidth: 0, fill: NET } : false}
                activeDot={ACTIVE_DOT} connectNulls={false} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

// ── Темп расходов: четыре накопленные линии ─────────────────────────────────

export function PaceChart({
  current,
  previous,
  average,
  budget,
  dayLabel,
  height = 210,
}: {
  current: number[];
  previous: number[];
  average: number[] | null | undefined;
  budget: (number | null)[] | null | undefined;
  /** Подпись дня по номеру от начала периода. */
  dayLabel: (i: number) => string;
  height?: number;
}) {
  const n = Math.max(current.length, previous.length, average?.length ?? 0, budget?.length ?? 0);
  const data = Array.from({ length: n }, (_, i) => ({
    i,
    cur: i < current.length ? current[i] : null,
    prev: i < previous.length ? previous[i] : null,
    avg: average && i < average.length ? average[i] : null,
    plan: budget && i < budget.length ? budget[i] : null,
  }));
  const all = data.flatMap((d) => [d.cur, d.prev, d.avg, d.plan]).filter((v): v is number => v !== null);
  const ticks = niceTicks(0, Math.max(0, ...all));
  const tickText = axisText(ticks, formatRubShort, formatRub);
  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid {...GRID} vertical={false} />
          <XAxis dataKey="i" tick={AXIS_TICK} tickLine={false} axisLine={{ stroke: "var(--app-border)" }}
                 tickFormatter={(i) => dayLabel(Number(i))} interval="preserveStartEnd" minTickGap={22} />
          <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={axisWidth(ticks.map(tickText))}
                 ticks={ticks} domain={[ticks[0], ticks[ticks.length - 1]]} interval={0}
                 tickFormatter={(v) => tickText(Number(v))} />
          <Tooltip
            cursor={{ stroke: "var(--t-faint)", strokeWidth: 1 }}
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null;
              const p = payload[0].payload as (typeof data)[number];
              const rows: TipRow[] = [];
              if (p.cur !== null) rows.push({ label: "Этот период", value: formatRub(p.cur), color: SERIES_MAIN });
              if (p.prev !== null) rows.push({ label: "Прошлый", value: formatRub(p.prev), color: SERIES_PREV });
              if (p.avg !== null) rows.push({ label: "Средний темп", value: formatRub(p.avg), color: AVERAGE });
              if (p.plan !== null) rows.push({ label: "План бюджета", value: formatRub(p.plan), color: BUDGET });
              return <TipBox title={dayLabel(p.i)} rows={rows} />;
            }}
          />
          {budget && (
            <Line dataKey="plan" stroke={BUDGET} strokeWidth={1.75} strokeDasharray="6 4" dot={false}
                  isAnimationActive={false} connectNulls={false} activeDot={ACTIVE_DOT} />
          )}
          {average && (
            <Line dataKey="avg" stroke={AVERAGE} strokeWidth={2} strokeDasharray="1 4" strokeLinecap="round"
                  dot={false} isAnimationActive={false} activeDot={ACTIVE_DOT} />
          )}
          <Line dataKey="prev" stroke={SERIES_PREV} strokeWidth={2} dot={false} isAnimationActive={false} activeDot={ACTIVE_DOT} />
          <Line dataKey="cur" stroke={SERIES_MAIN} strokeWidth={2} dot={false} isAnimationActive={false} activeDot={ACTIVE_DOT} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

// ── Кредитный долг по картам: области одна над другой ───────────────────────

export function StackedAreaChart({
  dates,
  titles,
  colors,
  values,
  dateLabel,
  height = 190,
}: {
  dates: string[];
  titles: string[];
  colors: string[];
  /** [точка][серия] */
  values: number[][];
  dateLabel: (iso: string) => string;
  height?: number;
}) {
  const data = dates.map((date, i) => {
    const row: Record<string, number | string> = { date };
    titles.forEach((_, k) => { row[`s${k}`] = values[i]?.[k] ?? 0; });
    return row;
  });
  const totals = values.map((r) => r.reduce((s, v) => s + v, 0));
  const ticks = niceTicks(0, Math.max(0, ...totals));
  const tickText = axisText(ticks, formatRubShort, formatRub);
  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid {...GRID} vertical={false} />
          <XAxis dataKey="date" tick={AXIS_TICK} tickLine={false} axisLine={{ stroke: "var(--app-border)" }}
                 tickFormatter={(d) => dateLabel(String(d))} interval="preserveStartEnd" minTickGap={24} />
          <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={axisWidth(ticks.map(tickText))}
                 ticks={ticks} domain={[ticks[0], ticks[ticks.length - 1]]} interval={0}
                 tickFormatter={(v) => tickText(Number(v))} />
          <Tooltip
            cursor={{ stroke: "var(--t-faint)", strokeWidth: 1 }}
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null;
              const p = payload[0].payload as Record<string, number | string>;
              const i = dates.indexOf(String(p.date));
              const rows: TipRow[] = [{ label: "Всего", value: formatRub(totals[i] ?? 0) }];
              titles.forEach((t, k) => {
                const v = values[i]?.[k] ?? 0;
                if (v > 0 || titles.length === 1) rows.push({ label: t, value: formatRub(v), color: colors[k] });
              });
              return <TipBox title={dateLabel(String(p.date))} rows={rows} />;
            }}
          />
          {titles.map((t, k) => (
            <Area
              key={t}
              dataKey={`s${k}`}
              stackId="credit"
              type="monotone"
              stroke={colors[k]}
              strokeWidth={2}
              fill={colors[k]}
              fillOpacity={0.28}
              isAnimationActive={false}
              activeDot={false}
            />
          ))}
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

// ── Доля сбережений: нарастающая линия или столбики по интервалам ───────────

export interface RatePoint {
  label: string;
  title: string;
  rate: number | null;
}

/**
 * Значение за нижним краем шкалы (rateScale): треугольник остриём вниз на
 * самом краю — «дальше вниз». На столбике (он уже красный) — выемкой цветом
 * фона, на линии — красным с кольцом фона.
 */
function UnderMark({ cx, cy, value, onBar }: { cx?: number; cy?: number; value?: unknown; onBar: boolean }) {
  if (cx == null || cy == null || value == null) return <g />;
  return (
    <path
      d={`M${cx - 5},${cy - 9} L${cx + 5},${cy - 9} L${cx},${cy - 1} Z`}
      fill={onBar ? "var(--app-sheet-bg)" : CHART_GOAL.below}
      stroke={onBar ? "none" : "var(--app-sheet-bg)"}
      strokeWidth={1.5}
      strokeLinejoin="round"
    />
  );
}

export function RateChart({
  data,
  mode,
  height = 160,
}: {
  data: RatePoint[];
  /** line — нарастающим итогом (неделя, месяц), bars — по интервалам. */
  mode: "line" | "bars";
  height?: number;
}) {
  // Снизу доля не ограничена (−900 % в первые дни месяца) — шкала не ниже
  // −100 %, остальное прижато к краю и помечено; в подсказке — как есть.
  const { ticks, floor } = rateScale(data.map((d) => d.rate));
  const rows = data.map((d) => ({
    ...d,
    plot: d.rate === null ? null : floor !== null ? Math.max(d.rate, floor) : d.rate,
    under: floor !== null && d.rate !== null && d.rate < floor ? floor : null,
  }));
  const fmt = (v: number) => formatPct(v, { digits: 0 });
  const colorOf = (v: number | null) => (v !== null && v < 0 ? CHART_GOAL.below : SERIES_MAIN);
  const tooltip = (
    <Tooltip
      cursor={mode === "bars" ? { fill: "color-mix(in srgb, var(--app-accent) 7%, transparent)" } : { stroke: "var(--t-faint)", strokeWidth: 1 }}
      content={({ active, payload }) => {
        if (!active || !payload?.length) return null;
        const p = payload[0].payload as RatePoint;
        return (
          <TipBox
            title={p.title}
            rows={[p.rate === null
              ? { label: "Доля сбережений", value: "—" }
              : { label: p.rate < 0 ? "Дефицит" : "Доля сбережений", value: fmt(p.rate), color: colorOf(p.rate) }]}
          />
        );
      }}
    />
  );
  const axes = (
    <>
      <CartesianGrid {...GRID} vertical={false} />
      <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={false}
             interval="preserveStartEnd" minTickGap={mode === "bars" ? 2 : 14} />
      <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={axisWidth(ticks.map(fmt))}
             ticks={ticks} domain={[ticks[0], ticks[ticks.length - 1]]} interval={0}
             tickFormatter={(v) => fmt(Number(v))} />
      {ticks[0] < 0 && <ReferenceLine y={0} stroke="var(--t-faint)" strokeOpacity={0.7} />}
    </>
  );
  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        {mode === "bars" ? (
          <ComposedChart data={rows} margin={{ top: 6, right: 4, left: 0, bottom: 0 }} barCategoryGap="28%">
            {axes}
            {tooltip}
            <Bar dataKey="plot" maxBarSize={28} radius={[4, 4, 0, 0]} isAnimationActive={false}>
              {rows.map((d, i) => (
                <Cell key={i} fill={colorOf(d.rate)} />
              ))}
            </Bar>
            {floor !== null && (
              <Line dataKey="under" stroke="none" isAnimationActive={false} activeDot={false} legendType="none"
                    dot={(p) => <UnderMark cx={p.cx} cy={p.cy} value={p.value} onBar />} />
            )}
          </ComposedChart>
        ) : (
          <LineChart data={rows} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
            {axes}
            {tooltip}
            <Line dataKey="plot" stroke={SERIES_MAIN} strokeWidth={2} dot={false} isAnimationActive={false}
                  connectNulls={false} activeDot={ACTIVE_DOT} />
            {floor !== null && (
              <Line dataKey="under" stroke="none" isAnimationActive={false} activeDot={false} legendType="none"
                    dot={(p) => <UnderMark cx={p.cx} cy={p.cy} value={p.value} onBar={false} />} />
            )}
          </LineChart>
        )}
      </ResponsiveContainer>
    </div>
  );
}
