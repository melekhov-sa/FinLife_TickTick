"""История чистого капитала по дням (app/application/capital_history.py).

Капитал на сегодня — ровно «Фин. результат» дашборда, прошлое
восстанавливается назад: всё, что изменило капитал после конца дня,
вычитается. Проверяем, что в историю честно попадают операции, долги и
коллекция, а граница дня — московская полночь.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import JSON, create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.application.capital_history import (
    accounting_start,
    capital_on_days,
    capital_parts_on_days,
    credit_debt_on_days,
    current_capital,
)
from app.infrastructure.db.models import (
    CollectionCategory,
    CollectionItem,
    CollectionPriceHistory,
    DebtModel,
    DebtPaymentModel,
    EventLog,
    TransactionFeed,
    WalletBalance,
)
from app.infrastructure.db.session import Base
from app.utils.clock import local_date_of, local_midnight, today_local

ACCT = 1
TODAY = today_local()


def _day(days_ago: int) -> date:
    return TODAY - timedelta(days=days_ago)


def _wallet(db, wid, balance, wtype="REGULAR", archived=False, currency="RUB"):
    db.add(WalletBalance(
        wallet_id=wid, account_id=ACCT, title=f"W{wid}", currency=currency,
        wallet_type=wtype, balance=Decimal(str(balance)), is_archived=archived,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    ))
    db.flush()


_tid = iter(range(1, 10_000))


def _op(db, op_type, amount, at, wallet_id=1, from_wallet_id=None, to_wallet_id=None):
    db.add(TransactionFeed(
        transaction_id=next(_tid), account_id=ACCT, operation_type=op_type,
        amount=Decimal(str(amount)), currency="RUB", wallet_id=wallet_id,
        from_wallet_id=from_wallet_id, to_wallet_id=to_wallet_id,
        description="", occurred_at=at,
    ))
    db.flush()


def _noon(days_ago: int) -> datetime:
    return local_midnight(_day(days_ago)) + timedelta(hours=12)


class TestToday:
    def test_today_is_exactly_the_dashboard_figure(self, db_session):
        _wallet(db_session, 1, 120_000)
        _wallet(db_session, 2, -20_000, wtype="CREDIT")
        values = capital_on_days(db_session, ACCT, [TODAY])
        assert values[TODAY] == current_capital(db_session, ACCT) == 100_000

    def test_future_days_are_skipped(self, db_session):
        _wallet(db_session, 1, 1_000)
        assert capital_on_days(db_session, ACCT, [TODAY + timedelta(days=3)]) == {}


class TestOperations:
    def test_income_appears_on_its_day(self, db_session):
        _wallet(db_session, 1, 10_000)
        _op(db_session, "INCOME", 3_000, _noon(5))
        values = capital_on_days(db_session, ACCT, [_day(6), _day(5), _day(4)])
        assert values[_day(6)] == 7_000
        assert values[_day(5)] == 10_000
        assert values[_day(4)] == 10_000

    def test_expense_from_a_credit_card_lowers_capital(self, db_session):
        _wallet(db_session, 1, -5_000, wtype="CREDIT")
        _op(db_session, "EXPENSE", 5_000, _noon(2))
        values = capital_on_days(db_session, ACCT, [_day(3), TODAY])
        assert values[_day(3)] == 0
        assert values[TODAY] == -5_000

    def test_transfer_between_own_wallets_changes_nothing(self, db_session):
        _wallet(db_session, 1, 1_000)
        _wallet(db_session, 2, 9_000, wtype="SAVINGS")
        _op(db_session, "TRANSFER", 4_000, _noon(3), wallet_id=None,
            from_wallet_id=1, to_wallet_id=2)
        values = capital_on_days(db_session, ACCT, [_day(4), TODAY])
        assert values[_day(4)] == values[TODAY] == 10_000

    def test_day_ends_at_moscow_midnight(self, db_session):
        _wallet(db_session, 1, 10_000)
        day = _day(5)
        # 23:30 по Москве — ещё этот день; 00:30 следующего — уже нет.
        _op(db_session, "INCOME", 100, local_midnight(day) + timedelta(hours=23, minutes=30))
        _op(db_session, "INCOME", 1_000, local_midnight(day) + timedelta(hours=24, minutes=30))
        values = capital_on_days(db_session, ACCT, [day])
        assert values[day] == 10_000 - 1_000

    def test_operations_of_other_accounts_are_ignored(self, db_session):
        _wallet(db_session, 1, 10_000)
        db_session.add(TransactionFeed(
            transaction_id=999, account_id=2, operation_type="INCOME",
            amount=Decimal("5000"), currency="RUB", wallet_id=1,
            description="", occurred_at=_noon(1),
        ))
        db_session.flush()
        values = capital_on_days(db_session, ACCT, [_day(2)])
        assert values[_day(2)] == 10_000


class TestDebtsAndCollection:
    def test_lending_money_keeps_capital_flat(self, db_session):
        # Дал в долг 10 000: кошелёк −10 000, «мне должны» +10 000.
        _wallet(db_session, 1, 40_000)
        _op(db_session, "EXPENSE", 10_000, _noon(10))
        db_session.add(DebtModel(
            account_id=ACCT, direction="LENT", counterparty="Друг",
            amount=Decimal("10000"), currency="RUB", opened_date=_day(10),
        ))
        db_session.flush()
        values = capital_on_days(db_session, ACCT, [_day(11), _day(10), TODAY])
        assert values[_day(11)] == values[_day(10)] == values[TODAY] == 50_000

    def test_debt_payment_moves_capital_on_its_date(self, db_session):
        # Я должен 30 000, 5 дней назад отдал 10 000 из «бесплатных» денег
        # (без операции) — долг уменьшился, капитал вырос.
        _wallet(db_session, 1, 100_000)
        debt = DebtModel(
            account_id=ACCT, direction="BORROWED", counterparty="Банк мамы",
            amount=Decimal("30000"), currency="RUB", opened_date=_day(60),
        )
        db_session.add(debt)
        db_session.flush()
        db_session.add(DebtPaymentModel(
            debt_id=debt.debt_id, account_id=ACCT, amount=Decimal("10000"), paid_date=_day(5),
        ))
        db_session.flush()
        values = capital_on_days(db_session, ACCT, [_day(6), _day(5), TODAY])
        assert values[TODAY] == 80_000
        assert values[_day(5)] == 80_000
        assert values[_day(6)] == 70_000

    def test_collection_item_counts_from_its_purchase_date(self, db_session):
        _wallet(db_session, 1, 50_000)
        cat = CollectionCategory(account_id=ACCT, name="Монеты")
        db_session.add(cat)
        db_session.flush()
        # Купили за 8 000 с кошелька, сейчас стоит 12 000.
        _op(db_session, "EXPENSE", 8_000, _noon(7))
        db_session.add(CollectionItem(
            account_id=ACCT, category_id=cat.id, name="Рубль 1924",
            acquisition_date=_day(7), acquisition_price=Decimal("8000"),
            current_value=Decimal("12000"),
        ))
        db_session.flush()
        values = capital_on_days(db_session, ACCT, [_day(8), TODAY])
        assert values[TODAY] == 62_000
        assert values[_day(8)] == 58_000


class TestArchivedWallets:
    """Архивные кошельки — в прошлом до дня архивации (решение В-3)."""

    @staticmethod
    def _archive(db, wid, days_ago):
        db.add(EventLog(
            account_id=ACCT, event_type="wallet_archived",
            payload_json={"wallet_id": wid, "archived_at": _noon(days_ago).isoformat()},
            occurred_at=_noon(days_ago),
        ))
        db.flush()

    def test_money_moved_out_before_archiving_stays_in_the_past(self, db_session):
        # 10 дней назад на «Старой карте» лежало 20 000; 5 дней назад их
        # перевели на основную, карту убрали в архив. Капитал не менялся.
        _wallet(db_session, 1, 30_000)
        _wallet(db_session, 2, 0, archived=True)
        _op(db_session, "TRANSFER", 20_000, _noon(5), wallet_id=None,
            from_wallet_id=2, to_wallet_id=1)
        self._archive(db_session, 2, 4)
        values = capital_on_days(db_session, ACCT, [_day(10), _day(5), TODAY])
        assert values[_day(10)] == values[_day(5)] == values[TODAY] == 30_000

    def test_wallet_with_money_leaves_capital_on_archive_day(self, db_session):
        _wallet(db_session, 1, 30_000)
        _wallet(db_session, 2, 5_000, archived=True)
        self._archive(db_session, 2, 3)
        values = capital_on_days(db_session, ACCT, [_day(4), _day(3), TODAY])
        assert values[_day(4)] == 35_000
        assert values[_day(3)] == 30_000
        assert values[TODAY] == 30_000

    def test_archived_card_debt_counts_until_archived(self, db_session):
        _wallet(db_session, 5, -100_000, wtype="CREDIT")
        _wallet(db_session, 6, -10_000, wtype="CREDIT", archived=True)
        self._archive(db_session, 6, 2)
        debt = credit_debt_on_days(db_session, ACCT, [_day(3), _day(2), TODAY])
        assert debt[_day(3)] == 110_000
        assert debt[_day(2)] == debt[TODAY] == 100_000


class TestCreditPerCard:
    def test_overpayment_is_an_asset_not_a_smaller_debt(self, db_session):
        _wallet(db_session, 1, 10_000)
        _wallet(db_session, 5, -50_000, wtype="CREDIT")
        _wallet(db_session, 6, 3_000, wtype="CREDIT")
        _op(db_session, "INCOME", 1_000, _noon(2))
        parts, _, _ = capital_parts_on_days(db_session, ACCT, [_day(3), TODAY])
        for p in parts.values():
            assert p.credit_debt == 50_000
            assert p.credit_overpay == 3_000
        assert parts[_day(3)].net == 10_000 - 1_000 - 50_000 + 3_000
        assert parts[TODAY].net == current_capital(db_session, ACCT)


class TestCollectionHistory:
    """Коллекция в прошлом — по истории оценок (решение В-4)."""

    def test_value_follows_the_valuations(self, db_session):
        _wallet(db_session, 1, 0)
        cat = CollectionCategory(account_id=ACCT, name="Монеты")
        db_session.add(cat)
        db_session.flush()
        item = CollectionItem(
            account_id=ACCT, category_id=cat.id, name="Рубль 1924",
            acquisition_date=_day(30), acquisition_price=Decimal("8000"),
            current_value=Decimal("12000"),
        )
        db_session.add(item)
        db_session.flush()
        for ago, value in ((20, "9000"), (10, "12000")):
            db_session.add(CollectionPriceHistory(
                item_id=item.id, account_id=ACCT, valued_at=_day(ago), value=Decimal(value),
            ))
        db_session.flush()
        values = capital_on_days(
            db_session, ACCT, [_day(31), _day(25), _day(20), _day(15), _day(10), TODAY],
        )
        assert values[_day(31)] == 0           # ещё не купили
        assert values[_day(25)] == 8_000       # до первой оценки — цена покупки
        assert values[_day(20)] == 9_000
        assert values[_day(15)] == 9_000
        assert values[_day(10)] == 12_000
        assert values[TODAY] == 12_000


class TestAccountingStart:
    def test_first_wallet_or_operation(self, db_session):
        assert accounting_start(db_session, ACCT) is None
        _wallet(db_session, 1, 0)   # заведён 1 января 2026
        _op(db_session, "INCOME", 100, datetime(2025, 12, 31, 12, tzinfo=timezone.utc))
        assert accounting_start(db_session, ACCT) == date(2025, 12, 31)


class TestDebtTimeline:
    """Долги на начало каждого дня — как при прямом подсчёте «в лоб».

    Цель капитала спрашивает это для ~90 дней подряд, поэтому расчёт
    ускорен (накопленные суммы платежей, дата закрытия один раз); здесь
    сверяем его с простым определением на долгах всех видов.
    """

    @staticmethod
    def _naive(debts, payments, day):
        net = Decimal("0")
        for d in debts:
            if d.opened_date >= day:
                continue
            if d.closed_at is not None and local_date_of(d.closed_at) < day:
                continue
            paid = sum((p.amount for p in payments if p.debt_id == d.debt_id and p.paid_date < day),
                       Decimal("0"))
            remaining = d.amount - paid
            if remaining <= 0:
                continue
            net += remaining if d.direction == "LENT" else -remaining
        return net

    def test_matches_direct_count_every_day(self, db_session):
        from app.application.capital_history import _Debts

        specs = [
            # направление, сумма, открыт (дней назад), закрыт (дней назад) или None
            ("LENT", "10000", 40, None),
            ("BORROWED", "30000", 35, None),
            ("LENT", "5000", 30, 12),        # закрыт посреди окна
            ("BORROWED", "8000", 25, None),  # переплачен
            ("LENT", "7000", 3, None),       # открыт почти сегодня
        ]
        debts = []
        for direction, amount, opened, closed in specs:
            debt = DebtModel(
                account_id=ACCT, direction=direction, counterparty="X",
                amount=Decimal(amount), currency="RUB", opened_date=_day(opened),
                status="CLOSED" if closed is not None else "OPEN",
                closed_at=_noon(closed) if closed is not None else None,
            )
            db_session.add(debt)
            db_session.flush()
            debts.append(debt)
        pays = [
            (0, "2500", 20), (0, "2500", 20), (0, "1000", 5),   # два платежа в один день
            (1, "10000", 30), (1, "5000", 10),
            (2, "5000", 12),
            (3, "6000", 20), (3, "4000", 15),                   # больше суммы долга
        ]
        payments = []
        for idx, amount, ago in pays:
            p = DebtPaymentModel(debt_id=debts[idx].debt_id, account_id=ACCT,
                                 amount=Decimal(amount), paid_date=_day(ago))
            db_session.add(p)
            payments.append(p)
        db_session.flush()

        timeline = _Debts(db_session, ACCT)
        for ago in range(45, -2, -1):
            day = _day(ago)
            assert timeline.net_before(day) == self._naive(debts, payments, day), day


# ── Время с поясом, как отдаёт Postgres ──────────────────────────────────────

@pytest.fixture()
def pg_db(pg_like_datetimes):
    eng = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False},
                        poolclass=StaticPool)
    for table in Base.metadata.tables.values():
        for col in table.columns:
            if isinstance(col.type, JSONB):
                col.type = JSON()
    Base.metadata.create_all(eng)
    session = sessionmaker(bind=eng)()
    yield session
    session.close()
    eng.dispose()


def test_aware_timestamps_from_postgres(pg_db):
    _wallet(pg_db, 1, 10_000)
    _op(pg_db, "INCOME", 2_000, _noon(3))
    pg_db.add(DebtModel(
        account_id=ACCT, direction="LENT", counterparty="Коля",
        amount=Decimal("500"), currency="RUB", opened_date=_day(20),
        status="CLOSED", closed_at=_noon(4),
    ))
    pg_db.commit()
    values = capital_on_days(pg_db, ACCT, [_day(5), _day(4), TODAY])
    assert values[TODAY] == 10_000
    assert values[_day(4)] == 8_000
    assert values[_day(5)] == 8_500
