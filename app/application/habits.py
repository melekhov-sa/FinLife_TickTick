"""Habit use cases: создание, архив, отметки, счётчики, вехи серий."""
from datetime import date, timedelta
from sqlalchemy.orm import Session

from app.infrastructure.eventlog.repository import EventLogRepository
from app.infrastructure.db.models import HabitModel, HabitOccurrence, EventLog
from app.domain.habit import Habit
from app.domain.habit_occurrence import HabitOccurrenceEvent
from app.readmodels.projectors.habits import HabitsProjector
from app.readmodels.projectors.xp import XpProjector
from app.readmodels.projectors.activity import ActivityProjector
from app.application.recurrence_rules import CreateRecurrenceRuleUseCase
from app.application.occurrence_generator import OccurrenceGenerator
from app.application.id_sequence import next_entity_id
from app.utils.clock import now_utc, today_local

TOGGLE_WINDOW_DAYS = 14


class HabitValidationError(ValueError):
    pass


class CreateHabitUseCase:
    """Creates a habit AND its recurrence rule in one go."""
    def __init__(self, db: Session):
        self.db = db
        self.event_repo = EventLogRepository(db)

    def execute(
        self,
        account_id: int,
        title: str,
        freq: str,
        interval: int,
        start_date: str,
        note: str | None = None,
        active_until: str | None = None,
        category_id: int | None = None,
        by_weekday: str | None = None,
        by_monthday: int | None = None,
        level: int = 1,
        reminder_time: str | None = None,
        habit_type: str = "binary",
        target_count: int | None = None,
        unit_label: str | None = None,
        actor_user_id: int | None = None,
    ) -> int:
        title = title.strip()
        if not title:
            raise HabitValidationError("Название привычки не может быть пустым")

        if level not in (1, 2, 3):
            raise HabitValidationError("Уровень должен быть 1, 2 или 3")
        if freq == "WEEKLY" and not by_weekday:
            raise HabitValidationError("Для еженедельной привычки выберите хотя бы один день недели")
        if freq == "MONTHLY" and by_monthday is None:
            raise HabitValidationError("Для ежемесячной привычки укажите день месяца")
        if freq == "MONTHLY" and by_monthday is not None and (by_monthday < 1 or by_monthday > 31):
            raise HabitValidationError("День месяца должен быть от 1 до 31")

        rule_uc = CreateRecurrenceRuleUseCase(self.db)
        rule_id = rule_uc.execute(
            account_id=account_id,
            freq=freq,
            interval=interval,
            start_date=start_date,
            until_date=active_until,
            by_weekday=by_weekday,
            by_monthday=by_monthday,
            actor_user_id=actor_user_id,
        )

        if habit_type == "counter" and (not target_count or target_count < 1):
            raise HabitValidationError("Для привычки-счётчика укажите целевое количество (≥ 1)")

        habit_id = self._generate_id()
        payload = Habit.create(
            account_id=account_id,
            habit_id=habit_id,
            title=title,
            rule_id=rule_id,
            active_from=start_date,
            note=note,
            active_until=active_until,
            category_id=category_id,
            level=level,
            reminder_time=reminder_time,
            habit_type=habit_type,
            target_count=target_count,
            unit_label=unit_label,
        )

        self.event_repo.append_event(
            account_id=account_id,
            event_type="habit_created",
            payload=payload,
            actor_user_id=actor_user_id,
        )
        self.db.commit()
        HabitsProjector(self.db).run(account_id, event_types=["habit_created"])
        OccurrenceGenerator(self.db).generate_habit_occurrences(account_id)
        return habit_id

    def _generate_id(self) -> int:
        return next_entity_id(
            self.db,
            event_type='habit_created',
            payload_key='habit_id',
            column=HabitModel.habit_id,
        )


