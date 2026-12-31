"use client";

/**
 * Вкладка «Деньги» раздела «Статистика».
 *
 * Порядок — Д-14 (docs/statistics/finance.md): четыре плитки, затем пять
 * тематических разделов — состояние, потоки, источники и направления,
 * привычки, наблюдения. На компьютере — сетка в две колонки, на телефоне —
 * одна колонка (кроме плиток: они 2×2). Нажимаемые показатели открывают
 * расшифровку (money/drill.tsx).
 */

import type { MoneyStats } from "@/hooks/useStats";
import { formatPct, formatRub, pctChange, plural } from "@/lib/stats";
import { changeChip, DeltaChip, InsightsCard } from "./StatsBlocks";
import { MoneyCalendar } from "./money/calendar";
import { ExpenseCategories, IncomeSources } from "./money/categories";
import { DrillProvider, useDrill } from "./money/drill";
import { ExpensePace, IncomeExpense, Savings } from "./money/flows";
import { Behaviour, Regular, TopExpenses } from "./money/habits";
import { CapitalDynamics, CapitalStructure, CreditDynamics } from "./money/state";
import { Group, TapTile, downIsGood, signedChip, upIsGood } from "./money/ui";

// Карточки в ряду одной высоты; низ карточки (числа, итоги) прижат к краю —
// у соседей он на одной линии (PINNED в money/ui.tsx).
const GRID = "grid grid-cols-1 lg:grid-cols-2 gap-3 md:gap-4";

function pctText(p: number) {
  return formatPct(p, { sign: true, digits: 0 });
}

function avgFoot(avg: number | null, n: number) {
  if (avg === null) return undefined;
  // Средних меньше трёх периодов — честно говорим, по скольким (СТ-03).
  return n < 3
    ? `в среднем ${formatRub(avg)} за ${n} ${plural(n, "период", "периода", "периодов")}`
    : `в среднем ${formatRub(avg)}`;
}

function Tiles({ data }: { data: MoneyStats }) {
  const drill = useDrill();
  const { totals: t, capital: c, credit: cr, period } = data;
  const expensePct = pctChange(t.expense, t.prev_expense);
  const onDate = period.is_current ? "сейчас" : "на конец периода";
  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 md:gap-4">
      <TapTile
        label="Доходы"
        value={formatRub(t.income)}
        delta={changeChip(t.income, t.prev_income, "up", pctText)}
        foot={avgFoot(t.avg_income, t.avg_periods)}
        onClick={() => drill({ metric: "income" })}
      />
      <TapTile
        label="Расходы"
        value={formatRub(t.expense)}
        // Изменение расходов само по себе не хорошо и не плохо (СТ-07).
        delta={expensePct !== null && Number.isFinite(expensePct) ? (
          <DeltaChip text={pctText(expensePct)} tone="neutral"
                     direction={Math.abs(expensePct) < 1 ? "flat" : expensePct > 0 ? "up" : "down"} />
        ) : undefined}
        foot={avgFoot(t.avg_expense, t.avg_periods)}
        onClick={() => drill({ metric: "expense" })}
      />
      <TapTile
        label="Чистый капитал"
        value={c.end !== null ? formatRub(c.end) : "—"}
        delta={signedChip(c.change, upIsGood(c.change))}
        foot={c.end !== null ? onDate : "учёт ещё не начат"}
        onClick={c.end !== null ? () => drill({ metric: "capital" }) : undefined}
      />
      <TapTile
        label="Кредитный долг"
        value={cr ? formatRub(cr.end) : "—"}
        delta={cr ? signedChip(cr.change, downIsGood(cr.change)) : undefined}
        foot={cr ? onDate : "учёт ещё не начат"}
        onClick={cr ? () => drill({ metric: "credit" }) : undefined}
      />
    </div>
  );
}

function MoneyTabBody({ data }: { data: MoneyStats }) {
  const longPeriod = data.period.kind === "quarter" || data.period.kind === "year";
  return (
    <div className="space-y-3 md:space-y-4">
      <Tiles data={data} />

      <Group title="Финансовое состояние">
        <CapitalDynamics data={data} />
        <div className={GRID}>
          <CapitalStructure data={data} />
          <CreditDynamics data={data} />
        </div>
      </Group>

      <Group title="Денежные потоки">
        <div className={GRID}>
          <IncomeExpense data={data} />
          <ExpensePace data={data} />
          <Savings data={data} />
        </div>
      </Group>

      <Group title="Источники и направления">
        <div className={GRID}>
          <ExpenseCategories data={data} />
          <IncomeSources data={data} />
        </div>
      </Group>

      <Group title="Финансовые привычки">
        <div className={GRID}>
          <Behaviour data={data} />
          <Regular data={data} />
          {/* Квартал и год — календарь во всю ширину, список рядом не встанет. */}
          <TopExpenses data={data} wide={longPeriod} />
          <MoneyCalendar data={data} wide={longPeriod} />
        </div>
      </Group>

      <Group title="Аналитические выводы">
        <InsightsCard title="Наблюдения" items={data.insights} limit={6} empty="За этот период заметных изменений нет." />
      </Group>

      <p className="text-[11px] px-1" style={{ color: "var(--t-faint)" }}>
        Итоги считаются по месяцу бюджета операции, календарь и дни недели — по настоящей дате. Переводы между своими
        кошельками и погашение кредиток — не доход и не расход. Показатели со стрелкой или пунктиром открывают список записей.
      </p>
    </div>
  );
}

export function MoneyTab({ data }: { data: MoneyStats }) {
  return (
    <DrillProvider period={data.period.kind} offset={data.period.offset}>
      <MoneyTabBody data={data} />
    </DrillProvider>
  );
}
