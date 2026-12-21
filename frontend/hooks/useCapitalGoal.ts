import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";

export interface CapitalGoal {
  target_amount: number;
  target_date: string;
  start_amount: number;
  start_date: string;
}

export interface CapitalGoalState {
  goal: CapitalGoal | null;
  current_capital: number;
  remaining: number | null;
  progress_pct: number | null;
  days_left: number | null;
  months_left: number | null;
  need_per_month: number | null;
  pace_per_month: number | null;
  pace_months_used: number | null;
  forecast_date: string | null;
  on_track: boolean | null;
}

const KEY = ["capital-goal"];

export function useCapitalGoal() {
  return useQuery<CapitalGoalState>({
    queryKey: KEY,
    queryFn: () => api.get<CapitalGoalState>("/api/v2/capital-goal"),
    staleTime: 60_000,
  });
}

export function useSetCapitalGoal() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { target_amount: number; target_date: string }) =>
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