class ArchiveHabitUseCase:
    def __init__(self, db: Session):
        self.db = db
        self.event_repo = EventLogRepository(db)

    def execute(self, habit_id: int, account_id: int, actor_user_id: int | None = None) -> None:
        habit = self.db.query(HabitModel).filter(
            HabitModel.habit_id == habit_id,
            HabitModel.account_id == account_id,
        ).first()
        if not habit:
            raise HabitValidationError(f"Привычка #{habit_id} не найдена")
        if habit.is_archived:
            raise HabitValidationError("Привычка уже в архиве")

        payload = Habit.archive(habit_id)
        self.event_repo.append_event(
            account_id=account_id,
            event_type="habit_archived",
            payload=payload,
            actor_user_id=actor_user_id,
        )
        self.db.commit()
        HabitsProjector(self.db).run(account_id, event_types=["habit_archived"])


class UnarchiveHabitUseCase:
    def __init__(self, db: Session):
        self.db = db
        self.event_repo = EventLogRepository(db)

    def execute(self, habit_id: int, account_id: int, actor_user_id: int | None = None) -> None:
        habit = self.db.query(HabitModel).filter(
            HabitModel.habit_id == habit_id,
            HabitModel.account_id == account_id,
        ).first()
        if not habit:
            raise HabitValidationError(f"Привычка #{habit_id} не найдена")
        if not habit.is_archived:
            raise HabitValidationError("Привычка не в архиве")

        payload = Habit.unarchive(habit_id)
        self.event_repo.append_event(
            account_id=account_id,
            event_type="habit_unarchived",
            payload=payload,
            actor_user_id=actor_user_id,
        )
        self.db.commit()
        HabitsProjector(self.db).run(account_id, event_types=["habit_unarchived"])


class ToggleHabitOccurrenceUseCase:
    """Toggle occurrence: ACTIVE/SKIPPED -> DONE, DONE -> ACTIVE. 14-day window only."""
    def __init__(self, db: Session):
        self.db = db
        self.event_repo = EventLogRepository(db)

    def execute(self, occurrence_id: int, account_id: int, today: date | None = None,
                actor_user_id: int | None = None) -> str:
        if today is None:
            today = today_local()

        occ = self.db.query(HabitOccurrence).filter(
            HabitOccurrence.id == occurrence_id,
            HabitOccurrence.account_id == account_id,
        ).first()
        if not occ:
            raise HabitValidationError(f"Occurrence #{occurrence_id} не найден")

        earliest = today - timedelta(days=TOGGLE_WINDOW_DAYS - 1)
        if occ.scheduled_date < earliest:
            raise HabitValidationError("Нельзя менять статус старше 14 дней")
        if occ.scheduled_date > today:
            raise HabitValidationError("Нельзя менять статус будущих дат")

        if occ.status == "DONE":
            payload = HabitOccurrenceEvent.reset(occ.habit_id, occurrence_id, occ.scheduled_date.isoformat())
            event_type = "habit_occurrence_reset"
            new_status = "ACTIVE"
        else:
            payload = HabitOccurrenceEvent.complete(occ.habit_id, occurrence_id, occ.scheduled_date.isoformat())
            event_type = "habit_occurrence_completed"
            new_status = "DONE"

        self.event_repo.append_event(
            account_id=account_id, event_type=event_type,
            payload=payload, actor_user_id=actor_user_id,
        )
        self.db.commit()
        HabitsProjector(self.db).run(account_id, event_types=[event_type])
        if event_type == "habit_occurrence_completed":
            XpProjector(self.db).run(account_id, event_types=["habit_occurrence_completed"])
            ActivityProjector(self.db).run(account_id, event_types=["habit_occurrence_completed"])
        return new_status


