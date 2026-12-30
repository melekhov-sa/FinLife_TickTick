"use client";

import { Heatmap } from "@/components/primitives/Heatmap";
import type { MoneyCategory, MoneyStats } from "@/hooks/useStats";
import {
  bucketTitle, changeTone, formatPct, formatRub, formatRubShort, heatmapWeeks, longDate,
  parseISODate, pctChange, shortDate,
} from "@/lib/stats";
import {
  BarsChart, CapitalChart, ChartTable, CompareLines, Legend, RankedBars,
  SERIES_MAIN, SERIES_PREV,
} from "./StatsCharts";
import { changeChip, DeltaChip, InsightsCard, Quiet, Section, StatTile, toneColor } from "./StatsBlocks";


const EXPENSE = "var(--color-expense)";
const INCOME = "var(--color-income)";
const TOP_CATEGORIES = 8;

function pctText(p: number) {
  return formatPct(p, { sign: true, digits: 0 });
}

function categoryRows(list: MoneyCategory[], goodWhen: "up" | "down", limit: number) {
  // В прошлом периоде статей не было вовсе — сравнивать не с чем, показываем долю.
  const comparable = list.some((c) => c.prev_amount > 0);
  const shown = list.filter((c) => c.amount > 0).slice(0, limit);
  const rest = list.filter((c) => c.amount > 0).slice(limit);
  const rows = shown.map((c) => {
    const tone = changeTone(c.change_pct, goodWhen, 5);
    return {
      key: c.id ?? c.title,
      label: c.title,
      emoji: c.emoji,
      value: c.amount,
      valueLabel: formatRub(c.amount),
      note: comparable ? (
        <span style={{ color: toneColor(tone) }}>
          {c.prev_amount ? formatPct(c.change_pct ?? 0, { sign: true, digits: 0 }) : "новое"}
        </span>
      ) : (
        <span style={{ color: "var(--t-faint)" }}>{formatPct(c.share, { digits: 0 })}</span>
      ),
    };
  });
  if (rest.length) {
    const sum = rest.reduce((a, c) => a + c.amount, 0);
    rows.push({
      key: "rest",
      label: `Остальное (${rest.length})`,
      emoji: null,
      value: sum,
      valueLabel: formatRub(sum),
      note: <span style={{ color: "var(--t-faint)" }}>{formatPct(rest.reduce((a, c) => a + c.share, 0), { digits: 0 })}</span>,
    });
  }
  return rows;
}

