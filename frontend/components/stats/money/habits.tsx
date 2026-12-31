"use client";

/** Раздел 4 «Финансовые привычки»: поведение, регулярные платежи, крупнейшие расходы (Д-09 — Д-11). */

import Link from "next/link";
import { Repeat } from "lucide-react";
import { BarsChart, ChartTable, SERIES_MAIN, SERIES_PREV } from "@/components/stats/StatsCharts";
import { Quiet, Section } from "@/components/stats/StatsBlocks";
import type { MoneyStats } from "@/hooks/useStats";
import { bucketTitle, formatPct, formatRub, formatRubShort, longDate, plural } from "@/lib/stats";
import { useDrill } from "./drill";
import { Metric, PINNED, SplitBar, Swatch, TapRow, TitleWithHint } from "./ui";

function was(prev: number | null | undefined, format: (v: number) => string = (v) => formatRub(v)) {
  return prev === null || prev === undefined ? undefined : `было ${format(prev)}`;
}

export function Behaviour({ data }: { data: MoneyStats }) {
  const drill = useDrill();
  const b = data.behaviour;
  const m = data.mandatory;
  const kind = data.period.kind;
  return (
    <Section
      title={
        <TitleWithHint title="Финансовое поведение">
          <p>Дни без расходов — только завершённые дни: сегодняшний и будущие не считаются.</p>
          <p>Медиана — сумма, меньше которой половина расходных операций: её не сдвигает одна крупная трата.</p>
          <p>Дни недели и самый затратный день — по настоящей дате операции, итоги периода — по месяцу бюджета.</p>
          <p>Обязательные — статьи, отмеченные обязательными в «Бюджете».</p>
        </TitleWithHint>
      }
    >
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
        <Metric label="В среднем в день" value={formatRub(b.per_day)} sub={was(b.prev_per_day)} />
        <Metric label="Дней без расходов" value={String(b.no_spend_days)} sub={was(b.prev_no_spend_days, String)}
                onClick={() => drill({ metric: "no_spend" })} />
        <Metric label="Расходных операций" value={String(b.ops_count)} sub={was(b.prev_ops_count, String)}
                onClick={() => drill({ metric: "expense" })} />
        <Metric label="Средняя операция" value={b.avg_op !== null ? formatRub(b.avg_op) : "—"} sub={was(b.prev_avg_op)} />
        <Metric label="Медианная операция" value={b.median_op !== null ? formatRub(b.median_op) : "—"} sub={was(b.prev_median_op)} />
        <Metric
          label="Самый затратный день"
          value={b.max_day ? formatRub(b.max_day.amount) : "—"}
          sub={b.max_day ? `${longDate(b.max_day.date)} · ${formatPct(b.max_day.share, { digits: 0 })}` : undefined}
          onClick={b.max_day ? () => drill({ metric: "day", key: b.max_day!.date }) : undefined}
        />
      </div>

      {kind !== "week" && data.weekdays.some((w) => w.avg > 0) && (
        <div className="mt-4">
          <div className="text-[11.5px] mb-1" style={{ color: "var(--t-faint)" }}>Средние расходы по дням недели</div>
          <BarsChart
            data={data.weekdays.map((w) => ({ label: w.day, value: w.avg }))}
            format={(v) => formatRub(v)}
            axisFormat={formatRubShort}
            valueLabel="В среднем"
            color={SERIES_MAIN}
            height={130}
          />
          <ChartTable head={["День", "В среднем", "Всего"]} rows={data.weekdays.map((w) => [w.day, formatRub(w.avg), formatRub(w.total)])} />
        </div>
      )}

      <div className="mt-4">
        <div className="text-[11.5px] mb-1.5" style={{ color: "var(--t-faint)" }}>Обязательные и остальные расходы</div>
        {m && m.share !== null ? (
          <>
            <SplitBar parts={[
              { key: "mandatory", label: "Обязательные", value: m.amount, color: SERIES_MAIN },
              { key: "other", label: "Остальные", value: m.other_amount, color: SERIES_PREV },
            ]} />
            <div className="mt-1.5 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-[11.5px] tabular-nums" style={{ color: "var(--t-muted)" }}>
              <span className="inline-flex items-center gap-1.5"><Swatch color={SERIES_MAIN} />
                Обязательные {formatPct(m.share, { digits: 0 })} · {formatRub(m.amount)}</span>
              <span className="inline-flex items-center gap-1.5"><Swatch color={SERIES_PREV} />
                Остальные {formatPct(100 - m.share, { digits: 0 })} · {formatRub(m.other_amount)}</span>
            </div>
            {m.prev_share !== null && m.prev_share !== undefined && (
              <p className="mt-1 text-[11px]" style={{ color: "var(--t-faint)" }}>
                В прошлом периоде обязательные — {formatPct(m.prev_share, { digits: 0 })}
              </p>
            )}
          </>
        ) : (
          <p className="text-[12px]" style={{ color: "var(--t-faint)" }}>
            {m ? "Расходов за период нет." : <>Отметьте обязательные статьи в <Link href="/budget" className="underline">Бюджете</Link> — здесь появится их доля.</>}
          </p>
        )}
      </div>
    </Section>
  );
}

