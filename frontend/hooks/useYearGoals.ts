import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Schemas } from "@/types/contract";
import type { YearGoal, YearPhase } from "@/lib/yearGoals";

export type YearGoalsData = Omit<Schemas["YearGoalsOut"], "phase" | "goals"> & {
  phase: YearPhase;
  goals: YearGoal[];
};

export type YearGoalDetail = Omit<Schemas["YearGoalDetailOut"], "goal"> & { goal: YearGoal };

export type TaskGoalOption = Schemas["TaskGoalOption"];
export type EventGoalOption = Schemas["EventGoalOption"];

const KEY = ["year-goals"];

/** Всё, что зависит от целей года: экран, окно цели, поле «Цель года». */
export function invalidateYearGoals(qc: ReturnType<typeof useQueryClient>) {
  qc.invalidateQueries({ queryKey: KEY });
}

export function useYearGoals(year: number) {
  return useQuery<YearGoalsData>({
    queryKey: [...KEY, year],
    queryFn: () => api.get<YearGoalsData>(`/api/v2/year-goals?year=${year}`),
    // Выполнили задачу в Плане — экран целей должен это увидеть сразу.
    staleTime: 0,
  });
}

export function useYearGoalDetail(id: number | null) {
  return useQuery<YearGoalDetail>({
    queryKey: [...KEY, "detail", id],
    queryFn: () => api.get<YearGoalDetail>(`/api/v2/year-goals/${id}`),
    enabled: id !== null,
    staleTime: 0,
  });
}

export function useTaskGoalOptions(enabled = true) {
  return useQuery<TaskGoalOption[]>({
    queryKey: [...KEY, "task-goals"],
    queryFn: () => api.get<TaskGoalOption[]>("/api/v2/year-goals/task-goals"),
    staleTime: 60_000,
    enabled,
  });
}

/** Повторяющиеся события для цели и сколько раз они будут в году. */
export function useEventGoalOptions(year: number, enabled: boolean) {
  return useQuery<EventGoalOption[]>({
    queryKey: [...KEY, "event-options", year],
    queryFn: () => api.get<EventGoalOption[]>(`/api/v2/year-goals/event-options?year=${year}`),
    staleTime: 60_000,
    enabled,
  });
}

export function useCreateYearGoal() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["YearGoalCreate"]) => api.post<YearGoal>("/api/v2/year-goals", body),
    onSuccess: () => invalidateYearGoals(qc),
  });
}

export function useUpdateYearGoal() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: Schemas["YearGoalUpdate"] & { id: number }) =>
      api.patch<YearGoal>(`/api/v2/year-goals/${id}`, body),
    onSuccess: () => invalidateYearGoals(qc),
  });
}

/** Перенести цели года в следующий (задачи целей-задач переезжают). */
export function useCarryOverYearGoals() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["CarryOverRequest"]) =>
      api.post<Schemas["CarryOverOut"]>("/api/v2/year-goals/carry-over", body),
    onSuccess: () => {
      invalidateYearGoals(qc);
      qc.invalidateQueries({ queryKey: ["plan"] });
    },
  });
}

export function useDeleteYearGoal() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.delete(`/api/v2/year-goals/${id}`),
    onSuccess: () => {
      invalidateYearGoals(qc);
      // Задачи цели остались в Плане, но без цели.
      qc.invalidateQueries({ queryKey: ["plan"] });
    },
  });
}
