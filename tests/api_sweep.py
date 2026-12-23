"""Обход API под настоящей авторизацией — для тестов-стражей экранов.

- ApiClient: TestClient поверх db_session. «Под каким пользователем» —
  as_user(id). Подменяется только проверка подписи токена
  (deps._get_email_from_token): get_user_id, get_current_user и проверка
  админа работают как на проде — и через Depends, и при вызове внутри ручки.
  Сеть наружу закрыта: ручки, которые ходят в Кинопоиск, Telegram или ИИ,
  получают ошибку соединения, как при недоступном сервисе.
- seed_account: заполнить аккаунт через сами ручки создания — так же, как
  это делает приложение (события, проекции, побочные записи).
- get_requests: все GET-адреса /api/v2 с подставленными параметрами.
"""
import re
import urllib.request
from contextlib import ExitStack
from unittest.mock import patch

import httpx
import requests
from fastapi.testclient import TestClient

from app.api.v2 import deps
from app.infrastructure.db.models import (
    EventOccurrenceModel, HabitOccurrence, OperationOccurrence, TaskOccurrence, User,
)
from app.infrastructure.db.session import get_db
from app.main import app
from app.utils.clock import today_local
from tests.routes_helper import api_routes

ADMIN = 1
OTHER = 2


def _email(user_id: int) -> str:
    return f"user{user_id}@sweep.test"


def _no_network(*_a, **_kw):
    raise httpx.ConnectError("сеть в тестах закрыта")


def _no_network_requests(*_a, **_kw):
    raise requests.ConnectionError("сеть в тестах закрыта")


class ApiClient:
    def __init__(self, db):
        self.db = db
        self.user_id = ADMIN
        self._stack = ExitStack()
        self.client = TestClient(app, raise_server_exceptions=False,
                                 headers={"Authorization": "Bearer sweep"})

    def __enter__(self):
        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        for uid, admin in ((ADMIN, True), (OTHER, False)):
            if not self.db.query(User).filter(User.email == _email(uid)).first():
                self.db.add(User(id=uid, email=_email(uid), is_admin=admin))
        self.db.flush()

        s = self._stack
        s.enter_context(patch.object(deps, "_get_email_from_token",
                                     side_effect=lambda _token: _email(self.user_id)))
        s.enter_context(patch.object(httpx.HTTPTransport, "handle_request", _no_network))
        s.enter_context(patch.object(httpx.AsyncHTTPTransport, "handle_async_request", _no_network))
        s.enter_context(patch.object(requests.adapters.HTTPAdapter, "send", _no_network_requests))
        s.enter_context(patch.object(urllib.request, "urlopen", _no_network_requests))
        return self

    def __exit__(self, *exc):
        self._stack.close()
        app.dependency_overrides.pop(get_db, None)

    def as_user(self, user_id: int) -> "ApiClient":
        self.user_id = user_id
        return self

    def get(self, url, params=None):
        return self.client.get(url, params=params)

    def post(self, path, body=None):
        return self.client.post("/api/v2" + path, json=body)

    def create(self, path, body) -> dict:
        """POST, который обязан пройти: заполнение сломалось — видно сразу."""
        r = self.post(path, body)
        assert r.status_code < 300, f"заполнение: POST {path} → {r.status_code} {r.text[:300]}"
        return r.json() if r.content else {}


class Ids(dict):
    """id созданного; чего нет — 999 999 (несуществующий объект → 404)."""

    def __missing__(self, key):
        return "no-such-list" if key == "list_slug" else 999_999


