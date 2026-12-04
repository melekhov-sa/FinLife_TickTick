"use client";

import { useQuery } from "@tanstack/react-query";
import { EyeOff, Archive } from "lucide-react";
import { BottomSheet } from "@/components/ui/BottomSheet";
import { api } from "@/lib/api";

/**
 * Что спрятано в строке «Прочие».
 *
 * Туда сливается всё, чему не досталось строки в таблице: скрытые
 * статьи и архивные. Редкий расход вроде годового интернета статью
 * занимать не должен, но и безымянной суммой висеть не обязан —
 * поэтому по клику показываем, из чего она собрана.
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
}

function money(n: number): string {
  return new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 0 }).format(n);
}

export function OtherPlanSheet({
  target,
  onClose,
}: {
  target: OtherPlanTarget | null;
  onClose: () => void;
}) {
  const open = target !== null;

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
        <div className="space-y-3">
          <p className="text-[12px]" style={{ color: "var(--t-muted)" }}>
            {target.periodLabel}
          </p>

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
            <>
              <div className="flex items-baseline justify-between gap-2 text-[11px] font-semibold uppercase tracking-wide"
                   style={{ color: "var(--t-faint)" }}>
                <span>Статья</span>
                <span>План · Факт</span>
              </div>

              <div className="space-y-1.5">
                {rows.map((r) => (
                  <div
                    key={r.category_id}
                    className="flex items-baseline justify-between gap-2 rounded-lg px-2 py-1.5"
                    style={{ background: "var(--app-card-bg)" }}
                  >
                    <span className="min-w-0 truncate text-[13px] inline-flex items-center gap-1.5"
                          style={{ color: "var(--t-primary)" }}>
                      {r.is_archived
                        ? <Archive size={11} className="shrink-0 opacity-60" />
                        : r.is_hidden
                        ? <EyeOff size={11} className="shrink-0 opacity-60" />
                        : null}
                      {r.title}
                    </span>
                    <span className="shrink-0 tabular-nums text-[12.5px]">
                      <span style={{ color: "var(--t-secondary)" }}>{money(r.plan)}</span>
                      <span style={{ color: "var(--t-faint)" }}> · </span>
                      <span style={{ color: r.fact > 0 ? "var(--t-primary)" : "var(--t-faint)" }}>
                        {money(r.fact)}
                      </span>
                    </span>
                  </div>
                ))}
              </div>

              <div
                className="flex items-baseline justify-between gap-2 pt-2 text-[13px] font-semibold"
                style={{ borderTop: "1px solid var(--app-border)", color: "var(--t-primary)" }}
              >
                <span>Итого</span>
                <span className="tabular-nums">
                  {money(planTotal)} · {money(factTotal)}
                </span>
              </div>

              {restTotal > 0 && (
                <div className="flex items-baseline justify-between gap-2 text-[12.5px]">
                  <span style={{ color: "var(--t-muted)" }}>
                    {target.kind === "EXPENSE" ? "Осталось заплатить" : "Ещё ожидается"}
                  </span>
                  <span className="tabular-nums font-semibold" style={{ color: "var(--t-primary)" }}>
                    {money(restTotal)}
                  </span>
                </div>
              )}
            </>
          )}

          <p className="text-[11px] leading-snug" style={{ color: "var(--t-faint)" }}>
            Сюда попадают статьи без собственной строки: скрытые из бюджета и
            архивные. Чтобы статья считалась отдельно, верните её в бюджет
            через «Показать скрытые».
          </p>
        </div>
      )}
    </BottomSheet>
  );
}