class CompleteHabitOccurrenceUseCase:
    def __init__(self, db: Session):
        self.db = db
        self.event_repo = EventLogRepository(db)

    def execute(self, occurrence_id: int, account_id: int, actor_user_id: int | None = None) -> None:
        occ = self.db.query(HabitOccurrence).filter(
            HabitOccurrence.id == occurrence_id,
            HabitOccurrence.account_id == account_id,
        ).first()
        if not occ:
            raise HabitValidationError(f"Occurrence #{occurrence_id} не найден")

        payload = HabitOccurrenceEvent.complete(
            occ.habit_id, occurrence_id, occ.scheduled_date.isoformat()
        )
        self.event_repo.append_event(
            account_id=account_id,
            event_type="habit_occurrence_completed",
            payload=payload,
            actor_user_id=actor_user_id,
        )
        self.db.commit()
        HabitsProjector(self.db).run(account_id, event_types=["habit_occurrence_completed"])
        XpProjector(self.db).run(account_id, event_types=["habit_occurrence_completed"])
        ActivityProjector(self.db).run(account_id, event_types=["habit_occurrence_completed"])


def _get_or_create_today_occ(db: Session, habit_id: int, account_id: int) -> HabitOccurrence:
    """Get or create today's occurrence for a habit (shared by count use cases)."""
    today = today_local()
    occ = db.query(HabitOccurrence).filter(
        HabitOccurrence.habit_id == habit_id,
        HabitOccurrence.account_id == account_id,
        HabitOccurrence.scheduled_date == today,
    ).first()
    if not occ:
        occ = HabitOccurrence(
            account_id=account_id,
            habit_id=habit_id,
            scheduled_date=today,
            status="ACTIVE",
            completion_count=0,
        )
        db.add(occ)
        db.flush()
    return occ


class IncrementHabitCountUseCase:
    """Increment completion_count for today's counter habit occurrence."""
    def __init__(self, db: Session):
        self.db = db
        self.event_repo = EventLogRepository(db)

    def execute(self, habit_id: int, account_id: int, actor_user_id: int | None = None) -> dict:
        habit = self.db.query(HabitModel).filter(
            HabitModel.habit_id == habit_id,
            HabitModel.account_id == account_id,
        ).first()
        if not habit:
            raise HabitValidationError(f"Привычка #{habit_id} не найдена")
        if (habit.habit_type or "binary") != "counter":
            raise HabitValidationError("Привычка не является счётчиком")
        target = habit.target_count or 1

        occ = _get_or_create_today_occ(self.db, habit_id, account_id)
        new_count = (occ.completion_count or 0) + 1

        payload = HabitOccurrenceEvent.count_changed(
            habit_id, occ.id, occ.scheduled_date.isoformat(), new_count, target
        )
        self.event_repo.append_event(
            account_id=account_id,
            event_type="habit_occurrence_count_changed",
            payload=payload,
            actor_user_id=actor_user_id,
        )
        self.db.commit()
        HabitsProjector(self.db).run(account_id, event_types=["habit_occurrence_count_changed"])
        if payload["status"] == "DONE":
            XpProjector(self.db).run(account_id, event_types=["habit_occurrence_completed"])
            ActivityProjector(self.db).run(account_id, event_types=["habit_occurrence_completed"])
        return {"count": new_count, "target": target, "done": payload["status"] == "DONE"}


class DecrementHabitCountUseCase:
    """Decrement completion_count for today's counter habit occurrence (undo)."""
    def __init__(self, db: Session):
        self.db = db
        self.event_repo = EventLogRepository(db)

    def execute(self, habit_id: int, account_id: int, actor_user_id: int | None = None) -> dict:
        habit = self.db.query(HabitModel).filter(
            HabitModel.habit_id == habit_id,
            HabitModel.account_id == account_id,
        ).first()
        if not habit:
            raise HabitValidationError(f"Привычка #{habit_id} не найдена")
        if (habit.habit_type or "binary") != "counter":
            raise HabitValidationError("Привычка не является счётчиком")
        target = habit.target_count or 1

        occ = _get_or_create_today_occ(self.db, habit_id, account_id)
        current = occ.completion_count or 0
        if current <= 0:
            return {"count": 0, "target": target, "done": False}

        new_count = current - 1
        payload = HabitOccurrenceEvent.count_changed(
            habit_id, occ.id, occ.scheduled_date.isoformat(), new_count, target
        )
        self.event_repo.append_event(
            account_id=account_id,
            event_type="habit_occurrence_count_changed",
            payload=payload,
            actor_user_id=actor_user_id,
        )
        self.db.commit()
        HabitsProjector(self.db).run(account_id, event_types=["habit_occurrence_count_changed"])
        return {"count": new_count, "target": target, "done": payload["status"] == "DONE"}


