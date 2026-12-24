"""График сумм шаблона плановой операции и правка платежей из бюджета.

«С 1 января +5 ₽, с 1 июля ещё +10» — сумма шаблона меняется с даты, а
не задним числом: платежи до даты остаются по старой сумме, после — по
новой. Своя сумма отдельного платежа (amount_override) важнее графика.
Из окна платежа можно поменять сумму «этот и следующие» — это строка
графика с даты этого платежа. В окне клетки бюджета — список плановых
операций, из которых сложился план, с тем же окном платежа.
"""
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.application.budget_matrix import BudgetMatrixService
from app.application.plan import _op_occ_to_item
from app.infrastructure.db.models import (
    CategoryInfo, OperationOccurrence, OperationTemplateAmount, OperationTemplateModel,
    RecurrenceRuleModel, WalletBalance,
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
    with patch("app.api.v2.planned_ops.get_user_id", return_value=ACCT), \
         patch("app.api.v2.budget.get_user_id", return_value=ACCT):
        yield TestClient(app)
    app.dependency_overrides.clear()


def _category(db, category_id, account_id=ACCT, title="Аренда", parent_id=None, kind="EXPENSE"):
    if db.get(CategoryInfo, category_id) is None:
        db.add(CategoryInfo(
            category_id=category_id, account_id=account_id, title=title, parent_id=parent_id,
            category_type=kind, is_system=False, is_archived=False, created_at=_NOW,
        ))
        db.flush()


def _template(db, account_id=ACCT, amount="100", wallet_id=100, category_id=100, title="Интернет"):
    if db.get(WalletBalance, wallet_id) is None:
        db.add(WalletBalance(
            wallet_id=wallet_id, account_id=account_id, title="Кошелёк", currency="RUB",
            wallet_type="REGULAR", balance=100000, is_archived=False, created_at=_NOW,
        ))
    _category(db, category_id, account_id)
    rule = RecurrenceRuleModel(account_id=account_id, freq="MONTHLY", interval=1, start_date=date(2026, 1, 1))
    db.add(rule)
    db.flush()
    t = OperationTemplateModel(
        account_id=account_id, title=title, kind="EXPENSE",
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


def _monthly(db, tmpl, months):
    return [_occ(db, tmpl, date(y, m, 10)) for (y, m) in months]


def _plans(db, year, month, count, category_id=100):
    db.expire_all()
    view = BudgetMatrixService(db).build(
        account_id=ACCT, grain="month", range_count=count, anchor_year=year, anchor_month=month,
    )
    row = next(r for r in view["expense_rows"] if r["category_id"] == category_id)
    return [c["plan"] for c in row["cells"]]


def _schedule(db, template_id):
    db.expire_all()
    rows = (db.query(OperationTemplateAmount)
            .filter(OperationTemplateAmount.template_id == template_id)
            .order_by(OperationTemplateAmount.effective_from).all())
    return [(r.effective_from, r.amount) for r in rows]


SCHEDULE = {"amount_changes": [
    {"effective_from": "2027-01-01", "amount": "105"},
    {"effective_from": "2027-07-01", "amount": "115"},
]}


# ── График сумм шаблона ──────────────────────────────────────────────────────

class TestTemplateSchedule:
    def test_amount_changes_from_dates_not_retroactively(self, db, client):
        t = _template(db, amount="100")
        _monthly(db, t, [(2026, 12), (2027, 1), (2027, 6), (2027, 7)])
        db.commit()

        r = client.patch(f"/api/v2/planned-ops/{t.template_id}", json=SCHEDULE)
        assert r.status_code == 200, r.text

        assert _plans(db, 2026, 12, 2) == [Decimal("100"), Decimal("105")]
        assert _plans(db, 2027, 6, 2) == [Decimal("105"), Decimal("115")]
        # сам шаблон (сумма до первого изменения) не тронут
        assert db.get(OperationTemplateModel, t.template_id).amount == Decimal("100")

    def test_own_amount_of_a_payment_beats_schedule(self, db, client):
        t = _template(db, amount="100")
        jan = _occ(db, t, date(2027, 1, 10))
        jan.amount_override = Decimal("99")
        db.commit()
        client.patch(f"/api/v2/planned-ops/{t.template_id}", json=SCHEDULE)
        assert _plans(db, 2027, 1, 1) == [Decimal("99")]

    def test_list_returns_schedule_and_amount_in_effect(self, db, client):
        t = _template(db, amount="100")
        db.commit()
        client.patch(f"/api/v2/planned-ops/{t.template_id}", json=SCHEDULE)
        with patch("app.api.v2.planned_ops.today_local", return_value=date(2027, 3, 1)):
            item = next(i for i in client.get("/api/v2/planned-ops").json() if i["template_id"] == t.template_id)
        assert [(c["effective_from"], Decimal(c["amount"])) for c in item["amount_changes"]] == [
            ("2027-01-01", Decimal("105")), ("2027-07-01", Decimal("115")),
        ]
        assert Decimal(item["amount_now"]) == Decimal("105")
        assert item["next_change"]["effective_from"] == "2027-07-01"
        assert Decimal(item["next_change"]["amount"]) == Decimal("115")

    def test_saving_list_replaces_it_and_empty_list_clears(self, db, client):
        t = _template(db, amount="100")
        db.commit()
        client.patch(f"/api/v2/planned-ops/{t.template_id}", json=SCHEDULE)
        r = client.patch(f"/api/v2/planned-ops/{t.template_id}",
                         json={"amount_changes": [{"effective_from": "2027-03-01", "amount": "120"}]})
        assert r.status_code == 200
        assert _schedule(db, t.template_id) == [(date(2027, 3, 1), Decimal("120"))]

        assert client.patch(f"/api/v2/planned-ops/{t.template_id}", json={"amount_changes": []}).status_code == 200
        assert _schedule(db, t.template_id) == []

    def test_other_fields_leave_schedule_alone(self, db, client):
        t = _template(db, amount="100")
        db.commit()
        client.patch(f"/api/v2/planned-ops/{t.template_id}", json=SCHEDULE)
        client.patch(f"/api/v2/planned-ops/{t.template_id}", json={"title": "Интернет дома"})
        assert len(_schedule(db, t.template_id)) == 2

    @pytest.mark.parametrize("changes, word", [
        ([{"effective_from": "завтра", "amount": "105"}], "дат"),
        ([{"effective_from": "2027-01-01", "amount": "0"}], "сумм"),
        ([{"effective_from": "2027-01-01", "amount": "abc"}], "сумм"),
        ([{"effective_from": "2027-01-01", "amount": "105"},
          {"effective_from": "2027-01-01", "amount": "110"}], "дат"),
    ])
    def test_bad_schedule_is_400_and_changes_nothing(self, db, client, changes, word):
        t = _template(db, amount="100")
        db.commit()
        client.patch(f"/api/v2/planned-ops/{t.template_id}", json=SCHEDULE)
        r = client.patch(f"/api/v2/planned-ops/{t.template_id}",
                         json={"title": "Новое", "amount_changes": changes})
        assert r.status_code == 400
        assert word in r.json()["detail"].lower()
        assert len(_schedule(db, t.template_id)) == 2
        assert db.get(OperationTemplateModel, t.template_id).title == "Интернет"

    def test_template_without_amount_becomes_known_from_date(self, db, client):
        t = _template(db, amount=None)
        _monthly(db, t, [(2026, 12), (2027, 1)])
        db.commit()
        client.patch(f"/api/v2/planned-ops/{t.template_id}",
                     json={"amount_changes": [{"effective_from": "2027-01-01", "amount": "50"}]})
        db.expire_all()
        view = BudgetMatrixService(db).build(
            account_id=ACCT, grain="month", range_count=2, anchor_year=2026, anchor_month=12,
        )
        cells = next(r for r in view["expense_rows"] if r["category_id"] == 100)["cells"]
        assert cells[0].get("plan_unknown") and cells[0]["plan"] == 0
        assert cells[1]["plan"] == Decimal("50") and not cells[1].get("plan_unknown")

    def test_other_account_template_is_404(self, db, client):
        t = _template(db, account_id=OTHER_ACCT, wallet_id=200, category_id=200)
        db.commit()
        r = client.patch(f"/api/v2/planned-ops/{t.template_id}", json=SCHEDULE)
        assert r.status_code == 404
        assert _schedule(db, t.template_id) == []

    def test_plan_entry_shows_amount_and_series_amount_of_its_date(self, db, client):
        t = _template(db, amount="100")
        db.commit()
        client.patch(f"/api/v2/planned-ops/{t.template_id}", json=SCHEDULE)
        db.expire_all()
        t = db.get(OperationTemplateModel, t.template_id)
        o = _occ(db, t, date(2027, 2, 10))
        o.amount_override = Decimal("150")
        item = _op_occ_to_item(o, t, date(2027, 1, 1), {})
        assert item["meta"]["amount"] == Decimal("150")
        assert item["meta"]["template_amount"] == Decimal("105")
        assert item["meta"]["next_amount_change"] == {"effective_from": "2027-07-01", "amount": 115.0}


# ── «Этот и следующие» из окна платежа ───────────────────────────────────────

class TestThisAndFollowing:
    def test_sets_amount_from_this_payment_on(self, db, client):
        t = _template(db, amount="100")
        mar, apr, may = _monthly(db, t, [(2027, 3), (2027, 4), (2027, 5)])
        apr.amount_override = Decimal("130")
        db.commit()

        r = client.patch(f"/api/v2/planned-ops/occurrences/{apr.id}",
                         json={"amount": "120", "apply_to": "following"})
        assert r.status_code == 200, r.text

        assert _schedule(db, t.template_id) == [(date(2027, 4, 10), Decimal("120"))]
        assert db.get(OperationOccurrence, apr.id).amount_override is None  # следует графику
        assert _plans(db, 2027, 3, 3) == [Decimal("100"), Decimal("120"), Decimal("120")]

    def test_moved_payment_counts_from_its_own_date(self, db, client):
        t = _template(db, amount="100")
        apr = _occ(db, t, date(2027, 4, 10))
        apr.display_date = date(2027, 4, 20)
        db.commit()
        client.patch(f"/api/v2/planned-ops/occurrences/{apr.id}", json={"amount": "120", "apply_to": "following"})
        assert _schedule(db, t.template_id) == [(date(2027, 4, 10), Decimal("120"))]

    def test_same_amount_as_in_effect_adds_nothing(self, db, client):
        t = _template(db, amount="100")
        apr = _occ(db, t, date(2027, 4, 10))
        db.commit()
        assert client.patch(f"/api/v2/planned-ops/occurrences/{apr.id}",
                            json={"amount": "100", "apply_to": "following"}).status_code == 200
        assert _schedule(db, t.template_id) == []

    def test_empty_amount_with_following_is_400(self, db, client):
        t = _template(db, amount="100")
        apr = _occ(db, t, date(2027, 4, 10))
        db.commit()
        r = client.patch(f"/api/v2/planned-ops/occurrences/{apr.id}", json={"amount": None, "apply_to": "following"})
        assert r.status_code == 400
        assert "сумм" in r.json()["detail"].lower()

    def test_unknown_scope_is_rejected(self, db, client):
        t = _template(db, amount="100")
        apr = _occ(db, t, date(2027, 4, 10))
        db.commit()
        r = client.patch(f"/api/v2/planned-ops/occurrences/{apr.id}", json={"amount": "120", "apply_to": "all"})
        assert r.status_code in (400, 422)
        assert _schedule(db, t.template_id) == []

    def test_this_only_is_default(self, db, client):
        t = _template(db, amount="100")
        apr, may = _monthly(db, t, [(2027, 4), (2027, 5)])
        db.commit()
        client.patch(f"/api/v2/planned-ops/occurrences/{apr.id}", json={"amount": "120"})
        assert _schedule(db, t.template_id) == []
        assert _plans(db, 2027, 4, 2) == [Decimal("120"), Decimal("100")]

    def test_own_amount_equal_to_schedule_is_not_kept(self, db, client):
        t = _template(db, amount="100")
        jul = _occ(db, t, date(2027, 7, 10))
        jul.amount_override = Decimal("90")
        db.commit()
        client.patch(f"/api/v2/planned-ops/{t.template_id}", json=SCHEDULE)
        client.patch(f"/api/v2/planned-ops/occurrences/{jul.id}", json={"amount": "115"})
        assert db.get(OperationOccurrence, jul.id).amount_override is None


# ── Плановые операции в клетке бюджета ───────────────────────────────────────

class TestBudgetCellPlannedOps:
    def _get(self, client, **q):
        qs = "&".join(f"{k}={v}" for k, v in q.items())
        r = client.get(f"/api/v2/budget/planned-ops?{qs}")
        assert r.status_code == 200, r.text
        return r.json()

    def test_lists_what_the_cell_plan_is_made_of(self, db, client):
        t = _template(db, amount="100", title="Интернет")
        t2 = _template(db, amount="40", title="Телефон")
        jan, _feb = _monthly(db, t, [(2027, 1), (2027, 2)])
        jan2 = _occ(db, t2, date(2027, 1, 25))
        jan2.amount_override = Decimal("45")
        _occ(db, t2, date(2027, 1, 5), status="SKIPPED")  # пропущенные в план не входят
        db.commit()

        items = self._get(client, category_id=100, kind="EXPENSE", start="2027-01-01", end="2027-02-01")
        assert [(i["occurrence_id"], i["title"], i["amount"], i["template_amount"]) for i in items] == [
            (jan.id, "Интернет", 100.0, 100.0),
            (jan2.id, "Телефон", 45.0, 40.0),
        ]
        assert sum(i["amount"] for i in items) == float(_plans(db, 2027, 1, 1)[0])

    def test_group_row_includes_subcategories(self, db, client):
        _category(db, 300, title="Дом")
        _category(db, 301, title="Интернет", parent_id=300)
        t = _template(db, amount="100", category_id=301)
        _occ(db, t, date(2027, 1, 10))
        db.commit()
        items = self._get(client, category_id=300, kind="EXPENSE", start="2027-01-01", end="2027-02-01")
        assert [i["category_title"] for i in items] == ["Интернет"]

    def test_moved_payment_counts_in_month_it_was_moved_to(self, db, client):
        t = _template(db, amount="100")
        o = _occ(db, t, date(2027, 1, 30))
        o.display_date = date(2027, 2, 2)
        db.commit()
        assert self._get(client, category_id=100, kind="EXPENSE", start="2027-01-01", end="2027-02-01") == []
        feb = self._get(client, category_id=100, kind="EXPENSE", start="2027-02-01", end="2027-03-01")
        assert [i["date"] for i in feb] == ["2027-02-02"]

    def test_done_payment_is_listed_as_done(self, db, client):
        t = _template(db, amount="100")
        _occ(db, t, date(2027, 1, 10), status="DONE")
        db.commit()
        items = self._get(client, category_id=100, kind="EXPENSE", start="2027-01-01", end="2027-02-01")
        assert [i["status"] for i in items] == ["DONE"]

    def test_other_account_sees_nothing(self, db, client):
        t = _template(db, account_id=OTHER_ACCT, wallet_id=200, category_id=200)
        _occ(db, t, date(2027, 1, 10), account_id=OTHER_ACCT)
        db.commit()
        assert self._get(client, category_id=200, kind="EXPENSE", start="2027-01-01", end="2027-02-01") == []

    def test_bad_dates_are_400(self, db, client):
        r = client.get("/api/v2/budget/planned-ops?category_id=100&kind=EXPENSE&start=вчера&end=2027-02-01")
        assert r.status_code == 400
