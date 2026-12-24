"use client";

import { useEffect, useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { PageHeader } from "@/components/primitives/PageHeader";
import { api } from "@/lib/api";
import { useMe } from "@/hooks/useMe";
import { UserPlus, Trash2 } from "lucide-react";
import { clsx } from "clsx";
import { useRouter } from "next/navigation";
import { Button } from "@/components/primitives/Button";
import { Input } from "@/components/primitives/Input";
import { Avatar } from "@/components/primitives/Avatar";
import { EmptyState } from "@/components/primitives/EmptyState";
import type { Schemas } from "@/types/contract";

type Contact = Schemas["ContactItem"];

export default function ContactsPage() {
  const { data: me } = useMe();
  const router = useRouter();
  const qc = useQueryClient();
  const [newName, setNewName] = useState("");
  const [confirmId, setConfirmId] = useState<number | null>(null);

  // me ещё грузится → null; пришло и не админ → true
  const notAdmin = !!me && !me.is_admin;

  const { data: contacts = [] } = useQuery<Contact[]>({
    queryKey: ["contacts"],
    queryFn: () => api.get("/api/v2/contacts"),
    // Не дёргать админский эндпоинт у того, кому он всё равно откажет.
    enabled: !notAdmin,
  });

  const createMut = useMutation({
    mutationFn: (name: string) => api.post("/api/v2/contacts", { name }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["contacts"] }); setNewName(""); },
  });

  const deleteMut = useMutation({
    mutationFn: (id: number) => api.delete(`/api/v2/contacts/${id}`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["contacts"] }); setConfirmId(null); },
  });

  // Редирект — побочный эффект, его нельзя делать прямо в рендере.
  useEffect(() => {
    if (notAdmin) router.replace("/settings");
  }, [notAdmin, router]);

  // Ранний выход ТОЛЬКО после всех хуков: иначе при загрузке me их количество
  // менялось между рендерами и React падал («Rendered fewer hooks than expected»).
  if (notAdmin) return null;

  return (
    <>
      <PageHeader title="Участники" density="compact" />
      <main className="flex-1 p-6">
        <div className="max-w-md space-y-4">
          <p className="text-[12px]" style={{ color: "var(--t-faint)" }}>
            Управление участниками подписок. Добавьте людей, чтобы потом назначать их в подписки.
          </p>

          {/* Add form */}
          <div className="flex gap-2 items-start">
            <Input
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && newName.trim()) createMut.mutate(newName.trim()); }}
              placeholder="Имя участника"
              size="md"
              className="flex-1"
            />
            <Button
              onClick={() => newName.trim() && createMut.mutate(newName.trim())}
              disabled={!newName.trim() || createMut.isPending}
              variant="primary"
              size="md"
              leftIcon={<UserPlus size={14} />}
            >
              Добавить
            </Button>
          </div>

          {/* List */}
          <div className="space-y-1">
            {contacts.map((c) => (
              <div
                key={c.id}
                className="flex items-center gap-3 py-3 px-4 rounded-xl border transition-all"
                style={{ borderColor: "rgba(255,255,255,0.06)", background: "rgba(255,255,255,0.02)" }}
              >
                <Avatar name={c.name} size="md" className="bg-[var(--app-accent-light)] text-[var(--app-accent-ink)]/80" />
                <span className="flex-1 text-[14px] font-medium" style={{ color: "var(--t-primary)" }}>
                  {c.name}
                </span>
                <button
                  onClick={() => {
                    if (confirmId === c.id) deleteMut.mutate(c.id);
                    else setConfirmId(c.id);
                  }}
                  onBlur={() => setTimeout(() => setConfirmId(null), 200)}
                  className={clsx(
                    "w-7 h-7 rounded-lg flex items-center justify-center border transition-all",
                    confirmId === c.id
                      ? "bg-red-600 border-red-500 text-[#fff]"
                      : "border-transparent hover:bg-red-500/10 hover:border-red-500/20"
                  )}
                  style={{ color: confirmId === c.id ? undefined : "var(--t-faint)" }}
                  title={confirmId === c.id ? "Удалить?" : "Удалить участника"}
                >
                  <Trash2 size={13} />
                </button>
              </div>
            ))}
            {contacts.length === 0 && (
              <EmptyState
                icon={<UserPlus size={24} />}
                title="Нет участников"
                description="Добавьте первого участника, чтобы назначать его в подписки."
                size="sm"
              />
            )}
          </div>
        </div>
      </main>
    </>
  );
}
