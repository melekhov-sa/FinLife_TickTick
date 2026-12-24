"use client";

/**
 * Окно одного платежа плановой операции (из Плана, календаря и главной).
 *
 * Сумму и дату можно поменять у этого экземпляра: остальные повторы и
 * шаблон остаются как были (PATCH /planned-ops/occurrences/{id}). Бюджет
 * сразу считает новую сумму. Стёрли сумму — снова сумма всех повторов.
 */

import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { BottomSheet } from "@/components/ui/BottomSheet";
import { FormRow } from "@/components/ui/FormRow";
import { Button } from "@/components/primitives/Button";
import { DateInput } from "@/components/primitives/DateInput";
import { Input } from "@/components/primitives/Input";
import { useToast } from "@/components/primitives/Toast";
import { errorMessage } from "@/lib/formErrors";
import { amountText, occurrencePatch, type OccurrencePatchBody } from "@/lib/plannedOccurrence";
import { parseAmount } from "@/lib/stats";

interface Entry {
  id: number;
  title: string;
  date?: string | null;
  is_done: boolean;
  meta: Record<string, unknown>;
}

// Всё, где видна сумма или дата платежа.
const AFFECTED = [
  "plan", "plan-calendar", "dashboard", "budget-matrix", "budget",
  "planned-ops", "planned-ops-upcoming", "stats", "budget-insights",
];

const money = (n: number) =>
  `${new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 }).format(n)} ₽`;

function num(v: unknown): number | null {
  if (v == null || v === "") return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

interface Props {
  entry: Entry;
  onClose: () => void;
  /** «Выполнить» — провести платёж сейчас; сумма из поля, если она верная. */
  onExecute?: (amount: number | null) => void;
}

export function PlannedOccurrenceSheet({ entry, onClose, onExecute }: Props) {
  const qc = useQueryClient();
  const { toast } = useToast();
  const occurrenceId = num(entry.meta.occurrence_id) ?? entry.id;
  const current = {
    amount: num(entry.meta.amount),
    templateAmount: num(entry.meta.template_amount),
    date: entry.date ?? "",
  };
  const kindLabel = typeof entry.meta.op_kind_label === "string" ? entry.meta.op_kind_label : "Плановая операция";

  const [amount, setAmount] = useState(amountText(current.amount));
  const [date, setDate] = useState(current.date);
  const [error, setError] = useState<string | null>(null);

  const { mutate: save, isPending } = useMutation({
    mutationFn: (body: OccurrencePatchBody) => api.patch(`/api/v2/planned-ops/occurrences/${occurrenceId}`, body),
    onSuccess: () => {
      for (const key of AFFECTED) qc.invalidateQueries({ queryKey: [key] });
      toast({ title: "Сохранено", description: "Изменился только этот платёж", variant: "success" });
      onClose();
    },
    onError: (err) => setError(errorMessage(err, "Не удалось сохранить платёж")),
  });

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const { body, error: bad } = occurrencePatch({ amount, date }, current);
    if (bad) { setError(bad); return; }
    if (!body) { onClose(); return; }
    setError(null);
    save(body);
  }

  const typed = parseAmount(amount);
  const tpl = current.templateAmount;
  const differs = tpl != null && typed !== null && typed !== tpl;

  if (entry.is_done) {
    return (
      <BottomSheet open onClose={onClose} title={entry.title} detent="half">
        <p className="text-[13px]" style={{ color: "var(--t-muted)" }}>{kindLabel}</p>
        <p className="mt-2 text-[22px] font-semibold tabular-nums" style={{ color: "var(--t-primary)" }}>
          {current.amount != null ? money(current.amount) : "—"}
        </p>
        <p className="mt-2 text-[13px] font-medium" style={{ color: "var(--c-success-fg)" }}>Платёж проведён</p>
      </BottomSheet>
    );
  }

  return (
    <BottomSheet
      open
      onClose={onClose}
      title={entry.title}
      detent="half"
      onSubmit={submit}
      footer={
        <div className="flex gap-2">
          {onExecute && (
            <Button
              type="button"
              variant="secondary"
              size="md"
              fullWidth
              disabled={isPending}
              onClick={() => onExecute(typed !== null && typed > 0 ? typed : current.amount)}
            >
              Выполнить
            </Button>
          )}
          <Button type="submit" variant="primary" size="md" loading={isPending} fullWidth>
            Сохранить
          </Button>
        </div>
      }
    >
      <div className="space-y-4">
        <p className="text-[13px]" style={{ color: "var(--t-muted)" }}>{kindLabel}</p>

        <FormRow
          label="Сумма этого платежа"
          error={error}
          hint={
            tpl != null ? (
              <span>
                Обычно {money(tpl)} — поменяется только этот платёж, остальные останутся.
                {differs && (
                  <>
                    {" "}
                    <button
                      type="button"
                      className="underline underline-offset-2"
                      style={{ color: "var(--app-accent)" }}
                      onClick={() => { setAmount(amountText(tpl)); setError(null); }}
                    >
                      Вернуть {money(tpl)}
                    </button>
                  </>
                )}
              </span>
            ) : (
              "У повторов сумма не задана — эта будет только у этого платежа."
            )
          }
        >
          <Input
            value={amount}
            onChange={(e) => { setAmount(e.target.value); setError(null); }}
            inputMode="decimal"
            placeholder={tpl != null ? amountText(tpl) : "0"}
            suffix="₽"
            size="lg"
            tabular
            aria-label="Сумма этого платежа"
          />
        </FormRow>

        <FormRow label="Дата" hint="Перенос тоже только для этого платежа.">
          <DateInput value={date} onChange={setDate} />
        </FormRow>
      </div>
    </BottomSheet>
  );
}
