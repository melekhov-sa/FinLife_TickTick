"use client";

import { useState } from "react";
import { clsx } from "clsx";
import { Target, Check, TriangleAlert, Pencil } from "lucide-react";
import { BottomSheet } from "@/components/ui/BottomSheet";
import { Button } from "@/components/primitives/Button";
import {
  useCapitalGoal, useSetCapitalGoal, useDeleteCapitalGoal,
} from "@/hooks/useCapitalGoal";
import { todayISO } from "@/lib/utils";

function fmt(n: number) {
  return new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 0 }).format(Math.round(n));
}

function fmtDate(iso: string) {
  const d = new Date(iso + "T00:00:00");
  return d.toLocaleDateString("ru-RU", { day: "numeric", month: "long", year: "numeric" });
}

function fmtMonth(iso: string) {
  const d = new Date(iso + "T00:00:00");
  return d.toLocaleDateString("ru-RU", { month: "long", year: "numeric" });
}

export function CapitalGoalCard() {
  const { data, isLoading } = useCapitalGoal();
  const { mutate: save, isPending: saving } = useSetCapitalGoal();
  const { mutate: drop } = useDeleteCapitalGoal();

  const [sheetOpen, setSheetOpen] = useState(false);
  const [amount, setAmount] = useState("");
  const [targetDate, setTargetDate] = useState("");
  const [error, setError] = useState<string | null>(null);

  if (isLoading || !data) return null;

  const goal = data.goal;

  function openSheet() {
    setAmount(goal ? String(Math.round(goal.target_amount)) : "");
    setTargetDate(goal?.target_date ?? "");
    setError(null);
    setSheetOpen(true);
  }

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const value = Number(amount.replace(/\s/g, "").replace(",", "."));
    if (!value || value <= 0) { setError("Укажите сумму цели"); return; }
    if (!targetDate) { setError("Укажите дату"); return; }
    if (targetDate <= todayISO()) {
      setError("Дата должна быть в будущем");
      return;
    }
    save({ target_amount: value, target_date: targetDate }, {
      onSuccess: () => setSheetOpen(false),
      onError: () => setError("Не удалось сохранить"),
    });
  }

  const sheet = (
    <BottomSheet
      open={sheetOpen}
      onClose={() => setSheetOpen(false)}
      title={goal ? "Цель по капиталу" : "Поставить цель"}
      detent="half"
      onSubmit={submit}
      footer={
        <div className="flex items-center gap-2">
          {goal && (
            <Button
              type="button"
              variant="ghost"
              onClick={() => { drop(); setSheetOpen(false); }}
            >
              Снять цель
            </Button>
          )}
          <Button type="submit" className="flex-1" disabled={saving}>
            {saving ? "Сохраняю…" : "Сохранить"}
          </Button>
        </div>
      }
    >
      <div className="space-y-4">
        <div>
          <label className="block text-[12px] mb-1.5" style={{ color: "var(--t-muted)" }}>
            Какой капитал хочу
          </label>
          <input
            type="text"
            inputMode="numeric"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            placeholder="1 000 000"
            className="w-full px-3 py-2.5 rounded-xl text-[15px] tabular-nums outline-none"
            style={{
              background: "var(--app-card-bg)",
              border: "1px solid var(--app-border)",
              color: "var(--t-primary)",
            }}
          />
        </div>
        <div>
          <label className="block text-[12px] mb-1.5" style={{ color: "var(--t-muted)" }}>
            К какой дате
          </label>
          <input
            type="date"
            value={targetDate}
            onChange={(e) => setTargetDate(e.target.value)}
            className="w-full px-3 py-2.5 rounded-xl text-[15px] outline-none"
            style={{
              background: "var(--app-card-bg)",
              border: "1px solid var(--app-border)",
              color: "var(--t-primary)",
            }}
          />
        </div>
        <p className="text-[11px] leading-relaxed" style={{ color: "var(--t-faint)" }}>
          Капитал — это активы минус пассивы, та же цифра, что в «Финансах».
          Точка отсчёта фиксируется сейчас: {fmt(data.current_capital)} ₽, и при
          правке цели не сбрасывается.
        </p>
        {error && <p className="text-[12px] text-red-400">{error}</p>}
      </div>
    </BottomSheet>
  );

  // ── Цели нет ───────────────────────────────────────────────────────────────
  if (!goal) {
    return (
      <div className="dash-card p-3.5 md:p-5">
        <h2 className="text-[13px] md:text-[14px] font-semibold mb-1.5 flex items-center gap-1.5"
            style={{ letterSpacing: "-0.01em", color: "var(--t-primary)" }}>
          <Target size={14} strokeWidth={2} style={{ color: "var(--t-muted)" }} />
          Цель по капиталу
        </h2>
        <p className="text-[12px] mb-3" style={{ color: "var(--t-muted)" }}>
          Сейчас {fmt(data.current_capital)} ₽. Поставьте сумму и срок — покажу
          темп и успеваете ли вы.
        </p>
        <Button size="sm" variant="ghost" onClick={openSheet}>Поставить цель</Button>
        {sheet}
      </div>
    );
  }

  // ── Цель стоит ─────────────────────────────────────────────────────────────
  const progress = data.progress_pct ?? 0;
  const reached = (data.remaining ?? 0) <= 0;
  const onTrack = data.on_track === true;
  // Цвета палитры, а не hex — тема может их перекрасить
  const barColor = reached
    ? "var(--color-emerald-500, #10B981)"
    : onTrack ? "var(--app-accent)" : "var(--color-amber-500, #F59E0B)";

  return (
    <div className="dash-card p-3.5 md:p-5">
      <div className="flex items-start justify-between gap-2 mb-2">
        <h2 className="text-[13px] md:text-[14px] font-semibold flex items-center gap-1.5"
            style={{ letterSpacing: "-0.01em", color: "var(--t-primary)" }}>
          <Target size={14} strokeWidth={2} style={{ color: "var(--t-muted)" }} />
          Цель по капиталу
        </h2>
        <button
          type="button"
          onClick={openSheet}
          className="shrink-0 p-1 -m-1 transition-opacity hover:opacity-70"
          style={{ color: "var(--t-faint)" }}
          title="Изменить цель"
          aria-label="Изменить цель"
        >
          <Pencil size={13} />
        </button>
      </div>

      <p className="neon-num neon-accent neon-hero text-[15px] md:text-[17px] font-bold tabular-nums mb-0.5" style={{ color: "var(--t-primary)" }}>
        {fmt(goal.target_amount)} ₽
      </p>
      <p className="text-[11px] md:text-[12px] mb-2.5" style={{ color: "var(--t-faint)" }}>
        к {fmtDate(goal.target_date)}
      </p>

      <div className="neon-track h-1.5 rounded-full overflow-hidden bg-slate-200 dark:bg-white/[0.07] mb-2">
        <div
          className="neon-bar h-full rounded-full transition-all duration-500"
          style={{ width: `${Math.min(100, Math.max(0, progress))}%`, background: barColor }}
        />
      </div>

      <div className="space-y-1">
        <Row label={`Сейчас · ${progress}%`} value={`${fmt(data.current_capital)} ₽`} />
        {!reached && <Row label="Осталось" value={`${fmt(data.remaining ?? 0)} ₽`} />}
        {!reached && (data.need_per_month ?? 0) > 0 && (
          <Row label="Нужно в месяц" value={`${fmt(data.need_per_month ?? 0)} ₽`} />
        )}
        <Row
          label={`Темп за ${data.pace_months_used ?? 3} мес`}
          value={`${(data.pace_per_month ?? 0) >= 0 ? "" : "\u2212"}${fmt(Math.abs(data.pace_per_month ?? 0))} ₽/мес`}
          muted
        />
      </div>

      <div className="border-t border-slate-100 dark:border-white/[0.06] mt-2.5 pt-2.5">
        <p className={clsx("text-[11px] md:text-[12px] font-medium flex items-start gap-1.5")}
           style={{ color: reached || onTrack ? "var(--t-secondary)" : "var(--color-amber-500, #F59E0B)" }}>
          {reached || onTrack
            ? <Check size={13} className="mt-0.5 shrink-0" />
            : <TriangleAlert size={13} className="mt-0.5 shrink-0" />}
          <span>
            {reached
              ? "Цель достигнута"
              : onTrack
                ? data.forecast_date
                  ? `Успеваете — по текущему темпу к ${fmtMonth(data.forecast_date)}`
                  : "Успеваете"
                : data.forecast_date
                  ? `Отстаёте — по текущему темпу только к ${fmtMonth(data.forecast_date)}`
                  : "Отстаёте — при нынешнем темпе цель не достигается"}
          </span>
        </p>
      </div>

      {sheet}
    </div>
  );
}

function Row({ label, value, muted }: { label: string; value: string; muted?: boolean }) {
  return (
    <div className="flex items-baseline justify-between gap-2">
      <span className="text-[12px] md:text-[13px]" style={{ color: muted ? "var(--t-faint)" : "var(--t-muted)" }}>
        {label}
      </span>
      <span className="text-[12px] md:text-[13px] font-semibold tabular-nums" style={{ color: muted ? "var(--t-muted)" : "var(--t-primary)" }}>
        {value}
      </span>
    </div>
  );
}
