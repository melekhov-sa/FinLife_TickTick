/**
 * Последние операции по кошельку в форме новой операции.
 *
 * Юзер сверяет приложение с выпиской банка: что забыл внести и что уже
 * внёс (чтобы не внести второй раз). Поэтому дни — как в банке: по
 * местному времени, новые сверху, «Сегодня» / «Вчера» / «20 декабря».
 */
import type { Schemas } from "@/types/contract";
import { addDaysISO, localDayOf } from "@/lib/utils";

export type RecentTx = Pick<
  Schemas["TransactionItem"],
  | "transaction_id" | "operation_type" | "amount" | "currency"
  | "wallet_id" | "from_wallet_id" | "to_wallet_id"
  | "category_title" | "description" | "occurred_at"
>;

/** −1 — деньги ушли с кошелька (расход, перевод отсюда), +1 — пришли. */
export function directionFor(tx: RecentTx, walletId: number): 1 | -1 {
  if (tx.operation_type === "TRANSFER") return tx.from_wallet_id === walletId ? -1 : 1;
  return tx.operation_type === "INCOME" ? 1 : -1;
}

/** День операции на устройстве (YYYY-MM-DD). */
export function localDay(tx: RecentTx): string {
  return localDayOf(tx.occurred_at);
}

export interface DayGroup {
  day: string;
  label: string;
  items: RecentTx[];
}

function dayLabel(day: string, today: string): string {
  if (day === today) return "Сегодня";
  if (day === addDaysISO(today, -1)) return "Вчера";
  const [y, m, d] = day.split("-").map(Number);
  const text = new Date(y, m - 1, d).toLocaleDateString("ru-RU", { day: "numeric", month: "long" });
  return y === Number(today.slice(0, 4)) ? text : `${text} ${y}`;
}

/** Операции (уже новые сверху) → группы по дням с подписями. */
export function groupByDay(items: RecentTx[], today: string): DayGroup[] {
  const groups: DayGroup[] = [];
  for (const tx of items) {
    const day = localDay(tx);
    const last = groups[groups.length - 1];
    if (last && last.day === day) last.items.push(tx);
    else groups.push({ day, label: dayLabel(day, today), items: [tx] });
  }
  return groups;
}

function parseAmount(s: string): number {
  return Number(s.trim().replace(",", "."));
}

/** Сумма из базы («1500.00») совпадает с набранной («1500», «1500,5»)? */
export function sameAmount(txAmount: string, input: string): boolean {
  const typed = parseAmount(input);
  if (!input.trim() || !Number.isFinite(typed) || typed <= 0) return false;
  return Math.abs(parseAmount(txAmount) - typed) < 0.005;
}

/** Возможный повтор: операция на ту же сумму в тот же день. */
export function findDuplicate(items: RecentTx[], input: string, day: string): RecentTx | null {
  return items.find((tx) => localDay(tx) === day && sameAmount(tx.amount, input)) ?? null;
}

const CURRENCY_SYMBOL: Record<string, string> = {
  RUB: "₽", USD: "$", EUR: "€", GBP: "£", KZT: "₸", CNY: "¥", TRY: "₺",
};

/** «−1 250 ₽» / «+3 000 ₽» — со знаком относительно кошелька. */
export function signedAmountText(tx: RecentTx, walletId: number): string {
  const n = new Intl.NumberFormat("ru-RU", { minimumFractionDigits: 0, maximumFractionDigits: 2 })
    .format(Math.abs(parseAmount(tx.amount)));
  const sign = directionFor(tx, walletId) < 0 ? "\u2212" : "+";
  return `${sign}${n}\u00a0${CURRENCY_SYMBOL[tx.currency] ?? tx.currency}`;
}

/**
 * Запрос с пределом по времени. Без него зависший запрос (вход Supabase или
 * сервер не отвечают) держал «Загружаю…» бесконечно — так было на телефоне.
 * why() объясняет, где застряли; текст уходит в ошибку и на экран.
 */
export function withTimeout<T>(promise: Promise<T>, ms: number, why: () => Promise<string>): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    let settled = false;
    const timer = setTimeout(() => {
      why().then(
        (reason) => { if (!settled) { settled = true; reject(new Error(reason)); } },
        () => { if (!settled) { settled = true; reject(new Error("запрос не ответил")); } },
      );
    }, ms);
    promise.then(
      (value) => { if (!settled) { settled = true; clearTimeout(timer); resolve(value); } },
      (err) => { if (!settled) { settled = true; clearTimeout(timer); reject(err); } },
    );
  });
}
