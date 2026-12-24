"use client";

/**
 * Главный показатель на дашборде — чистый капитал (активы минус долги).
 *
 *   • крупно — капитал сейчас и его изменение за день / неделю / месяц;
 *   • график за месяц, 3 месяца, полгода, год или 3 года (выбор
 *     запоминается); максимум и минимум отмечены суммами; с целью — её
 *     пунктир, линия зелёная выше цели и красная ниже;
 *   • если поставлена цель — доля пройденного пути от старта к цели
 *     (бывает меньше нуля и больше 100 %), то же изменение в пунктах
 *     прогресса и прогноз по темпу последних трёх месяцев.
 *
 * Цифры считает сервер (/api/v2/capital-goal); формат — lib/stats.ts.
 */

import { useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { Check, ChevronRight, Pencil, Target, TriangleAlert } from "lucide-react";
import { BottomSheet } from "@/components/ui/BottomSheet";
import { Button } from "@/components/primitives/Button";
import { Switch } from "@/components/primitives/Switch";
import { CHART_GOAL, CHART_PALETTE } from "@/components/primitives/charts/chart-tokens";
import { DeltaChip, Legend, toneColor } from "@/components/stats/StatsBlocks";
import {
  isLongRange, useCapitalGoal, useCapitalHistory, useDeleteCapitalGoal, useSetCapitalGoal,
  type CapitalGoalState, type CapitalRange,
} from "@/hooks/useCapitalGoal";
import { errorMessage } from "@/lib/formErrors";
import {
  formatPct, formatPp, formatRub, formatRubShort, byMonth, goalPlacement, longDate, parseAmount, progressBar,
  type Tone,
} from "@/lib/stats";
import { todayISO } from "@/lib/utils";

// График капитала — на библиотеке recharts (~340 КБ кода). Грузим его отдельно,
// после карточки: иначе вся главная ждала бы эту библиотеку при открытии.
const CapitalChart = dynamic(
  () => import("@/components/stats/StatsCharts").then((m) => m.CapitalChart),
  { ssr: false, loading: () => <div className="h-full" aria-hidden /> },
);
const SERIES_MAIN = CHART_PALETTE[0];

const fieldStyle = {
  background: "var(--app-card-bg)",
  border: "1px solid var(--app-border)",
  color: "var(--t-primary)",
} as const;

const RANGES: { id: CapitalRange; label: string }[] = [
  { id: "1m", label: "1 мес" },
  { id: "3m", label: "3 мес" },
  { id: "6m", label: "Полгода" },
  { id: "1y", label: "Год" },
  { id: "3y", label: "3 года" },
];
const RANGE_KEY = "capital_chart_range";

function readRange(): CapitalRange {
  if (typeof window === "undefined") return "3m";
  const saved = window.localStorage.getItem(RANGE_KEY);
  return RANGES.find((r) => r.id === saved)?.id ?? "3m";
}

function dirOf(v: number): "up" | "down" | "flat" {
  return v > 0 ? "up" : v < 0 ? "down" : "flat";
}

function toneOf(v: number): Tone {
  return v > 0 ? "good" : v < 0 ? "bad" : "neutral";
}

export function NetWorthKpiCard() {
  const { data, isLoading } = useCapitalGoal();
  const [sheetOpen, setSheetOpen] = useState(false);
  const [range, setRange] = useState<CapitalRange>(readRange);
  // 1 и 3 месяца приходят вместе с карточкой; длинные периоды — отдельным запросом.
  const longHistory = useCapitalHistory(isLongRange(range) ? range : null);

  if (isLoading || !data) return null;
  const goal = data.goal;
  const history = data.history ?? [];
  const points = range === "1m"
    ? history.slice(-31) // 30 дней назад и сегодня
    : isLongRange(range) ? (longHistory.data ?? history) : history;
  const chartStale = isLongRange(range) && (longHistory.isPlaceholderData || !longHistory.data);

  const pickRange = (r: CapitalRange) => {
    setRange(r);
    try { window.localStorage.setItem(RANGE_KEY, r); } catch { /* приватный режим */ }
  };

  return (
    <div className="dash-card p-3.5 md:p-5">
      <div className="flex items-start justify-between gap-2">
        <h2 className="text-[13px] md:text-[14px] font-semibold flex items-center gap-1.5"
            style={{ letterSpacing: "-0.01em", color: "var(--t-primary)" }}>
          <Target size={14} strokeWidth={2} style={{ color: "var(--t-muted)" }} aria-hidden />
          Чистый капитал
        </h2>
        <Link
          href="/stats"
          className="shrink-0 inline-flex items-center gap-0.5 text-[11.5px] -mr-1 transition-opacity hover:opacity-70"
          style={{ color: "var(--t-faint)" }}
        >
          Статистика <ChevronRight size={13} aria-hidden />
        </Link>
      </div>

      <div className="mt-1 flex items-end justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[28px] md:text-[30px] font-bold leading-none truncate"
             style={{ color: "var(--t-primary)", letterSpacing: "-0.03em" }}>
            {formatRub(data.current_capital)}
          </p>
          <p className="text-[11px] mt-1" style={{ color: "var(--t-faint)" }}>активы минус долги</p>
        </div>
        {goal && data.progress != null && (
          <div className="text-right shrink-0">
            <p className="text-[20px] font-bold leading-none tabular-nums"
               style={{ color: data.progress < 0 ? "var(--c-danger-fg)" : "var(--t-primary)" }}>
              {formatPct(data.progress)}
            </p>
            <p className="text-[11px] mt-1" style={{ color: "var(--t-faint)" }}>пути к цели</p>
          </div>
        )}
      </div>

      {history.length >= 2 && (
        <div className="mt-2.5 flex justify-end">
          <RangeSwitch value={range} onChange={pickRange} />
        </div>
      )}

      {points.length >= 2 && (
        <div className="mt-1 -mx-1 transition-opacity" style={{ opacity: chartStale ? 0.5 : 1 }}>
          {/* Высота — классами: на телефоне ниже, на компьютере выше. Сверху и
              снизу внутри — место под суммы максимума и минимума. */}
          <div className="h-[128px] md:h-[168px]">
            <CapitalChart
              points={points}
              format={(v) => formatRub(v)}
              axisFormat={formatRubShort}
              dateLabel={longDate}
              height="100%"
              compact
              extremes
              goal={goal?.target_amount}
            />
          </div>
          {goal && <GoalLegend points={points} target={goal.target_amount} />}
        </div>
      )}

      <Deltas data={data} />

      {goal ? (
        <GoalBlock data={data} onEdit={() => setSheetOpen(true)} />
      ) : (
        <div className="mt-3 pt-3 flex items-center justify-between gap-3" style={{ borderTop: "1px solid var(--app-border)" }}>
          <p className="text-[12px]" style={{ color: "var(--t-muted)" }}>
            Поставьте цель — покажу, какой процент пути пройден и успеваете ли вы.
          </p>
          <Button size="sm" variant="ghost" onClick={() => setSheetOpen(true)}>Цель</Button>
        </div>
      )}

      <GoalSheet open={sheetOpen} onClose={() => setSheetOpen(false)} data={data} />
    </div>
  );
}

/** Подпись: какие цвета есть на линии и пунктир цели (если цель за краем графика — где она). */
function GoalLegend({ points, target }: { points: { value: number }[]; target: number }) {
  const values = points.map((p) => p.value);
  const place = goalPlacement(values, target);
  const where = place === "above" ? " — выше графика" : place === "below" ? " — ниже графика" : "";
  const items = [
    ...(values.some((v) => v >= target) ? [{ label: "выше цели", color: CHART_GOAL.above, line: true }] : []),
    ...(values.some((v) => v < target) ? [{ label: "ниже цели", color: CHART_GOAL.below, line: true }] : []),
    { label: `цель ${formatRub(target)}${where}`, color: "var(--t-muted)", dashed: true },
  ];
  return (
    <div className="mt-1 px-1">
      <Legend items={items} />
    </div>
  );
}

function RangeSwitch({ value, onChange }: { value: CapitalRange; onChange: (r: CapitalRange) => void }) {
  return (
    <div role="group" aria-label="Период графика"
         className="inline-flex gap-0.5 rounded-full p-0.5"
         style={{ border: "1px solid var(--app-border)" }}>
      {RANGES.map((r) => {
        const active = r.id === value;
        return (
          <button
            key={r.id}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(r.id)}
            className="h-[24px] px-2.5 rounded-full text-[11px] font-medium whitespace-nowrap transition-colors"
            style={{
              background: active ? "var(--app-accent-weak)" : "transparent",
              color: active ? "var(--app-accent-ink)" : "var(--t-faint)",
            }}
          >
            {r.label}
          </button>
        );
      })}
    </div>
  );
}

