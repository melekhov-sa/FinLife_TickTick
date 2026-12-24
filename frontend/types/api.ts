// Типы ответов API. Где у ручки есть модель ответа на сервере — тип берётся
// из сгенерированного контракта (types/contract.ts → openapi.generated.ts),
// а не пишется руками: так он не разойдётся с сервером молча. Ручные
// интерфейсы ниже — у ручек, которые пока отдают dict без модели.
import type { Narrow, Schemas } from "./contract";

// ── /api/v2/me ────────────────────────────────────────────────────────────────

export type UserMe = Schemas["UserMeResponse"];

// ── /api/v2/dashboard ─────────────────────────────────────────────────────────

export type DashboardItem = Schemas["DashboardItem"];

export type ProgressBlock = Schemas["ProgressBlock"];

export type HolidayInfo = Schemas["HolidayInfo"];

export type TodayBlock = Schemas["TodayBlock"];

export type UpcomingPayment = Schemas["UpcomingPayment"];

export type FinancialCurrencyBlock = Schemas["FinancialCurrencyBlock"];

export type FinStateBlock = Schemas["FinStateBlock"];

export type FeedEvent = Schemas["FeedEvent"];

export type FeedGroup = Schemas["FeedGroup"];

export type LevelBlock = Schemas["LevelBlock"];

export type WeekEvent = Schemas["WeekEvent"];

export type ExpiringSub = Schemas["ExpiringSub"];

export type ShoppingItem = Schemas["ShoppingItem"];

export type ExpiringDoc = Schemas["ExpiringDoc"];

export type Document = Schemas["DocumentOut"];

export type DashboardData = Schemas["DashboardResponse"];

// ── /api/v2/tasks ─────────────────────────────────────────────────────────────

export type TaskItem = Schemas["TaskItem"];

export type TaskAttachment = Schemas["AttachmentItem"];

// ── /api/v2/habits ────────────────────────────────────────────────────────────

export type HabitItem = Schemas["HabitItem"];

// ── /api/v2/notifications ─────────────────────────────────────────────────────

export type NotificationItem = Schemas["NotificationItem"];

export type BadgeResponse = Schemas["BadgeResponse"];

// ── /api/v2/subscriptions ─────────────────────────────────────────────────────

export type SubscriptionMember = Schemas["SubscriptionItem"]["members"][number];

export type SubscriptionItem = Schemas["SubscriptionItem"];

// ── /api/v2/events ────────────────────────────────────────────────────────────

export type CompletionMode = "end_of_day" | "at_event_end" | "manual";

export type EventItem = Narrow<Schemas["EventItem"], { completion_mode: CompletionMode }>;

// ── /api/v2/events/{id}/task-templates ────────────────────────────────────────

export interface EventTaskTemplateItem {
  id: number;
  event_id: number;
  title: string;
  days_before: number;
  reminder_offset_minutes: number | null;
  is_archived: boolean;
  is_after_event: boolean;
  minutes_after_end: number | null;
  auto_complete_mode: "end_of_day" | "at_event_end" | null;
}

// ── /api/v2/work-categories ───────────────────────────────────────────────────

export type WorkCategoryItem = Schemas["WorkCategoryFullItem"];

// ── /api/v2/wallets ───────────────────────────────────────────────────────────

export type WalletItem = Schemas["WalletItem"];

// ── /api/v2/task-templates ────────────────────────────────────────────────────

export type TaskTemplateItem = Schemas["TaskTemplateItem"];

// ── /api/v2/fin-categories ────────────────────────────────────────────────────

export type FinCategoryItem = Schemas["FinCategoryItemFull"];

// ── Budget Matrix ──────────────────────────────────────────────────────────
// Пояснения к полям — в модели ответа (app/api/v2/budget.py), они же в
// openapi.generated.ts. У ячеек разных разделов разный набор полей: лишние
// приходят null (у целей и долгов нет plan_manual/plan_planned).

/** Любая ячейка матрицы (статья, цель, долг, итоги): plan/fact/deviation
 *  есть всегда, остальное — смотря по разделу. */
