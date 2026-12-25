"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Schemas } from "@/types/contract";

export type MaintenanceItem = Schemas["MaintenanceOut"];

export function useMaintenance() {
  return useQuery<MaintenanceItem[]>({
    queryKey: ["maintenance"],
    queryFn: () => api.get<MaintenanceItem[]>("/api/v2/maintenance"),
  });
}

export function useCreateMaintenance() {
  const qc = useQueryClient();
  return useMutation({
    // Тела — модели запроса из контракта: лишнее поле сервер молча отбросил бы.
    mutationFn: (data: Schemas["MaintenanceCreate"]) => api.post<MaintenanceItem>("/api/v2/maintenance", data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["maintenance"] }),
  });
}

export function useUpdateMaintenance() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...data }: Schemas["MaintenanceUpdate"] & { id: number }) =>
      api.patch<MaintenanceItem>(`/api/v2/maintenance/${id}`, data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["maintenance"] }),
  });
}

export function useMarkMaintenanceDone() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, note }: { id: number; note?: string }) =>
      api.post<MaintenanceItem>(`/api/v2/maintenance/${id}/done`, { note: note || null }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["maintenance"] }),
  });
}

export function useArchiveMaintenance() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.delete(`/api/v2/maintenance/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["maintenance"] }),
  });
}