class SkipHabitOccurrenceUseCase:
    def __init__(self, db: Session):
        self.db = db
        self.event_repo = EventLogRepository(db)

    def execute(self, occurrence_id: int, account_id: int, actor_user_id: int | None = None) -> None:
        occ = self.db.query(HabitOccurrence).filter(
            HabitOccurrence.id == occurrence_id,
            HabitOccurrence.account_id == account_id,
        ).first()
        if not occ:
            raise HabitValidationError(f"Occurrence #{occurrence_id} не найден")

        payload = HabitOccurrenceEvent.skip(
            occ.habit_id, occurrence_id, occ.scheduled_date.isoformat()
        )
        self.event_repo.append_event(
            account_id=account_id,
            event_type="habit_occurrence_skipped",
            payload=payload,
            actor_user_id=actor_user_id,
        )
        self.db.commit()
        HabitsProjector(self.db).run(account_id, event_types=["habit_occurrence_skipped"])


class ResetHabitOccurrenceUseCase:
    def __init__(self, db: Session):
        self.db = db
        self.event_repo = EventLogRepository(db)

    def execute(self, occurrence_id: int, account_id: int, actor_user_id: int | None = None) -> None:
        occ = self.db.query(HabitOccurrence).filter(
            HabitOccurrence.id == occurrence_id,
            HabitOccurrence.account_id == account_id,
        ).first()
        if not occ:
            raise HabitValidationError(f"Occurrence #{occurrence_id} не найден")

        payload = HabitOccurrenceEvent.reset(
            occ.habit_id, occurrence_id, occ.scheduled_date.isoformat()
        )
        self.event_repo.append_event(
            account_id=account_id,
            event_type="habit_occurrence_reset",
            payload=payload,
            actor_user_id=actor_user_id,
        )
        self.db.commit()
        HabitsProjector(self.db).run(account_id, event_types=["habit_occurrence_reset"])


# --- Analytics & query helpers ---


# --- Heatmap ---


# --- Milestones ---

MILESTONE_THRESHOLDS = [7, 14, 30, 60, 100]


def check_and_emit_milestones(db: Session, account_id: int, habit_id: int,
                               current_streak: int, actor_user_id: int | None = None) -> list[int]:
    """Check if current streak hit any threshold and emit events. Returns newly reached thresholds."""
    from app.infrastructure.eventlog.repository import EventLogRepository

    newly_reached = []
    for threshold in MILESTONE_THRESHOLDS:
        if current_streak < threshold:
            break
        # Check if already emitted
        existing = db.query(EventLog).filter(
            EventLog.event_type == "habit_milestone_reached",
            EventLog.account_id == account_id,
        ).all()
        already_has = False
        for ev in existing:
            p = ev.payload_json
            if p.get("habit_id") == habit_id and p.get("threshold") == threshold:
                already_has = True
                break
        if already_has:
            continue

        event_repo = EventLogRepository(db)
        event_repo.append_event(
            account_id=account_id,
            event_type="habit_milestone_reached",
            payload={
                "habit_id": habit_id,
                "threshold": threshold,
                "current_streak": current_streak,
                "reached_at": now_utc().isoformat(),
            },
            actor_user_id=actor_user_id,
        )
        newly_reached.append(threshold)
    return newly_reached


