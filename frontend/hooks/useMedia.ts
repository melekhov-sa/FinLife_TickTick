"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Schemas } from "@/types/contract";

export type MediaEntry = Schemas["MediaEntryOut"];

export type LookupResult = Schemas["LookupResult"];

export type KpPremiereResult = Schemas["KpPremiereResult"];

export function useMedia(mediaType?: string, status?: string) {
  const params = new URLSearchParams();
  if (mediaType) params.set("media_type", mediaType);
  if (status) params.set("status", status);
  const qs = params.toString();
  return useQuery<MediaEntry[]>({
    queryKey: ["media", mediaType ?? "all", status ?? "all"],
    queryFn: () => api.get<MediaEntry[]>(`/api/v2/media${qs ? "?" + qs : ""}`),
  });
}

export function useLookupMedia(mediaType: string, q: string) {
  return useQuery<LookupResult[]>({
    queryKey: ["media-lookup", mediaType, q],
    queryFn: () => api.get<LookupResult[]>(`/api/v2/media/lookup?media_type=${mediaType}&q=${encodeURIComponent(q)}`),
    enabled: q.length >= 2,
    staleTime: 60_000,
  });
}

export function useCreateMedia() {
  const qc = useQueryClient();
  return useMutation({
    // Тело — модель запроса из контракта, не тип ответа: в ответе есть поля,
    // которых сервер при записи не принимает (молча отбросил бы).
    mutationFn: (data: Schemas["MediaCreate"]) =>
      api.post<MediaEntry>("/api/v2/media", data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["media"] }),
  });
}

export function useUpdateMedia() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...data }: Schemas["MediaUpdate"] & { id: number }) =>
      api.patch<MediaEntry>(`/api/v2/media/${id}`, data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["media"] }),
  });
}

export function useDeleteMedia() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.delete(`/api/v2/media/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["media"] }),
  });
}

export function useKpRefresh() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.post<MediaEntry>(`/api/v2/media/${id}/kp-refresh`, {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["media"] }),
  });
}
