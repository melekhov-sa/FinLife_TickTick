"use client";

import { useState, useRef, useEffect } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { BottomSheet } from "@/components/ui/BottomSheet";
import { FormRow } from "@/components/ui/FormRow";
import { Select } from "@/components/ui/Select";
import { RichNoteEditor } from "@/components/ui/RichNoteEditorLazy";
import { TaskReminders } from "@/components/tasks/TaskReminders";
import { TaskAttachments } from "@/components/tasks/TaskAttachments";
import { EventReminders } from "@/components/events/EventReminders";
import type { WorkCategoryItem, TaskItem } from "@/types/api";
import { Button } from "@/components/primitives/Button";
import { DateInput } from "@/components/primitives/DateInput";
import { TimeInput } from "@/components/primitives/TimeInput";
import { useToast } from "@/components/primitives/Toast";
import { PlannedOccurrenceSheet } from "@/components/plan/PlannedOccurrenceSheet";
import type * as PlanTypes from "@/components/plan/types";
import type { Schemas } from "@/types/contract";
import { entryEdit, invalidateAfterReschedule, saveEntryEdit, type EntryEdit, type EntryForm } from "@/lib/planEntryEdit";
import { invalidateYearGoals, useTaskGoalOptions } from "@/hooks/useYearGoals";
import { GoalBadge } from "@/components/year/GoalBadge";

// Окно открывают и из «Плана», и с главной (там запись дашборда без status) —
// поэтому только общие поля, но из контракта.
type PlanEntry = Pick<PlanTypes.PlanEntry,
  "id" | "kind" | "title" | "date" | "time" | "is_done" | "is_overdue" | "category_emoji" | "meta">;

type TripListOption = Pick<Schemas["ListCard"], "id" | "title" | "list_type">;

interface Props {
  entry: PlanEntry;
  onClose: () => void;
  /** Плановый платёж: «Выполнить» из окна (запись — с суммой из поля). */
  onExecute?: (entry: PlanEntry) => void;
}

export function EntryDetailModal({ entry, onClose, onExecute }: Props) {
  // Плановый платёж — своё окно: сумма и дата этого раза.
  if (entry.kind === "planned_op") {
    return (
      <PlannedOccurrenceSheet
        entry={entry}
        onClose={onClose}
        onExecute={onExecute ? (amount) => onExecute({ ...entry, meta: { ...entry.meta, amount } }) : undefined}
      />
    );
  }
  return <TaskEntryDetail entry={entry} onClose={onClose} />;
}

