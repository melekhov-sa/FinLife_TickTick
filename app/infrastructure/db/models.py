"""
SQLAlchemy ORM models (domain tables + readmodels)
"""
from decimal import Decimal
from datetime import date as date_type, time as time_type
from sqlalchemy import String, DateTime, Integer, SmallInteger, BigInteger, Text, TIMESTAMP, Date, Time, func, Boolean, Numeric, UniqueConstraint, Index, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import JSONB

from app.infrastructure.db.session import Base


class User(Base):
    """
    User model (existing)
    """
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)

    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    is_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    # UI-настройки: {"quick_expense": {"wallets": [...], "categories": [...]}, ...}
    ui_prefs: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}", default={})
    last_seen_at: Mapped[DateTime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )

    # UI theme: "{name}-{mode}", e.g. "graphite-emerald-light"
    theme: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # Budget view preferences persisted across sessions
    budget_grain: Mapped[str | None] = mapped_column(String(10), nullable=True)
    budget_range_count: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Daily digest push notifications
    digest_morning: Mapped[bool | None] = mapped_column(Boolean, nullable=True, server_default="true")
    digest_evening: Mapped[bool | None] = mapped_column(Boolean, nullable=True, server_default="true")

    # Onboarding completed — never show again
    onboarding_done: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")

    # Task-expense link feature toggle
    enable_task_expense_link: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")

    # Task presets (quick templates) feature toggle
    enable_task_templates: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")

    # Task reschedule reasons feature toggle
    enable_task_reschedule_reasons: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")

    # AI-generated commentary in weekly digests (opt-in; needs server OPENAI_API_KEY to actually work)
    ai_digest_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")


class EventLog(Base):
    """
    Event log - source of truth для Event Sourcing

    Все изменения в системе записываются как события (неизменяемые)
    """
    __tablename__ = "event_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    actor_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    event_type: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    payload_json: Mapped[dict] = mapped_column(JSONB, nullable=False)  # PostgreSQL JSONB

    occurred_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        index=True
    )
    idempotency_key: Mapped[str | None] = mapped_column(
        String(255),
        unique=True,
        nullable=True
    )
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.now(),
        nullable=False
    )


# ============================================================================
# Read Models (projections built from events)
# ============================================================================


class ProjectorCheckpoint(Base):
    """
    Infrastructure: Track projector progress for idempotent event processing
    """
    __tablename__ = "projector_checkpoints"

    id: Mapped[int] = mapped_column(primary_key=True)
    projector_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    last_event_id: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint('projector_name', 'account_id', name='uq_projector_account'),
    )


class WalletBalance(Base):
    """
    Read model: Current wallet balances (built by WalletBalancesProjector)
    """
    __tablename__ = "wallet_balances"

    wallet_id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, server_default="RUB")
    wallet_type: Mapped[str] = mapped_column(String(32), nullable=False, server_default="REGULAR")  # REGULAR, CREDIT, SAVINGS
    balance: Mapped[Decimal] = mapped_column(
        Numeric(precision=20, scale=2),
        nullable=False,
        server_default="0"
    )
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    folder_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Dynamics fields for wallets list
    balance_30d_ago: Mapped[Decimal | None] = mapped_column(Numeric(precision=20, scale=2), nullable=True)
    # ВНИМАНИЕ: не заполняется ничем — проектор её не трогает, всегда 0.
    # Не сортировать по ней. Частота использования считается на лету:
    # app/application/wallet_usage.py (поле operations_count_90d в API).
    operations_count_30d: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    last_operation_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)

    created_at: Mapped[DateTime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )


class WalletFolder(Base):
    """Simple organisational folders for grouping wallets (plain CRUD, not event-sourced)."""
    __tablename__ = "wallet_folders"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    wallet_type: Mapped[str] = mapped_column(String(32), nullable=False)  # REGULAR, CREDIT, SAVINGS
    position: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class CategoryInfo(Base):
    """
    Read model: Category information (built by CategoriesProjector)
    """
    __tablename__ = "categories"

    category_id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    category_type: Mapped[str] = mapped_column(String(20), nullable=False)  # INCOME/EXPENSE
    parent_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    # #RRGGBB; NULL = детерминированный цвет из палитры на фронте
    color: Mapped[str | None] = mapped_column(String(7), nullable=True)
    # Эмодзи категории; NULL = авто-подбор по названию на фронте
    emoji: Mapped[str | None] = mapped_column(String(8), nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    created_at: Mapped[DateTime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )


class TransactionFeed(Base):
    """
    Read model: Transaction feed for listing (built by TransactionsFeedProjector)
    """
    __tablename__ = "transactions_feed"

    transaction_id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    operation_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(precision=20, scale=2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)

    # For INCOME/EXPENSE
    wallet_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    category_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)

    # For TRANSFER
    from_wallet_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    to_wallet_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)

    # For TRANSFER with goals (SAVINGS wallets)
    from_goal_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    to_goal_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)

    description: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    occurred_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        index=True
    )

    task_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Trip container link
    list_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)

    # Бюджетный месяц-переопределение (1-е число месяца). NULL = по occurred_at.
    # Зарплата 31 января с budget_month=1 февраля учитывается в феврале.
    budget_month: Mapped[date_type | None] = mapped_column(Date, nullable=True)

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.now(),
        nullable=False
    )


# ============================================================================
# Tasks, Habits & Planned Operations Read Models
# ============================================================================


class WorkCategory(Base):
    """Read model: Work categories with emoji (separate from financial categories)"""
    __tablename__ = "work_categories"

    category_id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    title: Mapped[str] = mapped_column(String(256), nullable=False)
    emoji: Mapped[str | None] = mapped_column(String(16), nullable=True)
    slug: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint('account_id', 'title', name='uq_work_category_account_title'),
    )


class RecurrenceRuleModel(Base):
    """Read model: Recurrence rules (shared by habits, task templates, operation templates)"""
    __tablename__ = "recurrence_rules"

    rule_id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    freq: Mapped[str] = mapped_column(String(32), nullable=False)  # DAILY/WEEKLY/MONTHLY/YEARLY/INTERVAL_DAYS/MULTI_DATE
    interval: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    # SCHEDULE — даты из календаря (поведение по умолчанию и единственное до ноября 2026).
    # COMPLETION — цепочка: вхождения вперёд не генерируются, следующее создаётся
    # при закрытии текущего с датой «дата выполнения + interval единиц freq».
    # См. app/application/chained_recurrence.py
    anchor: Mapped[str] = mapped_column(String(16), nullable=False, server_default="SCHEDULE")
    start_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    until_date: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    count: Mapped[int | None] = mapped_column(Integer, nullable=True)

    by_weekday: Mapped[str | None] = mapped_column(String(64), nullable=True)  # "0,1,4" or "MO,TU,FR"
    by_monthday: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1..31
    monthday_clip_to_last_day: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    by_month: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1..12
    by_monthday_for_year: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1..31
    dates_json: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array of "YYYY-MM-DD"

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class TaskModel(Base):
    """Read model: One-off tasks"""
    __tablename__ = "tasks"

    task_id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    title: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    # DueSpec fields
    due_kind: Mapped[str] = mapped_column(String(16), nullable=False, server_default="NONE")  # NONE/DATE/DATETIME/WINDOW
    due_date: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    due_time: Mapped[time_type | None] = mapped_column(Time, nullable=True)       # for DATETIME
    due_start_time: Mapped[time_type | None] = mapped_column(Time, nullable=True)  # for WINDOW
    due_end_time: Mapped[time_type | None] = mapped_column(Time, nullable=True)    # for WINDOW

    status: Mapped[str] = mapped_column(String(32), nullable=False, server_default="ACTIVE")  # ACTIVE/DONE/ARCHIVED
    category_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # -> work_categories

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    archived_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)

    # Project board
    project_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True,
    )
    board_status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="backlog")

    # Manual sort order for dashboard today-block (NULL = not yet sorted)
    manual_order: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Task-expense link
    requires_expense: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    suggested_expense_category_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    suggested_amount: Mapped[Decimal | None] = mapped_column(Numeric(precision=20, scale=2), nullable=True)

    # Trip container link
    list_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)

    __table_args__ = (
        Index("ix_tasks_project_board", "project_id", "board_status"),
    )


class TaskReminderModel(Base):
    """Read model: Task reminders. reminder_kind='OFFSET' uses offset_minutes (minutes
    before task due_time). reminder_kind='FIXED_TIME' uses fixed_time (absolute time on
    task due_date, for date-only tasks)."""
    __tablename__ = "task_reminders"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    offset_minutes: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    reminder_kind: Mapped[str] = mapped_column(String(16), nullable=False, server_default="OFFSET")
    fixed_time: Mapped[Time | None] = mapped_column(Time, nullable=True)
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint('task_id', 'offset_minutes', 'reminder_kind', 'fixed_time', name='uq_task_reminder'),
    )


