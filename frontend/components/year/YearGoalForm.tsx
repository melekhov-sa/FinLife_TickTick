"use client";

/**
 * Форма цели года: новая (сначала тип, потом поля) и правка (название и
 * цель; тип и событие у цели не меняются — это была бы другая цель).
 */
import { useState } from "react";
import { BottomSheet } from "@/components/ui/BottomSheet";
import { Button } from "@/components/primitives/Button";
import { ConfirmDialog } from "@/components/primitives/ConfirmDialog";
import { Select } from "@/components/ui/Select";
import { errorMessage } from "@/lib/formErrors";
import {
  ENABLED_KINDS, KIND_META, eventOptionLabel, parseGoalNumber, type YearGoal, type YearGoalKind,
} from "@/lib/yearGoals";
import {
  useCreateYearGoal, useDeleteYearGoal, useEventGoalOptions, useUpdateYearGoal,
} from "@/hooks/useYearGoals";
import type { Schemas } from "@/types/contract";

const fieldStyle = {
  background: "var(--app-card-bg)",
  border: "1px solid var(--app-border)",
  color: "var(--t-primary)",
} as const;

const TARGET_LABEL: Partial<Record<YearGoalKind, (year: number) => string>> = {
  capital: (y) => `Капитал к 31 декабря ${y}`,
  credit: (y) => `Остаток по кредитам к 31 декабря ${y} — не больше`,
  weight: () => "Целевой вес, кг",
  event: () => "Сколько раз",
};

const TARGET_PLACEHOLDER: Partial<Record<YearGoalKind, string>> = {
  capital: "2 000 000",
  credit: "100 000",
  weight: "78",
  event: "90",
};

const HINT: Record<YearGoalKind, string> = {
  capital: "Старт — капитал на 1 января, даже если цель ставите посреди года. «По графику» — ровная линия от старта к цели на 31 декабря.",
  credit: "Старт — долг по кредитным кошелькам на 1 января. Новый кредит увеличивает долг и честно отбрасывает прогресс назад. «Я должен» из Долгов сюда не входит.",
  weight: "Старт — последний замер на 1 января или раньше (нет — первый замер года). Цель ниже старта — худеем, выше — набираем.",
  tasks: "Задачи добавляются из окна цели или полем «Цель года» в окне задачи. Цель не закрывается — это направление, видно, сколько сделано.",
  event: "Засчитывается каждое прошедшее вхождение, которое вы не пропустили. Пустое поле — цель равна максимуму: сколько раз событие будет в году по расписанию.",
};