function Deltas({ data }: { data: CapitalGoalState }) {
  const cells = [
    { label: "За день", rub: data.delta_day, pp: data.delta_day_pp },
    { label: "За неделю", rub: data.delta_week, pp: data.delta_week_pp },
    { label: "За месяц", rub: data.delta_month, pp: data.delta_month_pp },
  ];
  if (cells.every((c) => c.rub == null)) return null;
  return (
    <dl className="mt-2.5 grid grid-cols-3 gap-2">
      {cells.map((c) => (
        <div key={c.label} className="min-w-0">
          <dt className="text-[10.5px] md:text-[11px]" style={{ color: "var(--t-faint)" }}>{c.label}</dt>
          <dd className="mt-0.5">
            {c.rub != null ? (
              <DeltaChip text={formatRub(c.rub, { sign: true })} tone={toneOf(c.rub)} direction={dirOf(c.rub)} />
            ) : "—"}
            {data.goal && c.pp != null && (
              <div className="text-[10.5px] tabular-nums" style={{ color: toneColor(toneOf(c.pp)) }}>
                {formatPp(c.pp)}
              </div>
            )}
          </dd>
        </div>
      ))}
    </dl>
  );
}

function GoalBlock({ data, onEdit }: { data: CapitalGoalState; onEdit: () => void }) {
  const goal = data.goal!;
  const bar = progressBar(data.progress ?? data.progress_pct);
  const reached = (data.remaining ?? 0) <= 0;
  const onTrack = data.on_track === true;
  const barColor = reached ? "var(--c-success-ink)" : onTrack ? SERIES_MAIN : "var(--c-warning-ink)";

  return (
    <div className="mt-3 pt-3" style={{ borderTop: "1px solid var(--app-border)" }}>
      <div className="flex items-start justify-between gap-2 mb-1.5">
        <p className="text-[12px]" style={{ color: "var(--t-muted)" }}>
          Цель <b style={{ color: "var(--t-primary)" }}>{formatRub(goal.target_amount)}</b> к {longDate(goal.target_date)}{" "}
          {goal.target_date.slice(0, 4)}
        </p>
        <button
          type="button"
          onClick={onEdit}
          className="shrink-0 p-1 -m-1 transition-opacity hover:opacity-70"
          style={{ color: "var(--t-faint)" }}
          aria-label="Изменить цель"
          title="Изменить цель"
        >
          <Pencil size={13} />
        </button>
      </div>

      <div className="relative h-2 rounded-full overflow-hidden" style={{ background: "var(--app-border)" }}
           role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(data.progress ?? 0)}
           aria-label="Пройдено пути к цели">
        <div className="h-full rounded-full transition-all duration-500" style={{ width: `${bar.width}%`, background: barColor }} />
      </div>
      <div className="mt-1 flex justify-between text-[10.5px] tabular-nums" style={{ color: "var(--t-faint)" }}>
        <span>старт {formatRub(goal.start_amount)}</span>
        {!reached && <span>осталось {formatRub(data.remaining ?? 0)}</span>}
      </div>
      {bar.negative && (
        <p className="mt-1 text-[11px]" style={{ color: "var(--c-danger-fg)" }}>
          Капитал ниже точки старта — прогресс отрицательный.
        </p>
      )}

      <p className="mt-2 text-[11.5px] md:text-[12px] font-medium flex items-start gap-1.5"
         style={{ color: reached || onTrack ? "var(--c-success-fg)" : "var(--c-warning-fg)" }}>
        {reached || onTrack
          ? <Check size={13} className="mt-0.5 shrink-0" aria-hidden />
          : <TriangleAlert size={13} className="mt-0.5 shrink-0" aria-hidden />}
        <span>
          {reached
            ? "Цель достигнута"
            : onTrack
              ? data.forecast_date
                ? `Успеваете — при нынешнем темпе цель будет ${byMonth(data.forecast_date)}`
                : "Успеваете"
              : data.forecast_date
                ? `Отстаёте — при нынешнем темпе цель будет только ${byMonth(data.forecast_date)}`
                : "Отстаёте — при нынешнем темпе цель не приближается"}
        </span>
      </p>
      {!reached && (
        <p className="mt-0.5 text-[11px] tabular-nums" style={{ color: "var(--t-faint)" }}>
          Темп {formatRub(data.pace_per_month ?? 0, { sign: true })}/мес
          {(data.need_per_month ?? 0) > 0 ? ` · нужно ${formatRub(data.need_per_month ?? 0)}/мес` : ""}
        </p>
      )}
    </div>
  );
}

