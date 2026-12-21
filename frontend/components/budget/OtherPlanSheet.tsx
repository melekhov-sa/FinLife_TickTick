"use client";

import { useQuery } from "@tanstack/react-query";
import { Archive } from "lucide-react";
import { BottomSheet } from "@/components/ui/BottomSheet";
import { api } from "@/lib/api";

/**
 * Что спрятано в строке «Прочие».
 *
 * Туда сливается всё, чему не досталось строки в таблице: скрытые
 * статьи, архивные и операции вообще без статьи. Редкий расход вроде
 * годового интернета статью занимать не должен, но и безымянной суммой
 * висеть не обязан — поэтому по клику показываем, из чего она собрана.
 *
 * Главный вопрос тут — «куда ушло больше всего», поэтому факт крупнее
 * плана, строки отсортированы по убыванию (это делает бэкенд), а доля
 * каждой статьи нарисована полоской: проценты в уме не считают.
 */

export interface OtherPlanTarget {
  kind: "INCOME" | "EXPENSE";
  label: string;
  year: number;
  month: number;
  periodLabel: string;
}

interface Row {
  category_id: number;
  title: string;
  plan: number;
  plan_manual: number;
  plan_planned: number;
  fact: number;
  is_hidden: boolean;
  is_archived: boolean;
  is_system: boolean;
}

function money(n: number): string {
  return new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 0 }).format(n);
}

/** Ширины числовых колонок держим в одном месте: шапка, строки и итог
 *  должны стоять по одной вертикали, иначе таблица читается как каша. */
const COL_PLAN = "w-[76px]";
const COL_FACT = "w-[92px]";