class UserReminderTimePreset(Base):
    """User-defined reminder time presets (e.g. 'За 15 минут', 'За 1 день')"""
    __tablename__ = "user_reminder_time_presets"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(64), nullable=False)
    offset_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    sort_order: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint('account_id', 'offset_minutes', name='uq_user_reminder_preset'),
    )


class TaskAttachmentModel(Base):
    """File attachments for tasks"""
    __tablename__ = "task_attachments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("tasks.task_id", ondelete="CASCADE"), nullable=False
    )
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    uploaded_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        Index("ix_task_attachments_task", "account_id", "task_id"),
    )


class TaskPresetModel(Base):
    """Task presets for quick form pre-filling"""
    __tablename__ = "task_presets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    title_template: Mapped[str] = mapped_column(Text, nullable=False)
    description_template: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_task_category_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TaskRescheduleReason(Base):
    """Dictionary of user-defined reschedule reasons"""
    __tablename__ = "task_reschedule_reasons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint('user_id', 'name', name='uq_reschedule_reason_user_name'),
    )


class TaskDueChangeLog(Base):
    """Log of task due_date changes (reschedules) with reasons"""
    __tablename__ = "task_due_change_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("tasks.task_id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    old_due_date: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    new_due_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    reason_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("task_reschedule_reasons.id", ondelete="SET NULL"), nullable=True
    )
    changed_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class HabitModel(Base):
    """Read model: Habits with streak tracking"""
    __tablename__ = "habits"

    habit_id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    title: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    rule_id: Mapped[int] = mapped_column(Integer, nullable=False)  # -> recurrence_rules
    category_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # -> work_categories

    active_from: Mapped[date_type] = mapped_column(Date, nullable=False)
    active_until: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    level: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="1")  # 1=simple, 2=medium, 3=hard

    current_streak: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    best_streak: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    done_count_30d: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    reminder_time: Mapped[time_type | None] = mapped_column(Time, nullable=True)
    deadline_time: Mapped[time_type | None] = mapped_column(Time, nullable=True)

    habit_type: Mapped[str] = mapped_column(String(32), nullable=False, server_default="binary")  # binary | counter
    target_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    unit_label: Mapped[str | None] = mapped_column(String(64), nullable=True)

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class HabitOccurrence(Base):
    """Read model: Habit occurrences (generated by recurrence engine)"""
    __tablename__ = "habit_occurrences"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    habit_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    scheduled_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, server_default="ACTIVE")  # ACTIVE/DONE/SKIPPED
    completion_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    completed_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint('account_id', 'habit_id', 'scheduled_date', name='uq_habit_occurrence'),
        Index('ix_habit_occ_date', 'account_id', 'habit_id', 'scheduled_date'),
    )


class TaskTemplateModel(Base):
    """Read model: Recurring task templates"""
    __tablename__ = "task_templates"

    template_id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    title: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    rule_id: Mapped[int] = mapped_column(Integer, nullable=False)  # -> recurrence_rules
    category_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # -> work_categories

    active_from: Mapped[date_type] = mapped_column(Date, nullable=False)
    active_until: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class TaskOccurrence(Base):
    """Read model: Task template occurrences (generated by recurrence engine)"""
    __tablename__ = "task_occurrences"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    template_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    scheduled_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    display_date: Mapped[date_type | None] = mapped_column(Date, nullable=True)  # set when rescheduled
    status: Mapped[str] = mapped_column(String(32), nullable=False, server_default="ACTIVE")  # ACTIVE/DONE/SKIPPED
    completed_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint('account_id', 'template_id', 'scheduled_date', name='uq_task_occurrence'),
        Index('ix_task_occ_date', 'account_id', 'template_id', 'scheduled_date'),
    )


class OperationTemplateModel(Base):
    """Read model: Planned financial operation templates"""
    __tablename__ = "operation_templates"

    template_id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    title: Mapped[str] = mapped_column(Text, nullable=False)
    rule_id: Mapped[int] = mapped_column(Integer, nullable=False)  # -> recurrence_rules

    active_from: Mapped[date_type] = mapped_column(Date, nullable=False)
    active_until: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")

    kind: Mapped[str] = mapped_column(String(32), nullable=False)  # INCOME/EXPENSE/TRANSFER
    amount: Mapped[Decimal | None] = mapped_column(Numeric(precision=20, scale=2), nullable=True)
    note: Mapped[str | None] = mapped_column(String(512), nullable=True)

    wallet_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # for INCOME/EXPENSE/TRANSFER (source)
    destination_wallet_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # for TRANSFER only
    category_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # -> categories (financial)
    work_category_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # -> work_categories
    from_goal_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # TRANSFER: goal for source SAVINGS wallet
    to_goal_id: Mapped[int | None] = mapped_column(Integer, nullable=True)    # TRANSFER: goal for dest SAVINGS wallet

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )

    # График сумм: «с 1 января — 105 ₽». Грузится одним запросом на всю
    # пачку шаблонов (selectin), поэтому сумма экземпляра в списках не
    # делает запроса на строку. Только чтение — строки пишутся напрямую.
    amount_changes: Mapped[list["OperationTemplateAmount"]] = relationship(
        primaryjoin="OperationTemplateModel.template_id == foreign(OperationTemplateAmount.template_id)",
        order_by="OperationTemplateAmount.effective_from",
        lazy="selectin",
        viewonly=True,
    )


