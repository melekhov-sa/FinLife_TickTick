"""Разбор строки «Прочие» в бюджете.

Туда сливается всё, чему не досталось строки в таблице: скрытые статьи
и архивные. Сумма была видна, а что внутри — нет: редкий расход вроде
годового интернета оставался безымянным.
"""
from datetime import date, datetime
from decimal import Decimal

import pytest

from app.application.budget import EnsureBudgetMonthUseCase, SetBudgetLineUseCase
from app.application.budget_matrix import BudgetMatrixService
from app.infrastructure.db.models import CategoryInfo, TransactionFeed

ACCOUNT = 1
_NOW = datetime(2026, 1, 1)


def _cat(db, cid, title, kind="EXPENSE", archived=False, system=False):
    db.add(CategoryInfo(
        category_id=cid, account_id=ACCOUNT, title=title, category_type=kind,
        is_system=system, is_archived=archived, sort_order=cid, created_at=_NOW,
    ))
    db.flush()


def _manual(db, cid, amount, year=2026, month=12, kind="EXPENSE"):
    mid = EnsureBudgetMonthUseCase(db).execute(ACCOUNT, year, month)
    SetBudgetLineUseCase(db).execute(ACCOUNT, mid, cid, kind, str(amount))


_SEQ = {"n": 1000}


def _planned_op(db, cid, amount, when=date(2026, 12, 15), kind="EXPENSE"):
    """Плановая операция по статье — именно так редкий годовой расход и
    попадает в бюджет, когда статья скрыта."""
    from app.infrastructure.db.models import (
        OperationOccurrence, OperationTemplateModel, RecurrenceRuleModel,
    )

    _SEQ["n"] += 1
    n = _SEQ["n"]
    db.add(RecurrenceRuleModel(
        rule_id=n, account_id=ACCOUNT, freq="YEARLY", interval=1,
        start_date=date(2026, 1, 1),
    ))
    db.flush()
    db.add(OperationTemplateModel(
        template_id=n, account_id=ACCOUNT, title=f"Шаблон {n}", rule_id=n,
        active_from=date(2026, 1, 1), kind=kind, amount=Decimal(str(amount)),
        category_id=cid, is_archived=False,
    ))
    db.flush()
    db.add(OperationOccurrence(
        id=n, account_id=ACCOUNT, template_id=n,
        scheduled_date=when, status="ACTIVE",
    ))
    db.flush()


def _fact(db, tx_id, cid, amount, when=datetime(2026, 12, 10, 12, 0)):
    db.add(TransactionFeed(
        transaction_id=tx_id, account_id=ACCOUNT, operation_type="EXPENSE",
        amount=Decimal(str(amount)), currency="RUB", wallet_id=1,
        category_id=cid, description="t", occurred_at=when,
    ))
    db.flush()


def _run(db, hidden=None):
    return BudgetMatrixService(db).other_breakdown(
        ACCOUNT, kind="EXPENSE", year=2026, month=12,
        hidden_category_ids=hidden or set(),
    )


class TestOtherBreakdown:
    def test_hidden_category_shows_up_with_its_planned_op(self, db_session):
        """Тот самый годовой интернет: статья скрыта, расход запланирован
        операцией — он и виден в разбивке."""
        _cat(db_session, 1, "Продукты")
        _cat(db_session, 2, "Интернет")
        _planned_op(db_session, 2, 12000)

        rows = _run(db_session, hidden={2})
        assert [(r["title"], r["plan"]) for r in rows] == [("Интернет", Decimal("12000"))]
        assert rows[0]["is_hidden"] is True

    def test_manual_plan_of_a_hidden_category_is_not_counted(self, db_session):
        """Отдельная дыра в бюджете, которую разбивка не должна прятать.

        Ручной план скрытой статьи не попадает ни в свою строку (её
        нет), ни в «Прочие»: там складываются только плановые операции
        и собственная сумма системной статьи. Разбивка обязана
        совпадать со строкой, поэтому такую сумму она тоже не
        показывает.
        """
        _cat(db_session, 2, "Интернет")
        _manual(db_session, 2, 12000)

        assert _run(db_session, hidden={2}) == []

    def test_shown_category_is_not_in_the_breakdown(self, db_session):
        """Видимая статья имеет свою строку и в «Прочие» не попадает."""
        _cat(db_session, 1, "Продукты")
        _manual(db_session, 1, 5000)

        assert _run(db_session) == []

    def test_archived_category_lands_here_too(self, db_session):
        _cat(db_session, 3, "Старая подписка", archived=True)
        _planned_op(db_session, 3, 700)

        rows = _run(db_session)
        assert [(r["title"], r["is_archived"]) for r in rows] == [("Старая подписка", True)]

    def test_the_system_row_is_marked(self, db_session):
        """Операции без статьи оседают на системной «Прочие расходы».

        Зовётся она так же, как сама строка бюджета, и внутри окна
        разбивки её имя читалось бы как тавтология — поэтому окну нужен
        признак, чтобы подписать строку иначе.
        """
        _cat(db_session, 9, "Прочие расходы", system=True)
        _fact(db_session, 109, 9, 95217)

        rows = _run(db_session)
        assert [(r["title"], r["is_system"]) for r in rows] == [("Прочие расходы", True)]

    def test_an_ordinary_row_is_not_marked_as_system(self, db_session):
        _cat(db_session, 2, "Интернет")
        _fact(db_session, 102, 2, 12000)

        assert _run(db_session, hidden={2})[0]["is_system"] is False

    def test_fact_without_plan_is_shown(self, db_session):
        _cat(db_session, 2, "Интернет")
        _fact(db_session, 101, 2, 12000)

        rows = _run(db_session, hidden={2})
        assert rows[0]["fact"] == Decimal("12000")
        assert rows[0]["plan"] == Decimal("0")

    def test_empty_categories_are_skipped(self, db_session):
        """Скрытая статья без плана и факта — не строка, а шум."""
        _cat(db_session, 2, "Интернет")
        _cat(db_session, 4, "Пустая")
        _planned_op(db_session, 2, 12000)

        rows = _run(db_session, hidden={2, 4})
        assert [r["title"] for r in rows] == ["Интернет"]

    def test_biggest_first(self, db_session):
        _cat(db_session, 2, "Интернет")
        _cat(db_session, 5, "Домен")
        _planned_op(db_session, 2, 12000)
        _planned_op(db_session, 5, 900)

        rows = _run(db_session, hidden={2, 5})
        assert [r["title"] for r in rows] == ["Интернет", "Домен"]

    def test_sum_matches_the_other_row(self, db_session):
        """Разбивка обязана сходиться с самой строкой «Прочие»."""
        _cat(db_session, 1, "Продукты")
        _cat(db_session, 2, "Интернет")
        _cat(db_session, 5, "Домен")
        _manual(db_session, 1, 5000)
        _planned_op(db_session, 2, 12000)
        _planned_op(db_session, 5, 900)

        view = BudgetMatrixService(db_session).build(
            account_id=ACCOUNT, grain="month", range_count=1,
            anchor_year=2026, anchor_month=12,
            hidden_category_ids={2, 5},
        )
        other_plan = view["other_expense"]["cells"][0]["plan"]
        rows = _run(db_session, hidden={2, 5})
        assert sum(r["plan"] for r in rows) == other_plan