export function YearGoalForm({
  open,
  onClose,
  year,
  goal,
}: {
  open: boolean;
  onClose: () => void;
  year: number;
  /** Есть — правка этой цели; нет — новая. */
  goal?: YearGoal | null;
}) {
  const create = useCreateYearGoal();
  const update = useUpdateYearGoal();
  const remove = useDeleteYearGoal();

  const [openedFor, setOpenedFor] = useState(false);
  const [kind, setKind] = useState<YearGoalKind | null>(null);
  const [title, setTitle] = useState("");
  const [target, setTarget] = useState("");
  const [eventId, setEventId] = useState<number | "">("");
  const [error, setError] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  // Форму заполняем при открытии — в рендере, не эффектом.
  if (open !== openedFor) {
    setOpenedFor(open);
    if (open) {
      setKind(goal ? goal.kind : null);
      setTitle(goal ? goal.title : "");
      setTarget(goal?.target_value != null ? String(goal.target_value).replace(".", ",") : "");
      setEventId(goal?.event_id ?? "");
      setError(null);
    }
  }

  function chooseKind(k: YearGoalKind) {
    setKind(k);
    // Название по умолчанию — имя типа; своё название не затираем.
    if (!title.trim() || ENABLED_KINDS.some((x) => KIND_META[x].label === title)) setTitle(KIND_META[k].label);
  }

  const { data: eventOptions, isLoading: eventsLoading } = useEventGoalOptions(year, open && !goal && kind === "event");
  const pickedEvent = eventOptions?.find((o) => o.event_id === eventId) ?? null;

  function chooseEvent(id: number | "") {
    const prev = eventOptions?.find((o) => o.event_id === eventId);
    const next = eventOptions?.find((o) => o.event_id === id);
    setEventId(id);
    // Название — по событию, пока своё не написали.
    if (next && (!title.trim() || title === KIND_META.event.label || title === prev?.title)) setTitle(next.title);
  }

  const needsTarget = kind !== null && kind !== "tasks";
  // У нового события пустое поле — цель по максимуму (считает сервер).
  const targetOptional = kind === "event" && !goal;
  const saving = create.isPending || update.isPending;

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!kind) { setError("Выберите тип цели"); return; }
    if (kind === "event" && !goal && eventId === "") { setError("Выберите событие"); return; }
    if (!title.trim()) { setError("Укажите название"); return; }
    let value: number | null = null;
    if (needsTarget && !(targetOptional && !target.trim())) {
      value = parseGoalNumber(target);
      if (value === null) { setError("Укажите цель числом"); return; }
    }
    const fail = (err: unknown) => setError(errorMessage(err, "Не удалось сохранить цель"));
    if (goal) {
      const body: Schemas["YearGoalUpdate"] & { id: number } = { id: goal.id, title: title.trim() };
      if (needsTarget) body.target_value = value;
      update.mutate(body, { onSuccess: onClose, onError: fail });
    } else {
      const body: Schemas["YearGoalCreate"] = {
        year, kind, title: title.trim(), target_value: needsTarget ? value : null,
        event_id: kind === "event" && eventId !== "" ? eventId : null,
      };
      create.mutate(body, { onSuccess: onClose, onError: fail });
    }
  }

  return (
    <>
      {/* Окно подтверждения ниже листа по слоям (z 100 против 9999) — лист
          на это время прячем; состояние формы остаётся. */}
      <BottomSheet
        open={open && !confirmDelete}
        onClose={onClose}
        title={goal ? "Цель года" : `Новая цель на ${year}`}
        detent="half"
        onSubmit={submit}
        footer={
          <div className="flex items-center gap-2">
            {goal && (
              <Button type="button" variant="ghost" onClick={() => setConfirmDelete(true)}>
                Снять цель
              </Button>
            )}
            <Button type="submit" className="flex-1" disabled={saving || !kind}>
              {saving ? "Сохраняю…" : goal ? "Сохранить" : "Поставить цель"}
            </Button>
          </div>
        }
      >
        <div className="space-y-4">
          {!goal && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2" role="radiogroup" aria-label="Тип цели">
              {ENABLED_KINDS.map((k) => {
                const m = KIND_META[k];
                const active = kind === k;
                return (
                  <button
                    key={k}
                    type="button"
                    role="radio"
                    aria-checked={active}
                    onClick={() => chooseKind(k)}
                    className="text-left rounded-xl p-3 transition-colors"
                    style={{
                      background: active ? "var(--app-accent-weak)" : "var(--app-card-bg)",
                      border: `1px solid ${active ? "var(--app-accent)" : "var(--app-border)"}`,
                    }}
                  >
                    <span className="text-[14px] font-semibold" style={{ color: "var(--t-primary)" }}>
                      <span className="mr-1.5" aria-hidden>{m.emoji}</span>{m.label}
                    </span>
                    <span className="block mt-0.5 text-[11.5px] leading-snug" style={{ color: "var(--t-muted)" }}>
                      {m.hint}
                    </span>
                  </button>
                );
              })}
            </div>
          )}

          {kind === "event" && !goal && (
            <div>
              <span className="block text-[12px] mb-1.5" style={{ color: "var(--t-muted)" }}>Событие</span>
              {eventsLoading ? (
                <p className="text-[13px]" style={{ color: "var(--t-muted)" }}>Загружаю события…</p>
              ) : eventOptions && eventOptions.length > 0 ? (
                <Select
                  value={eventId}
                  onChange={(v) => chooseEvent(v ? Number(v) : "")}
                  placeholder="Выберите повторяющееся событие"
                  options={eventOptions.map((o) => ({
                    value: String(o.event_id),
                    label: eventOptionLabel(o.title, o.max_count, year),
                  }))}
                />
              ) : (
                <p className="text-[13px] leading-snug" style={{ color: "var(--t-muted)" }}>
                  Повторяющихся событий нет. Заведите событие с повторением — например, тренировки два раза в неделю.
                </p>
              )}
            </div>
          )}

          {kind && (
            <div>
              <label htmlFor="year-goal-title" className="block text-[12px] mb-1.5" style={{ color: "var(--t-muted)" }}>
                Название
              </label>
              <input
                id="year-goal-title"
                type="text"
                value={title}
                maxLength={255}
                onChange={(e) => setTitle(e.target.value)}
                placeholder={kind === "tasks" ? "Например, ремонт на кухне" : KIND_META[kind].label}
                className="w-full px-3 py-2.5 rounded-xl text-[15px] outline-none"
                style={fieldStyle}
              />
            </div>
          )}

          {kind && needsTarget && (
            <div>
              <label htmlFor="year-goal-target" className="block text-[12px] mb-1.5" style={{ color: "var(--t-muted)" }}>
                {TARGET_LABEL[kind]?.(year)}
                {targetOptional && pickedEvent && pickedEvent.max_count > 0 && ` — максимум ${pickedEvent.max_count}`}
              </label>
              <input
                id="year-goal-target"
                type="text"
                inputMode="decimal"
                value={target}
                onChange={(e) => setTarget(e.target.value)}
                placeholder={targetOptional && pickedEvent && pickedEvent.max_count > 0
                  ? String(pickedEvent.max_count)
                  : TARGET_PLACEHOLDER[kind]}
                className="w-full px-3 py-2.5 rounded-xl text-[15px] tabular-nums outline-none"
                style={fieldStyle}
              />
            </div>
          )}

          {kind && (
            <p className="text-[11.5px] leading-relaxed" style={{ color: "var(--t-faint)" }}>
              {HINT[kind]}
            </p>
          )}

          {error && <p className="text-[12px]" style={{ color: "var(--c-danger-fg)" }}>{error}</p>}
        </div>
      </BottomSheet>

      <ConfirmDialog
        open={confirmDelete}
        title="Снять цель?"
        description={goal?.kind === "tasks"
          ? "Задачи останутся в Плане, просто без цели."
          : goal?.kind === "event"
            ? "Цель исчезнет из раздела «Год». Событие и его расписание не меняются."
            : "Цель исчезнет из раздела «Год». Данные (кошельки, замеры) не меняются."}
        confirmLabel="Снять"
        destructive
        onCancel={() => setConfirmDelete(false)}
        onConfirm={() => {
          setConfirmDelete(false);
          if (goal) remove.mutate(goal.id, { onSuccess: onClose, onError: (err) => setError(errorMessage(err, "Не удалось снять цель")) });
        }}
      />
    </>
  );
}