export type BudgetCell = Pick<Schemas["MatrixCell"], "plan" | "fact" | "deviation"> & Partial<Schemas["MatrixCell"]>;
/** Ячейка строки статьи: plan_manual/plan_planned/note есть всегда. */
export type BudgetCategoryCell = Schemas["MatrixCategoryCell"];
export type BudgetRow = Schemas["MatrixCategoryRow"];
export type BudgetGoalRow = Schemas["MatrixGoalRow"];
export type BudgetPeriod = Schemas["MatrixPeriod"];
export type BudgetSectionTotals = Schemas["MatrixSection"];
export type BudgetMatrix = Schemas["BudgetMatrixOut"];
export type BudgetDebtRow = Schemas["MatrixDebtRow"];
export type BudgetDebtSection = Schemas["MatrixDebtSection"];

// ── Digests ──────────────────────────────────────────────────────────────────

export interface DigestTaskPayload {
  completed: number;
  overdue_open: number;
  rescheduled: number;
  by_category_top: [string, number][];
}

export interface DigestHabitsPayload {
  longest_streak: { name: string; days: number } | null;
  broken_streaks: { name: string; days_before: number }[];
  completion_rate: number;
}

export interface DigestFinancePayload {
  income_total: number;
  expense_total: number;
  balance_delta: number;
  top_expense_category: [string, number] | null;
}

export interface DigestEfficiencyPayload {
  score: number;
  delta_vs_prev: number;
}

export interface DigestXpPayload {
  gained: number;
  level_before: number;
  level_after: number;
}

export interface DigestHighlightsPayload {
  most_productive_day: string | null;
  most_productive_count: number;
}

export interface DigestPeriodPayload {
  type: string;
  key: string;
  from: string;
  to: string;
}

// type, а не interface: payload у сервера — словарь, и уточнение должно в него влезать.
export type DigestPayload = {
  period: DigestPeriodPayload;
  tasks: DigestTaskPayload;
  habits: DigestHabitsPayload;
  finance: DigestFinancePayload;
  efficiency: DigestEfficiencyPayload;
  xp: DigestXpPayload;
  highlights: DigestHighlightsPayload;
};

export type DigestListItem = Schemas["DigestListItem"];

export type DigestDetail = Narrow<Schemas["DigestDetail"], { payload: DigestPayload }>;

// ── /api/v2/collection ───────────────────────────────────────────────────────

export type CollectionCategory = Narrow<Schemas["CategoryOut"], { tracking_type: "serial" | "name" | "pokemon" }>;

export type CollectionItem = Schemas["ItemOut"];

export type CollectionPriceHistory = Schemas["PriceHistoryOut"];

export type CollectionSummary = Schemas["CollectionSummary"];

export type PokemonCardResult = Schemas["PokemonCardOut"];

// ── /api/v2/counters ──────────────────────────────────────────────────────────

export type CounterItem = Narrow<Schemas["CounterOut"], { mode: "manual" | "auto_event" | "auto_task"; period_type: "year" | "month" }>;


// ── Кэшбеки по картам ────────────────────────────────────────────────────────
// percent приходит строкой: Decimal в ответе сервер отдаёт строкой.

export type CashbackEntry = Schemas["CashbackEntryOut"];

export type CashbackCard = Schemas["CashbackCardOut"];

export type CashbackMonth = Schemas["CashbackMonthOut"];

export type CashbackCategory = Schemas["CashbackCategoryOut"];

// ── Состояние бэкапа (только для админа) ─────────────────────────────────────

export type BackupStatus = Schemas["BackupStatusOut"];

export type ErrorSource = "backend" | "frontend" | "job" | "csp";

export type SystemErrorItem = Narrow<Schemas["ErrorItem"], { source: ErrorSource }>;

export type SlowPath = Schemas["SlowPath"];

export type SystemErrors = Narrow<Schemas["ErrorsOut"], { recent: SystemErrorItem[]; by_source: Partial<Record<ErrorSource, number>> }>;

export type NotifyHealth = Schemas["NotifyHealthOut"];