def seed_account(api: ApiClient, marker: str) -> Ids:
    """Аккаунт со всеми основными сущностями; marker — в каждом названии.

    Возвращает id созданного — для адресов с параметрами в пути.
    """
    today = today_local()
    t = today.isoformat()
    ids = Ids()
    ids["wallet"] = api.create("/wallets", {"title": f"{marker} кошелёк", "wallet_type": "REGULAR",
                                            "currency": "RUB", "initial_balance": "10000"})["wallet_id"]
    w2 = api.create("/wallets", {"title": f"{marker} второй", "wallet_type": "REGULAR",
                                 "currency": "RUB", "initial_balance": "500"})["wallet_id"]
    ids["category"] = ce = api.create("/fin-categories", {"title": f"{marker} расход",
                                                          "category_type": "EXPENSE"})["category_id"]
    ci = api.create("/fin-categories", {"title": f"{marker} доход", "category_type": "INCOME"})["category_id"]
    ids["transaction"] = api.create("/transactions", {
        "operation_type": "EXPENSE", "amount": "123", "wallet_id": ids["wallet"],
        "category_id": ce, "description": f"{marker} покупка"})["id"]
    api.create("/transactions", {"operation_type": "INCOME", "amount": "1000", "wallet_id": ids["wallet"],
                                 "category_id": ci, "description": f"{marker} зарплата"})
    api.create("/transactions", {"operation_type": "TRANSFER", "amount": "50", "from_wallet_id": ids["wallet"],
                                 "to_wallet_id": w2, "description": f"{marker} перевод"})
    ids["work_category"] = api.create("/work-categories", {"title": f"{marker} работа"})["category_id"]
    ids["task"] = api.create("/tasks", {"title": f"{marker} задача", "due_date": t})["id"]
    api.create("/tasks", {"title": f"{marker} задача без срока"})
    ids["task_preset"] = api.create("/task-presets", {"name": f"{marker} шаблон",
                                                      "title_template": f"{marker} по шаблону"})["id"]
    ids["habit"] = api.create("/habits", {"title": f"{marker} привычка"})["id"]
    ids["subscription"] = api.create("/subscriptions", {"name": f"{marker} подписка",
                                                        "expense_category_id": ce,
                                                        "income_category_id": ci})["id"]
    ids["contact"] = api.create("/contacts", {"name": f"{marker} контакт"})["id"]
    ids["event"] = api.create("/events", {"title": f"{marker} событие", "start_date": t})["id"]
    ids["debt"] = api.create("/debts", {"direction": "LENT", "counterparty": f"{marker} должник",
                                        "amount": "300"})["id"]
    ids["goal"] = api.create("/goals", {"title": f"{marker} цель", "currency": "RUB"})["goal_id"]
    ids["saving_plan"] = api.create("/goals/saving-plans", {
        "goal_id": ids["goal"], "target_amount": "1000", "start_month": today.strftime("%Y-%m"),
        "target_month": f"{today.year + 1}-{today.month:02d}"}).get("id")
    ids["op_template"] = api.create("/planned-ops", {
        "kind": "EXPENSE", "title": f"{marker} плановая", "amount": "200",
        "wallet_id": ids["wallet"], "category_id": ce, "freq": "MONTHLY"})["template_id"]
    lst = api.create("/lists", {"title": f"{marker} список", "list_type": "wishlist"})
    ids["list"], ids["list_slug"] = lst["id"], lst["slug"]
    ids["list_group"] = api.create(f"/lists/{lst['id']}/groups", {"title": f"{marker} группа"})["id"]
    ids["list_item"] = api.create(f"/lists/{lst['id']}/items", {"title": f"{marker} желание", "price": 100})["id"]
    ids["counter"] = api.create("/counters", {"title": f"{marker} счётчик"})["id"]
    ids["document"] = api.create("/documents", {"title": f"{marker} паспорт", "expiry_date": t})["id"]
    ids["maintenance"] = api.create("/maintenance", {"title": f"{marker} ТО", "interval_days": 30})["id"]
    ids["metric"] = api.create("/body-metrics", {"metric_type": "weight", "value": 70,
                                                 "note": f"{marker} вес"})["id"]
    ids["media"] = api.create("/media", {"media_type": "movie", "title": f"{marker} фильм"})["id"]
    ids["collection_category"] = api.create("/collection/categories", {"name": f"{marker} коллекция"})["id"]
    ids["collection_item"] = api.create("/collection/items", {"category_id": ids["collection_category"],
                                                              "name": f"{marker} экспонат"})["id"]
    ids["cashback_category"] = api.create("/cashback/categories", {"title": f"{marker} кешбэк"})["id"]
    ids["cashback_entry"] = api.create("/cashback/entries", {
        "wallet_id": ids["wallet"], "percent": "5", "category_id": ids["cashback_category"]}).get("id")

    # Вхождения (повторы событий, привычек, плановых операций) создают
    # проекторы — их id берём из базы.
    for key, model in (("event_occurrence", EventOccurrenceModel), ("habit_occurrence", HabitOccurrence),
                       ("op_occurrence", OperationOccurrence), ("task_occurrence", TaskOccurrence)):
        row = api.db.query(model.id).filter(model.account_id == api.user_id).order_by(model.id).first()
        if row:
            ids[key] = row[0]
    return ids


MISSING = Ids()  # пустой аккаунт: все объекты несуществующие


# (кусок пути, параметр) → ключ в ids; первое совпадение. Остальные
# параметры (вложения, напоминания, участники…) — несуществующие объекты.
_PATH_IDS = [
    ("/collection/categories/", "category_id", "collection_category"),
    ("/cashback/categories/", "category_id", "cashback_category"),
    ("/work-categories/", "category_id", "work_category"),
    ("/fin-categories/", "category_id", "category"),
    ("/collection/", "item_id", "collection_item"),
    ("/maintenance/", "item_id", "maintenance"),
    ("/lists/", "item_id", "list_item"),
    ("/share/", "item_id", "list_item"),
    ("/events/occurrences/", "occurrence_id", "event_occurrence"),
    ("/habits/occurrences/", "occurrence_id", "habit_occurrence"),
    ("/planned-ops/occurrences/", "occurrence_id", "op_occurrence"),
    ("/task-occurrences/", "occurrence_id", "task_occurrence"),
    ("/planned-ops/", "template_id", "op_template"),
    ("/media/", "entry_id", "media"),
    ("/cashback/entries/", "entry_id", "cashback_entry"),
    ("", "task_id", "task"), ("", "event_id", "event"), ("", "list_id", "list"),
    ("", "slug", "list_slug"), ("", "wallet_id", "wallet"), ("", "habit_id", "habit"),
    ("", "sub_id", "subscription"), ("", "debt_id", "debt"), ("", "counter_id", "counter"),
    ("", "goal_id", "goal"), ("", "plan_id", "saving_plan"), ("", "doc_id", "document"),
    ("", "preset_id", "task_preset"), ("", "contact_id", "contact"), ("", "metric_id", "metric"),
    ("", "transaction_id", "transaction"), ("", "group_id", "list_group"),
]
_PATH_CONST = {"user_id": ADMIN, "filename": "task.ics", "period_type": "week",
               "period_key": "2026-W51", "kind": "today"}


