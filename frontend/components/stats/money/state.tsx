"use client";

/** Раздел 1 «Финансовое состояние»: капитал, его структура, кредитный долг (Д-04, Д-05). */

import { CHART_PALETTE } from "@/components/primitives/charts/chart-tokens";
import { CapitalChart, ChartTable, Legend, SERIES_PREV } from "@/components/stats/StatsCharts";
import { Quiet, Section } from "@/components/stats/StatsBlocks";
import type { MoneyStats } from "@/hooks/useStats";
import { foldSeries } from "@/lib/moneyStats";
import { formatPct, formatRub, formatRubShort, longDate, shortDate } from "@/lib/stats";
import { StackedAreaChart } from "./charts";
import { useDrill } from "./drill";
import {
  BOTTOM, Metric, PINNED, SplitBar, Swatch, TapRow, TitleWithHint, downIsGood, signedChip, upIsGood,
} from "./ui";

type Structure = NonNullable<MoneyStats["structure"]>;
type StructureKey = Structure["assets"][number]["key"];

/**
 * Цвет строки структуры — за самой строкой, а не за её местом по сумме:
 * «Накопительные» одного цвета в любом месяце. Соседние сегменты полосы —
 * соседние слоты палитры (проверено валидатором dataviz: соседние пары
 * различимы и при дальтонизме). Обязательства — слоты 3–4, чтобы долг по
 * карте не был цвета обычных кошельков.
 */
const STRUCTURE_COLOR: Record<StructureKey, string> = {
  regular: CHART_PALETTE[0],
  savings: CHART_PALETTE[1],
  collection: CHART_PALETTE[2],
  lent: CHART_PALETTE[3],
  credit_overpay: CHART_PALETTE[4],
  credit: CHART_PALETTE[3],
  borrowed: CHART_PALETTE[4],
};

function startHint(start: string | null | undefined) {
  return start ? `Учёт идёт с ${longDate(start)} — с первой операции или первого кошелька.` : null;
}

export function CapitalDynamics({ data }: { data: MoneyStats }) {
  const c = data.capital;
  const kind = data.period.kind;
  return (
    <Section
      title={
        <TitleWithHint title="Динамика чистого капитала">
          <p>Чистый капитал = активы − обязательства на конец каждого дня. Сегодняшняя цифра — та же, что на главной.</p>
          <p>Прошлые дни пересчитаны по операциям: архивные кошельки учитываются до дня архивации, коллекция — по истории оценок, долги — по дате и погашениям.</p>
          {startHint(data.accounting_start) && <p>{startHint(data.accounting_start)}</p>}
        </TitleWithHint>
      }
      hint={c.start !== null && c.end !== null ? `${formatRub(c.start)} → ${formatRub(c.end)}` : undefined}
      aside={signedChip(c.change, upIsGood(c.change))}
    >
      {c.points.length >= 2 ? (
        <>
          <CapitalChart
            points={c.points}
            format={(v) => formatRub(v)}
            axisFormat={formatRubShort}
            dateLabel={(iso) => (kind === "year" || kind === "quarter" ? shortDate(iso) : longDate(iso))}
            extremes
          />
          <ChartTable head={["Дата", "Капитал"]} rows={c.points.map((p) => [longDate(p.date), formatRub(p.value)])} />
        </>
      ) : (
        <Quiet>
          {data.accounting_start
            ? `Учёт начинается с ${longDate(data.accounting_start)} — за этот период истории нет.`
            : "Пока нет ни кошельков, ни операций."}
        </Quiet>
      )}
    </Section>
  );
}

