"use client";

import { Heatmap } from "@/components/primitives/Heatmap";
import type { TaskStats } from "@/hooks/useStats";
import {
  bucketTitle, formatPct, heatmapWeeks, longDate, parseISODate, plural,
} from "@/lib/stats";
import { BarsChart, ChartTable, Legend, RankedBars, SERIES_MAIN, SERIES_PREV } from "./StatsCharts";
import { changeChip, DeltaChip, InsightsCard, Quiet, Section, StatTile } from "./StatsBlocks";

const count = (v: number) => String(Math.round(v));

export function TasksTab({ data }: { data: TaskStats }) {
  const { totals: t, period } = data;
  const rec = data.recurring_schedule;

  const series = data.series.map((s) => ({
    label: s.label,
    title: bucketTitle(period.kind, s.start, s.end),
    value: s.done,
    line: s.created,
    future: s.done === null,
  }));

  const onTimeDiff =
    t.on_time_rate !== null && t.prev_on_time_rate !== null ? t.on_time_rate - t.prev_on_time_rate : null;

  return (
    <div className="space-y-3 md:space-y-4">
      <InsightsCard items={data.insights} empty="За этот период выполненных задач пока нет." />

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 md:gap-4">
        <StatTile
          label="Выполнено"
          value={t.done}
          delta={changeChip(t.done, t.prev_done, "up", (p) => formatPct(p, { sign: true, digits: 0 }))}
          foot={
            t.recurring
              ? `из них повторов: ${t.recurring}`
              : t.avg_per_day >= 0.5
                ? `${String(t.avg_per_day).replace(".", ",")} в день`
                : `за ${period.days_elapsed} ${plural(period.days_elapsed, "день", "дня", "дней")}`
          }
        />
        <StatTile
          label="Вовремя"
          value={t.on_time_rate !== null ? formatPct(t.on_time_rate, { digits: 0 }) : "—"}
          delta={
            onTimeDiff !== null && Math.abs(onTimeDiff) >= 1 ? (
              <DeltaChip
                text={`${onTimeDiff > 0 ? "+" : "\u2212"}${Math.abs(Math.round(onTimeDiff))} п.п.`}
                tone={onTimeDiff > 0 ? "good" : "bad"}
                direction={onTimeDiff > 0 ? "up" : "down"}
              />
            ) : undefined
          }
          foot={t.with_due ? `из ${t.with_due} со сроком` : "задач со сроком нет"}
        />
        <StatTile
          label="Просрочено сейчас"
          value={<span style={{ color: data.overdue.count ? "var(--c-danger-fg)" : undefined }}>{data.overdue.count}</span>}
          foot={data.overdue.items[0] ? `дольше всех: ${data.overdue.items[0].days} дн.` : "всё в срок"}
        />
        <StatTile
          label="Серия"
          value={`${data.streak.current} ${plural(data.streak.current, "день", "дня", "дней")}`}
          foot={`рекорд — ${data.streak.best}`}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 md:gap-4">
        <Section
          title="Выполнено и добавлено"
          hint={period.kind === "year" ? "По месяцам" : period.kind === "quarter" ? "По неделям" : "По дням"}
        >
          <BarsChart
            data={series}
            format={count}
            integer
            valueLabel="Выполнено"
            lineLabel="Добавлено"
            color={SERIES_MAIN}
            lineColor={SERIES_PREV}
          />
          <div className="mt-2">
            <Legend items={[{ label: "Выполнено", color: SERIES_MAIN }, { label: "Добавлено", color: SERIES_PREV, dashed: true }]} />
          </div>
          <p className="mt-1.5 text-[11.5px]" style={{ color: "var(--t-muted)" }}>
            За период добавлено {t.created}, закрыто {t.done}
          </p>
          <ChartTable
            head={["Период", "Выполнено", "Добавлено"]}
            rows={data.series.filter((s) => s.done !== null).map((s) => [
              bucketTitle(period.kind, s.start, s.end), s.done ?? 0, s.created ?? 0,
            ])}
          />
        </Section>

        <Section title="Когда вы продуктивны" hint="Выполненные задачи по дням недели и часам">
          <BarsChart
            data={data.weekdays.map((w) => ({ label: w.day, value: w.count }))}
            format={count}
            integer
            valueLabel="Выполнено"
            height={130}
          />
          <div className="text-[11.5px] mt-3 mb-1" style={{ color: "var(--t-faint)" }}>По часам</div>
          <BarsChart
            data={data.hours.map((h) => ({ label: String(h.hour), title: `${h.hour}:00–${h.hour + 1}:00`, value: h.count }))}
            format={count}
            integer
            valueLabel="Выполнено"
            height={120}
          />
        </Section>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 md:gap-4">
        <Section title="Просроченные" hint="Самые давние незакрытые задачи">
          {data.overdue.items.length ? (
            <ul className="space-y-2">
              {data.overdue.items.map((it) => (
                <li key={it.task_id} className="flex items-center justify-between gap-3">
                  <span className="text-[13px] truncate" style={{ color: "var(--t-secondary)" }}>{it.title}</span>
                  <span className="shrink-0 text-[12px] tabular-nums" style={{ color: "var(--c-danger-fg)" }}>
                    {it.days} {plural(it.days, "день", "дня", "дней")}
                  </span>
                </li>
              ))}
              {data.overdue.count > data.overdue.items.length && (
                <li className="text-[11.5px]" style={{ color: "var(--t-faint)" }}>
                  и ещё {data.overdue.count - data.overdue.items.length}
                </li>
              )}
            </ul>
          ) : (
            <Quiet>Просроченных задач нет.</Quiet>
          )}
        </Section>

        <Section title="Повторяющиеся задачи" hint="Насколько держится расписание за период">
          {rec.scheduled ? (
            <>
              <div className="flex items-baseline justify-between mb-2">
                <span className="text-[22px] font-bold" style={{ color: "var(--t-primary)" }}>
                  {rec.rate !== null ? formatPct(rec.rate, { digits: 0 }) : "—"}
                </span>
                <span className="text-[11.5px]" style={{ color: "var(--t-faint)" }}>по расписанию</span>
              </div>
              <ScheduleBar done={rec.done} missed={rec.missed} skipped={rec.skipped} />
            </>
          ) : (
            <Quiet>Повторяющихся задач в этом периоде нет.</Quiet>
          )}
          <div className="mt-4 pt-3" style={{ borderTop: "1px solid var(--app-border)" }}>
            <div className="flex items-baseline justify-between gap-2">
              <span className="text-[13px]" style={{ color: "var(--t-secondary)" }}>Переносы срока</span>
              <span className="text-[13px] font-semibold tabular-nums" style={{ color: "var(--t-primary)" }}>
                {t.reschedules}
                {t.prev_reschedules !== t.reschedules && (
                  <span className="ml-1.5 font-normal text-[11.5px]" style={{ color: "var(--t-faint)" }}>было {t.prev_reschedules}</span>
                )}
              </span>
            </div>
            {data.reschedule_top.length > 0 && (
              <ul className="mt-1.5 space-y-1">
                {data.reschedule_top.map((r) => (
                  <li key={r.task_id} className="flex justify-between gap-2 text-[12px]">
                    <span className="truncate" style={{ color: "var(--t-muted)" }}>{r.title}</span>
                    <span className="shrink-0 tabular-nums" style={{ color: "var(--t-faint)" }}>×{r.count}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Section>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 md:gap-4">
        <Section title="По категориям">
          {data.categories.length ? (
            <RankedBars
              rows={data.categories.slice(0, 8).map((c) => ({
                key: c.id ?? c.title,
                label: c.title,
                emoji: c.emoji,
                value: c.count,
                valueLabel: String(c.count),
                note: <span style={{ color: "var(--t-faint)" }}>{formatPct(c.share, { digits: 0 })}</span>,
              }))}
            />
          ) : (
            <Quiet>Пока нечего показать.</Quiet>
          )}
        </Section>

        {period.kind !== "week" && (
          <Section title="Календарь" hint="Сколько задач закрыто в каждый день">
            <div className="overflow-x-auto">
              <Heatmap
                cells={data.calendar}
                weeks={heatmapWeeks(period.start, period.end)}
                endDate={parseISODate(period.end)}
                showLegend={false}
                formatTooltip={(c) => `${longDate(c.date)}: ${c.value}`}
              />
            </div>
          </Section>
        )}
      </div>
    </div>
  );
}

function ScheduleBar({ done, missed, skipped }: { done: number; missed: number; skipped: number }) {
  const total = done + missed + skipped || 1;
  const parts = [
    { label: "Выполнено", value: done, color: SERIES_MAIN },
    { label: "Пропущено", value: missed, color: "var(--c-danger-ink)" },
    { label: "Осознанно пропущено", value: skipped, color: SERIES_PREV },
  ].filter((p) => p.value > 0);
  return (
    <>
      <div className="flex h-2 rounded-full overflow-hidden gap-[2px]" role="img"
           aria-label={parts.map((p) => `${p.label}: ${p.value}`).join(", ")}>
        {parts.map((p) => (
          <div key={p.label} style={{ width: `${(p.value / total) * 100}%`, background: p.color }} />
        ))}
      </div>
      <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-[11.5px]" style={{ color: "var(--t-muted)" }}>
        {parts.map((p) => (
          <span key={p.label} className="inline-flex items-center gap-1.5">
            <span aria-hidden style={{ width: 8, height: 8, borderRadius: 2, background: p.color, display: "inline-block" }} />
            {p.label} · {p.value}
          </span>
        ))}
      </div>
    </>
  );
}