class OperationTemplateAmount(Base):
    """Сумма шаблона плановой операции с даты (по scheduled_date платежа).

    До первой строки действует operation_templates.amount. Своя сумма
    платежа (amount_override) важнее графика. Правило — в
    app/application/occurrence_amount.py.
    """
    __tablename__ = "operation_template_amounts"
    __table_args__ = (
        UniqueConstraint("template_id", "effective_from", name="uq_template_amount_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    template_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    effective_from: Mapped[date_type] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(precision=20, scale=2), nullable=False)
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class OperationOccurrence(Base):
    """Read model: Planned operation occurrences (generated by recurrence engine)"""
    __tablename__ = "operation_occurrences"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    template_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    scheduled_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    display_date: Mapped[date_type | None] = mapped_column(Date, nullable=True)  # set when rescheduled
    # Своя сумма этого экземпляра (правка одного платежа); пусто — сумма шаблона.
    # Читать через OP_OCC_AMOUNT / occurrence_amount() (application/occurrence_amount.py).
    amount_override: Mapped[Decimal | None] = mapped_column(Numeric(precision=20, scale=2), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, server_default="ACTIVE")  # ACTIVE/DONE/SKIPPED
    completed_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    transaction_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # -> transactions_feed (when confirmed)

    __table_args__ = (
        UniqueConstraint('account_id', 'template_id', 'scheduled_date', name='uq_operation_occurrence'),
        Index('ix_op_occ_date', 'account_id', 'scheduled_date', 'status'),
    )


# ============================================================================
# Calendar Events Read Models
# ============================================================================

class CalendarEventModel(Base):
    """Read model: Calendar events (built by EventsProjector)"""
    __tablename__ = "events"

    event_id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category_id: Mapped[int] = mapped_column(Integer, nullable=False)  # -> work_categories
    birth_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    repeat_rule_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # -> recurrence_rules
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    # Template-level default times — propagated to rule-generated occurrences
    default_start_time: Mapped[time_type | None] = mapped_column(Time, nullable=True)
    default_end_time: Mapped[time_type | None] = mapped_column(Time, nullable=True)
    # end_of_day | at_event_end | manual
    completion_mode: Mapped[str] = mapped_column(String(20), nullable=False, server_default="end_of_day")

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class EventOccurrenceModel(Base):
    """Read model: Event occurrences (calendar fact instances)"""
    __tablename__ = "event_occurrences"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    event_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # -> events

    start_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    start_time: Mapped[time_type | None] = mapped_column(Time, nullable=True)  # null = all_day
    end_date: Mapped[date_type | None] = mapped_column(Date, nullable=True)  # for period events
    end_time: Mapped[time_type | None] = mapped_column(Time, nullable=True)

    is_cancelled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    # Когда отметили выполненным. Раньше хранился только флаг, и ответить
    # «когда я это закрыл» было нечем: updated_at ниже объявлен без onupdate.
    completed_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    source: Mapped[str] = mapped_column(String(16), nullable=False, server_default="'manual'")  # 'manual' | 'rule'

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint('account_id', 'event_id', 'start_date', 'source', name='uq_event_occurrence'),
        Index('ix_event_occ_date', 'account_id', 'start_date'),
    )


class EventReminderModel(Base):
    """Read model: Event reminders (per occurrence)"""
    __tablename__ = "event_reminders"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    occurrence_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # -> event_occurrences

    channel: Mapped[str] = mapped_column(String(16), nullable=False)  # 'ui' | 'telegram'
    mode: Mapped[str] = mapped_column(String(16), nullable=False)  # 'offset' | 'fixed_time'
    offset_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fixed_time: Mapped[time_type | None] = mapped_column(Time, nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class EventDefaultReminderModel(Base):
    """Read model: Default reminders for event (copied to occurrences on generation)"""
    __tablename__ = "event_default_reminders"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # -> events

    channel: Mapped[str] = mapped_column(String(16), nullable=False)  # 'ui' | 'telegram'
    mode: Mapped[str] = mapped_column(String(16), nullable=False)  # 'offset' | 'fixed_time'
    offset_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fixed_time: Mapped[time_type | None] = mapped_column(Time, nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class EventFilterPresetModel(Base):
    """Read model: Dashboard filter presets for events"""
    __tablename__ = "event_filter_presets"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    name: Mapped[str] = mapped_column(String(128), nullable=False)
    category_ids_json: Mapped[str] = mapped_column(Text, nullable=False, server_default="'[]'")  # JSON array
    is_selected: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


# ============================================================================
# Event Task Templates
# ============================================================================

# Раздел «задачи к событию» и «проверки» удалён 21.12.2026 — им не
# пользовались. Модели оставлены, чтобы alembic autogenerate не предложил
# снести таблицы вместе с данными.
class EventTaskTemplate(Base):
    """Templates for tasks that are auto-created relative to event occurrences."""
    __tablename__ = "event_task_templates"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # -> events
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # -> users

    title: Mapped[str] = mapped_column(Text, nullable=False)
    days_before: Mapped[int] = mapped_column(Integer, nullable=False)
    reminder_offset_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")

    # After-event tasks: create task N days AFTER the event (days_before reused as magnitude)
    is_after_event: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    # For same-day after tasks: minutes after event end_time to set as task due time
    minutes_after_end: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Auto-complete the pre-event task: null | 'end_of_day' | 'at_event_end'
    auto_complete_mode: Mapped[str | None] = mapped_column(String(20), nullable=True)

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class EventOccurrenceTask(Base):
    """Tracks which tasks were auto-created from a template for a specific occurrence date."""
    __tablename__ = "event_occurrence_tasks"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    template_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # -> event_task_templates
    occurrence_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    task_id: Mapped[int] = mapped_column(Integer, nullable=False)

    __table_args__ = (
        UniqueConstraint('template_id', 'occurrence_date', name='uq_event_occ_task'),
    )


# ============================================================================
# Budget Read Models
# ============================================================================


class BudgetVariant(Base):
    """Read model: Budget variant — defines base granularity for budget planning"""
    __tablename__ = "budget_variants"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    base_granularity: Mapped[str] = mapped_column(String(16), nullable=False, server_default="MONTH")  # DAY/WEEK/MONTH/YEAR
    week_starts_on: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")  # 1=Monday (ISO)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, server_default="'Europe/Moscow'")
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        Index('ix_budget_variant_account_archived', 'account_id', 'is_archived'),
    )


class BudgetMonth(Base):
    """Read model: Budget month header (built by BudgetProjector)"""
    __tablename__ = "budget_months"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    budget_variant_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)  # -> budget_variants

    year: Mapped[int] = mapped_column(Integer, nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)  # 1..12
    is_locked: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint('account_id', 'year', 'month', name='uq_budget_month'),
    )


class BudgetLine(Base):
    """Read model: Budget plan line per category (built by BudgetProjector)"""
    __tablename__ = "budget_lines"

    id: Mapped[int] = mapped_column(primary_key=True)
    budget_month_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # -> budget_months
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    category_id: Mapped[int] = mapped_column(Integer, nullable=False)  # -> categories (financial)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # INCOME / EXPENSE
    plan_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=20, scale=2), nullable=False, server_default="0"
    )
    note: Mapped[str | None] = mapped_column(String(512), nullable=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint('budget_month_id', 'category_id', 'kind', name='uq_budget_line'),
        Index('ix_budget_line_month', 'budget_month_id'),
    )


class BudgetPlanTemplate(Base):
    """Read model: Budget plan template — default amounts for a variant"""
    __tablename__ = "budget_plan_templates"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    budget_variant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # -> budget_variants
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    category_id: Mapped[int] = mapped_column(Integer, nullable=False)  # -> categories
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # INCOME / EXPENSE
    default_planned_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=20, scale=2), nullable=False, server_default="0"
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint('budget_variant_id', 'category_id', 'kind', name='uq_budget_plan_template'),
        Index('ix_budget_plan_template_variant', 'budget_variant_id'),
    )


class BudgetVariantHiddenCategory(Base):
    """Join table: categories hidden from a budget variant's matrix view.

    Presence of a row means the category is HIDDEN.
    Absence = visible (default: all visible).
    """
    __tablename__ = "budget_variant_hidden_categories"

    variant_id: Mapped[int] = mapped_column(Integer, nullable=False, primary_key=True)
    category_id: Mapped[int] = mapped_column(Integer, nullable=False, primary_key=True)

    __table_args__ = (
        Index('ix_bvhc_variant', 'variant_id'),
    )


class BudgetVariantHiddenGoal(Base):
    """Join table: goals hidden from a budget variant's matrix view.

    Presence of a row means the goal is HIDDEN.
    Absence = visible (default: all visible).
    """
    __tablename__ = "budget_variant_hidden_goals"

    variant_id: Mapped[int] = mapped_column(Integer, nullable=False, primary_key=True)
    goal_id: Mapped[int] = mapped_column(Integer, nullable=False, primary_key=True)

    __table_args__ = (
        Index('ix_bvhg_variant', 'variant_id'),
    )


class BudgetVariantHiddenWithdrawalGoal(Base):
    """Join table: goals hidden from the 'withdrawal' section of a budget variant's matrix view.

    Presence of a row means the goal is HIDDEN in 'Взять из отложенного'.
    Absence = visible (default: all visible).
    """
    __tablename__ = "budget_variant_hidden_withdrawal_goals"

    variant_id: Mapped[int] = mapped_column(Integer, nullable=False, primary_key=True)
    goal_id: Mapped[int] = mapped_column(Integer, nullable=False, primary_key=True)

    __table_args__ = (
        Index('ix_bvhwg_variant', 'variant_id'),
    )


# ============================================================================
# Subscriptions Models
# ============================================================================


class SubscriptionModel(Base):
    """Subscription tracking: links expense and income categories"""
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    expense_category_id: Mapped[int] = mapped_column(Integer, nullable=False)  # -> categories (EXPENSE)
    income_category_id: Mapped[int] = mapped_column(Integer, nullable=False)   # -> categories (INCOME)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    paid_until_self: Mapped[date_type | None] = mapped_column(Date, nullable=True)

    # Notification settings
    # Включено по умолчанию: раньше флаг не выставлялся нигде, оставался false,
    # и ежедневное задание отсекало вообще все подписки — уведомления об
    # окончании не приходили ни разу. 0 = напомнить в день окончания.
    notify_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    notify_days_before: Mapped[int | None] = mapped_column(Integer, nullable=True, default=0, server_default="0")

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class ContactModel(Base):
    """Global contact directory — people who participate in subscriptions"""
    __tablename__ = "contacts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class BudgetPeriodClosure(Base):
    """Статья/цель закрыта на период: «больше сюда не потрачу/не отложу».

    Убирает «осталось потратить X» из плана и учитывается в прогнозе баланса.
    """
    __tablename__ = "budget_period_closures"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(16), nullable=False)  # category|goal|withdrawal
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("account_id", "year", "month", "entity_type", "entity_id", name="uq_budget_period_closure"),
    )


class PlanAccuracyVerdict(Base):
    """Ручная оценка выбивающейся из плана статьи за закрытый месяц.

    FIT  — недорасход «вписался» (сэкономил/дешевле) → считается точным.
    MISS — реальный промах → считается мимо.
    Перерасход вне коридора всегда мимо и вердиктом не помечается.
    """
    __tablename__ = "plan_accuracy_verdicts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    category_id: Mapped[int] = mapped_column(Integer, nullable=False)
    verdict: Mapped[str] = mapped_column(String(8), nullable=False)  # FIT | MISS
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("account_id", "year", "month", "category_id", name="uq_plan_accuracy_verdict"),
    )


