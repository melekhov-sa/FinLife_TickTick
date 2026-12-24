import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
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
