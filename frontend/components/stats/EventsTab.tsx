"use client";

import { Cake } from "lucide-react";
import { Heatmap } from "@/components/primitives/Heatmap";
import type { EventItem, EventStats } from "@/hooks/useStats";
import {
  bucketTitle, formatPct, heatmapWeeks, longDate, parseISODate, pctChange, plural,
} from "@/lib/stats";
import { BarsChart, ChartTable, RankedBars } from "./StatsCharts";
import { DeltaChip, InsightsCard, Quiet, Section, StatTile } from "./StatsBlocks";

const count = (v: number) => String(Math.round(v));

function when(days: number): string {
  if (days === 0) return "сегодня";
  if (days === 1) return "завтра";
  return `через ${days} ${plural(days, "день", "дня", "дней")}`;
}

function neutralChange(cur: number, prev: number) {
  const pct = pctChange(cur, prev);
  if (pct === null) return undefined;
  const dir = Math.abs(pct) < 1 ? "flat" : pct > 0 ? "up" : "down";
  return <DeltaChip text={formatPct(pct, { sign: true, digits: 0 })} tone="neutral" direction={dir} />;
}

function EventRow({ it, birthday }: { it: EventItem; birthday?: boolean }) {
  return (
    <li className="flex items-center justify-between gap-3">
      <div className="min-w-0">
        <div className="text-[13px] truncate" style={{ color: "var(--t-secondary)" }}>
          {birthday ? <Cake size={13} className="inline mr-1 -mt-0.5" aria-hidden /> : it.emoji ? <span className="mr-1">{it.emoji}</span> : null}
          {it.title}
          {birthday && it.birthday_age ? (
            <span style={{ color: "var(--t-faint)" }}> · {it.birthday_age} {plural(it.birthday_age, "год", "года", "лет")}</span>
          ) : null}
        </div>
        <div className="text-[11px]" style={{ color: "var(--t-faint)" }}>
          {longDate(it.date)}{it.time ? `, ${it.time}` : ""}
        </div>
      </div>
      <span className="shrink-0 text-[11.5px]" style={{ color: it.days_until <= 1 ? "var(--app-accent)" : "var(--t-muted)" }}>
        {when(it.days_until)}
      </span>
    </li>
  );
}

export function EventsTab({ data }: { data: EventStats }) {
  const { totals: t, period } = data;

  return (
    <div className="space-y-3 md:space-y-4">
      <InsightsCard items={data.insights} empty="В этом периоде событий нет." />

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 md:gap-4">
        <StatTile
          label="Событий за период"
          value={t.total}
          // Больше событий — не хорошо и не плохо: чип нейтральный по смыслу
          delta={neutralChange(t.compared, t.prev_compared)}
          foot={period.is_current ? `прошло ${t.past}, впереди ${t.upcoming}` : undefined}
        />
        <StatTile label="Отмечено выполненными" value={t.completed} foot={t.past ? `из ${t.past} прошедших` : undefined} />
        <StatTile label="Отменено" value={t.cancelled} />
        <StatTile label="Свободных дней" value={t.free_days} foot={`из ${period.days_elapsed}`} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 md:gap-4">
        <Section title="Ближайшие 30 дней">
          {data.upcoming.length ? (
            <ul className="space-y-2.5">{data.upcoming.map((it) => <EventRow key={`${it.event_id}-${it.date}`} it={it} />)}</ul>
          ) : (
            <Quiet>Ничего не запланировано.</Quiet>
          )}
        </Section>
        <Section title="Дни рождения" hint="В ближайшие два месяца">
          {data.birthdays.length ? (
            <ul className="space-y-2.5">{data.birthdays.map((it) => <EventRow key={`${it.event_id}-${it.date}`} it={it} birthday />)}</ul>
          ) : (
            <Quiet>В ближайшие два месяца дней рождения нет.</Quiet>
          )}
        </Section>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 md:gap-4">
        <Section
          title="Плотность"
          hint={period.kind === "year" ? "По месяцам; будущее — бледнее" : period.kind === "quarter" ? "По неделям; будущее — бледнее" : "По дням; будущее — бледнее"}
        >
          {t.total === 0 ? <Quiet>В этом периоде событий нет.</Quiet> : <BarsChart
            data={data.series.map((s) => ({
              label: s.label,
              title: bucketTitle(period.kind, s.start, s.end),
              value: s.count,
              future: s.future,
            }))}
            format={count}
            integer
            valueLabel="Событий"
          />}
          {t.total > 0 && <ChartTable
            head={["Период", "Событий"]}
            rows={data.series.map((s) => [bucketTitle(period.kind, s.start, s.end), s.count])}
          />}
          {t.total > 0 && (
            <>
              <div className="text-[11.5px] mt-3 mb-1" style={{ color: "var(--t-faint)" }}>По дням недели</div>
              <BarsChart data={data.weekdays.map((w) => ({ label: w.day, value: w.count }))} format={count}
            integer valueLabel="Событий" height={120} />
            </>
          )}
        </Section>

        <div className="space-y-3 md:space-y-4">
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
          {period.kind !== "week" && t.total > 0 && (
            <Section title="Календарь">
              <div className="overflow-x-auto">
                <Heatmap
                  cells={data.calendar}
                  weeks={heatmapWeeks(period.start, period.end)}
                  endDate={parseISODate(period.end)}
                  showLegend={false}
                  formatTooltip={(c) => `${longDate(c.date)}: ${c.value} ${plural(c.value, "событие", "события", "событий")}`}
                />
              </div>
            </Section>
          )}
        </div>
      </div>
    </div>
  );
}
