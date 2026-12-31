"use client";

/**
 * Календарь расходов (Д-12): неделя — семь дней в ряд, месяц — обычный
 * календарь, квартал — три мини-календаря, год — карта в стиле GitHub с
 * прокруткой вбок на телефоне. Шкала — нейтральная (оттенки цвета текста,
 * без «хорошо/плохо»), будущие дни — пунктиром и в расчёт не входят.
 * Нажал на день — сумма, доля от расходов периода и кнопка к операциям.
 */

import { useState, type CSSProperties, type ReactNode } from "react";
import { Quiet, Section } from "@/components/stats/StatsBlocks";
import type { MoneyStats } from "@/hooks/useStats";
import { cellAmount, intensityScale, monthGrid, monthsOf } from "@/lib/moneyStats";
import { formatPct, formatRub, longDate, monthYear, plural } from "@/lib/stats";
import { useDrill } from "./drill";
import { Metric, PINNED, TapText, TitleWithHint } from "./ui";

type Day = MoneyStats["calendar"][number];
type Level = 0 | 1 | 2 | 3 | 4;

const WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"];
/** Доля цвета текста в заливке дня по уровню: заметно, но цифры читаются. */
const LEVEL_MIX = [0, 9, 18, 30, 44];
/** Число дня — цвет текста с прозрачностью: серый на светлой клетке сливался. */
const DAY_NUM = "color-mix(in srgb, var(--t-primary) 62%, transparent)";

function cellStyle(day: Day | undefined, level: Level, selected: boolean): CSSProperties {
  const ring: CSSProperties = selected ? { boxShadow: "0 0 0 2px var(--app-accent)" } : {};
  if (!day) return {};
  if (day.future) return { border: "1px dashed var(--app-border)", opacity: 0.55 };
  if (!level) return { border: "1px solid var(--app-border)", ...ring };
  return {
    background: `color-mix(in srgb, var(--t-primary) ${LEVEL_MIX[level]}%, transparent)`,
    border: "1px solid transparent",
    ...ring,
  };
}

function dayNum(iso: string): number {
  return Number(iso.slice(8, 10));
}

interface CellApi {
  day: (date: string) => Day | undefined;
  level: (date: string) => Level;
  selected: string | null;
  pick: (date: string) => void;
}

/** Клетка дня: кнопка для прошедших, просто рамка для будущих. */
function Cell({ date, api, className, children }: {
  date: string | null; api: CellApi; className: string; children?: (d: Day) => ReactNode;
}) {
  if (!date) return <div className={className} aria-hidden />;
  const d = api.day(date);
  if (!d) return <div className={className} aria-hidden />;
  const style = cellStyle(d, api.level(date), api.selected === date);
  if (d.future) {
    return <div className={className} style={style} title={`${longDate(date)} — впереди`}>{children?.(d)}</div>;
  }
  return (
    <button
      type="button"
      onClick={() => api.pick(date)}
      aria-pressed={api.selected === date}
      aria-label={`${longDate(date)}: ${formatRub(d.value ?? 0)}`}
      title={`${longDate(date)}: ${formatRub(d.value ?? 0)}`}
      className={`${className} transition-[box-shadow,filter] hover:brightness-110`}
      style={style}
    >
      {children?.(d)}
    </button>
  );
}

function WeekView({ dates, api }: { dates: string[]; api: CellApi }) {
  return (
    <div className="grid grid-cols-7 gap-1.5">
      {dates.map((date, i) => (
        <div key={date} className="min-w-0">
          <div className="text-center text-[10.5px] mb-1" style={{ color: "var(--t-faint)" }}>{WEEKDAYS[i]}</div>
          <Cell date={date} api={api} className="w-full h-16 rounded-lg flex flex-col items-center justify-center gap-0.5">
            {(d) => (
              <>
                <span className="text-[11px]" style={{ color: DAY_NUM }}>{dayNum(date)}</span>
                <span className="text-[11.5px] font-semibold tabular-nums" style={{ color: "var(--t-primary)" }}>
                  {d.future ? "" : d.value ? cellAmount(d.value) : "—"}
                </span>
              </>
            )}
          </Cell>
        </div>
      ))}
    </div>
  );
}

