"""Средний факт по статье за последние закрытые месяцы.

Нужен, чтобы поправить план: видно, сколько по статье уходило в
среднем, и насколько план от этого отличается.

Считался он в матрице давно, но фронт его не запрашивал, и изъян
никто не замечал: окно отсчитывалось от первого показанного периода.
Пролистал бюджет вперёд — «последние 3 месяца» уезжали в будущее, и
среднее молча становилось нулём. Теперь окно всегда от текущего
месяца, сам текущий не в счёт — он ещё не закончился.
"""
from datetime import date, datetime
from decimal import Decimal

import pytest

from app.application.budget_matrix import BudgetMatrixService
from app.infrastructure.db.models import CategoryInfo, TransactionFeed
from app.utils.clock import today_local

ACCOUNT = 1
_NOW = datetime(2026, 1, 1)
_ZERO = Decimal("0")

_TX = {"n": 7000}


def _cat(db, cid, title, kind="EXPENSE"):
    db.add(CategoryInfo(
        category_id=cid, account_id=ACCOUNT, title=title, category_type=kind,
        is_system=False, is_archived=False, sort_order=cid, created_at=_NOW,
    ))
    db.flush()


def _fact(db, cid, amount, when, kind="EXPENSE"):
    _TX["n"] += 1
    db.add(TransactionFeed(
        transaction_id=_TX["n"], account_id=ACCOUNT, operation_type=kind,
        amount=Decimal(str(amount)), currency="RUB", wallet_id=1,
        category_id=cid, description="t", occurred_at=when,
    ))
    db.flush()


def _months_back(n: int) -> datetime:
    """Середина месяца, который был n месяцев назад (n=1 — прошлый)."""
    today = today_local()
    total = today.year * 12 + (today.month - 1) - n
    return datetime(total // 12, total % 12 + 1, 15, 12, 0)


def _rows(db, avg_months=3, year=None, month=None):
    today = today_local()
    v = BudgetMatrixService(db).build(
        account_id=ACCOUNT, grain="month", range_count=1,
        anchor_year=year or today.year, anchor_month=month or today.month,
        avg_months=avg_months,
    )
    return {r["title"]: r for r in v["expense_rows"] + v["income_rows"]}


class TestAvgFact:
    def test_average_over_three_closed_months(self, db_session):
        _cat(db_session, 1, "Продукты")
        for n, amount in ((1, 12000), (2, 9000), (3, 15000)):
            _fact(db_session, 1, amount, _months_back(n))

        row = _rows(db_session)["Продукты"]
        assert row["avg_fact"] == Decimal("12000")   # (12+9+15)/3
        assert row["avg_months_used"] == 3

    def test_the_current_month_is_not_counted(self, db_session):
        """Он ещё не закончился — среднее по нему занижало бы."""
        _cat(db_session, 1, "Продукты")
        _fact(db_session, 1, 90000, datetime.now().replace(day=1, hour=12))

        row = _rows(db_session)["Продукты"]
        assert row["avg_fact"] == _ZERO
        assert row["avg_months_used"] == 0

    def test_months_without_spending_still_count_as_months(self, db_session):
        """Вопрос «сколько уходит в месяц», а пустой месяц — тоже месяц."""
        _cat(db_session, 1, "Подарки")
        _fact(db_session, 1, 9000, _months_back(2))

        row = _rows(db_session)["Подарки"]
        assert row["avg_fact"] == Decimal("3000")    # 9000 / 3, не 9000
        assert row["avg_months_used"] == 1           # но подпись это скажет

    def test_looking_at_a_future_month_keeps_the_same_average(self, db_session):
        """Тот самый изъян: окно отсчитывалось от показанного периода.

        Пролистал бюджет на год вперёд — «последние 3 месяца» уезжали
        в будущее, и среднее обнулялось.
        """
        _cat(db_session, 1, "Продукты")
        _fact(db_session, 1, 12000, _months_back(1))

        today = today_local()
        row = _rows(db_session, year=today.year + 1, month=today.month)["Продукты"]
        assert row["avg_fact"] == Decimal("4000")    # 12000 / 3

    def test_income_and_expense_do_not_mix(self, db_session):
        _cat(db_session, 1, "Подарки", kind="EXPENSE")
        _cat(db_session, 2, "Возврат подарков", kind="INCOME")
        _fact(db_session, 1, 3000, _months_back(1), kind="EXPENSE")
        _fact(db_session, 2, 30000, _months_back(1), kind="INCOME")

        rows = _rows(db_session)
        assert rows["Подарки"]["avg_fact"] == Decimal("1000")
        assert rows["Возврат подарков"]["avg_fact"] == Decimal("10000")

    def test_zero_without_the_flag(self, db_session):
        """avg_months=0 — лишнего запроса в базу не делаем."""
        _cat(db_session, 1, "Продукты")
        _fact(db_session, 1, 12000, _months_back(1))

        assert _rows(db_session, avg_months=0)["Продукты"]["avg_fact"] == _ZERO

    @pytest.mark.skip(
        reason="Зависит от диалекта: BUDGET_DT приводит budget_month к TIMESTAMP. "
               "На Postgres это настоящая дата, на SQLite — число 2026, и ни "
               "сравнение, ни strftime не работают. Та же причина, что у "
               "пропущенных тестов в test_budget_matrix.py. Снять, когда тесты "
               "поедут на Postgres; сам SQL проверен компиляцией ниже."
    )
    def test_budget_month_override_moves_the_fact(self, db_session):
        """Операция, отнесённая к другому месяцу бюджета, считается там."""
        _cat(db_session, 1, "Зарплата", kind="INCOME")
        _TX["n"] += 1
        # Операция текущего месяца, но бюджетный месяц — прошлый
        prev = _months_back(1)
        db_session.add(TransactionFeed(
            transaction_id=_TX["n"], account_id=ACCOUNT, operation_type="INCOME",
            amount=Decimal("60000"), currency="RUB", wallet_id=1,
            category_id=1, description="зп", occurred_at=datetime.now(),
            budget_month=date(prev.year, prev.month, 1),
        ))
        db_session.flush()

        assert _rows(db_session)["Зарплата"]["avg_fact"] == Decimal("20000")


def test_group_by_respects_the_budget_month_on_postgres():
    """То, что SQLite проверить не может, — проверяем компиляцией.

    Группировка должна идти по BUDGET_DT (месяц бюджета с откатом на
    дату операции), а не по голой occurred_at: иначе зарплата, отнесённая
    к другому месяцу, попадала бы в среднее не туда.
    """
    from sqlalchemy import extract
    from sqlalchemy.dialects import postgresql
    from app.application.budget_matrix import BUDGET_DT

    sql = str(extract("year", BUDGET_DT).compile(dialect=postgresql.dialect()))
    assert sql == (
        "EXTRACT(year FROM coalesce(CAST(transactions_feed.budget_month AS "
        "TIMESTAMP WITH TIME ZONE), transactions_feed.occurred_at))"
    )
