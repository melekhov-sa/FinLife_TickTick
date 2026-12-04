"""Остаток по строке «Прочие».

«Прочие» — мешок: туда сливаются все статьи без собственной строки
(скрытые и архивные). Остаток считался как план минус факт по всему
мешку сразу, и факт по одной статье гасил план по другой.

На проде это выглядело так: плановая операция на 12 000 по скрытому
«Интернету» не оплачена, по другим скрытым статьям потрачено 6 911, —
и в колонке «Ост» стояло 5 089, будто заплатить осталось всего пять
тысяч. На деле нетронутыми оставались все 12 000.

Теперь остаток считается по каждой статье отдельно и складываются
только положительные — та же конвенция, что у строки-группы:
перерасход по статье даёт 0, а не минус.
"""
from datetime import date, datetime
from decimal import Decimal

from app.application.budget import EnsureBudgetMonthUseCase, SetBudgetLineUseCase
from app.application.budget_matrix import BudgetMatrixService
from app.infrastructure.db.models import CategoryInfo, TransactionFeed

ACCOUNT = 1
_NOW = datetime(2026, 1, 1)
_ZERO = Decimal("0")


def _cat(db, cid, title, kind="EXPENSE", archived=False, system=False):
    db.add(CategoryInfo(
        category_id=cid, account_id=ACCOUNT, title=title, category_type=kind,
        is_system=system, is_archived=archived, sort_order=cid, created_at=_NOW,
    ))
    db.flush()


_SEQ = {"n": 2000}


def _planned_op(db, cid, amount, when=date(2026, 12, 15), kind="EXPENSE"):
    """Плановая операция по статье — так редкий годовой расход и попадает
    в бюджет, когда статья скрыта."""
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


_TX = {"n": 500}


def _fact(db, cid, amount, when=datetime(2026, 12, 10, 12, 0)):
    _TX["n"] += 1
    db.add(TransactionFeed(
        transaction_id=_TX["n"], account_id=ACCOUNT, operation_type="EXPENSE",
        amount=Decimal(str(amount)), currency="RUB", wallet_id=1,
        category_id=cid, description="t", occurred_at=when,
    ))
    db.flush()


def _manual_other(db, amount, year=2026, month=12):
    """Ручная сумма, вписанная в саму строку «Прочие расходы»."""
    sys_cat = db.query(CategoryInfo).filter(
        CategoryInfo.account_id == ACCOUNT,
        CategoryInfo.title == "Прочие расходы",
    ).one()
    mid = EnsureBudgetMonthUseCase(db).execute(ACCOUNT, year, month)
    SetBudgetLineUseCase(db).execute(
        ACCOUNT, mid, sys_cat.category_id, "EXPENSE", str(amount),
    )


def _other(db, hidden=None, year=2026, month=12):
    view = BudgetMatrixService(db).build(
        account_id=ACCOUNT, grain="month", range_count=1,
        anchor_year=year, anchor_month=month,
        hidden_category_ids=hidden or set(),
    )
    return view["other_expense"]["cells"][0]


