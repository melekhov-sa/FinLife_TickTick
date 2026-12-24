"use client";

/**
 * Последние операции выбранного кошелька — под формой новой операции.
 *
 * Юзер вносит операции по выписке банка: список показывает, что уже
 * внесено, а строки на ту же сумму подсвечены — чтобы не внести второй раз.
 */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { clsx } from "clsx";
import { api } from "@/lib/api";
import { supabase } from "@/lib/supabase";
import { reportClientError } from "@/lib/errorReporter";
import { errorMessage } from "@/lib/formErrors";
import { todayISO } from "@/lib/utils";
import type { Schemas } from "@/types/contract";
import type { WalletItem } from "@/types/api";
import {
  directionFor, groupByDay, sameAmount, signedAmountText, withTimeout, type RecentTx,
} from "@/lib/walletRecentOps";

const LOAD = 30;
const SHOWN = 6;
const TIMEOUT_MS = 12_000;

/**
 * Где застрял запрос: если и сессия Supabase не отвечает за 3 с — дело во
 * входе (токен не обновляется), иначе — сервер не ответил. На телефоне
 * список крутился бесконечно (24.12), причину так и не увидели.
 */
async function whyStuck(): Promise<string> {
  const auth = supabase.auth.getSession().then(() => "ok", () => "ok");
  const slow = new Promise<string>((r) => setTimeout(() => r("stuck"), 3000));
  const state = await Promise.race([auth, slow]);
  const reason = state === "stuck" ? "вход (Supabase) не отвечает" : "сервер не ответил";
  return `Не загрузилось за ${TIMEOUT_MS / 1000} с: ${reason}`;
}

/** Ключ начинается с "transactions" — после сохранения операции список обновится сам. */
export function useWalletRecentOps(walletId: number | "") {
  return useQuery({
    queryKey: ["transactions", "wallet-recent", walletId],
    queryFn: async () => {
      try {
        return await withTimeout(
          api.get<Schemas["TransactionsPage"]>(`/api/v2/transactions?wallet_id=${walletId}&per_page=${LOAD}`),
          TIMEOUT_MS,
          whyStuck,
        );
      } catch (err) {
        // Зависание — в журнал ошибок: по нему видно, вход это или сервер.
        if (err instanceof Error && err.message.startsWith("Не загрузилось")) {
          reportClientError("error", new Error(`Последние операции кошелька: ${err.message}`));
        }
        throw err;
      }
    },
    select: (page): RecentTx[] => page.items,
    enabled: walletId !== "",
    staleTime: 30_000,
    // Повторы с ожиданием растянули бы «Загружаю…» на полминуты — лучше
    // сразу сказать и дать кнопку «Повторить».
    retry: false,
  });
}

interface Props {
  walletId: number;
  wallets: WalletItem[];
  items: RecentTx[] | undefined;
  loading: boolean;
  error: unknown;
  onRetry: () => void;
  amount: string;
}

export function WalletRecentOps({ walletId, wallets, items, loading, error, onRetry, amount }: Props) {
  const [all, setAll] = useState(false);
  const walletTitle = (id: number | null) => wallets.find((w) => w.wallet_id === id)?.title ?? "—";

  const visible = (items ?? []).slice(0, all ? LOAD : SHOWN);
  const groups = groupByDay(visible, todayISO());

  return (
    <section aria-label="Последние операции по кошельку" className="pt-1">
      <h3 className="mb-1.5 text-[12px] font-semibold truncate" style={{ color: "var(--t-secondary)" }}>
        Последние операции · {walletTitle(walletId)}
      </h3>

      {loading ? (
        <p className="text-[12px]" style={{ color: "var(--t-faint)" }}>Загружаю…</p>
      ) : error ? (
        <p className="text-[12px]" style={{ color: "var(--t-faint)" }}>
          {errorMessage(error, "Не удалось загрузить операции")}{" "}
          <button type="button" onClick={onRetry} className="font-medium" style={{ color: "var(--app-accent)" }}>
            Повторить
          </button>
        </p>
      ) : groups.length === 0 ? (
        <p className="text-[12px]" style={{ color: "var(--t-faint)" }}>По этому кошельку операций ещё нет</p>
      ) : (
        <div className="rounded-xl border overflow-hidden" style={{ borderColor: "var(--app-border)" }}>
          {groups.map((g) => (
            <div key={g.day}>
              <div
                className="px-3 pt-2 pb-0.5 text-[10.5px] font-medium uppercase tracking-wider"
                style={{ color: "var(--t-faint)" }}
              >
                {g.label}
              </div>
              {g.items.map((tx) => {
                const dir = directionFor(tx, walletId);
                const transfer = tx.operation_type === "TRANSFER";
                const title = tx.category_title
                  ?? (transfer
                    ? dir < 0 ? `Перевод → ${walletTitle(tx.to_wallet_id)}` : `Перевод ← ${walletTitle(tx.from_wallet_id)}`
                    : tx.operation_type === "INCOME" ? "Доход" : "Расход");
                const match = sameAmount(tx.amount, amount);
                const time = new Date(tx.occurred_at).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });
                return (
                  <div
                    key={tx.transaction_id}
                    className="flex items-center gap-2 px-3 py-1.5 text-[12.5px]"
                    style={match ? { background: "var(--app-accent-weak)" } : undefined}
                    title={match ? "Та же сумма, что вы вводите" : undefined}
                  >
                    <span className="flex-1 min-w-0 truncate" style={{ color: "var(--t-primary)" }}>
                      {title}
                      {tx.description && <span style={{ color: "var(--t-faint)" }}> · {tx.description}</span>}
                    </span>
                    <span className="shrink-0 text-[11px] tabular-nums" style={{ color: "var(--t-faint)" }}>{time}</span>
                    <span
                      className={clsx(
                        "shrink-0 min-w-[76px] text-right tabular-nums font-medium",
                        !transfer && (dir < 0 ? "money-expense" : "money-income"),
                      )}
                      style={transfer ? { color: "var(--t-secondary)" } : undefined}
                    >
                      {signedAmountText(tx, walletId)}
                    </span>
                  </div>
                );
              })}
            </div>
          ))}
        </div>
      )}

      {(items?.length ?? 0) > SHOWN && (
        <button
          type="button"
          onClick={() => setAll((v) => !v)}
          className="mt-1.5 text-[12px] font-medium"
          style={{ color: "var(--app-accent)" }}
        >
          {all ? "Свернуть" : `Показать ещё (${(items?.length ?? 0) - SHOWN})`}
        </button>
      )}
    </section>
  );
}
