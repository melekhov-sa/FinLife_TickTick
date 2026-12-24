import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Schemas } from "@/types/contract";

export type StatsPeriodKind = "week" | "month" | "quarter" | "year";
export type StatsSection = "money" | "tasks" | "events" | "habits";

// Форматы ответов — из моделей сервера (app/api/v2/stats.py) через контракт.
export type StatsPeriod = Schemas["StatsPeriodOut"];
export type Insight = Schemas["InsightOut"];
export type DayValue = Schemas["DayValueOut"];
export type MoneyCategory = Schemas["MoneyCategoryOut"];
export type MoneyStats = Schemas["MoneyStatsOut"];
export type CountItem = Schemas["CountItemOut"];
export type TaskStats = Schemas["TaskStatsOut"];
export type EventItem = Schemas["StatsEventItemOut"];
export type EventStats = Schemas["EventStatsOut"];
export type HabitStats = Schemas["HabitStatsOut"];

type SectionData = {
  money: MoneyStats;
  tasks: TaskStats;
  events: EventStats;
  habits: HabitStats;
};

export function useStats<S extends StatsSection>(section: S, period: StatsPeriodKind, offset: number) {
  return useQuery<SectionData[S]>({
    queryKey: ["stats", section, period, offset],
    queryFn: () => api.get<SectionData[S]>(`/api/v2/stats/${section}?period=${period}&offset=${offset}`),
    staleTime: 60_000,
    // При смене периода держим прошлый ответ, пока грузится новый, — без мигания.
    // Только того же раздела: ответ «Денег» во вкладке «Задачи» сломал бы показ.
    placeholderData: (prev, prevQuery) => (prevQuery?.queryKey[1] === section ? prev : undefined),
  });
}
