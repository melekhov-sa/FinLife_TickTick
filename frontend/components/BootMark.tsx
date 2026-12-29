"use client";

import { useEffect } from "react";
import { api } from "@/lib/api";
import { markBooted, type BootReport } from "@/lib/bootWatchdog";

const APP_VERSION = process.env.NEXT_PUBLIC_APP_VERSION ?? "dev";

async function sendBootReport(report: BootReport): Promise<boolean> {
  try {
    await api.post("/api/v2/system/client-errors", { kind: "error", ...report });
    return true;
  } catch {
    return false;   // нет сессии (страница входа) или сети — отправим в следующий раз
  }
}

/** Оболочка запустилась — сторожу запуска (lib/bootWatchdog.ts) можно отдыхать. */
export function BootMark() {
  useEffect(() => markBooted(APP_VERSION, sendBootReport), []);
  return null;
}