export function Regular({ data }: { data: MoneyStats }) {
  const drill = useDrill();
  const r = data.regular;
  const kind = data.period.kind;
  const title = (
    <TitleWithHint title="Регулярные платежи">
      <p>Регулярные — расходы по статьям, отмеченным «регулярный платёж» на странице «Статьи» (вместе с подстатьями).</p>
      <p>План — план этих статей в «Бюджете». Доля — от всех расходов периода.</p>
      <p>Счётчики — по запланированным платежам: проведён (в том числе отмеченный без операции), ожидает, просрочен, пропущен.</p>
      <p>Погашение кредитов — перевод на кредитку, не расход: показан отдельной строкой и в сумму не входит.</p>
    </TitleWithHint>
  );
  if (!r.configured) {
    return (
      <Section title={title}>
        <div className="flex items-start gap-3 py-1">
          <span className="shrink-0 w-8 h-8 rounded-lg inline-flex items-center justify-center"
                style={{ background: "var(--app-accent-weak)", color: "var(--app-accent)" }}>
            <Repeat size={16} aria-hidden />
          </span>
          <p className="text-[12.5px] leading-relaxed" style={{ color: "var(--t-muted)" }}>
            Отметьте статьи регулярными платежами на странице{" "}
            <Link href="/categories" className="underline font-medium" style={{ color: "var(--app-accent)" }}>«Статьи»</Link>
            {" "}— связь, аренду, подписки. Здесь появятся план, факт и счётчики платежей.
          </p>
        </div>
        {r.credit_repayment > 0 && <CreditRepayment data={data} />}
      </Section>
    );
  }
  const c = r.counts;
  return (
    <Section title={title}>
      <div className="grid grid-cols-3 gap-2">
        <Metric label="План" value={r.plan !== null ? formatRub(r.plan) : "—"} sub={r.plan === null ? "нет в бюджете" : undefined} />
        <Metric label="Проведено" value={formatRub(r.fact)} sub={was(r.prev_fact)} onClick={() => drill({ metric: "regular", key: "fact" })} />
        <Metric label="Доля расходов" value={r.share !== null ? formatPct(r.share, { digits: 0 }) : "—"}
                sub={r.change_pct !== null && r.change_pct !== undefined ? `${formatPct(r.change_pct, { sign: true, digits: 0 })} к прошлому` : undefined} />
      </div>

      <div className="mt-3 grid grid-cols-4 gap-1.5">
        {([
          ["done", "Проведено", c.done, c.done_without_op ? `${c.done_without_op} без операции` : undefined],
          ["pending", "Ожидает", c.pending, undefined],
          ["overdue", "Просрочено", c.overdue, r.overdue_amount > 0 ? formatRub(r.overdue_amount) : undefined],
          ["skipped", "Пропущено", c.skipped, undefined],
        ] as const).map(([key, label, n, sub]) => (
          <button
            key={key}
            type="button"
            onClick={() => drill({ metric: "regular", key })}
            disabled={n === 0}
            className="rounded-xl px-1.5 py-2 text-center transition-colors enabled:hover:bg-[var(--app-accent-weak)] disabled:cursor-default"
            style={{ background: "color-mix(in srgb, var(--t-primary) 4%, transparent)" }}
          >
            <div className="text-[16px] font-bold tabular-nums leading-tight"
                 style={{ color: key === "overdue" && n > 0 ? "var(--c-danger-fg)" : n === 0 ? "var(--t-faint)" : "var(--t-primary)" }}>
              {n > 0 ? <span className="underline decoration-dotted underline-offset-[3px] decoration-[1.5px]" style={{ textDecorationColor: "var(--t-faint)" }}>{n}</span> : n}
            </div>
            <div className="text-[10.5px] leading-tight mt-0.5" style={{ color: "var(--t-faint)" }}>{label}</div>
            {sub && <div className="text-[10px] leading-tight mt-0.5" style={{ color: key === "overdue" ? "var(--c-danger-fg)" : "var(--t-faint)" }}>{sub}</div>}
          </button>
        ))}
      </div>

      {r.categories.length > 0 && (
        <div className="mt-4">
          <div className="text-[11.5px] mb-1" style={{ color: "var(--t-faint)" }}>Структура</div>
          <ul className="space-y-0.5">
            {r.categories.map((cat) => (
              <li key={cat.id ?? cat.title}>
                <TapRow onClick={() => drill({ metric: "category", key: cat.id === null ? "none" : String(cat.id), kind: "EXPENSE" })}>
                  <span className="flex items-baseline justify-between gap-2 text-[12.5px]">
                    <span className="truncate" style={{ color: "var(--t-secondary)" }}>
                      {cat.emoji && <span className="mr-1">{cat.emoji}</span>}
                      {cat.title}
                    </span>
                    <span className="shrink-0 tabular-nums">
                      <span className="font-medium" style={{ color: "var(--t-primary)" }}>{formatRub(cat.fact)}</span>
                      {cat.plan !== null && <span style={{ color: "var(--t-faint)" }}> из {formatRub(cat.plan)}</span>}
                    </span>
                  </span>
                </TapRow>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Нагрузка по дням недели или месяца — пара пиков в дни оплаты, это не динамика:
          график — для квартала (по неделям) и года (по месяцам). */}
      {(kind === "quarter" || kind === "year") && r.points.some((p) => (p.value ?? 0) > 0) && (
        <div className="mt-4">
          <div className="text-[11.5px] mb-1" style={{ color: "var(--t-faint)" }}>Регулярная нагрузка по интервалам</div>
          <BarsChart
            data={r.points.map((p) => ({
              label: p.label,
              title: bucketTitle(kind, p.start, p.end),
              value: p.value,
              future: p.value === null,
            }))}
            format={(v) => formatRub(v)}
            axisFormat={formatRubShort}
            valueLabel="Регулярные"
            height={120}
          />
        </div>
      )}

      <CreditRepayment data={data} />
    </Section>
  );
}

function CreditRepayment({ data }: { data: MoneyStats }) {
  const drill = useDrill();
  const r = data.regular;
  if (!r.credit_repayment && !r.prev_credit_repayment) return null;
  return (
    <div className="mt-3 pt-2.5 border-t" style={{ borderColor: "var(--app-border)" }}>
      <TapRow onClick={() => drill({ metric: "regular", key: "credit" })} label="Погашение кредитов: переводы">
        <span className="flex items-baseline justify-between gap-2 text-[12.5px]">
          <span style={{ color: "var(--t-secondary)" }}>Погашение кредитов</span>
          <span className="tabular-nums">
            <span className="font-medium" style={{ color: "var(--t-primary)" }}>{formatRub(r.credit_repayment)}</span>
            <span style={{ color: "var(--t-faint)" }}> · было {formatRub(r.prev_credit_repayment)}</span>
          </span>
        </span>
      </TapRow>
    </div>
  );
}

export function TopExpenses({ data, wide = false }: { data: MoneyStats; wide?: boolean }) {
  const drill = useDrill();
  const top = data.top_expenses;
  const s = data.top_summary;
  return (
    <Section
      className={wide ? "lg:col-span-2" : PINNED}
      title="Крупнейшие расходы"
      hint={top.length ? `${top.length} ${plural(top.length, "операция", "операции", "операций")} с наибольшей суммой` : undefined}
    >
      {!top.length ? (
        <Quiet>Расходов за период нет.</Quiet>
      ) : (
        <div className={wide ? "lg:grid lg:grid-cols-[minmax(0,1fr)_280px] lg:gap-6" : "flex-1 flex flex-col"}>
          <ul className="space-y-0.5">
            {top.map((op) => (
              <li key={op.transaction_id}>
                <TapRow onClick={() => drill({ metric: "op", key: String(op.transaction_id) })} label={`${op.description || op.category}: операция`}>
                  <span className="flex items-center justify-between gap-3">
                    <span className="min-w-0">
                      <span className="block text-[13px] truncate" style={{ color: "var(--t-secondary)" }}>
                        {op.emoji && <span className="mr-1">{op.emoji}</span>}
                        {op.description || op.category}
                      </span>
                      <span className="block text-[11px] truncate" style={{ color: "var(--t-faint)" }}>
                        {longDate(op.date)}{op.description ? ` · ${op.category}` : ""}
                      </span>
                    </span>
                    <span className="shrink-0 text-right">
                      <span className="block text-[13px] font-semibold tabular-nums" style={{ color: "var(--t-primary)" }}>{formatRub(op.amount)}</span>
                      {op.share !== null && op.share !== undefined && (
                        <span className="block text-[11px] tabular-nums" style={{ color: "var(--t-faint)" }}>
                          {formatPct(op.share, { digits: 0 })} расходов
                        </span>
                      )}
                    </span>
                  </span>
                </TapRow>
              </li>
            ))}
          </ul>
          {/* Не в ширину — ряд итогов прижат к низу, на одной линии с итогами календаря. */}
          <div className={`grid grid-cols-3 gap-2 ${wide ? "mt-3 lg:mt-0 lg:grid-cols-1 lg:content-start" : "mt-auto pt-3"}`}>
            <Metric
              label="Вместе"
              value={formatRub(s.total)}
              sub={s.share !== null ? `${formatPct(s.share, { digits: 0 })} расходов` : undefined}
              onClick={() => drill({ metric: "top" })}
            />
            <Metric label="Расходы без них" value={formatRub(s.rest_total)} />
            <Metric label="В день без них" value={formatRub(s.rest_per_day)} />
          </div>
        </div>
      )}
    </Section>
  );
}