class TestOtherRemainder:
    def test_unpaid_planned_op_is_not_eaten_by_other_categories(self, db_session):
        """Тот самый случай с прода."""
        _cat(db_session, 1, "Интернет")
        _cat(db_session, 2, "Подарки")
        _planned_op(db_session, 1, 12000)
        _fact(db_session, 2, 6911)

        cell = _other(db_session, hidden={1, 2})

        assert cell["plan"] == Decimal("12000")
        assert cell["fact"] == Decimal("6911")
        # Раньше здесь было 12000 - 6911 = 5089
        assert cell["plan_rest"] == Decimal("12000")

    def test_payment_of_the_same_category_does_reduce_it(self, db_session):
        """По своей статье факт остаток уменьшает — иначе смысла нет."""
        _cat(db_session, 1, "Интернет")
        _planned_op(db_session, 1, 12000)
        _fact(db_session, 1, 5000)

        cell = _other(db_session, hidden={1})

        assert cell["plan_rest"] == Decimal("7000")

    def test_paid_in_full_leaves_nothing(self, db_session):
        _cat(db_session, 1, "Интернет")
        _planned_op(db_session, 1, 12000)
        _fact(db_session, 1, 12000)

        assert _other(db_session, hidden={1})["plan_rest"] == _ZERO

    def test_overspend_gives_zero_not_a_minus(self, db_session):
        """Конвенция строки-группы: перевыполнение в общий итог не уходит."""
        _cat(db_session, 1, "Интернет")
        _planned_op(db_session, 1, 1000)
        _fact(db_session, 1, 1500)

        assert _other(db_session, hidden={1})["plan_rest"] == _ZERO

    def test_overspend_in_one_category_does_not_hide_another_plan(self, db_session):
        """Минус по одной статье не должен гасить план по другой."""
        _cat(db_session, 1, "Интернет")
        _cat(db_session, 2, "Подарки")
        _planned_op(db_session, 1, 12000)
        _planned_op(db_session, 2, 1000)
        _fact(db_session, 2, 5000)

        cell = _other(db_session, hidden={1, 2})

        assert cell["plan"] == Decimal("13000")
        assert cell["fact"] == Decimal("5000")
        # 12 000 целы, по «Подаркам» перерасход — он даёт 0
        assert cell["plan_rest"] == Decimal("12000")

    def test_fact_without_any_plan_leaves_zero(self, db_session):
        _cat(db_session, 1, "Подарки")
        _fact(db_session, 1, 6911)

        cell = _other(db_session, hidden={1})

        assert cell["plan"] == _ZERO
        assert cell["plan_rest"] == _ZERO

    def test_manual_amount_of_the_other_row_itself_counts(self, db_session):
        """Руками вписанная сумма принадлежит самой «Прочие»."""
        _cat(db_session, 1, "Интернет")
        _cat(db_session, 9, "Прочие расходы", system=True)
        _planned_op(db_session, 1, 12000)
        _manual_other(db_session, 3000)

        cell = _other(db_session, hidden={1})

        assert cell["plan"] == Decimal("15000")
        assert cell["plan_rest"] == Decimal("15000")

    def test_manual_amount_is_reduced_by_the_other_rows_own_fact(self, db_session):
        """Факт по самой «Прочие» гасит её ручную сумму, а не чужой план."""
        _cat(db_session, 1, "Интернет")
        _cat(db_session, 9, "Прочие расходы", system=True)
        _planned_op(db_session, 1, 12000)
        _manual_other(db_session, 3000)

        sys_cat = db_session.query(CategoryInfo).filter(
            CategoryInfo.title == "Прочие расходы",
        ).one()
        _fact(db_session, sys_cat.category_id, 1000)

        cell = _other(db_session, hidden={1})

        assert cell["plan_rest"] == Decimal("14000")   # 12000 + (3000 - 1000)

    def test_the_manual_reserve_is_spent_by_unplanned_facts(self, db_session):
        """Ручная сумма — резерв на мелочь, а не план конкретной статьи.

        Потратил 5 000 по скрытым «Подаркам», которых ни в одном плане
        не было, — резерв в 3 000 израсходован. А названная плановая
        операция на 12 000 при этом цела.
        """
        _cat(db_session, 1, "Интернет")
        _cat(db_session, 2, "Подарки")
        _cat(db_session, 9, "Прочие расходы", system=True)
        _planned_op(db_session, 1, 12000)
        _fact(db_session, 2, 5000)
        _manual_other(db_session, 3000)

        cell = _other(db_session, hidden={1, 2})

        assert cell["plan"] == Decimal("15000")
        assert cell["plan_rest"] == Decimal("12000")

    def test_a_partly_spent_reserve_keeps_the_rest(self, db_session):
        _cat(db_session, 1, "Подарки")
        _cat(db_session, 9, "Прочие расходы", system=True)
        _fact(db_session, 1, 1200)
        _manual_other(db_session, 3000)

        assert _other(db_session, hidden={1})["plan_rest"] == Decimal("1800")