class CategorySuggestLog(Base):
    """Что подсказали при вводе операции и что юзер выбрал (обучение движка)."""
    __tablename__ = "category_suggest_log"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    operation_type: Mapped[str] = mapped_column(String(16), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(precision=20, scale=2), nullable=False)
    wallet_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    suggested_category_id: Mapped[int] = mapped_column(Integer, nullable=False)
    chosen_category_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    accepted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


# Проверки событий (да/нет перед повторением) — раздел удалён 21.12.2026.
class CheckModel(Base):
    """Проверка: да/нет-вопрос перед событием или на конкретную дату."""
    __tablename__ = "checks"

    check_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    question: Mapped[str] = mapped_column(String(500), nullable=False)
    event_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)  # -> events
    days_before: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    ask_date: Mapped[date_type | None] = mapped_column(Date, nullable=True)  # одиночный вопрос
    fallback_task_title: Mapped[str | None] = mapped_column(String(300), nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class CheckAnswerModel(Base):
    """Ответ на проверку по конкретной дате повторения (дедуп + история)."""
    __tablename__ = "check_answers"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    check_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("checks.check_id", ondelete="CASCADE"), nullable=False
    )
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    occurrence_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    answer: Mapped[str] = mapped_column(String(8), nullable=False)  # YES | NO
    task_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    answered_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("check_id", "occurrence_date", name="uq_check_answer"),
    )


class DebtModel(Base):
    """Долги и займы: кому/от кого, сумма, срок, частичные возвраты."""
    __tablename__ = "debts"

    debt_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    direction: Mapped[str] = mapped_column(String(16), nullable=False)  # LENT (мне должны) | BORROWED (я должен)
    counterparty: Mapped[str] = mapped_column(String(255), nullable=False)
    contact_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # -> contacts.id (без FK: контакт можно удалить)

    amount: Mapped[Decimal] = mapped_column(Numeric(precision=20, scale=2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, server_default="RUB")
    opened_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    due_date: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    note: Mapped[str] = mapped_column(Text, nullable=False, server_default="")

    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="OPEN")  # OPEN | CLOSED
    closed_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class DebtPaymentModel(Base):
    """Частичный возврат по долгу."""
    __tablename__ = "debt_payments"

    payment_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    debt_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("debts.debt_id", ondelete="CASCADE"), nullable=False, index=True
    )
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    amount: Mapped[Decimal] = mapped_column(Numeric(precision=20, scale=2), nullable=False)
    paid_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    note: Mapped[str] = mapped_column(String(500), nullable=False, server_default="")
    # Операция, из которой создан платёж. Без этой связи отмена операции
    # оставляла бы платёж висеть: долг считался бы погашенным, хотя
    # денег не уходило.
    transaction_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class WishModel(Base):
    """Read model: Wishes - long-term intentions backlog"""
    __tablename__ = "wishes"

    wish_id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    title: Mapped[str] = mapped_column(String(500), nullable=False)
    wish_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # PURCHASE, EVENT, PLACE, OTHER
    status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # IDEA, CONSIDERING, PLANNED, DONE, CANCELED

    # Scheduling (mutually exclusive)
    target_date: Mapped[date_type | None] = mapped_column(Date, nullable=True, index=True)
    target_month: Mapped[str | None] = mapped_column(String(7), nullable=True, index=True)  # YYYY-MM format

    # Finance
    estimated_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    is_recurring: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false", index=True)
    last_completed_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)

    # Meta
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[DateTime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )


# ============================================================================
# Goals (Savings Goals) Read Models
# ============================================================================


class GoalInfo(Base):
    """Read model: Savings goals (built by GoalsProjector)"""
    __tablename__ = "goals"

    goal_id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    target_amount: Mapped[Decimal | None] = mapped_column(Numeric(precision=20, scale=2), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")

    created_at: Mapped[DateTime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )


class GoalWalletBalance(Base):
    """Read model: Goal x Wallet balance (built by GoalWalletBalancesProjector)"""
    __tablename__ = "goal_wallet_balances"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    goal_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    wallet_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=20, scale=2), nullable=False, server_default="0"
    )

    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint('goal_id', 'wallet_id', name='uq_goal_wallet'),
        Index('ix_goal_wallet_account', 'account_id', 'goal_id'),
    )


class BudgetGoalPlan(Base):
    """Read model: Budget savings plan per goal per month (built by BudgetProjector)"""
    __tablename__ = "budget_goal_plans"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    budget_month_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # -> budget_months
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    goal_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # -> goals

    plan_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=20, scale=2), nullable=False, server_default="0"
    )
    note: Mapped[str | None] = mapped_column(String(512), nullable=True)

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint('budget_month_id', 'goal_id', name='uq_budget_goal_plan'),
        Index('ix_budget_goal_plan_month', 'budget_month_id'),
    )


class GoalSavingPlan(Base):
    """Накопительный план на цель: «к декабрю нужно 30 000, копить с января».

    Бюджет выводит из него помесячный взнос и подставляет в строку
    «Отложить». Сами расчётные суммы нигде не хранятся: иначе правка
    срока оставляла бы устаревшие цифры, а ежегодный режим требовал бы
    фонового задания, дописывающего следующий год.
    """
    __tablename__ = "goal_saving_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    goal_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    # «На др брата». В бюджете планы одной цели складываются в одно
    # число, и без названия разбивку не прочитать.
    title: Mapped[str] = mapped_column(String(120), nullable=False, server_default="")

    target_amount: Mapped[Decimal] = mapped_column(Numeric(precision=20, scale=2), nullable=False)

    # YYYY-MM. Строка, а не дата: день здесь ничего не значит, а
    # лексикографическое сравнение совпадает с хронологическим.
    start_month: Mapped[str] = mapped_column(String(7), nullable=False)
    target_month: Mapped[str] = mapped_column(String(7), nullable=False)

    # Копить ли в сам целевой месяц. Для страховки в декабре обычно нет:
    # деньги должны лежать к его началу.
    save_in_target_month: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    repeat_yearly: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")

    # Что план делает в целевом месяце. Копить — половина дела: деньги
    # надо ещё забрать из отложенного и потратить.
    withdraw_in_target: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    # Статья, в которую подставить плановый расход. None — не подставлять.
    expense_category_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Округлять взнос вверх до сотни: делением почти всегда выходит сумма
    # с копейками, а переводить 1 454,55 каждый месяц неудобно.
    #
    # default= обязателен вдобавок к server_default: на SQLite строковый
    # серверный дефолт "false" читается обратно как True, и тесты
    # получали округление там, где его не просили.
    round_to_100: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class BudgetGoalWithdrawalPlan(Base):
    """Read model: Budget withdrawal plan per goal per month ('Взять из отложенного')."""
    __tablename__ = "budget_goal_withdrawal_plans"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    budget_month_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    goal_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    plan_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=20, scale=2), nullable=False, server_default="0"
    )
    note: Mapped[str | None] = mapped_column(String(512), nullable=True)

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint('budget_month_id', 'goal_id', name='uq_budget_goal_withdrawal_plan'),
        Index('ix_bgwp_month', 'budget_month_id'),
    )


class SubscriptionMemberModel(Base):
    """Link table: which contact participates in which subscription"""
    __tablename__ = "subscription_members"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    subscription_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    contact_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # -> contacts
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")

    payment_per_year: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    payment_per_month: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    paid_until: Mapped[date_type | None] = mapped_column(Date, nullable=True)

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class SubscriptionCoverageModel(Base):
    """Coverage period: OPERATION (tied to transaction) or INITIAL (manual entry)"""
    __tablename__ = "subscription_coverages"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    subscription_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    source_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="OPERATION", server_default="OPERATION",
    )  # OPERATION / INITIAL
    payer_type: Mapped[str] = mapped_column(String(16), nullable=False)  # SELF / MEMBER
    member_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # -> subscription_members
    transaction_id: Mapped[int | None] = mapped_column(Integer, nullable=True, unique=True)  # -> transactions_feed (NULL for INITIAL)
    start_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    end_date: Mapped[date_type] = mapped_column(Date, nullable=False)  # inclusive

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint('transaction_id', name='uq_coverage_transaction'),
        Index('ix_coverage_sub_payer', 'subscription_id', 'payer_type', 'member_id'),
    )


class SubscriptionNotificationLog(Base):
    """Log of sent subscription expiration notifications (prevents duplicates)."""
    __tablename__ = "subscription_notification_log"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    subscription_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    member_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # NULL = SELF
    notified_for_date: Mapped[date_type] = mapped_column(Date, nullable=False)

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint('subscription_id', 'member_id', 'notified_for_date',
                         name='uq_sub_notification_log'),
    )


# ============================================================================
# Documents
# ============================================================================


