"use client";

import { useEffect } from "react";
import { installGlobalErrorHandlers } from "@/lib/errorReporter";

/** Ставит ловушки ошибок браузера → журнал на сервере (lib/errorReporter.ts). */
export function ClientErrorReporter() {
  useEffect(() => installGlobalErrorHandlers(), []);
  return null;
}
