"""Сумма одного экземпляра плановой операции.

В календаре открыл платёж на 10 ₽, поставил 15 — этот экземпляр везде
15 (план, бюджет, напоминание, проведение), остальные повторы — 10, как
в шаблоне. Сумма экземпляра хранится в operation_occurrences.amount_override.
"""
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.application.budget_matrix import BudgetMatrixService
from app.application.notification_engine import _run_payment_due_tomorrow
from app.application.operation_templates import ConfirmOperationOccurrenceUseCase
from app.application.plan import _op_occ_to_item
from app.infrastructure.db.models import (
    CategoryInfo, NotificationModel, OperationOccurrence, OperationTemplateModel,
    RecurrenceRuleModel, TransactionFeed, WalletBalance,
)
from app.infrastructure.db.session import get_db
from app.main import app

ACCT = 1
OTHER_ACCT = 2
_NOW = datetime(2026, 1, 1)


@pytest.fixture()
def db(db_session):
    return db_session


@pytest.fixture()
def client(db):
    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    with patch("app.api.v2.planned_ops.get_user_id", return_value=ACCT):
        yield TestClient(app)
    app.dependency_overrides.clear()


def _template(db, account_id=ACCT, amount="5000", wallet_id=100, category_id=100):
    if db.get(WalletBalance, wallet_id) is None:
        db.add(WalletBalance(
            wallet_id=wallet_id, account_id=account_id, title="Кошелёк", currency="RUB",
            wallet_type="REGULAR", balance=100000, is_archived=False, created_at=_NOW,
        ))
    if db.get(CategoryInfo, category_id) is None:
        db.add(CategoryInfo(
            category_id=category_id, account_id=account_id, title="Аренда",
            category_type="EXPENSE", is_system=False, is_archived=False, created_at=_NOW,
        ))
    rule = RecurrenceRuleModel(account_id=account_id, freq="MONTHLY", interval=1, start_date=date(2026, 1, 1))
    db.add(rule)
    db.flush()
    t = OperationTemplateModel(
        account_id=account_id, title="Аренда", kind="EXPENSE",
        amount=Decimal(amount) if amount is not None else None,
        wallet_id=wallet_id, category_id=category_id,
        rule_id=rule.rule_id, active_from=date(2026, 1, 1), is_archived=False,
    )
    db.add(t)
    db.flush()
    return t


def _occ(db, tmpl, day, status="ACTIVE", account_id=ACCT):
    o = OperationOccurrence(account_id=account_id, template_id=tmpl.template_id, scheduled_date=day, status=status)
    db.add(o)
    db.flush()
    return o


def _override(db, occ_id):
    db.expire_all()
    return db.get(OperationOccurrence, occ_id).amount_override


# ── Ручка ───────────────────────────────────────────────────────────────────

class TestSetOccurrenceAmount:
    def test_changes_only_this_occurrence(self, db, client):
        t = _template(db)
        april, may = _occ(db, t, date(2026, 4, 20)), _occ(db, t, date(2026, 5, 20))
        db.commit()

        r = client.patch(f"/api/v2/planned-ops/occurrences/{april.id}", json={"amount": "5 500,50"})
        assert r.status_code == 200, r.text

        assert _override(db, april.id) == Decimal("5500.50")
        assert _override(db, may.id) is None
        assert db.get(OperationTemplateModel, t.template_id).amount == Decimal("5000")

    def test_same_as_template_or_empty_clears_override(self, db, client):
        t = _template(db)
        o = _occ(db, t, date(2026, 4, 20))
        o.amount_override = Decimal("7000")
        db.commit()

        assert client.patch(f"/api/v2/planned-ops/occurrences/{o.id}", json={"amount": "5000"}).status_code == 200
        assert _override(db, o.id) is None

        o.amount_override = Decimal("7000")
        db.commit()
        assert client.patch(f"/api/v2/planned-ops/occurrences/{o.id}", json={"amount": None}).status_code == 200
        assert _override(db, o.id) is None

    def test_template_without_amount_gets_one_for_this_occurrence(self, db, client):
        t = _template(db, amount=None)
        o = _occ(db, t, date(2026, 4, 20))
        db.commit()
        assert client.patch(f"/api/v2/planned-ops/occurrences/{o.id}", json={"amount": "300"}).status_code == 200
        assert _override(db, o.id) == Decimal("300")

    @pytest.mark.parametrize("bad", ["abc", "0", "-10"])
    def test_bad_amount_is_400_with_text(self, db, client, bad):
        t = _template(db)
        o = _occ(db, t, date(2026, 4, 20))
        db.commit()
        r = client.patch(f"/api/v2/planned-ops/occurrences/{o.id}", json={"amount": bad})
        assert r.status_code == 400
        assert "сумм" in r.json()["detail"].lower()

    def test_date_and_amount_together(self, db, client):
        t = _template(db)
        o = _occ(db, t, date(2026, 4, 20))
        db.commit()
        r = client.patch(f"/api/v2/planned-ops/occurrences/{o.id}",
                         json={"scheduled_date": "2026-04-25", "amount": "6000"})
        assert r.status_code == 200
        db.expire_all()
        got = db.get(OperationOccurrence, o.id)
        assert got.display_date == date(2026, 4, 25)
        assert got.amount_override == Decimal("6000")

    def test_empty_body_is_400(self, db, client):
        t = _template(db)
        o = _occ(db, t, date(2026, 4, 20))
        db.commit()
        assert client.patch(f"/api/v2/planned-ops/occurrences/{o.id}", json={}).status_code == 400

    def test_done_occurrence_is_400(self, db, client):
        t = _template(db)
        o = _occ(db, t, date(2026, 4, 20), status="DONE")
        db.commit()
        r = client.patch(f"/api/v2/planned-ops/occurrences/{o.id}", json={"amount": "6000"})
        assert r.status_code == 400

    def test_other_account_is_404(self, db, client):
        t = _template(db, account_id=OTHER_ACCT, wallet_id=200, category_id=200)
        o = _occ(db, t, date(2026, 4, 20), account_id=OTHER_ACCT)
        db.commit()
        r = client.patch(f"/api/v2/planned-ops/occurrences/{o.id}", json={"amount": "6000"})
        assert r.status_code == 404
        assert _override(db, o.id) is None


