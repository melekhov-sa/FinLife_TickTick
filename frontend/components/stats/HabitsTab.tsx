"use client";

import { Flame } from "lucide-react";
import { Heatmap } from "@/components/primitives/Heatmap";
import type { HabitStats } from "@/hooks/useStats";
import {
  bucketTitle, formatPct, heatmapWeeks, longDate, parseISODate, plural,
} from "@/lib/stats";
import { BarsChart, ChartTable, SERIES_MAIN } from "./StatsCharts";
import { DeltaChip, InsightsCard, Quiet, Section, StatTile, toneColor } from "./StatsBlocks";

const pct0 = (v: number) => formatPct(v, { digits: 0 });

export function HabitsTab({ data }: { data: HabitStats }) {
  const { totals: t, period } = data;
  const diff = t.rate !== null && t.prev_rate !== null ? t.rate - t.prev_rate : null;
  const active = data.habits.filter((h) => !h.archived);
  const archived = data.habits.filter((h) => h.archived);

  return (
    <div className="space-y-3 md:space-y-4">
      <InsightsCard items={data.insights} empty="В этом периоде привычек по расписанию не было." />

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 md:gap-4">
        <StatTile
          label="Выполнение"
          value={t.rate !== null ? pct0(t.rate) : "—"}
          delta={
            diff !== null && Math.abs(diff) >= 1 ? (
              <DeltaChip
                text={`${diff > 0 ? "+" : "\u2212"}${Math.abs(Math.round(diff))} п.п.`}
                tone={diff > 0 ? "good" : "bad"}
                direction={diff > 0 ? "up" : "down"}
              />
            ) : undefined
          }
          foot={t.prev_rate !== null ? `было ${pct0(t.prev_rate)}` : undefined}
        />
        <StatTile label="Выполнено" value={t.done} foot={`привычек: ${t.habits}`} />
        <StatTile
          label="Пропущено"
          value={<span style={{ color: t.missed ? "var(--c-danger-fg)" : undefined }}>{t.missed}</span>}
          foot={t.skipped ? `и осознанно: ${t.skipped}` : undefined}
        />
        <StatTile
          label="Идеальных дней"
          value={t.perfect_days}
          foot="все привычки выполнены"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 md:gap-4">
        <Section title="По привычкам" hint="Выполнение за период и текущая серия">
          {active.length ? (
            <ul className="space-y-3">
              {active.map((h) => {
                const d = h.rate !== null && h.prev_rate !== null ? h.rate - h.prev_rate : null;
                return (
                  <li key={h.habit_id}>
                    <div className="flex items-baseline justify-between gap-2 mb-1">
                      <span className="text-[13px] truncate" style={{ color: "var(--t-secondary)" }}>
                        {h.emoji && <span className="mr-1">{h.emoji}</span>}
                        {h.title}
                      </span>
                      <span className="shrink-0 text-[13px] font-semibold tabular-nums" style={{ color: "var(--t-primary)" }}>
                        {h.rate !== null ? pct0(h.rate) : "—"}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <div className="flex-1 h-1.5 rounded-full overflow-hidden" style={{ background: "var(--app-border)" }}>
                        <div className="h-full rounded-full" style={{ width: `${h.rate ?? 0}%`, background: SERIES_MAIN }} />
                      </div>
                      <span className="shrink-0 inline-flex items-center gap-0.5 text-[11px] tabular-nums" style={{ color: "var(--t-faint)" }}
                            title="Текущая серия">
                        <Flame size={11} aria-hidden />
                        {h.current_streak}
                      </span>
                      {d !== null && Math.abs(d) >= 5 && (
                        <span className="shrink-0 text-[11px] tabular-nums" style={{ color: toneColor(d > 0 ? "good" : "bad") }}>
                          {d > 0 ? "+" : "\u2212"}{Math.abs(Math.round(d))}
                        </span>
                      )}
                    </div>
                    <div className="text-[10.5px] mt-0.5" style={{ color: "var(--t-faint)" }}>
                      {h.done} из {h.due}
                      {h.skipped ? ` · осознанно пропущено ${h.skipped}` : ""} · рекорд {h.best_streak}{" "}
                      {plural(h.best_streak, "день", "дня", "дней")}
                    </div>
                  </li>
                );
              })}
            </ul>
          ) : (
            <Quiet>Привычек в этом периоде нет.</Quiet>
          )}
          {archived.length > 0 && (
            <p className="text-[11px] mt-3" style={{ color: "var(--t-faint)" }}>
              В архиве: {archived.map((h) => h.title).join(", ")}
            </p>
          )}
        </Section>

        <div className="space-y-3 md:space-y-4">
          <Section title="Динамика" hint={period.kind === "year" ? "По месяцам" : period.kind === "quarter" ? "По неделям" : "По дням"}>
            <BarsChart
              data={data.series.map((s) => ({
                label: s.label,
                title: bucketTitle(period.kind, s.start, s.end),
                value: s.rate,
                future: s.rate === null,
              }))}
              format={pct0}
              valueLabel="Выполнение"
              yMax={100}
            />
            <ChartTable
              head={["Период", "Выполнение", "Выполнено"]}
              rows={data.series.filter((s) => s.rate !== null).map((s) => [
                bucketTitle(period.kind, s.start, s.end), pct0(s.rate ?? 0), s.done ?? 0,
              ])}
            />
            {data.weekdays.some((w) => w.rate !== null) && (
              <>
                <div className="text-[11.5px] mt-3 mb-1" style={{ color: "var(--t-faint)" }}>По дням недели</div>
                <BarsChart
                  data={data.weekdays.map((w) => ({ label: w.day, value: w.rate }))}
                  format={pct0}
                  valueLabel="Выполнение"
                  height={120}
                  yMax={100}
                />
              </>
            )}
          </Section>

          {period.kind !== "week" && (
            <Section title="Календарь" hint="Доля выполненных привычек в каждый день">
              <div className="overflow-x-auto">
                <Heatmap
                  cells={data.calendar.map((c) => ({ date: c.date, value: c.rate ?? 0 }))}
                  weeks={heatmapWeeks(period.start, period.end)}
                  endDate={parseISODate(period.end)}
                  showLegend={false}
                  formatTooltip={(c) => {
                    const day = data.calendar.find((x) => x.date === c.date);
                    if (!day || !day.due) return `${longDate(c.date)}: привычек не было`;
                    return `${longDate(c.date)}: ${day.value} из ${day.due}`;
                  }}
                />
              </div>
            </Section>
          )}
        </div>
      </div>
    </div>
  );
}
