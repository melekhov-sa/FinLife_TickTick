"use client";

/**
 * График цели года: факт по месяцам и пунктиром ровная линия плана от
 * старта 1 января к цели 31 декабря. Грузится отдельно (recharts ~340 КБ) —
 * см. YearGoalSheet.
 */
import {
  CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import {
  CHART_AXIS, CHART_PALETTE, CHART_TOOLTIP_ITEM_STYLE, CHART_TOOLTIP_LABEL_STYLE, CHART_TOOLTIP_STYLE,
} from "@/components/primitives/charts/chart-tokens";
import { shortDate } from "@/lib/stats";
import { dateToISO } from "@/lib/utils";

const MONTHS = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"];

function toT(iso: string): number {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d).getTime();
}

export function YearGoalChart({
  year,
  points,
  plan,
  format,
  axisFormat,
  height = 190,
}: {
  year: number;
  points: { date: string; value: number }[];
  plan: { date: string; value: number }[];
  format: (v: number) => string;
  axisFormat: (v: number) => string;
  height?: number;
}) {
  const fact = points.map((p) => ({ t: toT(p.date), fact: p.value }));
  const line = plan.map((p) => ({ t: toT(p.date), plan: p.value }));
  const start = toT(`${year}-01-01`);
  const end = toT(`${year}-12-31`);
  const ticks = [0, 3, 6, 9].map((m) => new Date(year, m, 1).getTime());

  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
        <CartesianGrid stroke="var(--app-border)" strokeOpacity={0.7} vertical={false} />
        <XAxis
          dataKey="t"
          type="number"
          domain={[start, end]}
          ticks={ticks}
          tickFormatter={(t: number) => MONTHS[new Date(t).getMonth()]}
          tick={{ ...CHART_AXIS, fontSize: 10.5 }}
          axisLine={false}
          tickLine={false}
          allowDuplicatedCategory={false}
        />
        <YAxis
          width={52}
          domain={["auto", "auto"]}
          tickFormatter={axisFormat}
          tick={{ ...CHART_AXIS, fontSize: 10.5 }}
          axisLine={false}
          tickLine={false}
        />
        <Tooltip
          contentStyle={CHART_TOOLTIP_STYLE}
          itemStyle={CHART_TOOLTIP_ITEM_STYLE}
          labelStyle={CHART_TOOLTIP_LABEL_STYLE}
          labelFormatter={(t) => shortDate(dateToISO(new Date(Number(t))))}
          formatter={(v, name) => [format(Number(v)), name === "fact" ? "Факт" : "План"]}
        />
        <Line
          data={line}
          dataKey="plan"
          name="plan"
          stroke="var(--t-faint)"
          strokeDasharray="5 4"
          strokeWidth={1.5}
          dot={false}
          isAnimationActive={false}
        />
        <Line
          data={fact}
          dataKey="fact"
          name="fact"
          stroke={CHART_PALETTE[0]}
          strokeWidth={2.25}
          dot={{ r: 2.5, strokeWidth: 0, fill: CHART_PALETTE[0] }}
          activeDot={{ r: 4 }}
          isAnimationActive={false}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
