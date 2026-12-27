"use client";

import { useState } from "react";
import { KeyRound, Monitor, Smartphone } from "lucide-react";
import { PageHeader } from "@/components/primitives/PageHeader";
import { Button } from "@/components/primitives/Button";
import { Badge } from "@/components/primitives/Badge";
import { ChangePasswordModal } from "@/components/modals/ChangePasswordModal";
import {
  useAuthSessions, useRevokeOtherSessions, useRevokeSession, type AuthSessionItem,
} from "@/hooks/useAuthSessions";
import { errorMessage } from "@/lib/formErrors";

const when = new Intl.DateTimeFormat("ru-RU", {
  day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
});

const cardStyle = { background: "var(--app-card-bg, var(--app-sidebar-bg))", borderColor: "var(--app-border)" };

function isPhone(device: string): boolean {
  return /iPhone|iPad|Android/.test(device);
}

function SessionRow({ s, onRevoke, revoking }: { s: AuthSessionItem; onRevoke: () => void; revoking: boolean }) {
  const Icon = isPhone(s.device) ? Smartphone : Monitor;
  return (
    <div className="flex items-center gap-3 px-4 py-3 rounded-2xl border" style={cardStyle}>
      <Icon size={18} className="shrink-0" style={{ color: "var(--t-muted)" }} />
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <span className="text-[14px] font-medium truncate" style={{ color: "var(--t-primary)" }}>{s.device}</span>
          {s.current && <Badge variant="accent" size="sm">Это устройство</Badge>}
        </div>
        <p className="text-[12px] mt-0.5" style={{ color: "var(--t-faint)" }}>
          Последний раз: {when.format(new Date(s.last_seen_at))}{s.ip ? ` · IP ${s.ip}` : ""}
        </p>
      </div>
      {!s.current && (
        <Button variant="secondary" size="sm" onClick={onRevoke} loading={revoking}>
          Выйти
        </Button>
      )}
    </div>
  );
}

export default function DevicesSettingsPage() {
  const { data, isLoading, error } = useAuthSessions();
  const revoke = useRevokeSession();
  const revokeOthers = useRevokeOtherSessions();
  const [showPassword, setShowPassword] = useState(false);
  const actionError = revoke.error ?? revokeOthers.error;
  const sessions = data ?? [];

  return (
    <>
      <PageHeader title="Вход и устройства" density="compact" />

      <main className="flex-1 p-3 md:p-6 w-full max-w-xl space-y-4">
        <div className="rounded-2xl p-5 flex items-start gap-4 border" style={cardStyle}>
          <div
            className="w-10 h-10 rounded-xl flex items-center justify-center shrink-0"
            style={{ background: "var(--app-accent)" }}
          >
            <KeyRound size={20} color="#fff" />
          </div>
          <div className="flex-1">
            <p className="text-[14px] font-semibold mb-1" style={{ color: "var(--t-primary)" }}>
              Где выполнен вход
            </p>
            <p className="text-[12px] leading-relaxed" style={{ color: "var(--t-faint)" }}>
              Незнакомое устройство — выйдите на нём и смените пароль. О каждом новом входе приходит
              сообщение в Telegram.
            </p>
            <Button variant="outline" size="sm" className="mt-3" onClick={() => setShowPassword(true)}>
              Сменить пароль
            </Button>
          </div>
        </div>

        {isLoading ? (
          <div className="h-20 rounded-2xl animate-pulse" style={{ background: "var(--app-border)" }} />
        ) : error ? (
          <p className="text-[13px] text-red-400">{errorMessage(error, "Не удалось загрузить список устройств")}</p>
        ) : (
          <div className="space-y-2">
            {sessions.map((s) => (
              <SessionRow
                key={s.id}
                s={s}
                onRevoke={() => revoke.mutate(s.id)}
                revoking={revoke.isPending && revoke.variables === s.id}
              />
            ))}
          </div>
        )}

        {sessions.length > 1 && (
          <Button variant="secondary" size="md" onClick={() => revokeOthers.mutate()} loading={revokeOthers.isPending}>
            Выйти на всех остальных
          </Button>
        )}

        {actionError && (
          <p className="text-[13px] text-red-400">{errorMessage(actionError, "Не удалось выйти на устройстве")}</p>
        )}
      </main>

      {showPassword && <ChangePasswordModal onClose={() => setShowPassword(false)} />}
    </>
  );
}
