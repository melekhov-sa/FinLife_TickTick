import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Schemas } from "@/types/contract";

/** Сессии входа: где выполнен вход (Настройки → «Вход и устройства»). */
export type AuthSessionItem = Schemas["AuthSessionOut"];

export function useAuthSessions() {
  return useQuery<AuthSessionItem[]>({
    queryKey: ["auth-sessions"],
    queryFn: () => api.get<AuthSessionItem[]>("/api/v2/auth/sessions"),
  });
}

export function useRevokeSession() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.delete<Schemas["AuthOkOut"]>(`/api/v2/auth/sessions/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["auth-sessions"] }),
  });
}

export function useRevokeOtherSessions() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.post<Schemas["AuthRevokedOut"]>("/api/v2/auth/sessions/revoke-others"),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["auth-sessions"] }),
  });
}