class DocumentModel(Base):
    """Personal documents with expiry tracking (passport, visa, driver license, etc.)"""
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    doc_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    issued_date: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    notify_days_before: Mapped[int | None] = mapped_column(Integer, nullable=True, server_default="30")
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


# ============================================================================
# Maintenance
# ============================================================================


class MaintenanceItemModel(Base):
    """Maintenance tracker: recurring tasks with rolling interval from last completion."""
    __tablename__ = "maintenance_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    interval_days: Mapped[int] = mapped_column(Integer, nullable=False)
    last_done_date: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    last_done_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    notify_days_before: Mapped[int | None] = mapped_column(Integer, nullable=True, server_default="3")
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


# ============================================================================
# Body Metrics
# ============================================================================


class BodyMetricModel(Base):
    """Body metrics tracker: weight, blood pressure, pulse."""
    __tablename__ = "body_metrics"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    metric_type: Mapped[str] = mapped_column(String(50), nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    value2: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    recorded_at: Mapped[date_type] = mapped_column(Date, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


# ============================================================================
# Media Log
# ============================================================================


class MediaEntryModel(Base):
    """Media log: books, movies, series, games with status and rating."""
    __tablename__ = "media_entries"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    media_type: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    author: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="want")
    rating: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    cover_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    finished_at: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    release_date: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    release_date_source: Mapped[str | None] = mapped_column(String(10), nullable=True)
    kp_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    episodes_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    next_episode_date: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    next_episode_label: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # Событие календаря: премьера фильма или серия сериала. Через него
    # запись попадает в План и висит там, пока её не отметят.
    event_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


# ============================================================================
# Football Matches (раздел удалён)
# ============================================================================
# Вкладка «Матчи» и страница футбола убраны. Модель оставлена по той же
# причине, что и у меню: таблицу никто не дропал, а без модели alembic
# autogenerate предложил бы её снести. Удалять — отдельной миграцией.


class FootballMatchModel(Base):
    """Global table of football fixtures fetched from api-football.com."""
    __tablename__ = "football_matches"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    external_id: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)

    match_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    match_time: Mapped[str | None] = mapped_column(String(10), nullable=True)

    home_team: Mapped[str] = mapped_column(String(100), nullable=False)
    away_team: Mapped[str] = mapped_column(String(100), nullable=False)
    competition: Mapped[str] = mapped_column(String(100), nullable=False)
    venue: Mapped[str | None] = mapped_column(String(100), nullable=True)

    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="NS")
    score_home: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score_away: Mapped[int | None] = mapped_column(Integer, nullable=True)

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)

# ============================================================================
# Meal Plan (раздел удалён)
# ============================================================================
# Страницей и API «Меню на неделю» не пользовались, и они убраны. Модели
# остались намеренно: таблицы в базе никто не дропал, а без модели
# alembic autogenerate предложил бы их снести вместе с данными. Удалять
# — только вместе с миграцией, осознанно.


class DishModel(Base):
    """Dish catalog entry."""
    __tablename__ = "dishes"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    meal_types: Mapped[str | None] = mapped_column(Text, nullable=True)  # comma-separated
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)  # HTML from Tiptap
    created_at: Mapped[DateTime] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)


class DishIngredientModel(Base):
    """Ingredient row for a dish."""
    __tablename__ = "dish_ingredients"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    dish_id: Mapped[int] = mapped_column(Integer, ForeignKey("dishes.id", ondelete="CASCADE"), nullable=False, index=True)
    ingredient_name: Mapped[str] = mapped_column(Text, nullable=False)
    quantity: Mapped[str | None] = mapped_column(String(50), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(30), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")


class MealPlanEntryModel(Base):
    """Weekly meal plan entries: one row per (account, week, day, slot)."""
    __tablename__ = "meal_plan_entries"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    week_start: Mapped[date_type] = mapped_column(Date, nullable=False)
    day_of_week: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    meal_slot: Mapped[str] = mapped_column(String(20), nullable=False)
    dish_name: Mapped[str] = mapped_column(Text, nullable=False)
    dish_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("dishes.id", ondelete="SET NULL"), nullable=True)

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


# ============================================================================
# XP / Gamification
# ============================================================================


class UserXpState(Base):
    """Read model: User XP and level state (built by XpProjector)."""
    __tablename__ = "user_xp_state"

    user_id: Mapped[int] = mapped_column(primary_key=True)
    level: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    total_xp: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    current_level_xp: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    xp_to_next_level: Mapped[int] = mapped_column(Integer, nullable=False, server_default="100")
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class XpEvent(Base):
    """Read model: Individual XP award record (idempotency + history)."""
    __tablename__ = "xp_events"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    source_event_id: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    xp_amount: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class UserActivityDaily(Base):
    """Read model: daily activity aggregation per user (built by ActivityProjector)."""
    __tablename__ = "user_activity_daily"

    user_id: Mapped[int] = mapped_column(Integer, nullable=False, primary_key=True)
    day_date: Mapped[date_type] = mapped_column(Date, nullable=False, primary_key=True)
    ops_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    tasks_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    habits_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    # Своя колонка, а не плюс к задачам: подписи в графиках иначе врали бы.
    events_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    goals_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    points: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class ProjectModel(Base):
    """Projects — containers for tasks with board statuses."""
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="planned", index=True)

    start_date: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    due_date: Mapped[date_type | None] = mapped_column(Date, nullable=True)

    board_columns: Mapped[str | None] = mapped_column(Text, nullable=True)
    hide_from_plan: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false", default=False)

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class ProjectAnalyticsSnapshot(Base):
    """Monthly analytics snapshot for a project."""
    __tablename__ = "project_analytics_snapshot"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False,
    )
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    calculated_at = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)

    # discipline
    tasks_completed_total: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    tasks_completed_on_time: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    tasks_completed_late: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    discipline_percent = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    overdue_open_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    # reschedule
    reschedule_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    # velocity (weeks 1-5 of the month)
    velocity_week1: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    velocity_week2: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    velocity_week3: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    velocity_week4: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    velocity_week5: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    # cycle time
    avg_cycle_time_days = mapped_column(Numeric(6, 2), nullable=False, server_default="0")

    __table_args__ = (
        UniqueConstraint("project_id", "year", "month", name="uq_project_analytics_ym"),
    )


class StrategicMonthSnapshot(Base):
    """Monthly strategic dashboard snapshot (Life Score)."""
    __tablename__ = "strategic_month_snapshot"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    calculated_at = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)

    # Finance
    assets_total = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    debt_total = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    debt_ratio = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    savings_total = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    income_mtd = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    expense_mtd = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    savings_rate = mapped_column(Numeric(6, 2), nullable=False, server_default="0")

    # Projects
    active_projects_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    projects_avg_discipline = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    projects_overdue_total: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    # Discipline
    global_discipline_percent = mapped_column(Numeric(6, 2), nullable=False, server_default="0")

    # Focus
    in_progress_total: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    focus_score = mapped_column(Numeric(6, 2), nullable=False, server_default="0")

    # Scores
    finance_score = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    discipline_score = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    project_score = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    life_score = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    life_score_projection = mapped_column(Numeric(6, 2), nullable=False, server_default="0")

    __table_args__ = (
        UniqueConstraint("account_id", "year", "month", name="uq_strategic_snapshot_aym"),
    )


class StrategicScoreBreakdown(Base):
    """Per-metric breakdown for a strategic snapshot."""
    __tablename__ = "strategic_score_breakdown"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    snapshot_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("strategic_month_snapshot.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    component: Mapped[str] = mapped_column(String(20), nullable=False)
    metric_key: Mapped[str] = mapped_column(String(50), nullable=False)
    raw_value = mapped_column(Numeric(14, 2), nullable=True)
    normalized_score = mapped_column(Numeric(6, 2), nullable=False)
    weight = mapped_column(Numeric(6, 3), nullable=False)
    penalty_value = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    penalty_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    link_url: Mapped[str | None] = mapped_column(Text, nullable=True)


class StrategicDailySnapshot(Base):
    """Daily Life Score snapshot for intra-month dynamics."""
    __tablename__ = "strategic_daily_snapshot"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False)
    date: Mapped[date_type] = mapped_column(Date, nullable=False)
    life_score = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    finance_score = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    discipline_score = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    project_score = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    focus_score = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    created_at = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("account_id", "date", name="uq_strategic_daily_ad"),
    )


class StrategicWeeklyReview(Base):
    """Weekly review aggregation."""
    __tablename__ = "strategic_weekly_review"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    week_number: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)
    life_score_avg = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    finance_avg = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    discipline_avg = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    project_avg = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    focus_avg = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    main_problem: Mapped[str | None] = mapped_column(Text, nullable=True)
    improvement_trend = mapped_column(Numeric(6, 2), nullable=False, server_default="0")

    __table_args__ = (
        UniqueConstraint("account_id", "year", "week_number", name="uq_strategic_weekly_ayw"),
    )


