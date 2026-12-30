"use client";

/**
 * Расшифровка показателей «Денег» (СТ-04, решение В-17).
 *
 * Нажал на показатель — снизу открывается окно со списком записей, из
 * которых он сложен. Только просмотр: исправить запись можно в «Операциях»,
 * туда ведёт кнопка с теми же фильтрами. Закрыл окно — страница стоит, где
 * стояла (позиция прокрутки возвращается).
 */

import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { ArrowLeft, ChevronRight, ExternalLink } from "lucide-react";
import { BottomSheet } from "@/components/ui/BottomSheet";
import { Skeleton } from "@/components/primitives/Skeleton";
import { useMoneyBreakdown, type MoneyBreakdownRow, type StatsPeriodKind } from "@/hooks/useStats";
import { operationsHref, type BreakdownRequest } from "@/lib/moneyStats";
import { formatRub, longDate, plural } from "@/lib/stats";
import { errorMessage } from "@/lib/formErrors";

type Open = (req: BreakdownRequest) => void;

const DrillContext = createContext<Open>(() => {});

/** Открыть расшифровку показателя. */
export function useDrill(): Open {
  return useContext(DrillContext);
}

function scroller(): HTMLElement | null {
  return typeof document === "undefined" ? null : document.getElementById("app-scroll");
}

export function DrillProvider({
  period,
  offset,
  children,
}: {
  period: StatsPeriodKind;
  offset: number;
  children: ReactNode;
}) {
  // Стопка — чтобы из списка кредиток провалиться в операции карты и вернуться.
  const [stack, setStack] = useState<BreakdownRequest[]>([]);
  const saved = useRef<number | null>(null);

  const open = useCallback<Open>((req) => {
    saved.current = scroller()?.scrollTop ?? null;
    setStack([req]);
  }, []);

  const close = useCallback(() => {
    setStack([]);
    const top = saved.current;
    if (top === null) return;
    // Окно возвращает фокус на кнопку, и браузер может прокрутить к ней:
    // ставим страницу на место после этого.
    requestAnimationFrame(() => {
      const el = scroller();
      if (el) el.scrollTop = top;
    });
  }, []);

  const current = stack.length ? stack[stack.length - 1] : null;
  return (
    <DrillContext.Provider value={open}>
      {children}
      <BreakdownSheet
        req={current}
        period={period}
        offset={offset}
        onClose={close}
        onBack={stack.length > 1 ? () => setStack((s) => s.slice(0, -1)) : undefined}
        onDeeper={(req) => setStack((s) => [...s, req])}
      />
    </DrillContext.Provider>
  );
}

/** Строка, в которую можно провалиться глубже: кредитка → её операции. */
function deeper(req: BreakdownRequest, row: MoneyBreakdownRow): BreakdownRequest | null {
  if (row.kind !== "wallet" || row.id === null) return null;
  if (req.metric === "credit" && !req.key) return { metric: "credit", key: String(row.id) };
  if (req.metric === "structure" && req.key === "credit") return { metric: "credit", key: String(row.id) };
  return null;
}

function amountText(row: MoneyBreakdownRow): string {
  if (row.amount === null) return "";
  if (row.operation_type === "EXPENSE") return formatRub(-row.amount);
  if (row.operation_type === "INCOME") return formatRub(row.amount, { sign: true });
  return formatRub(row.amount);
}

