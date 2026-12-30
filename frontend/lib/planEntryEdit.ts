/**
 * Перенос и правка записи «Плана» — одно место на «План», главную и окно
 * записи.
 *
 * Ручка зависит от типа, и это важно: у записи kind="task" в поле id лежит
 * task_id, а у task_occ / event / planned_op — id ВХОЖДЕНИЯ. Окно
 * «Перенести» когда-то всегда било в PATCH /tasks/{entry.id}; его починили,
 * а окно записи (тап по названию) продолжало: срок повторяющейся задачи
 * «сохранялся», но двигалась обычная задача с тем же номером, если такая
 * находилась, а само повторение оставалось на месте. Поэтому ручки здесь,
 * а не в каждом окне своя копия.
 */

import type { QueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Schemas } from "@/types/contract";

/**
 * Время сохраняется только у обычной задачи: у остальных ручек в теле
 * запроса есть лишь new_date, да и колонки времени у вхождений нет.
 */
export function rescheduleEntryRequest(
  kind: string,
  id: number,
  newDate: string,
  newTime?: string | null,
) {
  if (kind === "task") {
    return api.patch(`/api/v2/tasks/${id}`, { due_date: newDate, due_time: newTime || null });
  }
  if (kind === "task_occ") {
    return api.post(`/api/v2/task-occurrences/${id}/reschedule`, { new_date: newDate });
  }
  if (kind === "event") {
    return api.post(`/api/v2/events/occurrences/${id}/reschedule`, { new_date: newDate });
  }
  if (kind === "planned_op") {
    return api.patch(`/api/v2/planned-ops/occurrences/${id}`, { scheduled_date: newDate });
  }
  throw new Error("Unsupported kind: " + kind);
}

/** Время переносится только у обычной задачи — см. rescheduleEntryRequest. */
export function supportsTime(kind: string): boolean {
  return kind === "task";
}

/**
 * Что перечитать после переноса.
 *
 * Общее для модалки, окна записи и перетаскивания: раньше мышью
 * обновлялись только план и дашборд, и страница «Плановые операции»
 * оставалась со старой датой до перезагрузки.
 */
export function invalidateAfterReschedule(qc: QueryClient, kind: string) {
  qc.invalidateQueries({ queryKey: ["plan"] });
  qc.invalidateQueries({ queryKey: ["plan-calendar"] });
  qc.invalidateQueries({ queryKey: ["dashboard"] });
  if (kind === "planned_op") {
    // Перенос операции сдвигает и план в бюджете, и ближайшие платежи.
    qc.invalidateQueries({ queryKey: ["planned-ops"] });
    qc.invalidateQueries({ queryKey: ["budget"] });
  }
  if (kind === "task_occ") {
    qc.invalidateQueries({ queryKey: ["tasks"] });
  }
}

/** Поля окна записи (EntryDetailModal) — как их видит форма. */
export interface EntryForm {
  title: string;
  dueDate: string;
  dueTime: string;
  categoryId: number | null;
  listId: number | null;
  /** Цель года «задачи» (раздел «Год»). */
  yearGoalId: number | null;
  note: string;
}

export type EntryEdit =
  | { type: "none" }
  | { type: "task"; body: Schemas["UpdateTaskRequest"] }
  | { type: "occurrence"; newDate: string };

/**
 * Что отправить по «Сохранить».
 *
 * У вхождения повторяющейся задачи своё — только дата этого раза:
 * название, категория и заметка живут в шаблоне, времени у вхождения нет.
 * Окно эти поля у него и не показывает; здесь они не уходят, даже если
 * форма что-то в них держит.
 */
export function entryEdit(kind: string, initial: EntryForm, form: EntryForm): EntryEdit {
  if (kind === "task_occ") {
    if (!form.dueDate || form.dueDate === initial.dueDate) return { type: "none" };
    return { type: "occurrence", newDate: form.dueDate };
  }
  if (kind !== "task") return { type: "none" };

  const body: Schemas["UpdateTaskRequest"] = {};
  const title = form.title.trim();
  if (title !== initial.title) body.title = title;
  if (form.dueDate !== initial.dueDate) body.due_date = form.dueDate || null;
  if (form.dueTime !== initial.dueTime) body.due_time = form.dueTime || null;
  if (form.categoryId !== initial.categoryId) body.category_id = form.categoryId;
  if (form.listId !== initial.listId) body.list_id = form.listId;
  if (form.yearGoalId !== initial.yearGoalId) body.year_goal_id = form.yearGoalId;
  if (form.note !== initial.note) body.note = form.note || null;
  return Object.keys(body).length > 0 ? { type: "task", body } : { type: "none" };
}

/** Запрос по плану правки: id — тот, что у записи (задачи или вхождения). */
export function saveEntryEdit(id: number, edit: Exclude<EntryEdit, { type: "none" }>) {
  if (edit.type === "occurrence") return rescheduleEntryRequest("task_occ", id, edit.newDate);
  return api.patch(`/api/v2/tasks/${id}`, edit.body);
}