class EfficiencySettings(Base):
    """Per-user settings for Efficiency Score weights and thresholds."""
    __tablename__ = "efficiency_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)

    # Metric weights (normalised to sum=1.0 on save)
    w_ontime = mapped_column(Numeric(5, 3), nullable=False, server_default="0.250")
    w_overdue = mapped_column(Numeric(5, 3), nullable=False, server_default="0.200")
    w_reschedule = mapped_column(Numeric(5, 3), nullable=False, server_default="0.150")
    w_churn = mapped_column(Numeric(5, 3), nullable=False, server_default="0.150")
    w_wip = mapped_column(Numeric(5, 3), nullable=False, server_default="0.150")
    w_velocity = mapped_column(Numeric(5, 3), nullable=False, server_default="0.100")

    # Thresholds: green = best zone, yellow = acceptable (penalty beyond yellow)
    thr_ontime_green = mapped_column(Numeric(5, 2), nullable=False, server_default="85.0")
    thr_ontime_yellow = mapped_column(Numeric(5, 2), nullable=False, server_default="70.0")
    thr_overdue_green: Mapped[int] = mapped_column(Integer, nullable=False, server_default="3")
    thr_overdue_yellow: Mapped[int] = mapped_column(Integer, nullable=False, server_default="7")
    thr_reschedule_green: Mapped[int] = mapped_column(Integer, nullable=False, server_default="3")
    thr_reschedule_yellow: Mapped[int] = mapped_column(Integer, nullable=False, server_default="7")
    thr_churn_green: Mapped[int] = mapped_column(Integer, nullable=False, server_default="2")
    thr_churn_yellow: Mapped[int] = mapped_column(Integer, nullable=False, server_default="5")
    thr_wip_green: Mapped[int] = mapped_column(Integer, nullable=False, server_default="5")
    thr_wip_yellow: Mapped[int] = mapped_column(Integer, nullable=False, server_default="10")
    thr_velocity_green = mapped_column(Numeric(5, 2), nullable=False, server_default="5.0")
    thr_velocity_yellow = mapped_column(Numeric(5, 2), nullable=False, server_default="2.0")

    updated_at = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)


class EfficiencySnapshot(Base):
    """Daily snapshot of computed efficiency metrics and composite score."""
    __tablename__ = "efficiency_snapshot"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_date: Mapped[date_type] = mapped_column(Date, nullable=False)

    # Raw metric values
    ontime_rate = mapped_column(Numeric(5, 2), nullable=False, server_default="0")
    overdue_open: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    reschedule_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    churn_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    wip_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    velocity_7d = mapped_column(Numeric(5, 2), nullable=False, server_default="0")

    # Normalised sub-scores (0–100)
    s_ontime = mapped_column(Numeric(5, 2), nullable=False, server_default="0")
    s_overdue = mapped_column(Numeric(5, 2), nullable=False, server_default="0")
    s_reschedule = mapped_column(Numeric(5, 2), nullable=False, server_default="0")
    s_churn = mapped_column(Numeric(5, 2), nullable=False, server_default="0")
    s_wip = mapped_column(Numeric(5, 2), nullable=False, server_default="0")
    s_velocity = mapped_column(Numeric(5, 2), nullable=False, server_default="0")

    # Composite score
    efficiency_score = mapped_column(Numeric(5, 2), nullable=False, server_default="0")
    calculated_at = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("account_id", "snapshot_date", name="uq_efficiency_snapshot_ad"),
    )


class EfficiencySnapshotItem(Base):
    """Per-task drill-down items for an efficiency snapshot."""
    __tablename__ = "efficiency_snapshot_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    snapshot_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("efficiency_snapshot.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    metric_key: Mapped[str] = mapped_column(String(32), nullable=False)
    task_id: Mapped[int] = mapped_column(Integer, nullable=False)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)


class PushSubscription(Base):
    """Web Push subscription for a user device."""
    __tablename__ = "push_subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    endpoint: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    p256dh: Mapped[str] = mapped_column(Text, nullable=False)
    auth: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


# ── Knowledge Base ──

class ArticleModel(Base):
    """Knowledge base article."""
    __tablename__ = "articles"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content_md: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    type: Mapped[str] = mapped_column(String(20), nullable=False, server_default="note", index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="draft", index=True)
    pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class TagModel(Base):
    """Knowledge base tag."""
    __tablename__ = "tags"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False)

    __table_args__ = (
        UniqueConstraint("account_id", "name", name="uq_tag_account_name"),
    )


class ArticleTagModel(Base):
    """Many-to-many: article <-> tag."""
    __tablename__ = "article_tags"

    article_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("articles.id", ondelete="CASCADE"),
        nullable=False, primary_key=True,
    )
    tag_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("tags.id", ondelete="CASCADE"),
        nullable=False, primary_key=True,
    )


class ArticleLinkModel(Base):
    """Polymorphic link: article -> any entity (project, task, etc.)."""
    __tablename__ = "article_links"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    article_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("articles.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    entity_type: Mapped[str] = mapped_column(String(30), nullable=False)
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)

    __table_args__ = (
        Index("ix_article_links_entity", "entity_type", "entity_id"),
    )


# ── Project Tags ──

class ProjectTagModel(Base):
    """Tag scoped to a project."""
    __tablename__ = "project_tags"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    color: Mapped[str | None] = mapped_column(String(20), nullable=True)
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False,
    )

    __table_args__ = (
        UniqueConstraint("project_id", "name", name="uq_project_tag_name"),
    )


class TaskProjectTagModel(Base):
    """Many-to-many: task <-> project tag."""
    __tablename__ = "task_project_tags"

    task_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("tasks.task_id", ondelete="CASCADE"),
        nullable=False, primary_key=True, index=True,
    )
    project_tag_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("project_tags.id", ondelete="CASCADE"),
        nullable=False, primary_key=True, index=True,
    )


# ============================================================================
# Notification Engine
# ============================================================================

class NotificationRule(Base):
    """Rule registry — each row defines one notification rule type."""
    __tablename__ = "notification_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    params_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})


class NotificationModel(Base):
    """One notification record per distinct event occurrence (deduped per day)."""
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    rule_code: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="info")
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    body_inapp: Mapped[str] = mapped_column(Text, nullable=False)
    body_telegram: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class NotificationDelivery(Base):
    """Per-channel delivery tracking for each notification."""
    __tablename__ = "notification_deliveries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    notification_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("notifications.id", ondelete="CASCADE"), nullable=False
    )
    channel: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    sent_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (UniqueConstraint("notification_id", "channel", name="uq_delivery_channel"),)


class UserNotificationSettings(Base):
    """Per-user notification preferences and quiet hours."""
    __tablename__ = "user_notification_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    quiet_start: Mapped[time_type | None] = mapped_column(Time, nullable=True)
    quiet_end: Mapped[time_type | None] = mapped_column(Time, nullable=True)
    channels_json: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default={"inapp": True, "telegram": False, "email": False}
    )
    # {kind: {"enabled": bool, "silent": bool}} — настройки по видам уведомлений
    rule_prefs_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})


class TelegramSettings(Base):
    """User's Telegram bot token + chat_id for notification delivery."""
    __tablename__ = "telegram_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    bot_token: Mapped[str | None] = mapped_column(String(512), nullable=True)
    chat_id: Mapped[str | None] = mapped_column(String(512), nullable=True)
    connected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    connected_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    # Секрет в URL вебхука (команды бота); NULL = вебхук не зарегистрирован
    webhook_secret: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    # Подтверждённое смещение getUpdates для long-polling
    poll_offset: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")


class EmailSettings(Base):
    """User's email settings for notification delivery (stub)."""
    __tablename__ = "email_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    email: Mapped[str | None] = mapped_column(String(256), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class StrategyTarget(Base):
    """Persistent personal target for a strategy metric."""
    __tablename__ = "strategy_targets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    # DEBT_LOAD | TASK_DISCIPLINE | HABIT_DISCIPLINE | INCOME_CATEGORY
    metric_type: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    target_value: Mapped[float] = mapped_column(nullable=False)
    baseline_value: Mapped[float | None] = mapped_column(nullable=True)
    category_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


# ============================================================================
# Shared Lists (wishlist, giftlist, roadmap)
# ============================================================================