# ── Где эта сумма видна ──────────────────────────────────────────────────────

class TestOverrideIsUsedEverywhere:
    def test_budget_plan_of_that_month(self, db):
        t = _template(db, amount="10")
        _occ(db, t, date(2026, 1, 10)).amount_override = Decimal("15")
        _occ(db, t, date(2026, 2, 10))
        db.flush()
        view = BudgetMatrixService(db).build(
            account_id=ACCT, grain="month", range_count=2, anchor_year=2026, anchor_month=1,
        )
        row = next(r for r in view["expense_rows"] if r["category_id"] == 100)
        assert row["cells"][0]["plan"] == Decimal("15")  # изменённый экземпляр
        assert row["cells"][1]["plan"] == Decimal("10")  # остальные — как в шаблоне

    def test_template_without_amount_is_known_after_override(self, db):
        t = _template(db, amount=None)
        _occ(db, t, date(2026, 1, 10)).amount_override = Decimal("300")
        db.flush()
        view = BudgetMatrixService(db).build(
            account_id=ACCT, grain="month", range_count=1, anchor_year=2026, anchor_month=1,
        )
        row = next(r for r in view["expense_rows"] if r["category_id"] == 100)
        assert row["cells"][0]["plan"] == Decimal("300")
        assert not row["cells"][0].get("plan_unknown")

    def test_plan_entry_shows_occurrence_amount_and_template_amount(self, db):
        t = _template(db, amount="10")
        o = _occ(db, t, date(2026, 1, 10))
        o.amount_override = Decimal("15")
        item = _op_occ_to_item(o, t, date(2026, 1, 1), {})
        assert item["meta"]["amount"] == Decimal("15")
        assert item["meta"]["template_amount"] == Decimal("10")

    def test_upcoming_list(self, db, client):
        t = _template(db, amount="10")
        o = _occ(db, t, date(2099, 1, 10))
        o.amount_override = Decimal("15")
        db.commit()
        with patch("app.api.v2.planned_ops.today_local", return_value=date(2099, 1, 1)), \
             patch("app.application.occurrence_generator.OccurrenceGenerator.generate_operation_occurrences"):
            items = client.get("/api/v2/planned-ops/upcoming").json()
        assert [Decimal(i["amount"]) for i in items if i["id"] == o.id] == [Decimal("15")]

    def test_confirm_takes_occurrence_amount(self, db):
        t = _template(db, amount="10")
        o = _occ(db, t, date(2026, 1, 10))
        o.amount_override = Decimal("15")
        db.flush()
        tx_id = ConfirmOperationOccurrenceUseCase(db).execute(o.id, ACCT, actor_user_id=ACCT)
        tx = db.query(TransactionFeed).filter(TransactionFeed.transaction_id == tx_id).one()
        assert tx.amount == Decimal("15")

    def test_payment_due_tomorrow_text(self, db):
        from tests.test_application.test_notifications import _seed_rules, _settings
        _seed_rules(db)
        _settings(db)
        today = date(2026, 1, 9)
        t = _template(db, amount="10")
        o = _occ(db, t, date(2026, 1, 10))
        o.amount_override = Decimal("15")
        db.flush()
        _run_payment_due_tomorrow(db, ACCT, today, ["inapp"])
        n = db.query(NotificationModel).filter_by(user_id=ACCT, rule_code="PAYMENT_DUE_TOMORROW").one()
        assert "15" in n.body_inapp and "10.00" not in n.body_inapp
