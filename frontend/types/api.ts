// ── /api/v2/me ────────────────────────────────────────────────────────────────

export interface UserMe {
  id: number;
  email: string;
  theme: string | null;
  is_admin: boolean;
  onboarding_done: boolean;
  enable_task_expense_link: boolean;
  enable_task_templates: boolean;
  enable_task_reschedule_reasons: boolean;
  ai_digest_enabled: boolean;
  ai_digest_available: boolean;
  vacation?: boolean;
  vacation_end?: string | null;
}

// ── /api/v2/dashboard ─────────────────────────────────────────────────────────

export interface DashboardItem {
  kind: string;
  id: number;
  title: string;
  date: string | null;
  time: string | null;
  is_done: boolean;
  is_overdue: boolean;
  category_emoji: string | null;
  category_name: string | null;
  meta: Record<string, unknown>;
}

export interface ProgressBlock {
  total: number;
  done: number;
  left: number;
}

export interface HolidayInfo {
  name: string;
  icon: string;
  theme: string;  // "winter" | "christmas" | "military" | "rose" | "spring" | "victory" | "tricolor" | "unity"
}

export interface TodayBlock {
  overdue: DashboardItem[];
  active: DashboardItem[];
  done: DashboardItem[];
  events: DashboardItem[];
  progress: ProgressBlock;
  holiday: HolidayInfo | null;
  vacation?: boolean;
  vacation_end?: string | null;
}

export interface UpcomingPayment {
  occurrence_id: number;
  template_id: number;
  title: string;
  scheduled_date: string;
  kind: string;
  kind_label: string;
  /** null у шаблона без заданной суммы. */
  amount: number | null;
  amount_formatted: string;
  days_until: number;
  wallet_id: number | null;
  destination_wallet_id: number | null;
  category_id: number | null;
}

export interface HeatmapCell {
  date: string;
  done_count: number;
  due_count: number;
  ratio: number;
  level: number;
}

export interface FinancialCurrencyBlock {
  income: number;
  expense: number;
  difference: number;
}

export interface FinStateBlock {
  regular_total: number;
  credit_total: number;
  savings_total: number;
  collection_total: number;
  collection_cost: number;
  /** Активы и пассивы целиком, включая долги. Разница — фин. результат. */
  assets_total?: number;
  liabilities_total?: number;
  financial_result: number;
  debt_load_pct: number | null;
  capital_delta_30: number | null;
}

export interface FeedEvent {
  icon: string;
  title: string;
  subtitle: string;
  occurred_at: string;
  time_str: string;
  amount_label: string | null;
  amount_css: string | null;
}

export interface FeedGroup {
  label: string;
  date: string;
  events: FeedEvent[];
}

export interface LevelBlock {
  level: number;
  total_xp: number;
  current_level_xp: number;
  xp_to_next_level: number;
  percent_progress: number;
  xp_this_month: number;
}

export interface EfficiencyBlock {
  score: number;
  snapshot_date: string | null;
}

export interface WeekEvent {
  event_id: number;
  occurrence_id: number;
  title: string;
  start_date: string;
  start_time: string | null;
  category_emoji: string | null;
  is_today: boolean;
  person_age: number | null;
  is_jubilee: boolean;
  completion_mode: string;
  is_completed: boolean;
}

export interface ExpiringSub {
  subscription_id: number;
  /** null — своя часть подписки, иначе конкретный участник. */
  member_id: number | null;
  contact_name: string;
  subscription_title: string;
  paid_until: string;
  days_left: number;
}

export interface ShoppingItem {
  id: number;
  title: string;
  status: string;
  sort_order: number;
  price: number | null;
  currency: string;
  /** Дата, к которой хочется купить; в этот день заводится задача «Купить …». */
  want_by: string | null;
}

export interface ExpiringDoc {
  id: number;
  title: string;
  doc_type: string | null;
  expiry_date: string;
  days_left: number;
}

export interface Document {
  id: number;
  title: string;
  doc_type: string | null;
  issued_date: string | null;
  expiry_date: string;
  notify_days_before: number | null;
  note: string | null;
  is_archived: boolean;
  days_until_expiry: number;
  is_expired: boolean;
}

export interface DashboardData {
  today: TodayBlock;
  upcoming_payments: UpcomingPayment[];
  habit_heatmap: HeatmapCell[];
  financial_summary: Record<string, FinancialCurrencyBlock>;
  fin_state: FinStateBlock;
  feed: FeedGroup[];
  level: LevelBlock | null;
  efficiency: EfficiencyBlock | null;
  week_events: WeekEvent[];
  expiring_subs: ExpiringSub[];
  expiring_docs: ExpiringDoc[];
  shopping_list_id: number | null;
  shopping_items: ShoppingItem[];
}