def _path_value(name: str, path: str, ids: Ids):
    if name in _PATH_CONST:
        return _PATH_CONST[name]
    for part, param, key in _PATH_IDS:
        if param == name and part in path:
            return ids[key]
    return 999_999


def fill_path(path: str, ids: Ids) -> str:
    return re.sub(r"\{(\w+)(?::\w+)?\}", lambda m: str(_path_value(m.group(1), path, ids)), path)


def _query_samples(ids: Ids, q: str) -> dict:
    today = today_local()
    return {
        "year": today.year, "month": today.month, "category_id": ids["category"],
        "kind": "EXPENSE", "goal_id": ids["goal"], "q": q, "media_type": "book",
        "kp_id": 1, "token": "x" * 32,
    }


def get_requests(ids: dict, q: str = "тест") -> list[tuple[str, str, dict]]:
    """(шаблон пути, адрес, обязательные параметры запроса) для всех GET /api/v2.

    Новый обязательный параметр, которого нет в образцах, роняет тест с
    KeyError — образец надо дописать сюда.
    """
    samples = _query_samples(ids, q)
    out = []
    for r in api_routes(app.routes):
        if "GET" not in r.methods or not r.path.startswith("/api/v2"):
            continue
        url = fill_path(r.path, ids)
        params = {f.name: samples[f.name] for f in r.original_route.dependant.query_params if f.field_info.is_required()}
        out.append((r.path, url, params))
    return sorted(out)


_EXC_LINE = re.compile(r"^[\w.]*(Error|Exception)\b.*:")


def server_error_text(caplog, path: str, method: str = "GET") -> str:
    """Суть ошибки из лога app.main для упавшего адреса: «Тип: сообщение»."""
    for rec in caplog.records:
        msg = rec.getMessage()
        if f"ERROR on {method} {path}" in msg:
            lines = [ln for ln in msg.splitlines() if _EXC_LINE.match(ln)]
            return lines[-1][:300] if lines else "(трассировка без строки ошибки)"
    return "(нет в логе)"


# ── Изменяющие ручки ──────────────────────────────────────────────────────

HACK = "ВЗЛОМ"
# Эти поля заполняем всегда, даже необязательные: PATCH с одними
# обязательными полями ничего бы не менял, и чужой доступ остался бы незаметен.
_RENAMABLE = {"title", "name", "description", "note", "counterparty"}


def _resolve(schema: dict, comps: dict) -> dict:
    while "$ref" in schema:
        schema = comps[schema["$ref"].split("/")[-1]]
    return schema


def _sample(schema: dict, comps: dict):
    s = _resolve(schema, comps)
    if "anyOf" in s:
        options = [o for o in s["anyOf"] if _resolve(o, comps).get("type") != "null"]
        return _sample(options[0], comps) if options else None
    if "enum" in s:
        return s["enum"][0]
    kind, fmt = s.get("type"), s.get("format")
    if kind == "string":
        return today_local().isoformat() if fmt == "date" else HACK
    return {"integer": 1, "number": 1, "boolean": True, "array": [], "object": {}}.get(kind)


def _body(op: dict, comps: dict):
    content = (op.get("requestBody") or {}).get("content", {})
    if "application/json" not in content:
        return None  # без тела или файл (multipart) — шлём как есть
    s = _resolve(content["application/json"]["schema"], comps)
    props, required = s.get("properties", {}), set(s.get("required", []))
    return {k: _sample(v, comps) for k, v in props.items() if k in required or k in _RENAMABLE}


def write_requests(ids: Ids) -> list[tuple[str, str, str, object]]:
    """(метод, шаблон, адрес, тело) — все POST/PUT/PATCH/DELETE /api/v2 с id в пути."""
    spec = app.openapi()
    comps = spec.get("components", {}).get("schemas", {})
    out = []
    for path, ops in spec["paths"].items():
        if not path.startswith("/api/v2") or "{" not in path:
            continue
        for method in ("post", "put", "patch", "delete"):
            if method in ops:
                out.append((method.upper(), path, fill_path(path, ids), _body(ops[method], comps)))
    # Удаления — последними: сначала проверяем, что чужое нельзя изменить
    return sorted(out, key=lambda x: (x[0] == "DELETE", x[1]))