export function MoneyTab({ data }: { data: MoneyStats }) {
  const { totals: t, period } = data;
  const empty = t.income === 0 && t.expense === 0;

  const capital = data.capital;
  const capChange = capital.change;

  const series = data.series.map((s) => ({
    label: s.label,
    title: bucketTitle(period.kind, s.start, s.end),
    value: s.expense,
    line: period.kind === "month" ? undefined : s.income,
    future: s.expense === null,
  }));

  const expenseChange = pctChange(t.expense, t.prev_expense);

  return (
    <div className="space-y-3 md:space-y-4">
      <InsightsCard items={data.insights} empty="За этот период операций пока нет." />

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 md:gap-4">
        <StatTile
          label="Доходы"
          value={formatRub(t.income)}
          delta={changeChip(t.income, t.prev_income, "up", pctText)}
          foot={t.avg_income !== null ? `в среднем ${formatRub(t.avg_income)}` : undefined}
        />
        <StatTile
          label="Расходы"
          value={formatRub(t.expense)}
          delta={changeChip(t.expense, t.prev_expense, "down", pctText)}
          foot={t.avg_expense !== null ? `в среднем ${formatRub(t.avg_expense)}` : undefined}
        />
        <StatTile
          label="Отложено"
          value={<span style={{ color: t.net < 0 ? "var(--c-danger-fg)" : undefined }}>{formatRub(t.net, { sign: true })}</span>}
          delta={
            t.savings_rate !== null ? (
              <DeltaChip
                text={`${formatPct(t.savings_rate, { digits: 0 })} дохода`}
                tone={t.savings_rate >= 10 ? "good" : t.savings_rate < 0 ? "bad" : "neutral"}
                direction={t.savings_rate >= 0 ? "up" : "down"}
              />
            ) : undefined
          }
          foot={t.prev_savings_rate !== null ? `было ${formatPct(t.prev_savings_rate, { digits: 0 })}` : undefined}
        />
        <StatTile
          label="Капитал за период"
          value={
            capChange !== null ? (
              <span style={{ color: capChange < 0 ? "var(--c-danger-fg)" : capChange > 0 ? "var(--c-success-fg)" : undefined }}>
                {formatRub(capChange, { sign: true })}
              </span>
            ) : "—"
          }
          foot={capital.end !== null ? `сейчас ${formatRub(capital.end)}` : undefined}
        />
      </div>

      {empty ? null : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 md:gap-4">
          <Section
            title="Темп трат"
            hint={`Накопленные расходы: ${period.label.toLowerCase()} против прошлого`}
          >
            <CompareLines
              current={data.cumulative.current}
              previous={data.cumulative.previous}
              dayLabel={(i) => `${i + 1}`}
              format={formatRubShort}
              currentLabel="Этот период"
              previousLabel="Прошлый"
            />
            <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
              <Legend items={[{ label: "Этот период", color: SERIES_MAIN }, { label: "Прошлый", color: SERIES_PREV }]} />
              {expenseChange !== null && (
                <span className="text-[11.5px]" style={{ color: toneColor(changeTone(expenseChange, "down", 3)) }}>
                  {formatPct(expenseChange, { sign: true, digits: 0 })} к тому же дню
                </span>
              )}
            </div>
            {data.forecast && (
              <p className="mt-2 text-[12px]" style={{ color: "var(--t-muted)" }}>
                При таком темпе к концу периода — около{" "}
                <b style={{ color: "var(--t-primary)" }}>{formatRub(data.forecast.expense)}</b>
                {data.forecast.vs_avg_pct !== null && (
                  <span style={{ color: toneColor(changeTone(data.forecast.vs_avg_pct, "down", 5)) }}>
                    {" "}({formatPct(data.forecast.vs_avg_pct, { sign: true, digits: 0 })} к среднему)
                  </span>
                )}
              </p>
            )}
            <ChartTable
              head={["День", "Этот период", "Прошлый"]}
              rows={Array.from({ length: Math.max(data.cumulative.current.length, data.cumulative.previous.length) }, (_, i) => [
                i + 1,
                data.cumulative.current[i] !== undefined ? formatRub(data.cumulative.current[i]) : "—",
                data.cumulative.previous[i] !== undefined ? formatRub(data.cumulative.previous[i]) : "—",
              ])}
            />
          </Section>

          <Section
            title={period.kind === "month" ? "Расходы по дням" : "Доходы и расходы"}
            hint={period.kind === "year" ? "По месяцам" : period.kind === "quarter" ? "По неделям" : undefined}
          >
            <BarsChart
              data={series}
              format={(v) => formatRub(v)}
              axisFormat={formatRubShort}
              valueLabel="Расходы"
              lineLabel="Доходы"
              color={EXPENSE}
              lineColor={INCOME}
            />
            {period.kind !== "month" && (
              <div className="mt-2">
                <Legend items={[{ label: "Расходы", color: EXPENSE }, { label: "Доходы", color: INCOME, line: true }]} />
              </div>
            )}
            <ChartTable
              head={["Период", "Доходы", "Расходы"]}
              rows={data.series.filter((s) => s.expense !== null).map((s) => [
                bucketTitle(period.kind, s.start, s.end), formatRub(s.income ?? 0), formatRub(s.expense ?? 0),
              ])}
            />
          </Section>
        </div>
      )}

      {capital.points.length >= 2 && (
        <Section
          title="Чистый капитал"
          hint="Активы минус долги на конец каждого дня — та же цифра, что на главной"
          aside={
            capChange !== null ? (
              <DeltaChip
                text={formatRub(capChange, { sign: true })}
                tone={capChange > 0 ? "good" : capChange < 0 ? "bad" : "neutral"}
                direction={capChange > 0 ? "up" : capChange < 0 ? "down" : "flat"}
              />
            ) : undefined
          }
        >
          <CapitalChart
            points={capital.points}
            format={(v) => formatRub(v)}
            axisFormat={formatRubShort}
            dateLabel={(iso) => (period.kind === "year" || period.kind === "quarter" ? shortDate(iso) : longDate(iso))}
          />
          <ChartTable head={["Дата", "Капитал"]} rows={capital.points.map((p) => [longDate(p.date), formatRub(p.value)])} />
        </Section>
      )}

      {!empty && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 md:gap-4">
          <Section
            title="Куда уходят деньги"
            hint={data.categories.some((c) => c.prev_amount > 0)
              ? "Статьи расходов и изменение к прошлому периоду"
              : "Статьи расходов и их доля — в прошлом периоде трат не было"}
          >
            {data.categories.some((c) => c.amount > 0) ? (
              <RankedBars rows={categoryRows(data.categories, "down", TOP_CATEGORIES)} color={EXPENSE} />
            ) : (
              <Quiet>Расходов за период нет.</Quiet>
            )}
          </Section>

          <div className="space-y-3 md:space-y-4">
            <Section title="Откуда приходят">
              {data.income_sources.some((c) => c.amount > 0) ? (
                <RankedBars rows={categoryRows(data.income_sources, "up", 5)} color={INCOME} />
              ) : (
                <Quiet>Доходов за период нет.</Quiet>
              )}
            </Section>

            <Section title="Как вы тратите">
              <dl className="grid grid-cols-3 gap-2 text-center">
                <Fact label="В среднем в день" value={formatRub(t.per_day_expense)} />
                <Fact label="Дней без трат" value={String(t.no_spend_days)} />
                <Fact
                  label="Обязательные"
                  value={data.mandatory?.share != null ? formatPct(data.mandatory.share, { digits: 0 }) : "—"}
                  hint={data.mandatory ? undefined : "отметьте статьи в бюджете"}
                />
              </dl>
              {period.kind !== "week" && (
                <div className="mt-3">
                  <div className="text-[11.5px] mb-1" style={{ color: "var(--t-faint)" }}>Средние траты по дням недели</div>
                  <BarsChart
                    data={data.weekdays.map((w) => ({ label: w.day, value: w.avg }))}
                    format={(v) => formatRub(v)}
                    axisFormat={formatRubShort}
                    valueLabel="В среднем"
                    color={SERIES_MAIN}
                    height={130}
                  />
                </div>
              )}
            </Section>
          </div>
        </div>
      )}

      {data.top_expenses.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 md:gap-4">
          <Section title="Крупнейшие траты">
            <ul className="divide-y" style={{ borderColor: "var(--app-border)" }}>
              {data.top_expenses.map((op) => (
                <li key={op.transaction_id} className="flex items-center justify-between gap-3 py-2 first:pt-0 last:pb-0"
                    style={{ borderColor: "var(--app-border)" }}>
                  <div className="min-w-0">
                    <div className="text-[13px] truncate" style={{ color: "var(--t-secondary)" }}>
                      {op.emoji && <span className="mr-1">{op.emoji}</span>}
                      {op.description || op.category}
                    </div>
                    <div className="text-[11px]" style={{ color: "var(--t-faint)" }}>
                      {longDate(op.date)}{op.description ? ` · ${op.category}` : ""}
                    </div>
                  </div>
                  <span className="shrink-0 text-[13px] font-semibold tabular-nums" style={{ color: "var(--t-primary)" }}>
                    {formatRub(op.amount)}
                  </span>
                </li>
              ))}
            </ul>
          </Section>

          {period.kind !== "week" && (
            <Section title="Календарь трат" hint="Чем темнее день, тем больше потрачено">
              <div className="overflow-x-auto">
                <Heatmap
                  cells={data.calendar.filter((c) => !c.future).map((c) => ({ date: c.date, value: c.value ?? 0 }))}
                  weeks={heatmapWeeks(period.start, period.end)}
                  endDate={parseISODate(period.end)}
                  showLegend={false}
                  formatTooltip={(c) => `${longDate(c.date)}: ${formatRub(c.value)}`}
                />
              </div>
            </Section>
          )}
        </div>
      )}

      <p className="text-[11px] px-1" style={{ color: "var(--t-faint)" }}>
        Деньги считаются по бюджетному месяцу операции, переводы между своими кошельками — не доход и не расход.
      </p>
    </div>
  );
}

function Fact({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-xl py-2 px-1" style={{ background: "var(--app-bg)" }}>
      <dd className="text-[15px] font-bold tabular-nums" style={{ color: "var(--t-primary)" }}>{value}</dd>
      <dt className="text-[10.5px] leading-tight mt-0.5" style={{ color: "var(--t-faint)" }}>
        {label}
        {hint && <span className="block opacity-80">{hint}</span>}
      </dt>
    </div>
  );
}
