/**
 * Правка одного экземпляра плановой операции (окно платежа в Плане,
 * календаре и бюджете): своя сумма и перенос даты.
 *
 * scope "this" — только этот платёж; остальные повторы и шаблон не
 * меняются, пустая сумма — снова сумма шаблона.
 * scope "following" — сумма для этого и следующих: сервер добавит строку
 * в график сумм шаблона с даты этого платежа.
 */
import { parseAmount } from "@/lib/stats";

export type AmountScope = "this" | "following";

export interface OccurrencePatchBody {
  amount?: string | null;
  scheduled_date?: string;
  apply_to?: "following";
}

/** Сумма для поля ввода: число или строка сервера → «1500.5», нет суммы → "". */
export function amountText(v: number | string | null | undefined): string {
  if (v == null || v === "") return "";
  const n = Number(v);
  return Number.isFinite(n) ? String(n) : "";
}

/** Что отправить в PATCH /planned-ops/occurrences/{id}; body: null — ничего не поменялось. */
export function occurrencePatch(
  form: { amount: string; date: string; scope?: AmountScope },
  current: { amount: number | null; templateAmount: number | null; date: string },
): { body: OccurrencePatchBody | null; error?: string } {
  const body: OccurrencePatchBody = {};
  const following = form.scope === "following";
  const text = form.amount.trim();
  if (text === "") {
    if (following) return { body: null, error: "Укажите сумму для этого и следующих платежей" };
    if (current.amount !== current.templateAmount) body.amount = null;
  } else {
    const value = parseAmount(text);
    if (value === null) return { body: null, error: "Сумма — число, например 1 500" };
    if (value <= 0) return { body: null, error: "Сумма должна быть больше нуля" };
    if (following) {
      // Повторы получат эту сумму; если она уже у повторов и у платежа нет своей — менять нечего.
      if (value !== current.templateAmount || current.amount !== current.templateAmount) {
        body.amount = String(value);
        body.apply_to = "following";
      }
    } else if (value !== current.amount) {
      body.amount = String(value);
    }
  }
  if (form.date && form.date !== current.date) body.scheduled_date = form.date;
  return { body: Object.keys(body).length ? body : null };
}