function MonthView({ start, end, api }: { start: string; end: string; api: CellApi }) {
  return (
    <div>
      <div className="grid grid-cols-7 gap-1 mb-1">
        {WEEKDAYS.map((w) => (
          <div key={w} className="text-center text-[10.5px]" style={{ color: "var(--t-faint)" }}>{w}</div>
        ))}
      </div>
      <div className="grid grid-cols-7 gap-1">
        {monthGrid(start, end).flat().map((date, i) => (
          <Cell key={date ?? `x${i}`} date={date} api={api}
                className="h-11 md:h-12 rounded-lg flex flex-col items-center justify-center leading-none gap-1 min-w-0">
            {(d) => (
              <>
                <span className="text-[10.5px]" style={{ color: DAY_NUM }}>{dayNum(date as string)}</span>
                {!d.future && d.value ? (
                  <span className="text-[10px] md:text-[11px] font-semibold tabular-nums" style={{ color: "var(--t-primary)" }}>
                    {cellAmount(d.value)}
                  </span>
                ) : null}
              </>
            )}
          </Cell>
        ))}
      </div>
    </div>
  );
}

function QuarterView({ start, end, api }: { start: string; end: string; api: CellApi }) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 sm:gap-4">
      {monthsOf(start, end).map((m) => (
        <div key={m.first} className="min-w-0">
          <div className="text-[11.5px] font-medium mb-1 capitalize" style={{ color: "var(--t-muted)" }}>
            {monthYear(m.first).split(" ")[0]}
          </div>
          <div className="grid grid-cols-7 gap-[3px]">
            {WEEKDAYS.map((w) => (
              <div key={w} className="text-center text-[9.5px]" style={{ color: "var(--t-faint)" }}>{w.slice(0, 1)}</div>
            ))}
            {monthGrid(m.first, m.last).flat().map((date, i) => (
              <Cell key={date ?? `x${i}`} date={date} api={api}
                    className="h-7 sm:h-6 rounded-md flex items-center justify-center min-w-0">
                {() => <span className="text-[10px]" style={{ color: DAY_NUM }}>{dayNum(date as string)}</span>}
              </Cell>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

/** Клетка годовой карты — 12 px (w-3), зазор 2 px. */
const CELL = 12;
const GAP = 2;

function YearView({ start, end, api }: { start: string; end: string; api: CellApi }) {
  const weeks = monthGrid(start, end);
  // Подпись месяца — над неделей, где он начинается.
  const monthAt = weeks.map((w) => {
    const first = w.find((d) => d && dayNum(d) === 1);
    return first ? monthYear(first).split(" ")[0].slice(0, 3) : "";
  });
  return (
    <div className="overflow-x-auto overscroll-x-contain scroll-slim pb-1 -mx-1 px-1">
      <div className="inline-flex gap-1.5">
        <div className="flex flex-col pt-[15px]" style={{ gap: GAP }}>
          {WEEKDAYS.map((w, i) => (
            <div key={w} className="text-[9.5px] leading-none flex items-center" style={{ height: CELL, color: "var(--t-faint)" }}>
              {i % 2 === 0 ? w : ""}
            </div>
          ))}
        </div>
        <div>
          <div className="flex" style={{ gap: GAP, height: 13, marginBottom: 2 }}>
            {weeks.map((_, i) => (
              <div key={i} className="text-[9.5px] leading-none whitespace-nowrap overflow-visible" style={{ width: CELL, color: "var(--t-faint)" }}>
                {monthAt[i]}
              </div>
            ))}
          </div>
          <div className="flex" style={{ gap: GAP }}>
            {weeks.map((w, i) => (
              <div key={i} className="flex flex-col" style={{ gap: GAP }}>
                {w.map((date, k) => (
                  <Cell key={date ?? `x${k}`} date={date} api={api} className="w-3 h-3 rounded-[3px] shrink-0" />
                ))}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

function LegendRow() {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px]" style={{ color: "var(--t-faint)" }}>
      <span className="inline-flex items-center gap-1">
        Меньше
        {[1, 2, 3, 4].map((l) => (
          <span key={l} aria-hidden className="inline-block rounded-[3px]"
                style={{ width: 11, height: 11, background: `color-mix(in srgb, var(--t-primary) ${LEVEL_MIX[l]}%, transparent)` }} />
        ))}
        больше
      </span>
      <span className="inline-flex items-center gap-1">
        <span aria-hidden className="inline-block rounded-[3px]" style={{ width: 11, height: 11, border: "1px solid var(--app-border)" }} />
        без расходов
      </span>
      <span className="inline-flex items-center gap-1">
        <span aria-hidden className="inline-block rounded-[3px]" style={{ width: 11, height: 11, border: "1px dashed var(--app-border)" }} />
        впереди
      </span>
    </div>
  );
}

export function MoneyCalendar({ data, wide = false }: { data: MoneyStats; wide?: boolean }) {
  const drill = useDrill();
  const { period, calendar, calendar_summary: sum } = data;
  const byDate = new Map(calendar.map((d) => [d.date, d]));
  const scale = intensityScale(calendar.map((d) => (d.future ? null : d.value)));
  // Выбор дня — для своего периода: сменили период — выбор сам пропал.
  const periodKey = `${period.kind}:${period.start}`;
  const [sel, setSel] = useState<{ key: string; date: string } | null>(null);
  const selected = sel && sel.key === periodKey ? sel.date : null;
  const api: CellApi = {
    day: (date) => byDate.get(date),
    level: (date) => scale(byDate.get(date)?.value),
    selected,
    pick: (date) => setSel(selected === date ? null : { key: periodKey, date }),
  };
  const selDay = selected ? byDate.get(selected) : undefined;
  const hasPast = calendar.some((d) => !d.future);

  return (
    <Section
      className={wide ? "lg:col-span-2" : PINNED}
      title={
        <TitleWithHint title="Календарь расходов">
          <p>Расходы каждого дня — по настоящей дате операции. Поэтому сумма за период здесь может отличаться от итогов вверху: те считаются по месяцу бюджета.</p>
          <p>Цвет — сколько потрачено в этот день по сравнению с другими днями периода. Будущие дни — пунктиром, в расчёт не входят.</p>
        </TitleWithHint>
      }
    >
      {!hasPast ? (
        <Quiet>Период ещё не начался.</Quiet>
      ) : (
        <>
          {period.kind === "week" && <WeekView dates={calendar.map((d) => d.date)} api={api} />}
          {period.kind === "month" && <MonthView start={period.start} end={period.end} api={api} />}
          {period.kind === "quarter" && <QuarterView start={period.start} end={period.end} api={api} />}
          {period.kind === "year" && <YearView start={period.start} end={period.end} api={api} />}

          <div className="mt-2.5"><LegendRow /></div>

          <div className="mt-3 rounded-xl px-3 py-2 text-[12.5px] min-h-[40px] flex items-center"
               style={{ background: "color-mix(in srgb, var(--t-primary) 4%, transparent)", color: "var(--t-muted)" }}>
            {selected && selDay ? (
              <span className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
                <b style={{ color: "var(--t-primary)" }}>{longDate(selected)}</b>
                <span className="tabular-nums">{formatRub(selDay.value ?? 0)}</span>
                {sum.total > 0 && selDay.value ? (
                  <span className="tabular-nums">· {formatPct((selDay.value / sum.total) * 100, { digits: 1 })} расходов периода</span>
                ) : null}
                {selDay.value ? (
                  <TapText onClick={() => drill({ metric: "day", key: selected })}>Операции дня</TapText>
                ) : <span>· трат не было</span>}
              </span>
            ) : (
              <span style={{ color: "var(--t-faint)" }}>Нажмите на день — покажем сумму и операции</span>
            )}
          </div>

          <div className="mt-auto pt-3 grid grid-cols-2 sm:grid-cols-4 gap-2">
            <Metric label="Без расходов" value={`${sum.no_spend_days}`}
                    sub={plural(sum.no_spend_days, "день", "дня", "дней")} onClick={() => drill({ metric: "no_spend" })} />
            <Metric label="Самый затратный" value={sum.max_day ? formatRub(sum.max_day.amount) : "—"}
                    sub={sum.max_day ? longDate(sum.max_day.date) : undefined}
                    onClick={sum.max_day ? () => drill({ metric: "day", key: sum.max_day!.date }) : undefined} />
            <Metric label="Выше среднего" value={`${sum.above_avg}`}
                    sub={sum.avg !== null ? `в среднем ${formatRub(sum.avg)}` : undefined} />
            <Metric label="Ниже среднего" value={`${sum.below_avg}`} sub={plural(sum.below_avg, "день", "дня", "дней")} />
          </div>
        </>
      )}
    </Section>
  );
}
