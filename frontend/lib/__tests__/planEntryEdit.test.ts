import { beforeEach, describe, expect, it, vi } from "vitest";

const calls: { method: string; path: string; body: unknown }[] = [];
vi.mock("@/lib/api", () => ({
  api: {
    patch: vi.fn(async (path: string, body: unknown) => { calls.push({ method: "PATCH", path, body }); }),
    post: vi.fn(async (path: string, body: unknown) => { calls.push({ method: "POST", path, body }); }),
  },
}));

import { entryEdit, rescheduleEntryRequest, saveEntryEdit, type EntryForm } from "@/lib/planEntryEdit";

const initial: EntryForm = {
  title: "Полить цветы",
  dueDate: "2026-12-30",
  dueTime: "",
  categoryId: null,
  listId: null,
  yearGoalId: null,
  note: "",
};

beforeEach(() => { calls.length = 0; });

describe("rescheduleEntryRequest — ручка по типу записи", () => {
  it("обычная задача — PATCH задачи с датой и временем", async () => {
    await rescheduleEntryRequest("task", 7, "2027-01-02", "09:30");
    expect(calls).toEqual([{ method: "PATCH", path: "/api/v2/tasks/7", body: { due_date: "2027-01-02", due_time: "09:30" } }]);
  });

  it("повторяющаяся — перенос вхождения, не PATCH задачи", async () => {
    await rescheduleEntryRequest("task_occ", 7, "2027-01-02");
    expect(calls).toEqual([{ method: "POST", path: "/api/v2/task-occurrences/7/reschedule", body: { new_date: "2027-01-02" } }]);
  });

  it("событие и плановая операция — свои ручки", async () => {
    await rescheduleEntryRequest("event", 3, "2027-01-02");
    await rescheduleEntryRequest("planned_op", 4, "2027-01-02");
    expect(calls.map((c) => `${c.method} ${c.path}`)).toEqual([
      "POST /api/v2/events/occurrences/3/reschedule",
      "PATCH /api/v2/planned-ops/occurrences/4",
    ]);
  });

  it("неизвестный тип — ошибка, а не тихий PATCH задачи", () => {
    expect(() => rescheduleEntryRequest("habit", 1, "2027-01-02")).toThrow();
  });
});

describe("entryEdit — что отправит окно записи", () => {
  it("ничего не поменяли — запроса нет", () => {
    expect(entryEdit("task", initial, initial)).toEqual({ type: "none" });
    expect(entryEdit("task_occ", initial, initial)).toEqual({ type: "none" });
  });

  it("задача: уходят только изменённые поля", () => {
    const form = { ...initial, title: "  Полить фикус ", dueDate: "2027-01-05", note: "<p>раз в неделю</p>" };
    expect(entryEdit("task", initial, form)).toEqual({
      type: "task",
      body: { title: "Полить фикус", due_date: "2027-01-05", note: "<p>раз в неделю</p>" },
    });
  });

  it("задача: цель года ставится и снимается", () => {
    expect(entryEdit("task", initial, { ...initial, yearGoalId: 4 })).toEqual({ type: "task", body: { year_goal_id: 4 } });
    const linked = { ...initial, yearGoalId: 4 };
    expect(entryEdit("task", linked, { ...linked, yearGoalId: null })).toEqual({ type: "task", body: { year_goal_id: null } });
    expect(entryEdit("task_occ", initial, { ...initial, yearGoalId: 4 })).toEqual({ type: "none" });
  });

  it("задача: очищенное время уходит как null", () => {
    const withTime = { ...initial, dueTime: "10:00" };
    expect(entryEdit("task", withTime, { ...withTime, dueTime: "" })).toEqual({ type: "task", body: { due_time: null } });
  });

  // Баг: у вхождения в id лежит номер вхождения, а окно слало
  // PATCH /tasks/{id}. «Сохранено» приходило, если находилась обычная
  // задача с тем же номером, — двигалась она, а повторение оставалось.
  it("повторяющаяся: новая дата — перенос этого раза", () => {
    expect(entryEdit("task_occ", initial, { ...initial, dueDate: "2027-01-03" }))
      .toEqual({ type: "occurrence", newDate: "2027-01-03" });
  });

  it("повторяющаяся: поля шаблона окно не отправляет", () => {
    const form = { ...initial, title: "Другое", dueTime: "08:00", categoryId: 5, note: "x" };
    expect(entryEdit("task_occ", initial, form)).toEqual({ type: "none" });
  });

  it("повторяющаяся: дату не снять — без даты вхождения не бывает", () => {
    expect(entryEdit("task_occ", initial, { ...initial, dueDate: "" })).toEqual({ type: "none" });
  });

  it("событие и привычка из окна не правятся", () => {
    const form = { ...initial, title: "Другое" };
    expect(entryEdit("event", initial, form)).toEqual({ type: "none" });
    expect(entryEdit("habit", initial, form)).toEqual({ type: "none" });
  });
});

describe("saveEntryEdit — запрос по плану правки", () => {
  it("повторяющаяся задача никогда не бьёт в PATCH /tasks", async () => {
    await saveEntryEdit(42, { type: "occurrence", newDate: "2027-01-03" });
    expect(calls).toEqual([{ method: "POST", path: "/api/v2/task-occurrences/42/reschedule", body: { new_date: "2027-01-03" } }]);
  });

  it("обычная задача — PATCH с телом из плана", async () => {
    await saveEntryEdit(9, { type: "task", body: { title: "Новое" } });
    expect(calls).toEqual([{ method: "PATCH", path: "/api/v2/tasks/9", body: { title: "Новое" } }]);
  });
});
