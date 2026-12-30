"use client";

/**
 * Окно цели года. У капитала, кредитов и веса — график факта и плана и
 * цифры «старт / сейчас / по графику / цель». У события — «сделано /
 * пропущено / максимум / по графику / цель». У цели-задач — её задачи:
 * отметить выполненной можно прямо здесь, «+ Задача» создаёт новую уже в
 * этой цели.
 */
import dynamic from "next/dynamic";
import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Check, Pencil, Plus } from "lucide-react";
import { BottomSheet } from "@/components/ui/BottomSheet";
import { Button } from "@/components/primitives/Button";
import { Skeleton } from "@/components/primitives/Skeleton";
import { useToast } from "@/components/primitives/Toast";
import { CreateTaskModal } from "@/components/modals/lazy";
import { completeTaskLike, uncompleteTaskLike } from "@/lib/completion";
import { formatRubShort, shortDate } from "@/lib/stats";
import {
  KIND_META, TONE_COLOR, formatGoalValue, goalHeadline, paceLabel, progressPercent, type YearGoal,
} from "@/lib/yearGoals";
import { invalidateYearGoals, useYearGoalDetail, type YearGoalDetail } from "@/hooks/useYearGoals";

const YearGoalChart = dynamic(
  () => import("@/components/year/YearGoalChart").then((m) => m.YearGoalChart),
  { ssr: false, loading: () => <div style={{ height: 190 }} aria-hidden /> },
);

function axisFormat(goal: YearGoal): (v: number) => string {
  if (goal.unit === "rub") return (v) => formatRubShort(v);
  return (v) => String(Math.round(v * 10) / 10).replace(".", ",");
}

function numberRows(goal: YearGoal): [string, string][] {
  const v = (x: number | null) => formatGoalValue(goal.unit, x);
  if (goal.kind === "event") {
    const rows: [string, string][] = [
      ["Сделано", v(goal.event_done)],
      ["Пропущено", v(goal.event_skipped)],
      ["Максимум в году", v(goal.event_max)],
    ];
    if (goal.expected_value !== null) rows.push(["По графику на сегодня", v(goal.expected_value)]);
    rows.push(["Цель", v(goal.target_value)]);
    return rows;
  }
  const rows: [string, string][] = [
    ["Старт, 1 января", v(goal.start_value)],
    ["Сейчас", v(goal.current_value)],
  ];
  if (goal.expected_value !== null) rows.push(["По графику на сегодня", v(goal.expected_value)]);
  rows.push([goal.kind === "credit" ? "Цель — не больше" : "Цель, 31 декабря", v(goal.target_value)]);
  return rows;
}

