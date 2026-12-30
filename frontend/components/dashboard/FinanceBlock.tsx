"use client";

import { useState } from "react";
import Link from "next/link";
import { clsx } from "clsx";
import { BadgePercent, TrendingUp, Wallet } from "lucide-react";
import { CashbackSheet } from "@/components/cashback/CashbackSheet";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { FinStateBlock, FinancialCurrencyBlock } from "@/types/api";
import { CountUp } from "@/components/primitives/CountUp";

function fmt(n: number) {
  return new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 0 }).format(n);
}

interface Props {
  finState: FinStateBlock;
  financialSummary: Record<string, FinancialCurrencyBlock>;
}

export function FinanceBlock({ finState }: Props) {
  const result = finState.financial_result;
  const resultPositive = result >= 0;
  const delta = finState.capital_delta_30;

  // Личные долги: показываем строки только при ненулевых остатках
  const { data: debtsData } = useQuery<{ totals: Record<string, { lent: number; borrowed: number }> }>({
    queryKey: ["debts", "OPEN"],
    queryFn: () => api.get("/api/v2/debts?status=OPEN"),
    staleTime: 60_000,
  });
  const debtLent = debtsData?.totals?.["RUB"]?.lent ?? 0;
  const debtBorrowed = debtsData?.totals?.["RUB"]?.borrowed ?? 0;

  const [cashbackOpen, setCashbackOpen] = useState(false);

  return (
    <div className="dash-card p-3.5 md:p-5">
      <h2 className="text-[13px] md:text-[14px] font-semibold mb-2 md:mb-3 flex items-center gap-1.5" style={{ letterSpacing: "-0.01em", color: "var(--t-primary)" }}>
        <Wallet size={14} strokeWidth={2} style={{ color: "var(--t-muted)" }} />
        Финансы
      </h2>

      {/* Wallet rows */}
      <div className="space-y-1.5 md:space-y-2">
            {/* Regular */}
            <div className="flex items-baseline justify-between gap-2">
              <span className="text-[12px] md:text-[13px]" style={{ color: "var(--t-muted)" }}>Обычные кошельки</span>
              <span className="text-[13px] md:text-[14px] font-semibold tabular-nums" style={{ color: "var(--t-secondary)" }}>
                <CountUp value={finState.regular_total} /> ₽
              </span>
            </div>

            {/* Кредиты — долг по картам; переплата по карте — отдельной
                строкой, она в активах и долг по другой карте не гасит. */}
            <div className="flex items-baseline justify-between gap-2">
              <span className="text-[12px] md:text-[13px]" style={{ color: "var(--t-muted)" }}>Кредиты</span>
              <span className="text-[13px] md:text-[14px] font-semibold tabular-nums money-expense">
                <CountUp value={finState.credit_debt ? -finState.credit_debt : 0} /> ₽
              </span>
            </div>
            {(finState.credit_overpay ?? 0) > 0 && (
              <div className="flex items-baseline justify-between gap-2">
                <span className="text-[12px] md:text-[13px]" style={{ color: "var(--t-muted)" }}>Переплата по кредиткам</span>
                <span className="text-[13px] md:text-[14px] font-semibold tabular-nums money-income">
                  <CountUp value={finState.credit_overpay ?? 0} /> ₽
                </span>
              </div>
            )}

            {/* Личные долги — только ненулевые */}
            {debtLent > 0 && (
              <Link href="/debts" className="flex items-baseline justify-between gap-2">
                <span className="text-[12px] md:text-[13px]" style={{ color: "var(--t-muted)" }}>Мне должны</span>
                <span className="text-[13px] md:text-[14px] font-semibold tabular-nums money-income">
                  <CountUp value={debtLent} /> ₽
                </span>
              </Link>
            )}
            {debtBorrowed > 0 && (
              <Link href="/debts" className="flex items-baseline justify-between gap-2">
                <span className="text-[12px] md:text-[13px]" style={{ color: "var(--t-muted)" }}>Я должен</span>
                <span className="text-[13px] md:text-[14px] font-semibold tabular-nums money-expense">
                  <CountUp value={debtBorrowed} /> ₽
                </span>
              </Link>
            )}

            {/* Savings — with delta inline */}
            <div className="flex items-start justify-between gap-2">
              <span className="text-[12px] md:text-[13px]" style={{ color: "var(--t-muted)" }}>Накопления</span>
              <div className="text-right">
                <p className="text-[13px] md:text-[14px] font-semibold tabular-nums money-income leading-snug">
                  <CountUp value={finState.savings_total} /> ₽
                </p>
                {delta !== null && (
                  <p className={clsx(
                    "text-[11px] md:text-[12px] font-medium tabular-nums leading-snug",
                    delta >= 0 ? "text-emerald-400/70" : "text-red-400/70"
                  )}>
                    {delta >= 0 ? "+" : ""}{fmt(delta)} ₽
                  </p>
                )}
              </div>
            </div>

            {/* Коллекция: в активы входит оценка, себестоимость — подписью,
                чтобы было видно, сколько вложено и сколько это стоит. */}
            {(finState.collection_value ?? 0) > 0 && (
              <div className="flex items-start justify-between gap-2">
                <span className="text-[12px] md:text-[13px] min-w-0 truncate" style={{ color: "var(--t-muted)" }}>Коллекция</span>
                <div className="text-right shrink-0">
                  <p className="text-[13px] md:text-[14px] font-semibold tabular-nums whitespace-nowrap leading-snug" style={{ color: "var(--t-secondary)" }}>
                    {fmt(finState.collection_value)} ₽
                  </p>
                  {finState.collection_cost > 0 && finState.collection_cost !== finState.collection_value && (
                    <p className="text-[11px] md:text-[12px] tabular-nums whitespace-nowrap leading-snug" style={{ color: "var(--t-faint)" }}>
                      вложено {fmt(finState.collection_cost)} ₽
                    </p>
                  )}
                </div>
              </div>
            )}
          </div>

          {/* Активы и пассивы: итог — их разница, и это видно прямо над
              ним. Раньше строки карточки с итогом не сходились, потому
              что долги показывались, но в результат не входили. */}
          {(finState.assets_total != null || finState.liabilities_total != null) && (
            <div className="border-t border-slate-100 dark:border-white/[0.06] mt-2.5 md:mt-3 pt-2.5 md:pt-3 space-y-1">
              <div className="flex items-baseline justify-between gap-2">
                <span className="text-[12px] md:text-[13px]" style={{ color: "var(--t-muted)" }}>Активы</span>
                <span className="text-[13px] md:text-[14px] font-semibold tabular-nums money-income">
                  <CountUp value={finState.assets_total ?? 0} /> ₽
                </span>
              </div>
              <div className="flex items-baseline justify-between gap-2">
                <span className="text-[12px] md:text-[13px]" style={{ color: "var(--t-muted)" }}>Пассивы</span>
                <span className="text-[13px] md:text-[14px] font-semibold tabular-nums money-expense">
                  <CountUp value={finState.liabilities_total ?? 0} /> ₽
                </span>
              </div>
            </div>
          )}

          {/* Financial result */}
          <div className="border-t border-slate-100 dark:border-white/[0.06] mt-2.5 md:mt-3 pt-2.5 md:pt-3 flex items-baseline justify-between gap-2">
            <span className="text-[12px] md:text-[13px]" style={{ color: "var(--t-muted)" }}>Фин. результат</span>
            <span className={clsx("text-[13px] md:text-[14px] font-semibold tabular-nums", resultPositive ? "money-income" : "money-expense")}>
              {resultPositive ? "" : "\u2212"}{fmt(Math.abs(result))} ₽
            </span>
          </div>

          {/* Debt load */}
          {finState.debt_load_pct !== null && finState.debt_load_pct !== undefined && (
            <div className="mt-1.5">
              <div className="flex items-baseline justify-between gap-2 mb-2">
                <span className="text-[11px] md:text-[12px]" style={{ color: "var(--t-faint)" }}>Долговая нагрузка</span>
                <span className="text-[11px] md:text-[12px] font-semibold tabular-nums" style={{ color: "var(--t-secondary)" }}>
                  {finState.debt_load_pct}%
                </span>
              </div>
              <div className="h-1 rounded-full overflow-hidden bg-slate-200 dark:bg-white/[0.07]">
                <div
                  className="h-full rounded-full transition-all duration-500"
                  style={{
                    width: `${Math.min(100, finState.debt_load_pct)}%`,
                    // Цвета палитры, а не hex — тема может их перекрасить
                    background:
                      finState.debt_load_pct >= 50 ? "var(--color-red-500, #EF4444)" :
                      finState.debt_load_pct >= 30 ? "var(--color-amber-500, #F59E0B)" :
                      "var(--color-emerald-500, #10B981)",
                  }}
                />
              </div>
            </div>
          )}

          {/* Quick links.
              flex-wrap + whitespace-nowrap обязательны: на десктопе этот блок
              стоит в колонке 260px, и четыре ссылки в строку не влезают —
              без переноса ломался текст внутри самих ссылок. */}
          <div className="border-t border-slate-100 dark:border-white/[0.05] mt-2.5 md:mt-3 pt-2 md:pt-2.5 flex flex-wrap items-center gap-x-3 gap-y-1.5">
            <a href="/wallets" className="text-[11px] md:text-[12px] font-medium whitespace-nowrap hover:text-[var(--app-accent)] transition-colors" style={{ color: "var(--t-muted)" }}>
              Кошельки →
            </a>
            <a href="/budget" className="text-[11px] md:text-[12px] font-medium whitespace-nowrap hover:text-[var(--app-accent)] transition-colors" style={{ color: "var(--t-muted)" }}>
              Бюджет →
            </a>
            {/* Кэшбеки открываются шторкой, поэтому кнопка, а не ссылка */}
            <button
              type="button"
              onClick={() => setCashbackOpen(true)}
              className="inline-flex items-center gap-1 text-[11px] md:text-[12px] font-medium whitespace-nowrap hover:text-[var(--app-accent)] transition-colors"
              style={{ color: "var(--t-muted)" }}
              title="Кэшбеки по картам за этот месяц"
            >
              <BadgePercent size={12} />
              Кэшбек
            </button>
            <a
              href="/stats"
              className="ml-auto inline-flex items-center gap-1 text-[11px] md:text-[12px] font-semibold whitespace-nowrap transition-opacity hover:opacity-80"
              style={{ color: "var(--app-accent)" }}
              title="Капитал и деньги — в «Статистике»"
            >
              <TrendingUp size={13} />
              Капитал
            </a>
      </div>

      <CashbackSheet open={cashbackOpen} onClose={() => setCashbackOpen(false)} />
    </div>
  );
}