// ── /api/v2/projects ──────────────────────────────────────────────────────────

export interface ProjectSummary {
  id: number;
  title: string;
  description: string | null;
  status: string;
  start_date: string | null;
  due_date: string | null;
  created_at: string;
  total_tasks: number;
  done_tasks: number;
  progress: number;
  hide_from_plan: boolean;
}

export interface ProjectTag {
  id: number;
  name: string;
  color: string;
}

export interface TaskCard {
  task_id: number;
  title: string;
  status: string;
  board_status: string;
  due_date: string | null;
  completed_at: string | null;
  is_overdue: boolean;
  tags: ProjectTag[];
  tag_ids: number[];
}

export interface BoardColumn {
  key: string;
  label: string;
}

export interface ProjectDetail extends ProjectSummary {
  columns: BoardColumn[];
  groups: Record<string, TaskCard[]>;
  tags: ProjectTag[];
}

// ── /api/v2/tasks ─────────────────────────────────────────────────────────────

export interface TaskItem {
  task_id: number;
  title: string;
  note: string | null;
  status: string;
  due_date: string | null;
  due_time?: string | null;
  due_kind?: string | null;
  completed_at: string | null;
  project_id: number | null;
  category_id: number | null;
  category_emoji: string | null;
  is_overdue: boolean;
  is_recurring: boolean;
  occurrence_id: number | null;
  tag_ids: number[];
}

export interface TaskAttachment {
  id: number;
  original_filename: string;
  file_size: number;
  mime_type: string;
  url: string;
  uploaded_at: string;
}

// ── /api/v2/habits ────────────────────────────────────────────────────────────

export interface HabitItem {
  habit_id: number;
  title: string;
  note: string | null;
  level: number;
  level_label: string;
  category_id: number | null;
  category_emoji: string | null;
  category_title: string | null;
  current_streak: number;
  best_streak: number;
  done_count_30d: number;
  reminder_time: string | null;
  done_today: boolean;
  scheduled_today: boolean;
  recent_days: boolean[];
  is_archived: boolean;
  habit_type: string;
  target_count: number | null;
  unit_label: string | null;
  today_count: number;
}

// ── /api/v2/efficiency ────────────────────────────────────────────────────────

export interface MetricCard {
  key: string;
  label: string;
  description: string;
  raw_value: number;
  sub_score: number; // 40 / 70 / 100
  weight: number;
  higher_is_better: boolean;
}

export interface EfficiencyData {
  score: number;
  snapshot_date: string;
  metrics: MetricCard[];
}

// ── /api/v2/notifications ─────────────────────────────────────────────────────

export interface NotificationItem {
  id: number;
  rule_code: string;
  entity_type: string | null;
  entity_id: number | null;
  severity: string;
  title: string;
  body_inapp: string;
  is_read: boolean;
  created_at: string;
}

export interface BadgeResponse {
  unread_count: number;
}

// ── /api/v2/subscriptions ─────────────────────────────────────────────────────

export interface SubscriptionMember {
  member_id: number;
  contact_id: number;
  contact_name: string;
  paid_until: string | null;
  days_left: number | null;
  payment_per_month: number | null;
}

export interface SubscriptionItem {
  id: number;
  name: string;
  paid_until_self: string | null;
  days_left_self: number | null;
  members: SubscriptionMember[];
  total_members: number;
  is_archived: boolean;
}

// ── /api/v2/events ────────────────────────────────────────────────────────────

export type CompletionMode = "end_of_day" | "at_event_end" | "manual";

export interface EventItem {
  occurrence_id: number;
  event_id: number;
  title: string;
  description: string | null;
  start_date: string;
  start_time: string | null;
  end_date: string | null;
  end_time: string | null;
  is_all_day: boolean;
  category_id: number | null;
  category_emoji: string | null;
  category_title: string | null;
  category_slug: string | null;
  is_today: boolean;
  is_past: boolean;
  birth_year: number | null;
  person_age: number | null;
  is_jubilee: boolean;
  is_completed: boolean;
  completion_mode: CompletionMode;
}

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

// ── /api/v2/knowledge ─────────────────────────────────────────────────────────

export interface ArticleTag {
  id: number;
  name: string;
}

export interface ArticleListItem {
  id: number;
  title: string;
  type: string;
  type_label: string;
  type_emoji: string;
  status: string;
  status_label: string;
  pinned: boolean;
  updated_at: string;
  tags: ArticleTag[];
}

// ── /api/v2/strategy ──────────────────────────────────────────────────────────

export interface StrategyScoreItem {
  key: string;
  label: string;
  score: number;
  raw_value: number | null;
  raw_label: string | null;
}

export interface StrategyHistoryPoint {
  year: number;
  month: number;
  life_score: number;
  finance_score: number;
  discipline_score: number;
  project_score: number;
  focus_score: number;
}