class SharedList(Base):
    """A shareable list: wishlist, gift list, roadmap, or trip."""
    __tablename__ = "shared_lists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    list_type: Mapped[str] = mapped_column(String(32), nullable=False)  # wishlist | giftlist | roadmap | trip
    slug: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    # JSON array of {key, label, color} for custom statuses; null = use defaults
    custom_statuses: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    # Trip-specific fields
    budget_amount: Mapped[Decimal | None] = mapped_column(Numeric(precision=20, scale=2), nullable=True)
    period_from: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    period_to: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class SharedListGroup(Base):
    """A group/category within a shared list."""
    __tablename__ = "shared_list_groups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    list_id: Mapped[int] = mapped_column(Integer, ForeignKey("shared_lists.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    sort_order: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="0")
    color: Mapped[str | None] = mapped_column(String(32), nullable=True)


class SharedListItem(Base):
    """An item within a shared list."""
    __tablename__ = "shared_list_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    list_id: Mapped[int] = mapped_column(Integer, ForeignKey("shared_lists.id", ondelete="CASCADE"), nullable=False, index=True)
    group_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("shared_list_groups.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    price: Mapped[Decimal | None] = mapped_column(Numeric(precision=14, scale=2), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, server_default="RUB")
    status: Mapped[str] = mapped_column(String(32), nullable=False, server_default="open")  # open | done | reserved
    # Дата, к которой хочется купить. В этот день заводится задача «Купить …».
    want_by: Mapped[date_type | None] = mapped_column(Date, nullable=True, index=True)
    # Та самая задача: защищает от повторного создания и связывает
    # её выполнение с отметкой «куплено». См. app/application/shopping_tasks.py
    task_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    reserved_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    planned_op_template_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # -> operation_templates
    sort_order: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="0")
    completed_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class ListPlanItem(Base):
    """Trip-list plan line item: airline 30000, hotel 50000, etc."""
    __tablename__ = "list_plan_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    list_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(precision=20, scale=2), nullable=False, server_default="0")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


# ============================================================================
# Digests (weekly / future monthly / quarterly / yearly recaps)
# ============================================================================

class DigestModel(Base):
    """Stored periodic digest (tasks, habits, finance, efficiency, XP summary)."""
    __tablename__ = "digests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    period_type: Mapped[str] = mapped_column(String(16), nullable=False)   # 'week' | 'month' | 'quarter' | 'year'
    period_key: Mapped[str] = mapped_column(String(16), nullable=False)    # e.g. '2026-W16'
    generated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    ai_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    viewed_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint('account_id', 'period_type', 'period_key', name='uq_digest_account_period'),
        Index('ix_digest_account_type_generated', 'account_id', 'period_type', 'generated_at'),
    )


# ============================================================================
# App Config (admin-managed key-value settings, e.g. OpenAI API key)
# ============================================================================

class AppConfigModel(Base):
    """Admin-managed application configuration (key-value store)."""
    __tablename__ = "app_config"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


# ============================================================================
# Digest Dispatch Log (idempotency guard for morning/evening push digests)
# ============================================================================

class DigestDispatchLog(Base):
    """One row per (user_id, kind, sent_date) — prevents duplicate digest pushes."""
    __tablename__ = "digest_dispatch_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)   # 'morning' | 'evening'
    sent_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    sent_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint('user_id', 'kind', 'sent_date', name='uq_digest_dispatch'),
    )


class ProductionCalendarCache(Base):
    """Persistent cache of Russian production calendar (from xmlcalendar.ru).

    day_types_json is a map {"YYYY-MM-DD": "work|weekend|holiday|preholiday"}
    for the whole year. Survives container restarts so we don't re-fetch on
    every boot and stay correct when xmlcalendar.ru is unreachable.
    """
    __tablename__ = "production_calendar_cache"

    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    day_types_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    fetched_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


# ============================================================================
# Counters
# ============================================================================

class CounterModel(Base):
    """Arbitrary counters — manual or auto-linked to event/task category."""
    __tablename__ = "counters"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    emoji: Mapped[str | None] = mapped_column(String(16), nullable=True)
    mode: Mapped[str] = mapped_column(String(32), nullable=False, server_default="manual")  # manual | auto_event | auto_task
    source_category_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    period_type: Mapped[str] = mapped_column(String(16), nullable=False, server_default="year")  # year | month
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    created_at: Mapped[DateTime] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)


class CounterEntryModel(Base):
    """Manual increment/decrement entries for CounterModel."""
    __tablename__ = "counter_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    counter_id: Mapped[int] = mapped_column(Integer, ForeignKey("counters.id", ondelete="CASCADE"), nullable=False, index=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    recorded_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    delta: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    created_at: Mapped[DateTime] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)


# ── CalDAV ──────────────────────────────────────────────────────────────────

class CalDAVTokenModel(Base):
    """CalDAV auth tokens — one per user, used for iPhone Reminders integration."""
    __tablename__ = "caldav_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    created_at: Mapped[DateTime] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)


# ── Collection ────────────────────────────────────────────────────────────────

class CollectionCategory(Base):
    __tablename__ = "collection_categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    emoji: Mapped[str | None] = mapped_column(String(10), nullable=True)
    # serial | name | pokemon
    tracking_type: Mapped[str] = mapped_column(String(20), nullable=False, server_default="name")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_at: Mapped[DateTime] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)


class CollectionItem(Base):
    __tablename__ = "collection_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    category_id: Mapped[int] = mapped_column(Integer, ForeignKey("collection_categories.id", ondelete="CASCADE"), nullable=False, index=True)

    # Common identifier
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    serial_number: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Banknote-specific
    denomination: Mapped[str | None] = mapped_column(String(50), nullable=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True)
    issue_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    series: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # Pokemon-specific
    pokemon_card_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    pokemon_set_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    pokemon_card_number: Mapped[str | None] = mapped_column(String(20), nullable=True)
    pokemon_rarity: Mapped[str | None] = mapped_column(String(80), nullable=True)
    pokemon_image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Financial
    acquisition_date: Mapped[date_type | None] = mapped_column(Date(), nullable=True)
    acquisition_price: Mapped[Decimal] = mapped_column(Numeric(precision=14, scale=2), nullable=False, server_default="0")
    current_value: Mapped[Decimal] = mapped_column(Numeric(precision=14, scale=2), nullable=False, server_default="0")

    # Common
    comment: Mapped[str | None] = mapped_column(Text(), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_at: Mapped[DateTime] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[DateTime] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class CollectionPriceHistory(Base):
    __tablename__ = "collection_price_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(Integer, ForeignKey("collection_items.id", ondelete="CASCADE"), nullable=False, index=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    valued_at: Mapped[date_type] = mapped_column(Date(), nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(precision=14, scale=2), nullable=False)
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[DateTime] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)


class PokemonCard(Base):
    """Local mirror of pokemontcg.io card data (loaded from GitHub JSON)."""
    __tablename__ = "pokemon_cards"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)   # e.g. "base1-4"
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    set_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    set_name: Mapped[str] = mapped_column(String(150), nullable=False)
    number: Mapped[str] = mapped_column(String(20), nullable=False)
    rarity: Mapped[str | None] = mapped_column(String(80), nullable=True)
    supertype: Mapped[str | None] = mapped_column(String(30), nullable=True)
    image_url_small: Mapped[str | None] = mapped_column(String(500), nullable=True)
    image_url_large: Mapped[str | None] = mapped_column(String(500), nullable=True)


# ── Флеш-карты (раздел удалён) ──────────────────────────────────────────────
# Страница, виджет дашборда и API убраны: ими не пользовались. Модели
# оставлены, как у меню и футбола: таблицы никто не дропал, а без модели
# alembic autogenerate предложил бы снести их вместе с содержимым.


