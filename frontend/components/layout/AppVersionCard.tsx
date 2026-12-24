"use client";

import { useQuery } from "@tanstack/react-query";
import { Info, RefreshCw } from "lucide-react";
import { api } from "@/lib/api";
import { Card } from "@/components/primitives/Card";
import type { Schemas } from "@/types/contract";

/**
 * «О приложении»: какой коммит у интерфейса и какой у сервера.
 *
 * Версии передаёт deploy_prod.sh при сборке. Если они разные — скорее
 * всего, iPhone показывает закэшированный старый интерфейс: помогает
 * перезагрузка. Локально обе версии — «dev».
 */

const UI_VERSION = process.env.NEXT_PUBLIC_APP_VERSION || "dev";
const UI_BUILD_TIME = process.env.NEXT_PUBLIC_APP_BUILD_TIME || "";

type ServerVersion = Schemas["VersionOut"];

function formatBuildTime(iso: string | null | undefined): string | null {
  if (!iso) return null;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  return d.toLocaleString("ru-RU", {
    timeZone: "Europe/Moscow",
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function VersionRow({ label, version, builtAt }: { label: string; version: string; builtAt: string | null }) {
  return (
    <div className="flex items-baseline justify-between gap-3 text-[13px]">
      <span style={{ color: "var(--t-muted)" }}>{label}</span>
      <span className="text-right" style={{ color: "var(--t-primary)" }}>
        <span className="font-mono">{version}</span>
        {builtAt && <span style={{ color: "var(--t-faint)" }}> · {builtAt}</span>}
      </span>
    </div>
  );
}

export function AppVersionCard() {
  const { data: server, isError } = useQuery<ServerVersion>({
    queryKey: ["system-version"],
    queryFn: () => api.get<ServerVersion>("/api/v2/system/version"),
    staleTime: 60_000,
  });

  const mismatch =
    !!server && server.version !== "dev" && UI_VERSION !== "dev" && server.version !== UI_VERSION;

  return (
    <Card padding="md" className="space-y-2.5">
      <div className="flex items-center gap-2">
        <Info size={15} style={{ color: "var(--t-faint)" }} />
        <h3 className="text-[13px] font-semibold" style={{ color: "var(--t-primary)" }}>
          О приложении
        </h3>
      </div>
      <VersionRow label="Интерфейс" version={UI_VERSION} builtAt={formatBuildTime(UI_BUILD_TIME)} />
      <VersionRow
        label="Сервер"
        version={server?.version ?? (isError ? "нет ответа" : "…")}
        builtAt={formatBuildTime(server?.build_time)}
      />
      {mismatch && (
        <div
          className="flex items-start gap-2 rounded-lg px-3 py-2 text-[12px]"
          style={{ background: "rgba(245,158,11,0.10)", color: "#f59e0b" }}
        >
          <RefreshCw size={13} className="shrink-0 mt-0.5" />
          <span>
            Интерфейс и сервер разных версий — похоже, открыта старая копия.
            Закройте приложение и откройте заново.
          </span>
        </div>
      )}
    </Card>
  );
}
