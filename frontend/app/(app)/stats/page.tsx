"use client";

/**
 * Статистика: деньги, задачи, события, привычки за неделю / месяц /
 * квартал / год. Текущий период сравнивается с тем же отрезком прошлого.
 * Расчёты — на сервере (/api/v2/stats/*), здесь только показ.
 */

import { useState } from "react";
import { PageHeader } from "@/components/primitives/PageHeader";
import { PeriodSwitcher, type PeriodScope } from "@/components/primitives/PeriodSwitcher";
import { Tabs } from "@/components/primitives/Tabs";
import { Skeleton } from "@/components/primitives/Skeleton";
import { EmptyState } from "@/components/primitives/EmptyState";
import { MoneyTab } from "@/components/stats/MoneyTab";
import { compareLabel } from "@/lib/stats";
import { TasksTab } from "@/components/stats/TasksTab";
import { EventsTab } from "@/components/stats/EventsTab";
import { HabitsTab } from "@/components/stats/HabitsTab";
import {
  useStats,
  type EventStats,
  type HabitStats,
  type MoneyStats,
  type StatsPeriodKind,
  type StatsSection,
  type TaskStats,
} from "@/hooks/useStats";

const TABS: { id: StatsSection; label: string }[] = [
  { id: "money", label: "Деньги" },
  { id: "tasks", label: "Задачи" },
  { id: "events", label: "События" },
  { id: "habits", label: "Привычки" },
];
const SCOPES: StatsPeriodKind[] = ["week", "month", "quarter", "year"];

export default function StatsPage() {
  const [tab, setTab] = useState<StatsSection>("money");
  const [kind, setKind] = useState<StatsPeriodKind>("month");
  const [offset, setOffset] = useState(0);

  const { data, isLoading, isError, isPlaceholderData, refetch } = useStats(tab, kind, offset);

  return (
    <>
      <PageHeader
        title="Статистика"
        subtitle={data ? compareLabel(data.period) : undefined}
        tabs={<Tabs items={TABS} active={tab} onChange={(id) => setTab(id as StatsSection)} />}
        period={
          <PeriodSwitcher
            scope={kind}
            scopes={SCOPES as PeriodScope[]}
            label={data?.period.label ?? "…"}
            onScopeChange={(s) => {
              setKind(s as StatsPeriodKind);
              setOffset(0);
            }}
            onPrev={() => setOffset((o) => o - 1)}
            onNext={() => setOffset((o) => Math.min(0, o + 1))}
            nextDisabled={offset >= 0}
          />
        }
      />
      <main className="flex-1 p-3 md:p-6 max-w-[1200px] w-full">
        {isLoading && !data && (
          <div className="space-y-3">
            <Skeleton variant="rect" className="h-28 rounded-xl" />
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
              {[0, 1, 2, 3].map((i) => <Skeleton key={i} variant="rect" className="h-24 rounded-xl" />)}
            </div>
            <Skeleton variant="rect" className="h-56 rounded-xl" />
          </div>
        )}

        {isError && !data && (
          <EmptyState
            variant="error"
            title="Не удалось загрузить статистику"
            description="Проверьте связь и попробуйте ещё раз."
            action={{ label: "Повторить", onClick: () => refetch() }}
          />
        )}

        {data && (
          // Пока грузится другой период — держим прошлый, приглушённым, без прыжков.
          <div style={{ opacity: isPlaceholderData ? 0.55 : 1, transition: "opacity .15s" }} aria-busy={isPlaceholderData}>
            {tab === "money" && <MoneyTab data={data as MoneyStats} />}
            {tab === "tasks" && <TasksTab data={data as TaskStats} />}
            {tab === "events" && <EventsTab data={data as EventStats} />}
            {tab === "habits" && <HabitsTab data={data as HabitStats} />}
          </div>
        )}
      </main>
    </>
  );
}
