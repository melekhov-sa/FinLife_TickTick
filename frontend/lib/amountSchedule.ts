/**
 * График сумм шаблона плановой операции: «с 1 января — 105 ₽, с 1 июля —
 * 115 ₽». До первой строки действует сумма шаблона. Сервер считает так же
 * (app/application/occurrence_amount.py); здесь — для формы шаблона:
 * подсказки и ввод прибавкой («+5» к сумме, что действует до этой даты).
 */
import { parseAmount } from "@/lib/stats";

export interface AmountChange {
  effective_from: string; // ГГГГ-ММ-ДД
  amount: string;
}

const byDate = (a: AmountChange, b: AmountChange) => a.effective_from.localeCompare(b.effective_from);

/** Сумма на дату: последняя строка не позже даты, иначе сумма шаблона. */
export function amountOnDate(base: string | number | null, changes: AmountChange[], dateISO: string): number | null {
  let amount = base == null || base === "" ? null : Number(base);
  for (const c of [...changes].sort(byDate)) {
    if (c.effective_from > dateISO) break;
    amount = Number(c.amount);
  }
  return amount !== null && Number.isFinite(amount) ? amount : null;
}

/** Сумма для новой строки: «120» — целиком, «+5» / «−3» — к сумме до этой даты. */
export function resolveChangeAmount(
  raw: string,
  base: string | number | null,
  changes: AmountChange[],
  dateISO: string,
): { amount?: number; error?: string } {
  const text = raw.trim().replace(/[\u2212\u2013]/g, "-");
  if (!text) return { error: "Укажите сумму: целиком (120) или прибавку (+5)" };
  const relative = /^[+-]/.test(text);
  const value = parseAmount(relative ? text.slice(1) : text);
  if (value === null) return { error: "Сумма — число: 120 или +5" };
  let amount = value;
  if (relative) {
    const before = amountOnDate(base, changes.filter((c) => c.effective_from < dateISO), dateISO);
    if (before === null) return { error: "До этой даты суммы нет — укажите сумму целиком" };
    amount = Math.round((before + (text.startsWith("-") ? -value : value)) * 100) / 100;
  }
  if (amount <= 0) return { error: "Сумма должна быть больше нуля" };
  return { amount };
}

/** Добавить строку в график; та же дата — заменить. Результат — по дате. */
export function addChange(changes: AmountChange[], change: AmountChange): AmountChange[] {
  return [...changes.filter((c) => c.effective_from !== change.effective_from), change].sort(byDate);
}
