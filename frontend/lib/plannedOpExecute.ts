import type { CreateOperationInitialValues } from "@/components/modals/CreateOperationModal";

/**
 * Плановая операция из любого списка — главная, «План», «Плановые». Окно
 * «Выполнить» заполняется из неё одинаково везде: раньше каждый экран
 * собирал поля сам, и на главной и в «Плане» забыли цели перевода.
 */
export interface PlannedOpSource {
  kind: string | null | undefined;
  amount: number | string | null | undefined;
  wallet_id?: number | null;
  destination_wallet_id?: number | null;
  category_id?: number | null;
  from_goal_id?: number | null;
  to_goal_id?: number | null;
}

const OP_TYPES = ["INCOME", "EXPENSE", "TRANSFER"] as const;

export function plannedOpInitialValues(op: PlannedOpSource): CreateOperationInitialValues {
  return {
    opType: OP_TYPES.find((t) => t === op.kind),
    amount: op.amount != null && op.amount !== "" ? String(op.amount) : undefined,
    walletId: op.wallet_id ?? undefined,
    fromWalletId: op.wallet_id ?? undefined,
    toWalletId: op.destination_wallet_id ?? undefined,
    categoryId: op.category_id ?? undefined,
    fromGoalId: op.from_goal_id ?? undefined,
    toGoalId: op.to_goal_id ?? undefined,
  };
}

const num = (v: unknown): number | null => (typeof v === "number" ? v : null);

/** Запись «Плана» хранит поля операции в meta без типов. */
export function planEntryOp(meta: Record<string, unknown>): PlannedOpSource {
  return {
    kind: typeof meta.op_kind === "string" ? meta.op_kind : null,
    amount: num(meta.amount),
    wallet_id: num(meta.wallet_id),
    destination_wallet_id: num(meta.destination_wallet_id),
    category_id: num(meta.category_id),
    from_goal_id: num(meta.from_goal_id),
    to_goal_id: num(meta.to_goal_id),
  };
}
