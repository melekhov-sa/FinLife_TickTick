import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { TaskAttachment } from "@/types/api";
import type { Schemas, WithDefaults } from "@/types/contract";

/** Новая задача: режим, тип срока и повтор сервер берёт по умолчанию. */
export type CreateTaskBody = WithDefaults<
  Schemas["CreateTaskRequest"], "mode" | "due_kind" | "requires_expense" | "interval" | "anchor"
>;

export function useCreateTask() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: CreateTaskBody) => api.post(`/api/v2/tasks`, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["tasks"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      qc.invalidateQueries({ queryKey: ["plan"] });
    },
  });
}

// ── Attachments ──────────────────────────────────────────────────────────────

export function useTaskAttachments(taskId: number) {
  return useQuery<TaskAttachment[]>({
    queryKey: ["task-attachments", taskId],
    queryFn: () => api.get<TaskAttachment[]>(`/api/v2/tasks/${taskId}/attachments`),
    staleTime: 30_000,
  });
}

export function useUploadAttachment() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ taskId, file }: { taskId: number; file: File }) => {
      // Вход — cookie сессии, браузер добавит её сам.
      const form = new FormData();
      form.append("file", file);
      const res = await fetch(`/api/v2/tasks/${taskId}/attachments`, {
        method: "POST",
        credentials: "same-origin",
        body: form,
      });
      if (!res.ok) {
        const text = await res.text();
        let detail = text;
        try { detail = JSON.parse(text).detail; } catch {}
        throw new Error(detail);
      }
      return res.json() as Promise<TaskAttachment>;
    },
    onSuccess: (_data, { taskId }) => {
      qc.invalidateQueries({ queryKey: ["task-attachments", taskId] });
    },
  });
}

export function useDeleteAttachment() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ taskId, attachmentId }: { taskId: number; attachmentId: number }) =>
      api.delete(`/api/v2/tasks/${taskId}/attachments/${attachmentId}`),
    onSuccess: (_data, { taskId }) => {
      qc.invalidateQueries({ queryKey: ["task-attachments", taskId] });
    },
  });
}

export function useReorderTasks() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (orderedIds: number[]) =>
      api.post('/api/v2/tasks/reorder', { ordered_ids: orderedIds }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['dashboard'] });
      qc.invalidateQueries({ queryKey: ['plan'] });
    },
  });
}