function TaskEntryDetail({ entry, onClose }: Props) {
  const qc = useQueryClient();
  const { toast } = useToast();
  const isTask = entry.kind === "task" || entry.kind === "task_occ";
  const isEvent = entry.kind === "event";
  const editable = isTask && !entry.is_done;
  // Вхождение повторяющейся задачи: в id — номер вхождения, своё у него
  // только дата этого раза. Название, категория и заметка — в шаблоне,
  // времени нет вовсе. Раньше окно показывало все поля и слало
  // PATCH /tasks/{id}: «Сохранено», а двигалась чужая задача с тем же
  // номером (см. lib/planEntryEdit.ts).
  const isOccurrence = entry.kind === "task_occ";
  const editableTask = editable && !isOccurrence;

  const initialCategoryId = typeof entry.meta.category_id === "number" ? entry.meta.category_id : null;
  const initialListId = typeof entry.meta.list_id === "number" ? (entry.meta.list_id as number) : null;
  const initialYearGoalId = typeof entry.meta.year_goal_id === "number" ? (entry.meta.year_goal_id as number) : null;
  const metaNote = typeof entry.meta.note === "string" ? (entry.meta.note as string) : "";

  const [title, setTitle] = useState(entry.title);
  const [dueDate, setDueDate] = useState((entry.date ?? (entry.meta.due_date as string) ?? ""));
  const [dueTime, setDueTime] = useState((entry.time ?? (entry.meta.due_time as string) ?? ""));
  const [categoryId, setCategoryId] = useState<number | null>(initialCategoryId);
  const [listId, setListId] = useState<number | "">(initialListId ?? "");
  const [yearGoalId, setYearGoalId] = useState<number | "">(initialYearGoalId ?? "");
  const [note, setNote] = useState(metaNote);
  const [noteEdited, setNoteEdited] = useState(false);
  const [initialNote, setInitialNote] = useState(metaNote);

  const formRef = useRef<HTMLFormElement | null>(null);

  // Fetch full task to get note (only for `task`, occurrence note lives on template).
  const { data: taskFull } = useQuery<TaskItem>({
    queryKey: ["task", entry.id],
    queryFn: () => api.get<TaskItem>(`/api/v2/tasks/${entry.id}`),
    staleTime: 30_000,
    enabled: entry.kind === "task" && !entry.is_done && !metaNote,
  });

  // Hydrate the note from full task once it arrives (only if user hasn't started editing).
  /* eslint-disable react-hooks/set-state-in-effect */
  useEffect(() => {
    if (taskFull && taskFull.note !== null && !noteEdited) {
      setInitialNote(taskFull.note);
      setNote(taskFull.note);
    }
  }, [taskFull, noteEdited]);
  /* eslint-enable react-hooks/set-state-in-effect */

  const { data: categories } = useQuery<WorkCategoryItem[]>({
    queryKey: ["work-categories"],
    queryFn: () => api.get<WorkCategoryItem[]>("/api/v2/work-categories"),
    staleTime: 5 * 60_000,
    enabled: editableTask,
  });
  const activeCategories = categories ?? [];

  const { data: tripLists } = useQuery<TripListOption[]>({
    queryKey: ["shared-lists", "trip"],
    queryFn: async () => {
      const all = await api.get<TripListOption[]>("/api/v2/lists");
      return all.filter((l) => l.list_type === "trip");
    },
    staleTime: 60_000,
    enabled: editableTask,
  });

  const { data: taskGoals } = useTaskGoalOptions(editableTask || initialYearGoalId !== null);
  // Золотая плашка — по выбранной цели (меняется вместе с полем).
  const shownGoalId = editableTask ? (yearGoalId || null) : initialYearGoalId;
  const shownGoalTitle = shownGoalId !== null ? taskGoals?.find((g) => g.id === shownGoalId)?.title : undefined;

  const { mutate: updateTask, isPending: updating } = useMutation({
    mutationFn: (edit: Exclude<EntryEdit, { type: "none" }>) => saveEntryEdit(entry.id, edit),
    onSuccess: () => {
      invalidateAfterReschedule(qc, entry.kind);
      if (entry.kind === "task") qc.invalidateQueries({ queryKey: ["task", entry.id] });
      invalidateYearGoals(qc);
      toast({ title: "Сохранено", variant: "success" });
      onClose();
    },
    onError: (err: Error) => {
      toast({ title: "Ошибка", description: err.message, variant: "danger" });
    },
  });

  // Title textarea — auto-resize to fit content so long titles wrap and stay fully visible
  const titleRef = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    const el = titleRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight}px`;
  }, [title]);

  function handleSave() {
    const initial: EntryForm = {
      title: entry.title,
      dueDate: entry.date ?? (entry.meta.due_date as string) ?? "",
      dueTime: entry.time ?? (entry.meta.due_time as string) ?? "",
      categoryId: initialCategoryId,
      listId: initialListId,
      yearGoalId: initialYearGoalId,
      note: initialNote,
    };
    const edit = entryEdit(entry.kind, initial, {
      title, dueDate, dueTime, categoryId, listId: listId || null, yearGoalId: yearGoalId || null, note,
    });
    if (edit.type === "none") onClose();
    else updateTask(edit);
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!editable) return;
    handleSave();
  }

  // Ctrl/Cmd + Enter
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (!editable) return;
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        formRef.current?.requestSubmit();
      }
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [editable]);

  return (
    <BottomSheet
      open
      onClose={onClose}
      title={isEvent ? "Событие" : "Задача"}
      onSubmit={editable ? handleSubmit : undefined}
      footer={
        editable ? (
          <Button
            type="submit"
            variant="primary"
            size="md"
            loading={updating}
            disabled={!title.trim() || (isOccurrence && !dueDate)}
            fullWidth
          >
            Сохранить
          </Button>
        ) : isTask && entry.is_done ? (
          <p className="text-center text-[13px] text-emerald-600 dark:text-emerald-400 font-medium">Задача выполнена</p>
        ) : null
      }
    >
      <div
        className="space-y-3 md:space-y-4"
        ref={(el) => {
          if (el && !formRef.current) {
            const f = el.closest("form");
            if (f instanceof HTMLFormElement) formRef.current = f;
          }
        }}
      >
        {/* Задача цели года — золотая плашка */}
        {shownGoalId !== null && <GoalBadge title={shownGoalTitle} />}

        {/* Title */}
        <FormRow
          label="Название"
          required={editableTask}
          hint={editable && isOccurrence ? (
            <>
              Повторяющаяся задача: здесь переносится только этот раз. Название,
              категория и заметка — в{" "}
              <a href="/recurring-tasks" style={{ color: "var(--app-accent)" }}>«Повторяющихся задачах»</a>.
            </>
          ) : undefined}
        >
          {editableTask ? (
            <textarea
              ref={titleRef}
              value={title}
              onChange={e => setTitle(e.target.value)}
              rows={1}
              className="w-full px-3 py-2 text-base rounded-xl border focus:outline-none focus:border-[var(--app-accent)] transition-colors bg-white dark:bg-white/[0.05] border-slate-300 dark:border-white/[0.08] text-slate-800 dark:text-white/85 resize-none overflow-hidden leading-snug"
            />
          ) : (
            <p className="text-[15px] font-medium pt-1.5" style={{ color: "var(--t-primary)" }}>
              {entry.category_emoji && <span className="mr-1.5">{entry.category_emoji}</span>}
              {entry.title}
            </p>
          )}
        </FormRow>

        {/* Due date — tasks only */}
        {editable && (
          <FormRow label="Дата">
            <DateInput
              value={dueDate}
              onChange={setDueDate}
            />
          </FormRow>
        )}

        {/* Time — у вхождения времени нет: поле «сохранялось» бы в никуда */}
        {editableTask ? (
          <FormRow label="Время" hint="Необязательно">
            <TimeInput
              value={dueTime}
              onChange={setDueTime}
            />
          </FormRow>
        ) : entry.time ? (
          <FormRow label="Время">
            <p className="text-[14px] pt-2" style={{ color: "var(--t-secondary)" }}>{entry.time}</p>
          </FormRow>
        ) : null}

        {/* Category — tasks only (у вхождения она в шаблоне) */}
        {editableTask && (
          <FormRow label="Категория">
            <Select
              value={categoryId !== null ? String(categoryId) : ""}
              onChange={(v) => setCategoryId(v ? Number(v) : null)}
              options={[
                { value: "", label: "— без категории —" },
                ...activeCategories.map((c) => ({
                  value: String(c.category_id),
                  label: c.title,
                  emoji: c.emoji ?? undefined,
                })),
              ]}
              placeholder="— без категории —"
            />
          </FormRow>
        )}

        {/* Trip list — tasks only */}
        {editableTask && tripLists && tripLists.length > 0 && (
          <FormRow label="Поездка" hint="Опционально — привязать к списку поездки">
            <Select
              value={listId}
              onChange={(v) => setListId(v ? Number(v) : "")}
              placeholder="— без списка —"
              options={[
                { value: "", label: "— без списка —" },
                ...tripLists.map((l) => ({ value: String(l.id), label: l.title })),
              ]}
            />
          </FormRow>
        )}

        {/* Цель года — обычная задача (раздел «Год») */}
        {editableTask && taskGoals && (taskGoals.length > 0 || initialYearGoalId !== null) && (
          <FormRow label="Цель года" hint="Опционально — задача войдёт в большую цель">
            <Select
              value={yearGoalId}
              onChange={(v) => setYearGoalId(v ? Number(v) : "")}
              placeholder="— без цели —"
              options={[
                { value: "", label: "— без цели —" },
                ...taskGoals.map((g) => ({ value: String(g.id), label: `${g.title} · ${g.year}` })),
              ]}
            />
          </FormRow>
        )}

        {/* Note — tasks only (заметка вхождения — в шаблоне, сюда не грузится) */}
        {editableTask && (
          <FormRow label="Заметка">
            <RichNoteEditor
              value={note}
              onChange={(v) => { setNote(v); setNoteEdited(true); }}
              placeholder="Опишите задачу…"
              minHeight={100}
            />
          </FormRow>
        )}

        {/* Файлы — только у обычной задачи: вложения висят на самой задаче,
            у вхождения повторяющейся своего id нет. Переехали сюда со
            страницы «Задачи», когда её убрали: другого места прикрепить
            файл к задаче в приложении не осталось. */}
        {entry.kind === "task" && (
          <FormRow label="Файлы">
            <TaskAttachments taskId={entry.id} disabled={entry.is_done} />
          </FormRow>
        )}

        {/* Reminders — regular tasks only (task_occ reminders live on template) */}
        {entry.kind === "task" && (
          <FormRow label="Напоминания">
            <TaskReminders
              taskId={entry.id}
              dueDate={dueDate || null}
              dueTime={dueTime || null}
              disabled={entry.is_done}
            />
          </FormRow>
        )}

        {/* Reminders — events */}
        {entry.kind === "event" && typeof entry.meta.event_id === "number" && (
          <FormRow label="Напоминания">
            <EventReminders
              eventId={entry.meta.event_id as number}
              startTime={entry.time ?? null}
            />
          </FormRow>
        )}

        {/* Overdue warning */}
        {entry.is_overdue && !entry.is_done && (
          <div className="flex items-center gap-2 px-3 py-2 rounded-lg bg-red-50 dark:bg-red-500/10 text-red-600 dark:text-red-400 text-[13px] font-medium">
            Просрочено
          </div>
        )}
      </div>
    </BottomSheet>
  );
}