function GoalSheet({ open, onClose, data }: { open: boolean; onClose: () => void; data: CapitalGoalState }) {
  const goal = data.goal;
  const { mutate: save, isPending: saving } = useSetCapitalGoal();
  const { mutate: drop } = useDeleteCapitalGoal();

  const [openedFor, setOpenedFor] = useState(false);
  const [amount, setAmount] = useState("");
  const [targetDate, setTargetDate] = useState("");
  const [restart, setRestart] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Форму заполняем при открытии — в рендере, не эффектом.
  if (open !== openedFor) {
    setOpenedFor(open);
    if (open) {
      setAmount(goal ? String(Math.round(goal.target_amount)) : "");
      setTargetDate(goal?.target_date ?? "");
      setRestart(false);
      setError(null);
    }
  }

  const startFor = !goal || restart ? data.current_capital : goal.start_amount;

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const value = parseAmount(amount);
    if (value === null) { setError("Укажите сумму цели"); return; }
    if (value <= startFor) {
      setError(`Цель должна быть больше ${!goal || restart ? "текущего капитала" : "суммы на старте"} — ${formatRub(startFor)}`);
      return;
    }
    if (!targetDate) { setError("Укажите дату"); return; }
    if (targetDate <= todayISO()) { setError("Дата должна быть в будущем"); return; }
    save({ target_amount: value, target_date: targetDate, restart }, {
      onSuccess: onClose,
      onError: (err) => setError(errorMessage(err, "Не удалось сохранить цель")),
    });
  }

  return (
    <BottomSheet
      open={open}
      onClose={onClose}
      title={goal ? "Цель по капиталу" : "Поставить цель"}
      detent="half"
      onSubmit={submit}
      footer={
        <div className="flex items-center gap-2">
          {goal && (
            <Button type="button" variant="ghost" onClick={() => { drop(); onClose(); }}>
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
          <label htmlFor="capital-goal-amount" className="block text-[12px] mb-1.5" style={{ color: "var(--t-muted)" }}>
            Какой капитал хочу
          </label>
          <input
            id="capital-goal-amount"
            type="text"
            inputMode="text"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            placeholder="1 000 000"
            className="w-full px-3 py-2.5 rounded-xl text-[15px] tabular-nums outline-none"
            style={fieldStyle}
          />
          <p className="text-[11px] mt-1" style={{ color: "var(--t-faint)" }}>
            Можно и в минусе: например, −100 000, если сейчас долгов больше.
          </p>
        </div>
        <div>
          <label htmlFor="capital-goal-date" className="block text-[12px] mb-1.5" style={{ color: "var(--t-muted)" }}>
            К какой дате
          </label>
          <input
            id="capital-goal-date"
            type="date"
            value={targetDate}
            onChange={(e) => setTargetDate(e.target.value)}
            className="w-full px-3 py-2.5 rounded-xl text-[15px] outline-none"
            style={fieldStyle}
          />
        </div>
        {goal && (
          <Switch
            checked={restart}
            onChange={setRestart}
            label="Начать отсчёт заново"
            description={`Старт станет ${formatRub(data.current_capital)} — сегодняшний капитал. Сейчас старт ${formatRub(goal.start_amount)} от ${longDate(goal.start_date)}.`}
          />
        )}
        <p className="text-[11px] leading-relaxed" style={{ color: "var(--t-faint)" }}>
          Капитал — активы минус долги, та же цифра, что в «Финансах». Прогресс —
          доля пути от старта ({formatRub(startFor)}) до цели: ушли ниже старта —
          он отрицательный.
        </p>
        {error && <p className="text-[12px]" style={{ color: "var(--c-danger-fg)" }}>{error}</p>}
      </div>
    </BottomSheet>
  );
}
