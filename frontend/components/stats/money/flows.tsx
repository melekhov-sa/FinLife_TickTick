"use client";

/** Раздел 2 «Денежные потоки»: доходы и расходы, темп расходов, сбережения (Д-02, Д-03, Д-06). */

import { CHART_GOAL } from "@/components/primitives/charts/chart-tokens";
import { ChartTable, Legend, SERIES_MAIN, SERIES_PREV } from "@/components/stats/StatsCharts";
import { Quiet, Section } from "@/components/stats/StatsBlocks";
import type { MoneyStats } from "@/hooks/useStats";
import { bucketTitle, formatPct, formatPp, formatRub, longDate, pctChange, plural, shortDate } from "@/lib/stats";
import { RATE_FLOOR } from "@/lib/moneyStats";
import { addDaysISO } from "@/lib/utils";
import { AVERAGE, BUDGET, EXPENSE, FlowChart, INCOME, NET, PaceChart, RateChart } from "./charts";
import { useDrill } from "./drill";
import { BOTTOM, Metric, PINNED, SplitBar, TitleWithHint, signedChip, upIsGood } from "./ui";

type Kind = MoneyStats["period"]["kind"];

/** Как называется интервал графика: дни, недели, месяцы. */
function intervals(kind: Kind, n: number): string {
  if (kind === "quarter") return plural(n, "неделя", "недели", "недель");
  if (kind === "year") return plural(n, "месяц", "месяца", "месяцев");
  return plural(n, "день", "дня", "дней");
}

/** Превышение плана больше чем на 10 % — красным (решение В-14). */
const OVERRUN_PCT = 10;

export function IncomeExpense({ data }: { data: MoneyStats }) {
  const drill = useDrill();
  const { period, series, series_summary: sum } = data;
  const points = series.map((s) => ({
    label: s.label,
    title: bucketTitle(period.kind, s.start, s.end),
    income: s.income,
    expense: s.expense,
    net: s.net,
  }));
  const hasAny = series.some((s) => (s.income ?? 0) > 0 || (s.expense ?? 0) > 0);
  return (
    <Section
      className={PINNED}
      title="Доходы и расходы"
      hint={period.kind === "year" ? "По месяцам" : period.kind === "quarter" ? "По неделям" : "По дням"}
    >
      {hasAny ? (
        <>
          <FlowChart
            data={points}
            onPick={(i) => drill({ metric: "bucket", key: `${series[i].start}:${series[i].end}` })}
          />
          <div className="mt-2 flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
            <Legend items={[
              { label: "Доходы", color: INCOME },
              { label: "Расходы", color: EXPENSE },
              { label: "Результат", color: NET, line: true },
            ]} />
          </div>
          <p className="mt-2 text-[12px]" style={{ color: "var(--t-muted)" }}>
            <span style={{ color: sum.surplus ? "var(--c-success-fg)" : undefined }}>
              Профицит — {sum.surplus} {intervals(period.kind, sum.surplus)}
            </span>
            {" · "}
            <span style={{ color: sum.deficit ? "var(--c-danger-fg)" : undefined }}>
              дефицит — {sum.deficit}
            </span>
            {sum.zero > 0 && <> · без движения — {sum.zero}</>}
          </p>
          <div className={BOTTOM}>
            <ChartTable
              head={["Период", "Доходы", "Расходы", "Результат"]}
              rows={series.filter((s) => s.net !== null).map((s) => [
                bucketTitle(period.kind, s.start, s.end), formatRub(s.income ?? 0), formatRub(s.expense ?? 0),
                formatRub(s.net ?? 0, { sign: true }),
              ])}
            />
          </div>
        </>
      ) : (
        <Quiet>Операций за период нет.</Quiet>
      )}
    </Section>
  );
}