export interface StrategyTarget {
  id: number;
  title: string;
  metric_type: string;
  target_value: number;
  current_value: number | null;
  progress_pct: number | null;
  is_active: boolean;
}

export interface StrategyData {
  year: number;
  month: number;
  life_score: number;
  scores: StrategyScoreItem[];
  history: StrategyHistoryPoint[];
  targets: StrategyTarget[];
}

// ── /api/v2/work-categories ───────────────────────────────────────────────────

export interface WorkCategoryItem {
  category_id: number;
  title: string;
  emoji: string | null;
  slug?: string | null;
  is_system?: boolean;
  is_archived?: boolean;
}

// ── /api/v2/wallets ───────────────────────────────────────────────────────────

export interface WalletItem {
  wallet_id: number;
  title: string;
  currency: string;
  wallet_type: string;
  balance: string;
  delta_30d: string;
  /** Операций за 90 дней. Используется для сортировки в пикерах. */
  operations_count_90d: number;
  last_operation_at: string | null;
  is_archived: boolean;
}

// ── /api/v2/task-templates ────────────────────────────────────────────────────

export interface TaskTemplateItem {
  template_id: number;
  title: string;
  note: string | null;
  category_id: number | null;
  category_emoji: string | null;
  freq: string;
  interval: number;
  /** SCHEDULE — по календарю; COMPLETION — через interval после выполнения. */
  anchor: string;
  active_from: string;
  active_until: string | null;
  is_archived: boolean;
  next_occurrence: string | null;
}

// ── /api/v2/fin-categories ────────────────────────────────────────────────────

export interface FinCategoryItem {
  category_id: number;
  title: string;
  category_type: string; // INCOME | EXPENSE
  parent_id: number | null;
  is_frequent: boolean;
  is_archived?: boolean;
  color?: string | null; // #RRGGBB; null = авто из палитры
  emoji?: string | null; // null = авто-подбор по названию
}

// ── Budget Matrix ──────────────────────────────────────────────────────────

export interface BudgetCell {
  plan: number;
  plan_manual: number;
  plan_planned: number;
  fact: number;
  deviation: number;
  note?: string;
  /** Есть плановая операция без суммы (amount не задан) — фронт рисует точку вместо «—». */
  plan_unknown?: boolean;
  /** Только у строки «Прочие»: остаток, посчитанный по каждой статье
   *  отдельно (сумма положительных). Простое план − факт здесь врёт:
   *  в мешке несколько статей, и факт одной гасил бы план другой. */
  plan_rest?: number;
  /** Только у строк накоплений: план посчитан накопительным планом цели,
   *  а не вписан руками. Показывается иначе — иначе непонятно, откуда
   *  в клетке сумма, которую не вводили. */
  is_computed?: boolean;
  /** Сколько из факта переведено заранее — до начала этого месяца
   *  (операции с выбранным «месяцем бюджета»). */
  fact_prepaid?: number;
}

export interface BudgetRow {
  category_id: number | null;
  title: string;
  kind: "INCOME" | "EXPENSE";
  parent_id: number | null;
  depth: number;
  is_group: boolean;
  is_child: boolean;
  cells: BudgetCell[];
  total: BudgetCell;
  /** Средний месячный факт по статье за N закрытых месяцев (avg_months). */
  avg_fact?: number;
  /** В скольких из этих месяцев факт вообще был — иначе редкая статья
   *  молча выглядела бы дешевле, чем она есть. */
  avg_months_used?: number;
}

export interface BudgetGoalRow {
  goal_id: number;
  title: string;
  currency: string;
  cells: BudgetCell[];
  total: BudgetCell;
  /** Средний месячный взнос по цели за N закрытых месяцев (avg_months). */
  avg_fact?: number;
  avg_months_used?: number;
}

export interface BudgetPeriod {
  index: number;
  label: string;
  short_label: string;
  range_start: string;
  range_end: string;
  year: number;
  month: number;
  has_manual_plan: boolean;
  /** В периоде есть хоть какой-то факт. У будущих месяцев это значит,
   *  что деньги внесены заранее — такую колонку надо показывать целиком,
   *  а не одним планом. */
  has_fact?: boolean;
}

export interface BudgetSectionTotals {
  cells: BudgetCell[];
  total: BudgetCell;
  avg_total?: number;
}

