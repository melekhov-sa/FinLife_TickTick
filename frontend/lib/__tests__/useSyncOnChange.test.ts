import { createElement, useState } from "react";
import { renderToString } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { useSyncOnChange } from "@/hooks/useSyncOnChange";

// Подстройка «доход → очистить цель», как в CreateOperationModal.
// Рендер на сервере: хватает, чтобы проверить первый рендер и смену
// значения прямо в рендере, без браузера.

type Opts = Parameters<typeof useSyncOnChange>[2];

/** Форма открыта сразу с типом `startType` и целью `initialGoal`. */
function GoalForm({ startType, initialGoal, opts }: { startType: string; initialGoal: string; opts?: Opts }) {
  const [type] = useState(startType);
  const [goal, setGoal] = useState(initialGoal);
  useSyncOnChange([type], () => { if (type === "INCOME") setGoal(""); }, opts);
  return `${type}:${goal || "—"}`;
}

/** Тип меняется после открытия: EXPENSE → INCOME. */
function SwitchToIncome({ initialGoal, opts }: { initialGoal: string; opts?: Opts }) {
  const [type, setType] = useState("EXPENSE");
  if (type === "EXPENSE") setType("INCOME");
  const [goal, setGoal] = useState(initialGoal);
  useSyncOnChange([type], () => { if (type === "INCOME") setGoal(""); }, opts);
  return `${type}:${goal || "—"}`;
}

const render = (el: Parameters<typeof renderToString>[0]) => renderToString(el);

describe("useSyncOnChange", () => {
  it("по умолчанию срабатывает и при открытии формы", () => {
    expect(render(createElement(GoalForm, { startType: "INCOME", initialGoal: "7" }))).toBe("INCOME:—");
  });

  it("skipFirst: при открытии не трогает переданное значение", () => {
    const html = render(createElement(GoalForm, { startType: "INCOME", initialGoal: "7", opts: { skipFirst: true } }));
    expect(html).toBe("INCOME:7");
  });

  it("skipFirst: смена значения после открытия всё так же срабатывает", () => {
    const html = render(createElement(SwitchToIncome, { initialGoal: "7", opts: { skipFirst: true } }));
    expect(html).toBe("INCOME:—");
  });
});
