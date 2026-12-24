/**
 * Правка одного экземпляра плановой операции (окно платежа в Плане и на
 * главной): своя сумма и перенос даты. Остальные повторы и шаблон не
 * меняются. Пустая сумма — снова сумма шаблона.
 */
import { parseAmount } from "@/lib/stats";

export interface OccurrencePatchBody {
  amount?: string | null;
  scheduled_date?: string;
}

/** Сумма для поля ввода: число или строка сервера → «1500.5», нет суммы → "". */
export function amountText(v: number | string | null | undefined): string {
  if (v == null || v === "") return "";
  const n = Number(v);
  return Number.isFinite(n) ? String(n) : "";
}

/** Что отправить в PATCH /planned-ops/occurrences/{id}; body: null — ничего не поменялось. */
export function occurrencePatch(
  form: { amount: string; date: string },
  current: { amount: number | null; templateAmount: number | null; date: string },
): { body: OccurrencePatchBody | null; error?: string } {
  const body: OccurrencePatchBody = {};
  const text = form.amount.trim();
  if (text === "") {
    if (current.amount !== current.templateAmount) body.amount = null;
  } else {
    const value = parseAmount(text);
    if (value === null) return { body: null, error: "Сумма — число, например 1 500" };
    if (value <= 0) return { body: null, error: "Сумма должна быть больше нуля" };
    if (value !== current.amount) body.amount = String(value);
  }
  if (form.date && form.date !== current.date) body.scheduled_date = form.date;
  return { body: Object.keys(body).length ? body : null };
}