export interface BudgetMatrix {
  grain: string;
  range_count: number;
  periods: BudgetPeriod[];
  income_rows: BudgetRow[];
  expense_rows: BudgetRow[];
  income_totals: BudgetSectionTotals;
  expense_totals: BudgetSectionTotals;
  other_income?: { cells: BudgetCell[]; total: BudgetCell };
  other_expense?: { cells: BudgetCell[]; total: BudgetCell };
  result: { cells: { plan: number; fact: number }[]; total: { plan: number; fact: number } };
  goal_rows: BudgetGoalRow[];
  goal_totals: BudgetSectionTotals;
  withdrawal_rows: BudgetGoalRow[];
  withdrawal_totals: BudgetSectionTotals;
  /** Долги со сроком: «вернут» и «отдать». Показываются только те, у
   *  которых проставлена дата — ставить остальные некуда. */
  debt_lent?: BudgetDebtSection;
  debt_borrowed?: BudgetDebtSection;
  avg_months: number;
  wallet_balance: number;
}

export interface BudgetDebtRow {
  debt_id: number;
  title: string;
  due_date: string | null;
  is_closed: boolean;
  cells: BudgetCell[];
  total: BudgetCell;
}

export interface BudgetDebtSection {
  rows: BudgetDebtRow[];
  cells: BudgetCell[];
  total: BudgetCell;
}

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

export interface DigestPayload {
  period: DigestPeriodPayload;
  tasks: DigestTaskPayload;
  habits: DigestHabitsPayload;
  finance: DigestFinancePayload;
  efficiency: DigestEfficiencyPayload;
  xp: DigestXpPayload;
  highlights: DigestHighlightsPayload;
}

export interface DigestListItem {
  id: number;
  period_type: string;
  period_key: string;
  generated_at: string;
  viewed_at: string | null;
  ai_comment: string | null;
  tasks_completed: number;
  habits_completion_rate: number;
  xp_gained: number;
}

export interface DigestDetail {
  id: number;
  period_type: string;
  period_key: string;
  generated_at: string;
  viewed_at: string | null;
  ai_comment: string | null;
  payload: DigestPayload;
}

// ── /api/v2/collection ───────────────────────────────────────────────────────

export interface CollectionCategory {
  id: number;
  name: string;
  emoji: string | null;
  tracking_type: "serial" | "name" | "pokemon";
  sort_order: number;
  item_count: number;
  total_value: number;
}

export interface CollectionItem {
  id: number;
  category_id: number;
  name: string | null;
  serial_number: string | null;
  denomination: string | null;
  country: string | null;
  issue_year: number | null;
  series: string | null;
  pokemon_card_id: string | null;
  pokemon_set_name: string | null;
  pokemon_card_number: string | null;
  pokemon_rarity: string | null;
  pokemon_image_url: string | null;
  acquisition_date: string | null;
  acquisition_price: number;
  current_value: number;
  roi_pct: number | null;
  comment: string | null;
  sort_order: number;
}

export interface CollectionPriceHistory {
  id: number;
  valued_at: string;
  value: number;
  note: string | null;
}

export interface CollectionSummary {
  total_acquisition: number;
  total_current_value: number;
  total_roi_pct: number | null;
  item_count: number;
  wallet_id: number | null;
}

export interface PokemonCardResult {
  id: string;
  name: string;
  set_id: string;
  set_name: string;
  number: string;
  rarity: string | null;
  supertype: string | null;
  image_url_small: string | null;
  image_url_large: string | null;
}

// ── /api/v2/counters ──────────────────────────────────────────────────────────

export interface CounterItem {
  id: number;
  title: string;
  emoji: string | null;
  mode: "manual" | "auto_event" | "auto_task";
  source_category_id: number | null;
  period_type: "year" | "month";
  sort_order: number;
  current_count: number;
  previous_count: number;
  current_label: string;
  previous_label: string;
}


// ── Кэшбеки по картам ────────────────────────────────────────────────────────
// percent приходит строкой: FastAPI сериализует Decimal в строку.

export interface CashbackEntry {
  id: number;
  category_id: number;
  category_title: string;
  percent: string;
  is_best: boolean;
  is_outranked: boolean;
}

export interface CashbackCard {
  wallet_id: number;
  title: string;
  entries: CashbackEntry[];
}

export interface CashbackMonth {
  month: string;
  cards: CashbackCard[];
}

export interface CashbackCategory {
  id: number;
  title: string;
}

// ── Состояние бэкапа (только для админа) ─────────────────────────────────────

export interface BackupStatus {
  configured: boolean;
  healthy: boolean;
  problem: string | null;
  last_run_at: string | null;
  age_hours: number | null;
  size_text: string | null;
  offsite_ok: boolean;
  config_ok: boolean;
}

export interface SystemErrorItem {
  occurred_at: string;
  method: string;
  path: string;
  message: string;
}

export interface SystemErrors {
  count_24h: number;
  recent: SystemErrorItem[];
}

export interface NotifyHealth {
  healthy: boolean;
  problem: string | null;
  hint: string | null;
  telegram_connected: boolean;
  channel_enabled: boolean;
  failures_24h: number;
  last_error: string | null;
  last_error_at: string | null;
}