function StructureGroup({
  title,
  total,
  items,
  onPick,
}: {
  title: string;
  total: number;
  items: Structure["assets"];
  onPick: (key: StructureKey) => void;
}) {
  return (
    <div>
      <div className="flex items-baseline justify-between gap-2 mb-1.5">
        <span className="text-[12px] font-medium" style={{ color: "var(--t-muted)" }}>{title}</span>
        <span className="text-[13px] font-semibold tabular-nums" style={{ color: "var(--t-primary)" }}>{formatRub(total)}</span>
      </div>
      {total > 0 ? (
        <SplitBar parts={items.map((it) => ({ key: it.key, label: it.title, value: it.amount, color: STRUCTURE_COLOR[it.key] }))} />
      ) : (
        <div className="h-2.5 rounded-full" style={{ background: "var(--app-border)" }} />
      )}
      <ul className="mt-2 space-y-0.5">
        {items.map((it) => (
          <li key={it.key}>
            <TapRow onClick={() => onPick(it.key)} label={`${it.title}: расшифровка`}>
              <span className="flex items-center gap-2 text-[12.5px]">
                {/* Нулевой строки на полосе нет — и цветной метки у неё нет. */}
                <Swatch color={it.amount > 0 ? STRUCTURE_COLOR[it.key] : null} />
                <span className="truncate flex-1" style={{ color: it.amount > 0 ? "var(--t-secondary)" : "var(--t-faint)" }}>{it.title}</span>
                <span className="tabular-nums w-10 text-right" style={{ color: "var(--t-faint)" }}>
                  {it.share !== null ? formatPct(it.share, { digits: 0 }) : ""}
                </span>
                <span className="tabular-nums font-medium min-w-[84px] text-right" style={{ color: "var(--t-primary)" }}>
                  {formatRub(it.amount)}
                </span>
              </span>
            </TapRow>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function CapitalStructure({ data }: { data: MoneyStats }) {
  const drill = useDrill();
  const st = data.structure;
  return (
    <Section
      title={
        <TitleWithHint title="Структура капитала">
          <p>Из чего сложен чистый капитал на конец периода: активы минус обязательства. Доля — внутри своей группы.</p>
          <p>Кредитки считаются по каждой карте: минус на карте — долг, плюс (переплата) — актив. Так долг не учитывается дважды.</p>
          <p>Коллекция — по последней оценке на эту дату. Долги — то, что осталось вернуть.</p>
        </TitleWithHint>
      }
      hint={st ? `На ${longDate(st.date)}` : undefined}
    >
      {!st ? (
        <Quiet>{startHint(data.accounting_start) ?? "Пока нет ни кошельков, ни операций."}</Quiet>
      ) : (
        <div className="space-y-4">
          <div className="grid grid-cols-3 gap-2">
            <Metric label="Активы" value={formatRub(st.assets_total)} />
            <Metric label="Обязательства" value={formatRub(st.liabilities_total)} />
            <Metric
              label="Чистый капитал"
              value={<span style={{ color: st.net < 0 ? "var(--c-danger-fg)" : undefined }}>{formatRub(st.net)}</span>}
              onClick={() => drill({ metric: "capital" })}
            />
          </div>
          <StructureGroup title="Активы" total={st.assets_total} items={st.assets}
                          onPick={(key) => drill({ metric: "structure", key })} />
          <StructureGroup title="Обязательства" total={st.liabilities_total} items={st.liabilities}
                          onPick={(key) => drill({ metric: "structure", key })} />
        </div>
      )}
    </Section>
  );
}

const MAX_CARDS = 6;

export function CreditDynamics({ data }: { data: MoneyStats }) {
  const drill = useDrill();
  const cr = data.credit;
  if (!cr) {
    return (
      <Section title="Динамика кредитного долга">
        <Quiet>{startHint(data.accounting_start) ?? "Пока нет ни кошельков, ни операций."}</Quiet>
      </Section>
    );
  }
  const fold = foldSeries(cr.wallets.map((w) => w.title), cr.points.map((p) => p.values), MAX_CARDS);
  const colors = fold.titles.map((_, i) => (fold.folded && i === fold.titles.length - 1 ? SERIES_PREV : CHART_PALETTE[i]));
  const hasDebt = cr.points.some((p) => p.total > 0);
  return (
    <Section
      className={PINNED}
      title={
        <TitleWithHint title="Динамика кредитного долга">
          <p>Долг по кредитным картам на конец каждого дня, по каждой карте отдельно. Переплата по карте — не долг, она в активах.</p>
          <p>Снижение долга — не сумма платежей: на остаток влияют и новые покупки по карте. Проценты и основной долг отдельно не считаются.</p>
          <p>Архивные карты учитываются до дня архивации.</p>
        </TitleWithHint>
      }
      aside={signedChip(cr.change, downIsGood(cr.change))}
    >
      <div className="grid grid-cols-3 gap-2 mb-3">
        <Metric label="На начало" value={cr.start !== null ? formatRub(cr.start) : "—"} />
        <Metric label="На конец" value={formatRub(cr.end)} onClick={() => drill({ metric: "credit" })} />
        <Metric
          label="Изменение"
          value={
            cr.change !== null ? (
              <span style={{ color: cr.change < 0 ? "var(--c-success-fg)" : cr.change > 0 ? "var(--c-danger-fg)" : undefined }}>
                {formatRub(cr.change, { sign: true })}
              </span>
            ) : "—"
          }
          sub={cr.change_pct !== null && cr.change_pct !== undefined ? formatPct(cr.change_pct, { sign: true, digits: 0 }) : undefined}
        />
      </div>

      {hasDebt && cr.points.length >= 2 ? (
        <>
          <StackedAreaChart
            dates={cr.points.map((p) => p.date)}
            titles={fold.titles}
            colors={colors}
            values={fold.values}
            dateLabel={shortDate}
          />
          {fold.titles.length > 1 && (
            <div className="mt-2">
              <Legend items={fold.titles.map((t, i) => ({ label: t, color: colors[i] }))} />
            </div>
          )}
        </>
      ) : (
        <Quiet>{cr.end === 0 ? "Долга по кредитным картам нет: 0 ₽." : "Мало точек для графика."}</Quiet>
      )}

      {cr.wallets.length > 0 && (
        <ul className="mt-3 space-y-0.5">
          {cr.wallets.map((w) => {
            const i = fold.titles.indexOf(w.title);
            return (
              <li key={w.wallet_id}>
                <TapRow onClick={() => drill({ metric: "credit", key: String(w.wallet_id) })} label={`${w.title}: операции`}>
                  <span className="flex items-center gap-2 text-[12.5px]">
                    <Swatch color={i >= 0 ? colors[i] : SERIES_PREV} />
                    <span className="truncate flex-1" style={{ color: "var(--t-secondary)" }}>
                      {w.title}
                      {w.is_archived && <span style={{ color: "var(--t-faint)" }}> · в архиве</span>}
                    </span>
                    {w.start !== null && (
                      <span className="tabular-nums" style={{ color: "var(--t-faint)" }}>{formatRub(w.start)} →</span>
                    )}
                    <span className="tabular-nums font-medium min-w-[76px] text-right" style={{ color: "var(--t-primary)" }}>
                      {formatRub(w.end)}
                    </span>
                  </span>
                </TapRow>
              </li>
            );
          })}
        </ul>
      )}
      {hasDebt && (
        <div className={BOTTOM}>
          <ChartTable
            head={["Дата", "Всего", ...fold.titles]}
            rows={cr.points.map((p, k) => [longDate(p.date), formatRub(p.total), ...fold.values[k].map((v) => formatRub(v))])}
          />
        </div>
      )}
    </Section>
  );
}