export function ExpensePace({ data }: { data: MoneyStats }) {
  const { period, cumulative: c, forecast, totals: t } = data;
  const dayLabel = (i: number) => shortDate(addDaysISO(period.start, i));
  const change = pctChange(t.expense, t.prev_expense);
  const hasBudget = !!c.budget && c.budget.some((v) => v !== null);
  // Прошлый период без расходов (до начала учёта) — линия на нуле ничего не говорит.
  const hasPrev = c.previous.some((v) => v > 0);
  const overrun = data.budget_fact !== null && data.budget_plan_to_date
    ? pctChange(data.budget_fact, data.budget_plan_to_date)
    : null;
  const legend = [
    { label: "Этот период", color: SERIES_MAIN, line: true },
    ...(hasPrev ? [{ label: "Прошлый", color: SERIES_PREV, line: true }] : []),
    ...(c.average ? [{ label: "Средний темп", color: AVERAGE, dotted: true }] : []),
    ...(hasBudget ? [{ label: "План бюджета", color: BUDGET, dashed: true }] : []),
  ];
  const n = Math.max(c.current.length, c.previous.length, c.average?.length ?? 0);
  return (
    <Section
      className={PINNED}
      title={
        <TitleWithHint title="Темп расходов">
          <p>Расходы нарастающим итогом с первого дня периода: этот период, прошлый и средний темп.</p>
          <p>Средний темп — по трём последним завершённым периодам, где были операции (ищем до 12 периодов назад).</p>
          <p>План бюджета — план всех статей расходов, кроме погашения кредитов, разложенный по дням месяца поровну. Это ориентир, а не расписание платежей. Если плана за месяц нет, линия прерывается.</p>
          <p>Прогноз появляется с третьего дня: текущий темп, продолженный до конца периода.</p>
        </TitleWithHint>
      }
      hint={`Накопленные расходы: ${period.label.toLowerCase()}`}
    >
      {c.current.length || c.previous.length ? (
        <>
          <PaceChart current={c.current} previous={hasPrev ? c.previous : []} average={c.average}
                     budget={hasBudget ? c.budget : null} dayLabel={dayLabel} />
          <div className="mt-2"><Legend items={legend} /></div>
          {hasBudget && c.budget_months < c.budget_months_total && (
            <p className="mt-1.5 text-[11.5px]" style={{ color: "var(--t-faint)" }}>
              План есть за {c.budget_months} из {c.budget_months_total} {plural(c.budget_months_total, "месяца", "месяцев", "месяцев")}
            </p>
          )}
          <div className="mt-2 space-y-1 text-[12px]" style={{ color: "var(--t-muted)" }}>
            {change !== null && (
              <p>{formatPct(change, { sign: true, digits: 0 })} к тому же дню прошлого периода</p>
            )}
            {overrun !== null && data.budget_fact !== null && data.budget_plan_to_date !== null && (
              <p style={{ color: overrun > OVERRUN_PCT ? "var(--c-danger-fg)" : undefined }}>
                Потрачено {formatRub(data.budget_fact)} при плане {formatRub(data.budget_plan_to_date)} на эти дни
                {" "}({formatPct(overrun, { sign: true, digits: 0 })})
              </p>
            )}
            {forecast && (
              <p>
                При таком темпе к концу периода — около{" "}
                <b style={{ color: "var(--t-primary)" }}>{formatRub(forecast.expense)}</b>
                {forecast.vs_avg_pct !== null && <> · {formatPct(forecast.vs_avg_pct, { sign: true, digits: 0 })} к среднему</>}
                {forecast.vs_budget_pct !== null && forecast.vs_budget_pct !== undefined && (
                  <span style={{ color: forecast.vs_budget_pct > OVERRUN_PCT ? "var(--c-danger-fg)" : undefined }}>
                    {" "}· {formatPct(forecast.vs_budget_pct, { sign: true, digits: 0 })} к плану
                  </span>
                )}
              </p>
            )}
          </div>
          <div className={BOTTOM}>
            <ChartTable
              head={["День", "Этот период", "Прошлый", "Средний", "План"]}
              rows={Array.from({ length: n }, (_, i) => [
                dayLabel(i),
                c.current[i] !== undefined ? formatRub(c.current[i]) : "—",
                c.previous[i] !== undefined ? formatRub(c.previous[i]) : "—",
                c.average?.[i] !== undefined ? formatRub(c.average[i]) : "—",
                c.budget?.[i] !== undefined && c.budget[i] !== null ? formatRub(c.budget[i] as number) : "—",
              ])}
            />
          </div>
        </>
      ) : (
        <Quiet>Расходов пока нет.</Quiet>
      )}
    </Section>
  );
}