export function OtherPlanSheet({
  target,
  onClose,
}: {
  target: OtherPlanTarget | null;
  onClose: () => void;
}) {
  const open = target !== null;
  const isExpense = target?.kind !== "INCOME";

  const { data, isLoading } = useQuery<{ rows: Row[] }>({
    queryKey: ["other-breakdown", target?.kind, target?.year, target?.month],
    queryFn: () =>
      api.get<{ rows: Row[] }>(
        `/api/v2/budget/other-breakdown?kind=${target!.kind}` +
          `&year=${target!.year}&month=${target!.month}`,
      ),
    enabled: open,
  });

  const rows = data?.rows ?? [];
  const planTotal = rows.reduce((s, r) => s + r.plan, 0);
  const factTotal = rows.reduce((s, r) => s + r.fact, 0);
  // Остаток — по каждой статье отдельно, как и в таблице. Простое
  // план − факт здесь врёт: статей несколько, и факт по одной гасил бы
  // план по другой.
  const restTotal = rows.reduce((s, r) => s + Math.max(0, r.plan - r.fact), 0);

  return (
    <BottomSheet open={open} onClose={onClose} title={target?.label ?? "Прочие"} detent="half">
      {target && (
        <div className="space-y-4">
          {/* Сводка: сначала ответ «сколько всего», потом разбор */}
          <div className="flex items-end justify-between gap-3">
            <div className="min-w-0">
              <div className="text-[11px] uppercase tracking-wide" style={{ color: "var(--t-faint)" }}>
                {target.periodLabel}
              </div>
              <div className="text-[22px] font-bold leading-tight tabular-nums" style={{ color: "var(--t-primary)" }}>
                {money(factTotal)} ₽
              </div>
            </div>
            {planTotal > 0 && (
              <div className="text-right shrink-0">
                <div className="text-[11px] uppercase tracking-wide" style={{ color: "var(--t-faint)" }}>
                  План
                </div>
                <div className="text-[14px] font-semibold tabular-nums" style={{ color: "var(--t-muted)" }}>
                  {money(planTotal)}
                </div>
              </div>
            )}
          </div>

          {isLoading && (
            <p className="text-[13px]" style={{ color: "var(--t-faint)" }}>
              Считаю…
            </p>
          )}

          {!isLoading && rows.length === 0 && (
            <p className="text-[13px]" style={{ color: "var(--t-faint)" }}>
              В этом месяце здесь ничего нет.
            </p>
          )}

          {rows.length > 0 && (
            <div>
              <div className="flex items-baseline gap-3 px-3 pb-1.5 text-[10.5px] font-semibold uppercase tracking-wide"
                   style={{ color: "var(--t-faint)" }}>
                <span className="flex-1 min-w-0">Статья</span>
                <span className={`${COL_PLAN} text-right`}>План</span>
                <span className={`${COL_FACT} text-right`}>Факт</span>
              </div>

              <div
                className="rounded-xl overflow-hidden"
                style={{ background: "var(--app-card-bg)", border: "1px solid var(--app-border)" }}
              >
                {rows.map((r, i) => {
                  // Доля считается от факта: вопрос «куда ушло», а не
                  // «что планировали». У строк без факта полоски нет.
                  const share = factTotal > 0 ? r.fact / factTotal : 0;
                  return (
                    <div
                      key={r.category_id}
                      className="px-3 py-2.5"
                      style={{ borderTop: i > 0 ? "1px solid var(--app-border)" : undefined }}
                    >
                      <div className="flex items-baseline gap-3">
                        <span className="flex-1 min-w-0 truncate text-[13px] inline-flex items-baseline gap-1.5"
                              style={{ color: "var(--t-primary)" }}>
                          <span className="truncate">
                            {/* Системная строка зовётся так же, как окно, —
                                внутри него это тавтология, а не подпись. */}
                            {r.is_system ? "Без статьи" : r.title}
                          </span>
                          {r.is_archived && (
                            <span title="Статья в архиве" className="shrink-0 self-center">
                              <Archive size={11} style={{ color: "var(--t-faint)" }} />
                            </span>
                          )}
                        </span>
                        <span className={`${COL_PLAN} shrink-0 text-right text-[12px] tabular-nums`}
                              style={{ color: "var(--t-faint)" }}>
                          {r.plan > 0 ? money(r.plan) : "—"}
                        </span>
                        <span className={`${COL_FACT} shrink-0 text-right text-[13.5px] font-semibold tabular-nums`}
                              style={{ color: r.fact > 0 ? "var(--t-primary)" : "var(--t-faint)" }}>
                          {r.fact > 0 ? money(r.fact) : "—"}
                        </span>
                      </div>
                      {share > 0 && (
                        <div className="mt-1.5 h-[3px] rounded-full overflow-hidden" style={{ background: "var(--app-border)" }}>
                          <div
                            className="h-full rounded-full"
                            style={{ width: `${Math.max(share * 100, 2)}%`, background: "var(--app-accent)" }}
                          />
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>

              <div
                className="mt-2 flex items-baseline gap-3 px-3 pt-2 text-[13px] font-bold"
                style={{ borderTop: "2px solid var(--app-accent)", color: "var(--t-primary)" }}
              >
                <span className="flex-1 min-w-0">Итого</span>
                <span className={`${COL_PLAN} shrink-0 text-right text-[12px] tabular-nums font-semibold`}
                      style={{ color: "var(--t-muted)" }}>
                  {planTotal > 0 ? money(planTotal) : "—"}
                </span>
                <span className={`${COL_FACT} shrink-0 text-right tabular-nums`}>{money(factTotal)}</span>
              </div>

              {restTotal > 0 && (
                <div className="flex items-baseline gap-3 px-3 pt-1.5 text-[12.5px]">
                  <span className="flex-1 min-w-0" style={{ color: "var(--t-muted)" }}>
                    {isExpense ? "Осталось заплатить" : "Ещё ожидается"}
                  </span>
                  <span className="shrink-0 tabular-nums font-semibold" style={{ color: "var(--t-primary)" }}>
                    {money(restTotal)}
                  </span>
                </div>
              )}
            </div>
          )}

          <p className="text-[11px] leading-snug" style={{ color: "var(--t-faint)" }}>
            Здесь статьи без своей строки в бюджете: скрытые, архивные и
            операции без статьи. Чтобы статья считалась отдельно, верните её
            через «Показать скрытые».
          </p>
        </div>
      )}
    </BottomSheet>
  );
}