class FlashcardCategory(Base):
    __tablename__ = "flashcard_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    emoji: Mapped[str | None] = mapped_column(String(10), nullable=True)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Flashcard(Base):
    __tablename__ = "flashcards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category_id: Mapped[int] = mapped_column(Integer, ForeignKey("flashcard_categories.id", ondelete="CASCADE"), nullable=False)
    word: Mapped[str] = mapped_column(String(200), nullable=False)
    short_definition: Mapped[str] = mapped_column(String(500), nullable=False)
    simple_explanation: Mapped[str] = mapped_column(Text(), nullable=False)
    example: Mapped[str] = mapped_column(Text(), nullable=False)
    difficulty: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class UserFlashcardProgress(Base):
    __tablename__ = "user_flashcard_progress"
    __table_args__ = (UniqueConstraint("account_id", "flashcard_id", name="uq_user_flashcard"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    flashcard_id: Mapped[int] = mapped_column(Integer, ForeignKey("flashcards.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="new")
    interval_days: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    ease_factor: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False, default=Decimal("2.5"))
    next_review_at: Mapped[date_type | None] = mapped_column(Date(), nullable=True)
    repetitions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    wrong_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    first_seen_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    last_reviewed_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)


class MandatoryCategory(Base):
    """Categories the user marks as mandatory (обязательные расходы). Kept in a
    separate table (not the event-sourced categories read model) so it survives
    projector rebuilds."""
    __tablename__ = "mandatory_categories"
    __table_args__ = (
        UniqueConstraint("account_id", "category_id", name="uq_mandatory_category"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    category_id: Mapped[int] = mapped_column(Integer, nullable=False)


# ── AI operations assistant (quick input) ────────────────────────────────────

class MerchantRule(Base):
    """Self-learning rules for the AI operations parser: normalized merchant
    key → preferred category/wallet. Confirmed choices bump `hits`; the parser
    trusts high-hit rules over LLM guesses. Not an operation field — a service
    table (counterparty is intentionally NOT stored on transactions)."""
    __tablename__ = "merchant_rules"
    __table_args__ = (
        UniqueConstraint("account_id", "merchant_key", name="uq_merchant_rule"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    merchant_key: Mapped[str] = mapped_column(String(128), nullable=False)  # lowercase, normalized
    category_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    wallet_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hits: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    last_used_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=func.now()
    )


class AiParseLog(Base):
    """History of AI parse sessions: source text, proposed operations, and the
    final user-confirmed result — for quality analysis and explanations."""
    __tablename__ = "ai_parse_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    source_text: Mapped[str] = mapped_column(Text, nullable=False)
    proposals_json: Mapped[str] = mapped_column(Text, nullable=False)  # JSON array as proposed
    final_json: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array as saved
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="PENDING")  # PENDING/RESOLVED/DISCARDED
    engine: Mapped[str] = mapped_column(String(16), nullable=False, server_default="llm")  # llm/rules/mixed
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=func.now()
    )
    resolved_at: Mapped[DateTime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)


class WalletBankRef(Base):
    """Bank account / card number references attached to a wallet so SMS text
    («СЧЁТ2670», карта *4212) can be matched to the right wallet. A wallet may
    have several refs. Separate table — wallet read model is projector-rebuilt."""
    __tablename__ = "wallet_bank_refs"
    __table_args__ = (
        UniqueConstraint("account_id", "ref_digits", name="uq_wallet_bank_ref"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    wallet_id: Mapped[int] = mapped_column(Integer, nullable=False)
    ref_type: Mapped[str] = mapped_column(String(8), nullable=False)  # ACCOUNT | CARD
    ref_digits: Mapped[str] = mapped_column(String(8), nullable=False)  # last digits as in SMS
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=func.now()
    )


class CashbackCategory(Base):
    """Справочник категорий кэшбека — наполняется пользователем постепенно.

    Категории переиспользуются между картами: именно поэтому они вынесены в
    отдельную таблицу, а не хранятся строкой в ставке — только так можно
    обнаружить, что одна категория заведена сразу на нескольких картах.
    """
    __tablename__ = "cashback_categories"
    __table_args__ = (
        UniqueConstraint("account_id", "title", name="uq_cashback_category_account_title"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=func.now()
    )


class CashbackEntry(Base):
    """Ставка кэшбека: карта + категория + процент на конкретный месяц.

    Месяц заполняется с нуля (копирования прошлого месяца нет by design).
    """
    __tablename__ = "cashback_entries"
    __table_args__ = (
        UniqueConstraint(
            "account_id", "wallet_id", "category_id", "period_month",
            name="uq_cashback_entry_card_category_month",
        ),
        Index("ix_cashback_entries_account_month", "account_id", "period_month"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    # Ссылка на кошелёк. FK не ставим: wallet_balances — read-model проектора.
    wallet_id: Mapped[int] = mapped_column(Integer, nullable=False)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("cashback_categories.id", ondelete="CASCADE"), nullable=False
    )
    percent: Mapped[Decimal] = mapped_column(Numeric(precision=5, scale=2), nullable=False)
    # Всегда 1-е число месяца.
    period_month: Mapped[date_type] = mapped_column(Date, nullable=False)
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class WidgetTokenModel(Base):
    """Токен для виджетов на домашнем экране iOS (Scriptable).

    Отдельный от CalDAV-токена намеренно: отзыв одного не должен ломать
    другое. Даёт доступ только на чтение виджетных данных.
    """
    __tablename__ = "widget_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class BackupStatusModel(Base):
    """Состояние последнего бэкапа — одна строка (id=1).

    Пишется скриптом backup_prod_db.sh через psql: контейнер приложения не
    видит папку с бэкапами, а в базу скрипт и так ходит. Нужно, чтобы тихий
    сбой выгрузки не оставался незамеченным месяцами, как это уже случилось.
    """
    __tablename__ = "backup_status"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_run_at: Mapped[DateTime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    size_text: Mapped[str | None] = mapped_column(String(32), nullable=True)
    offsite_ok: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    config_ok: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class ErrorEventModel(Base):
    """Необработанные исключения бэкенда — чтобы их было видно в приложении.

    Они и раньше ловились middleware, но уходили в stdout, то есть в docker
    logs, куда никто не смотрит. Поломку статистики бюджета так и нашли —
    случайно, по пустой странице.
    """
    __tablename__ = "error_events"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    occurred_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    # backend — исключение в запросе; frontend — ошибка в браузере/PWA;
    # job — сбой фоновой задачи (см. app/infrastructure/error_journal.py)
    source: Mapped[str] = mapped_column(String(20), nullable=False, server_default="backend")
    method: Mapped[str] = mapped_column(String(10), nullable=False)
    path: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)


class SlowRequestModel(Base):
    """Медленные запросы (> 500 мс на сервере) — что тормозит, видно в Настройках.

    path — шаблон маршрута (/api/v2/share/{slug}), а не конкретный адрес,
    чтобы одно медленное место не рассыпалось на сотню строк.
    """
    __tablename__ = "slow_requests"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    occurred_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    method: Mapped[str] = mapped_column(String(10), nullable=False)
    path: Mapped[str] = mapped_column(String(255), nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[int] = mapped_column(Integer, nullable=False)
    # Куда ушло время: «БД 59 запр. 120 мс · вход 450 мс · прочее 330 мс»
    detail: Mapped[str | None] = mapped_column(String(200), nullable=True)


class NotificationFailureModel(Base):
    """Неудачные отправки уведомлений — чтобы обрыв было видно в приложении.

    Поводом стал реальный случай: пользователь заблокировал своего бота в
    Telegram, уведомления перестали доходить, и месяцами никто не знал —
    приложение исправно писало «Telegram send failed» в лог, который не читают.
    """
    __tablename__ = "notification_failures"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    occurred_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    channel: Mapped[str] = mapped_column(String(16), nullable=False)   # telegram
    kind: Mapped[str] = mapped_column(String(32), nullable=False)      # task_reminder и т.п.
    error: Mapped[str] = mapped_column(Text, nullable=False)


class ReminderDeliveryModel(Base):
    """Отметка, что напоминание на конкретное время уже отправлено.

    Без неё напоминание жило ровно два минуты: диспетчер срабатывает раз в
    2 минуты и отправлял, только попав точно в это окно. Пропущенный тик —
    перезапуск контейнера, деплой, подвисшая база — терял напоминание
    навсегда, и система даже не знала, что должна была его отправить.

    С этой отметкой окно можно расширить: пропущенное догонит при следующем
    тике, а дубля не будет.
    """
    __tablename__ = "reminder_deliveries"
    __table_args__ = (
        UniqueConstraint("account_id", "kind", "entity_id", "fire_at",
                         name="uq_reminder_delivery"),
        Index("ix_reminder_deliveries_fire_at", "fire_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)      # task | event | habit
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)
    fire_at: Mapped[DateTime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    sent_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )


class CapitalGoalModel(Base):
    """Цель по чистому капиталу: «хочу N ₽ к такой-то дате».

    Одна цель на аккаунт — к ней и идём. `start_amount`/`start_date`
    фиксируются при постановке, чтобы прогресс считался от точки старта,
    а не от нуля: иначе с капиталом 500к и целью 1 млн прогресс сразу
    показал бы 50 % пройденного пути, которого никто не проходил.
    """
    __tablename__ = "capital_goals"
    __table_args__ = (
        Index("ix_capital_goals_account", "account_id", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, nullable=False)

    target_amount: Mapped[Decimal] = mapped_column(Numeric(precision=14, scale=2), nullable=False)
    target_date: Mapped[date_type] = mapped_column(Date, nullable=False)

    start_amount: Mapped[Decimal] = mapped_column(Numeric(precision=14, scale=2), nullable=False)
    start_date: Mapped[date_type] = mapped_column(Date, nullable=False)

    created_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[DateTime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