export function Savings({ data }: { data: MoneyStats }) {
  const s = data.savings;
  const { period, totals: t } = data;
  const deficit = s.is_deficit;
  // Неделя и месяц — нарастающим итогом (решение В-11), квартал и год — по интервалам.
  const cumulativeRate = period.kind === "week" || period.kind === "month";
  const ratePoints = s.points.map((p) => ({
    label: p.label,
    title: cumulativeRate
      ? `с ${longDate(period.start)} по ${longDate(p.end)}`
      : bucketTitle(period.kind, p.start, p.end),
    rate: p.rate,
  }));
  const hasRate = ratePoints.some((p) => p.rate !== null);
  const offScale = ratePoints.some((p) => p.rate !== null && p.rate < RATE_FLOOR);
  const rateChange = s.rate !== null && s.prev_rate !== null ? s.rate - s.prev_rate : null;
  return (
    <Section
      className="lg:col-span-2"
      title={
        <TitleWithHint title="Сбережения">
          <p>Сбережения = доходы − расходы за период. Доля = сбережения ÷ доходы × 100 %.</p>
          <p>Это не пополнения накопительных кошельков, а то, что из заработанного не потрачено. Без доходов долю не считаем; расходы больше доходов — дефицит.</p>
          <p>Для недели и месяца график нарастающий: доля с начала периода на каждый день. Для квартала и года — доля каждого интервала.</p>
        </TitleWithHint>
      }
      aside={signedChip(s.change, upIsGood(s.change))}
    >
      <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] gap-4 lg:gap-6">
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-2">
            <Metric
              label={deficit ? "Дефицит" : "Сбережения"}
              value={
                <span style={{ color: deficit ? "var(--c-danger-fg)" : s.amount > 0 ? "var(--c-success-fg)" : undefined }}>
                  {formatRub(s.amount, { sign: true })}
                </span>
              }
              sub={`было ${formatRub(s.prev_amount, { sign: true })}`}
            />
            <Metric
              label="Доля от доходов"
              value={s.rate !== null ? formatPct(s.rate, { digits: 0 }) : "—"}
              sub={s.rate === null ? "доходов нет" : rateChange !== null ? (
                <span style={{ color: rateChange > 0 ? "var(--c-success-fg)" : rateChange < 0 ? "var(--c-danger-fg)" : undefined }}>
                  {formatPp(rateChange)} к прошлому
                </span>
              ) : s.prev_rate === null ? "в прошлом доходов не было" : undefined}
            />
          </div>
          {t.income > 0 && (
            <div>
              <SplitBar parts={[
                { key: "spent", label: "Потрачено", value: Math.min(t.expense, t.income), color: SERIES_PREV },
                { key: "saved", label: "Отложено", value: Math.max(0, s.amount), color: SERIES_MAIN },
              ]} />
              <div className="mt-1.5 flex items-center justify-between gap-2 text-[11.5px] tabular-nums" style={{ color: "var(--t-muted)" }}>
                <span>Потрачено {s.spent_share !== null ? formatPct(Math.min(s.spent_share, 999), { digits: 0 }) : "—"}</span>
                <span>
                  {deficit
                    ? <span style={{ color: "var(--c-danger-fg)" }}>Расходы больше доходов на {formatRub(-s.amount)}</span>
                    : <>Отложено {s.rate !== null ? formatPct(s.rate, { digits: 0 }) : "—"}</>}
                </span>
              </div>
            </div>
          )}
          {t.income === 0 && t.expense > 0 && (
            <p className="text-[12px]" style={{ color: "var(--c-danger-fg)" }}>Доходов за период нет — расходы {formatRub(t.expense)}.</p>
          )}
        </div>
        <div className="min-w-0">
          {hasRate ? (
            <>
              <div className="text-[11.5px] mb-1" style={{ color: "var(--t-faint)" }}>
                {cumulativeRate ? "Доля сбережений с начала периода" : "Доля сбережений по интервалам"}
              </div>
              <RateChart data={ratePoints} mode={cumulativeRate ? "line" : "bars"} />
              {!cumulativeRate && ratePoints.some((p) => p.rate !== null && p.rate < 0) && (
                <div className="mt-1.5"><Legend items={[
                  { label: "Сбережения", color: SERIES_MAIN },
                  { label: "Дефицит", color: CHART_GOAL.below },
                ]} /></div>
              )}
              {offScale && (
                <p className="mt-1.5 text-[11.5px] flex items-start gap-1.5" style={{ color: "var(--t-faint)" }}>
                  <svg aria-hidden width="10" height="9" viewBox="0 0 10 9" className="shrink-0 mt-[3px]">
                    <path d="M0,0 L10,0 L5,8 Z" fill={CHART_GOAL.below} />
                  </svg>
                  <span>
                    Ниже {formatPct(RATE_FLOOR, { digits: 0 })} — за краем шкалы: расходы больше доходов вдвое и сильнее
                    {cumulativeRate ? " (обычно в первые дни, пока доходов мало)" : ""}. Точное значение — в подсказке.
                  </span>
                </p>
              )}
              <ChartTable
                head={["Интервал", "Доля сбережений"]}
                rows={ratePoints.filter((p) => p.rate !== null).map((p) => [p.title, formatPct(p.rate as number, { digits: 0 })])}
              />
            </>
          ) : (
            <Quiet>Доходов пока нет — долю сбережений не считаем.</Quiet>
          )}
        </div>
      </div>
    </Section>
  );
}