function Numbers({ goal }: { goal: YearGoal }) {
  const rows = numberRows(goal);
  return (
    <dl className="grid grid-cols-2 gap-x-3 gap-y-2 mt-3">
      {rows.map(([label, value]) => (
        <div key={label} className="min-w-0">
          <dt className="text-[11px]" style={{ color: "var(--t-faint)" }}>{label}</dt>
          <dd className="text-[14px] font-semibold tabular-nums" style={{ color: "var(--t-primary)" }}>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function TaskList({ detail, onAdd }: { detail: YearGoalDetail; onAdd: () => void }) {
  const qc = useQueryClient();
  const { toast } = useToast();
  const [busy, setBusy] = useState<number | null>(null);

  async function toggle(id: number, done: boolean) {
    setBusy(id);
    try {
      await (done ? uncompleteTaskLike("task", id) : completeTaskLike("task", id));
      invalidateYearGoals(qc);
      qc.invalidateQueries({ queryKey: ["plan"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    } catch {
      toast({ title: "Не удалось отметить задачу", variant: "danger" });
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="mt-3">
      {detail.tasks.length === 0 ? (
        <p className="text-[13px] py-3" style={{ color: "var(--t-muted)" }}>
          В цели пока нет задач. Добавьте первую — или выберите эту цель в поле «Цель года» у задачи в Плане.
        </p>
      ) : (
        <ul className="divide-y" style={{ borderColor: "var(--app-border)" }}>
          {detail.tasks.map((t) => (
            <li key={t.id} className="flex items-center gap-2.5 py-2" style={{ borderColor: "var(--app-border)" }}>
              <button
                type="button"
                onClick={() => toggle(t.id, t.is_done)}
                disabled={busy === t.id}
                aria-label={t.is_done ? "Вернуть в работу" : "Отметить выполненной"}
                className="shrink-0 w-[18px] h-[18px] rounded-full border-[1.5px] flex items-center justify-center transition-colors"
                style={{
                  borderColor: t.is_done ? "var(--c-success-ink)" : t.is_overdue ? "var(--c-danger-ink)" : "var(--t-faint)",
                  background: t.is_done ? "var(--c-success-ink)" : "transparent",
                }}
              >
                {t.is_done && <Check size={11} strokeWidth={3} color="#fff" aria-hidden />}
              </button>
              <span
                className={`flex-1 min-w-0 text-[14px] ${t.is_done ? "line-through" : ""}`}
                style={{ color: t.is_done ? "var(--t-muted)" : "var(--t-primary)" }}
              >
                {t.title}
              </span>
              {t.due_date && !t.is_done && (
                <span className="shrink-0 text-[11.5px] tabular-nums"
                      style={{ color: t.is_overdue ? "var(--c-danger-fg)" : "var(--t-faint)" }}>
                  {shortDate(t.due_date)}
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
      <Button type="button" variant="secondary" size="sm" className="mt-2" leftIcon={<Plus size={14} />} onClick={onAdd}>
        Задача
      </Button>
    </div>
  );
}

export function YearGoalSheet({
  goal,
  onClose,
  onEdit,
}: {
  goal: YearGoal;
  onClose: () => void;
  onEdit: () => void;
}) {
  const { data: detail, isLoading } = useYearGoalDetail(goal.id);
  const [addingTask, setAddingTask] = useState(false);
  // Свежие цифры — из окна; пока грузится — те, что были на карточке.
  const g = detail?.goal ?? goal;
  const pace = paceLabel(g);
  const pct = progressPercent(g);
  const isMetric = g.kind === "capital" || g.kind === "credit" || g.kind === "weight";

  return (
    <>
      <BottomSheet
        open={!addingTask}
        onClose={onClose}
        title={g.title}
        detent="full"
        footer={
          <Button type="button" variant="secondary" fullWidth leftIcon={<Pencil size={14} />} onClick={onEdit}>
            Изменить цель
          </Button>
        }
      >
        <p className="text-[12px]" style={{ color: "var(--t-faint)" }}>
          {KIND_META[g.kind].emoji} {KIND_META[g.kind].label} · {g.year}
        </p>
        <p className="mt-1 text-[15px] font-semibold tabular-nums" style={{ color: "var(--t-primary)" }}>
          {goalHeadline(g)}
          {pct !== null && <span className="ml-2 text-[13px]" style={{ color: "var(--t-muted)" }}>{Math.round(pct)}%</span>}
        </p>
        {pace && <p className="mt-0.5 text-[13px] font-medium" style={{ color: TONE_COLOR[pace.tone] }}>{pace.text}</p>}

        {isMetric && (
          <>
            {isLoading ? (
              <Skeleton className="mt-3 h-[190px] w-full rounded-xl" />
            ) : detail && detail.points.length > 0 ? (
              <div className="mt-3">
                <YearGoalChart
                  year={g.year}
                  points={detail.points}
                  plan={detail.plan}
                  format={(v) => formatGoalValue(g.unit, v)}
                  axisFormat={axisFormat(g)}
                />
                <div className="mt-1 flex gap-4 text-[11px]" style={{ color: "var(--t-muted)" }}>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="inline-block w-3 h-[2px] rounded" style={{ background: "var(--chart-accent, #6366F1)" }} />
                    факт
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="inline-block w-3 border-t border-dashed" style={{ borderColor: "var(--t-faint)" }} />
                    план — ровно к цели
                  </span>
                </div>
              </div>
            ) : (
              <p className="mt-3 text-[13px]" style={{ color: "var(--t-muted)" }}>
                {g.status === "not_started" ? "График появится, когда начнётся год." : "Пока нечего показать на графике."}
              </p>
            )}
            <Numbers goal={g} />
          </>
        )}

        {g.kind === "event" && (
          g.event_max === null ? (
            <p className="mt-3 text-[13px] leading-snug" style={{ color: "var(--t-muted)" }}>
              Событие удалено — цель больше не считается. Снять её можно в «Изменить цель».
            </p>
          ) : (
            <>
              {g.event_title && g.event_title !== g.title && (
                <p className="mt-2 text-[12px]" style={{ color: "var(--t-muted)" }}>Событие «{g.event_title}»</p>
              )}
              <Numbers goal={g} />
            </>
          )
        )}

        {g.kind === "tasks" && (
          isLoading || !detail
            ? <Skeleton className="mt-3 h-24 w-full rounded-xl" />
            : <TaskList detail={detail} onAdd={() => setAddingTask(true)} />
        )}
      </BottomSheet>

      {addingTask && (
        <CreateTaskModal initialYearGoalId={goal.id} onClose={() => setAddingTask(false)} />
      )}
    </>
  );
}