function BreakdownSheet({
  req,
  period,
  offset,
  onClose,
  onBack,
  onDeeper,
}: {
  req: BreakdownRequest | null;
  period: StatsPeriodKind;
  offset: number;
  onClose: () => void;
  onBack?: () => void;
  onDeeper: (req: BreakdownRequest) => void;
}) {
  const router = useRouter();
  const q = useMoneyBreakdown(req, period, offset);
  const data = q.data;
  const link = data?.link;

  const footer = link ? (
    <button
      type="button"
      onClick={() => {
        onClose();
        router.push(operationsHref(link));
      }}
      className="w-full inline-flex items-center justify-center gap-1.5 rounded-xl py-2.5 text-[13.5px] font-semibold"
      style={{ background: "var(--app-accent)", color: "#fff" }}
    >
      Открыть в Операциях
      <ExternalLink size={14} aria-hidden />
    </button>
  ) : undefined;

  const isDays = data?.rows.every((r) => r.kind === "day");
  return (
    <BottomSheet open={req !== null} onClose={onClose} title={data?.title ?? "Расшифровка"} footer={footer} detent="half">
      <div className="pb-2">
        {onBack && (
          <button
            type="button"
            onClick={onBack}
            className="mb-2 inline-flex items-center gap-1 text-[12.5px] font-medium"
            style={{ color: "var(--app-accent)" }}
          >
            <ArrowLeft size={14} aria-hidden /> Назад
          </button>
        )}

        {q.isPending ? (
          <div className="space-y-2">
            {[0, 1, 2, 3].map((i) => <Skeleton key={i} variant="rect" className="h-11 rounded-lg" />)}
          </div>
        ) : q.isError ? (
          <p className="text-[13px] py-3" style={{ color: "var(--c-danger-fg)" }}>
            {errorMessage(q.error, "Не удалось загрузить расшифровку")}
          </p>
        ) : data ? (
          <>
            <div className="flex items-baseline justify-between gap-2 mb-2">
              <span className="text-[12px]" style={{ color: "var(--t-faint)" }}>
                {data.subtitle} · {data.count} {isDays ? plural(data.count, "день", "дня", "дней") : plural(data.count, "запись", "записи", "записей")}
              </span>
              {data.total !== null && !isDays && data.count > 0 && (
                <span className="text-[14px] font-bold tabular-nums" style={{ color: "var(--t-primary)" }}>
                  {formatRub(data.total)}
                </span>
              )}
            </div>
            {data.rows.length === 0 ? (
              <p className="text-[13px] py-3" style={{ color: "var(--t-faint)" }}>Записей нет.</p>
            ) : (
              <ul className="divide-y" style={{ borderColor: "var(--app-border)" }}>
                {data.rows.map((row, i) => {
                  const next = req ? deeper(req, row) : null;
                  // Дата нужна у операций и платежей; у кошельков и долей — это просто конец периода.
                  const dated = row.kind === "operation" || row.kind === "payment";
                  const meta = [dated && row.date ? longDate(row.date) : null, row.subtitle].filter(Boolean).join(" · ");
                  const body = (
                    <>
                      <div className="min-w-0 flex-1">
                        <div className="text-[13px] truncate" style={{ color: "var(--t-secondary)" }}>
                          {row.kind === "day" && row.date ? longDate(row.date) : row.title}
                        </div>
                        {meta && <div className="text-[11px] truncate" style={{ color: "var(--t-faint)" }}>{meta}</div>}
                      </div>
                      <span className="shrink-0 text-[13px] font-semibold tabular-nums" style={{ color: "var(--t-primary)" }}>
                        {amountText(row)}
                      </span>
                      {next && <ChevronRight size={14} aria-hidden className="shrink-0" style={{ color: "var(--t-faint)" }} />}
                    </>
                  );
                  return (
                    <li key={`${row.kind}-${row.id ?? i}-${i}`} style={{ borderColor: "var(--app-border)" }}>
                      {next ? (
                        <button type="button" onClick={() => onDeeper(next)}
                                className="w-full flex items-center gap-2 py-2 text-left transition-colors hover:bg-[var(--app-accent-weak)]">
                          {body}
                        </button>
                      ) : (
                        <div className="flex items-center gap-2 py-2">{body}</div>
                      )}
                    </li>
                  );
                })}
              </ul>
            )}
            {data.truncated && (
              <p className="mt-2 text-[11.5px]" style={{ color: "var(--t-faint)" }}>
                Показаны первые {data.rows.length}. Все — в «Операциях».
              </p>
            )}
          </>
        ) : null}
      </div>
    </BottomSheet>
  );
}
