"use client";

import { useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Select } from "@/components/ui/Select";
import { DateInput } from "@/components/primitives/DateInput";
import { useKeyboardInset } from "@/lib/useKeyboardInset";
import { errorMessage } from "@/lib/formErrors";
import type { Schemas } from "@/types/contract";

type ContactItem = Schemas["ContactItem"];

interface Props {
  subId: number;
  onClose: () => void;
}

const inputCls =
  "w-full px-3 h-10 text-base rounded-xl border focus:outline-none focus:border-[var(--app-accent)] transition-colors bg-white dark:bg-white/[0.05] border-slate-300 dark:border-white/[0.08] text-slate-800 dark:text-white/85 placeholder-slate-400 dark:placeholder-white/25";
const labelCls =
  "block text-xs font-medium uppercase tracking-wider mb-1.5 text-slate-500 dark:text-white/72";

export function AddMemberModal({ subId, onClose }: Props) {
  const { inset: kbInset } = useKeyboardInset();
  const qc = useQueryClient();
  const overlayRef = useRef<HTMLDivElement>(null);

  const [contactId, setContactId] = useState<string>("");
  const [paymentPerMonth, setPaymentPerMonth] = useState("");
  const [paidUntil, setPaidUntil] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const { data: contacts = [] } = useQuery<ContactItem[]>({
    queryKey: ["contacts"],
    queryFn: () => api.get<ContactItem[]>("/api/v2/contacts"),
    staleTime: 60_000,
  });

  const contactOptions = [
    { value: "", label: "— Выберите участника —" },
    ...contacts.map((c) => ({ value: String(c.id), label: c.name })),
  ];

  async function handleSave() {
    if (!contactId) { setError("Выберите участника"); return; }
    setSaving(true);
    setError(null);
    try {
      await api.post(`/api/v2/subscriptions/${subId}/members`, {
        contact_id: Number(contactId),
        payment_per_month: paymentPerMonth ? parseFloat(paymentPerMonth) : null,
        paid_until: paidUntil || null,
      });
      qc.invalidateQueries({ queryKey: ["subscriptions"] });
      onClose();
    } catch (err) {
      // Сервер объясняет отказ (например, «Этот контакт уже добавлен в подписку»).
      setError(errorMessage(err, "Не удалось добавить участника"));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div
      ref={overlayRef}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 backdrop-blur-sm"
      style={{ paddingBottom: kbInset }}
      onClick={(e) => { if (e.target === overlayRef.current) onClose(); }}
    >
      <div className="w-full max-w-sm mx-4 bg-white dark:bg-[#1a1d23] border border-slate-200 dark:border-white/[0.09] rounded-2xl shadow-2xl p-6 max-h-[calc(100dvh-48px)] overflow-y-auto overscroll-contain">
        <h2 className="text-[15px] font-semibold text-slate-900 dark:text-white/90 mb-5">Добавить участника</h2>

        <div className="space-y-4">
          <div>
            <label className={labelCls}>Участник</label>
            <Select
              value={contactId}
              onChange={setContactId}
              options={contactOptions}
            />
          </div>

          <div>
            <label className={labelCls}>Сумма в месяц (₽)</label>
            <input
              type="number"
              min="0"
              step="0.01"
              value={paymentPerMonth}
              onChange={(e) => setPaymentPerMonth(e.target.value)}
              placeholder="необязательно"
              className={inputCls}
            />
          </div>

          <div>
            <label className={labelCls}>Оплачено до</label>
            <DateInput
              value={paidUntil}
              onChange={setPaidUntil}
            />
          </div>
        </div>

        {error && (
          <p className="text-xs text-red-400 bg-red-500/10 border border-red-500/20 rounded-xl px-3 py-2 mt-4">
            {error}
          </p>
        )}

        <div className="flex gap-2 mt-5">
          <button
            onClick={handleSave}
            disabled={saving || !contactId}
            className="flex-1 py-2.5 text-sm font-medium rounded-xl bg-[var(--app-accent)] hover:brightness-110 text-[#fff] disabled:opacity-50 transition-colors"
          >
            {saving ? "Сохраняем…" : "Добавить"}
          </button>
          <button
            onClick={onClose}
            className="px-4 py-2.5 text-sm font-medium rounded-xl bg-slate-50 dark:bg-white/[0.05] border border-slate-200 dark:border-white/[0.08] text-slate-700 dark:text-white/68 hover:bg-slate-100 dark:hover:bg-white/[0.08] transition-colors"
          >
            Отмена
          </button>
        </div>
      </div>
    </div>
  );
}
