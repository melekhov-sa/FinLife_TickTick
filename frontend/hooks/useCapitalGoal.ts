import { keepPreviousData, useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Schemas } from "@/types/contract";

export type CapitalGoal = Schemas["CapitalGoalOut"];

export type CapitalPoint = Schemas["CapitalPoint"];

export type CapitalGoalState = Schemas["CapitalGoalState"];

const KEY = ["capital-goal"];

export function useCapitalGoal() {
  return useQuery<CapitalGoalState>({
    queryKey: KEY,
    queryFn: () => api.get<CapitalGoalState>("/api/v2/capital-goal"),
    staleTime: 60_000,
  });
}

/**
 * Период графика на карточке капитала. 1 месяц, 3 месяца и полгода — из
 * истории, что приходит вместе с карточкой (183 дня); год и 3 года —
 * отдельным запросом.
 */
export type CapitalRange = "1m" | "3m" | "6m" | LongCapitalRange;
export type LongCapitalRange = "1y" | "3y";

export function isLongRange(r: CapitalRange): r is LongCapitalRange {
  return r === "1y" || r === "3y";
}

/** История за длинный период; null — не запрашивать. */
export function useCapitalHistory(period: LongCapitalRange | null) {
  return useQuery<CapitalPoint[]>({
    queryKey: [...KEY, "history", period],
    queryFn: () => api.get<CapitalPoint[]>(`/api/v2/capital-goal/history?period=${period}`),
    enabled: period !== null,
    staleTime: 5 * 60_000,
    // Пока грузится новый период, на графике остаётся прежний.
    placeholderData: keepPreviousData,
  });
}

export function useSetCapitalGoal() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { target_amount: number; target_date: string; restart?: boolean }) =>
      api.put<CapitalGoalState>("/api/v2/capital-goal", body),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  });
}

export function useDeleteCapitalGoal() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.delete("/api/v2/capital-goal"),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  });
}
