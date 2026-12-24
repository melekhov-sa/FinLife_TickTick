"""API v2 — состояние системы: бэкапы и ошибки бэкенда.

Смысл один: сделать тихие сбои заметными. Выгрузка бэкапов сломалась и
прожила так месяцами, а исключения уходили в stdout — и то, и другое
исправно сообщало о себе в логи, которые никто не читает. Приложение
читают каждый день.
"""
from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.v2.deps import get_user_id
from app.api.v2.rate_limit import by_ip, everyone, limit
from app.config import get_settings
from app.infrastructure import error_journal
from app.infrastructure.db.session import get_db
from app.infrastructure.db.models import (
    BackupStatusModel,
    ErrorEventModel,
    NotificationFailureModel,
    SlowRequestModel,
    TelegramSettings,
    User,
    UserNotificationSettings,
)

router = APIRouter()


class VersionOut(BaseModel):
    version: str
    build_time: str | None = None


@router.get("/system/version", response_model=VersionOut)
def version():
    """Какой коммит сейчас работает. Без входа: его сверяет deploy_prod.sh
    после выкладки, а номер коммита публичного репозитория — не секрет."""
    s = get_settings()
    return VersionOut(version=s.APP_VERSION, build_time=s.APP_BUILD_TIME or None)

# Бэкап идёт раз в сутки. Сутки + запас на сдвиг расписания и долгую выгрузку.
STALE_AFTER_HOURS = 30


class BackupStatusOut(BaseModel):
    configured: bool
    healthy: bool
    problem: str | None = None
    last_run_at: datetime | None = None
    age_hours: float | None = None
    size_text: str | None = None
    offsite_ok: bool = False
    config_ok: bool = False


@router.get("/system/backup-status", response_model=BackupStatusOut)
def backup_status(db: Session = Depends(get_db), user_id: int = Depends(get_user_id)):
    """Состояние бэкапа. Только для админа — это про сервер, а не про данные."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_admin:
        raise HTTPException(403, "Доступно только администратору")

    row = db.query(BackupStatusModel).filter(BackupStatusModel.id == 1).first()
    if not row:
        # Скрипт ещё ни разу не отчитался: либо не обновлён, либо не запускался.
        return BackupStatusOut(
            configured=False,
            healthy=False,
            problem="Бэкап ещё ни разу не отчитался о себе",
        )

    now = datetime.now(timezone.utc)
    last = row.last_run_at
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    age = (now - last).total_seconds() / 3600

    problem: str | None = None
    if age > STALE_AFTER_HOURS:
        problem = f"Последний бэкап был {int(age)} ч назад"
    elif not row.offsite_ok:
        problem = "Бэкап делается, но копия не уходит на Яндекс.Диск"
    elif not row.config_ok:
        problem = "База выгружается, а конфигурация сервера — нет"
    elif row.error:
        problem = row.error

    return BackupStatusOut(
        configured=True,
        healthy=problem is None,
        problem=problem,
        last_run_at=last,
        age_hours=round(age, 1),
        size_text=row.size_text,
        offsite_ok=row.offsite_ok,
        config_ok=row.config_ok,
    )


# ── Журнал ошибок и медленных запросов ───────────────────────────────────────

class ErrorItem(BaseModel):
    occurred_at: datetime
    source: str
    method: str
    path: str
    message: str


class SlowPath(BaseModel):
    method: str
    path: str
    count: int
    max_ms: int
    avg_ms: int


class SlowSummary(BaseModel):
    count: int
    top: list[SlowPath]


class ErrorGroup(BaseModel):
    """Одинаковые ошибки за сутки — одной строкой: сколько раз и когда последняя."""
    source: str
    method: str
    path: str
    message: str
    count: int
    last_at: datetime


class SlowItem(BaseModel):
    """Один из самых долгих запросов за сутки — с разбивкой времени."""
    occurred_at: datetime
    method: str
    path: str
    duration_ms: int
    detail: str | None = None


class ErrorsOut(BaseModel):
    count_24h: int
    by_source: dict[str, int]
    recent: list[ErrorItem]
    slow_24h: SlowSummary
    # Все виды ошибок за сутки (карточка показывала три последние записи
    # из десятков — сбои фоновых задач было не увидеть).
    groups: list[ErrorGroup] = []
    slowest: list[SlowItem] = []


@router.get("/system/errors", response_model=ErrorsOut)
def recent_errors(db: Session = Depends(get_db), user_id: int = Depends(get_user_id)):
    """Ошибки и медленные запросы за сутки. Только для админа.

    Ошибки — всех источников: сервер, само приложение (браузер / PWA на
    iPhone) и фоновые задачи. Раньше они уходили в stdout или никуда —
    поломку статистики бюджета так и нашли, случайно наткнувшись на пустую
    страницу.
    """
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_admin:
        raise HTTPException(403, "Доступно только администратору")

    since = datetime.now(timezone.utc) - timedelta(hours=24)
    by_source = dict(
        db.query(ErrorEventModel.source, func.count(ErrorEventModel.id))
        .filter(ErrorEventModel.occurred_at >= since)
        .group_by(ErrorEventModel.source)
        .all()
    )
    rows = (
        db.query(ErrorEventModel)
        .order_by(ErrorEventModel.occurred_at.desc(), ErrorEventModel.id.desc())
        .limit(10)
        .all()
    )
    slow_rows = (
        db.query(
            SlowRequestModel.method,
            SlowRequestModel.path,
            func.count(SlowRequestModel.id),
            func.max(SlowRequestModel.duration_ms),
            func.avg(SlowRequestModel.duration_ms),
        )
        .filter(SlowRequestModel.occurred_at >= since)
        .group_by(SlowRequestModel.method, SlowRequestModel.path)
        .order_by(func.count(SlowRequestModel.id).desc(), func.max(SlowRequestModel.duration_ms).desc())
        .all()
    )
    last_at = func.max(ErrorEventModel.occurred_at)
    group_rows = (
        db.query(
            ErrorEventModel.source, ErrorEventModel.method, ErrorEventModel.path,
            ErrorEventModel.message, func.count(ErrorEventModel.id), last_at,
        )
        .filter(ErrorEventModel.occurred_at >= since)
        .group_by(ErrorEventModel.source, ErrorEventModel.method,
                  ErrorEventModel.path, ErrorEventModel.message)
        .order_by(last_at.desc())
        .limit(30)
        .all()
    )
    slowest_rows = (
        db.query(SlowRequestModel)
        .filter(SlowRequestModel.occurred_at >= since)
        .order_by(SlowRequestModel.duration_ms.desc(), SlowRequestModel.id.desc())
        .limit(5)
        .all()
    )
    return ErrorsOut(
        groups=[
            ErrorGroup(source=s, method=m, path=p, message=msg[:1500], count=c, last_at=at)
            for s, m, p, msg, c, at in group_rows
        ],
        slowest=[
            SlowItem(occurred_at=r.occurred_at, method=r.method, path=r.path,
                     duration_ms=r.duration_ms, detail=r.detail)
            for r in slowest_rows
        ],
        count_24h=sum(by_source.values()),
        by_source=by_source,
        recent=[
            ErrorItem(
                occurred_at=r.occurred_at,
                source=r.source,
                method=r.method,
                path=r.path,
                message=r.message[:300],
            )
            for r in rows
        ],
        slow_24h=SlowSummary(
            count=sum(r[2] for r in slow_rows),
            top=[
                SlowPath(method=m, path=p, count=c, max_ms=int(mx), avg_ms=int(round(float(av))))
                for m, p, c, mx, av in slow_rows[:5]
            ],
        ),
    )


class ClientErrorIn(BaseModel):
    kind: Literal["error", "unhandledrejection", "react"]
    message: str
    stack: str | None = None
    url: str | None = None
    version: str | None = None


_CLIENT_KIND = {"error": "JS", "unhandledrejection": "REJECT", "react": "REACT"}
_CLIENT_LIMIT = 30            # ошибок
_CLIENT_WINDOW = 600          # за 10 минут на пользователя
_client_hits: dict[int, list[float]] = {}
_client_lock = threading.Lock()


def _client_rate_ok(user_id: int) -> bool:
    now = time.monotonic()
    with _client_lock:
        hits = [t for t in _client_hits.get(user_id, []) if now - t < _CLIENT_WINDOW]
        if len(hits) >= _CLIENT_LIMIT:
            _client_hits[user_id] = hits
            return False
        hits.append(now)
        _client_hits[user_id] = hits
        return True


@router.post("/system/client-errors", status_code=204, response_class=Response)
def client_error(body: ClientErrorIn, user_id: int = Depends(get_user_id)):
    """Ошибка из браузера / PWA → журнал ошибок (source=frontend).

    Без этого ошибка на iPhone была видна только на самом iPhone. Ответ
    всегда 204: сверх лимита (зациклившаяся ошибка) записи просто
    отбрасываются — клиенту об этом знать незачем.
    """
    if _client_rate_ok(user_id):
        text = body.message.strip()[:1000] or "(пустое сообщение)"
        if body.stack:
            text += "\n" + body.stack.strip()[:2500]
        if body.version:
            text += f"\n[версия {body.version[:40]}]"
        error_journal.record_error(
            "frontend", _CLIENT_KIND[body.kind], (body.url or "?")[:255], text,
        )
    return Response(status_code=204)


# Отчёты CSP шлёт браузер сам, без входа — адрес публичный, поэтому лимит
# на IP и общий потолок, тело читается вручную и не больше 10 КБ.
_CSP_MAX_BODY = 10_000


@router.post(
    "/system/csp-report", status_code=204, response_class=Response,
    dependencies=[
        Depends(limit("csp", 60, 600, key=by_ip)),
        Depends(limit("csp_all", 300, 600, key=everyone)),
    ],
)
async def csp_report(request: Request):
    """Нарушение Content-Security-Policy → журнал ошибок (source=csp).

    Политика включена (frontend/next.config.ts): браузер блокирует всё, что
    не в списке, и сообщает сюда. Запись здесь — значит что-то на странице
    не загрузилось или не выполнилось.
    """
    import json

    raw = (await request.body())[:_CSP_MAX_BODY]
    try:
        data = json.loads(raw or b"{}")
    except ValueError:
        return Response(status_code=204)
    # report-uri: {"csp-report": {...}}; Reporting API: [{"body": {...}}]
    if isinstance(data, list):
        data = (data[0] or {}).get("body", {}) if data and isinstance(data[0], dict) else {}
    rep = data.get("csp-report", data) if isinstance(data, dict) else {}
    if not isinstance(rep, dict):
        return Response(status_code=204)

    def g(*keys: str) -> str:
        for k in keys:
            v = rep.get(k)
            if v:
                return str(v)
        return ""

    directive = g("effective-directive", "effectiveDirective", "violated-directive")
    blocked = g("blocked-uri", "blockedURL") or "inline"
    doc = g("document-uri", "documentURL")
    where = g("source-file", "sourceFile")
    line = g("line-number", "lineNumber")
    from urllib.parse import urlsplit
    path = urlsplit(doc).path or "?"
    msg = f"{directive or '?'} ← {blocked}"
    if where:
        msg += f" ({where}{':' + line if line else ''})"
    await run_in_threadpool(error_journal.record_error, "csp", "CSP", path[:255], msg)
    return Response(status_code=204)


# ── Доставка уведомлений ──────────────────────────────────────────────────────

class NotifyHealthOut(BaseModel):
    healthy: bool
    problem: str | None = None
    hint: str | None = None
    telegram_connected: bool
    channel_enabled: bool
    failures_24h: int
    last_error: str | None = None
    last_error_at: datetime | None = None


@router.get("/system/notifications", response_model=NotifyHealthOut)
def notifications_health(db: Session = Depends(get_db), user_id: int = Depends(get_user_id)):
    """Доходят ли уведомления. Для каждого пользователя свой ответ — у всех
    свой бот, и обрыв у одного не виден другому.

    Повод: заблокированный в Telegram бот месяцами ронял все уведомления, а
    приложение показывало, что всё нормально.
    """
    settings = (
        db.query(UserNotificationSettings)
        .filter(UserNotificationSettings.user_id == user_id)
        .first()
    )
    tg = db.query(TelegramSettings).filter(TelegramSettings.user_id == user_id).first()

    channel_enabled = bool((settings.channels_json or {}).get("telegram")) if settings else False
    connected = bool(tg and tg.bot_token and tg.chat_id)

    since = datetime.now(timezone.utc) - timedelta(hours=24)
    failures = (
        db.query(NotificationFailureModel)
        .filter(
            NotificationFailureModel.user_id == user_id,
            NotificationFailureModel.occurred_at >= since,
        )
        .order_by(NotificationFailureModel.occurred_at.desc())
        .all()
    )

    problem: str | None = None
    hint: str | None = None
    if settings is not None and not settings.enabled:
        problem = "Уведомления выключены полностью"
        hint = "Включить можно здесь же, в настройках уведомлений"
    elif not connected:
        problem = "Telegram не подключён"
        hint = "Настройки → Уведомления → подключить бота"
    elif not channel_enabled:
        # Ровно этот случай был у второго пользователя: бот подключён,
        # а канал выключен, поэтому не приходило вообще ничего.
        problem = "Бот подключён, но канал Telegram выключен"
        hint = "Включить переключатель Telegram в настройках уведомлений"
    elif failures:
        problem = f"Не доходят: {failures[0].error}"
        if "blocked" in failures[0].error.lower():
            hint = "Открой чат с ботом в Telegram и нажми «Разблокировать», затем /start"

    return NotifyHealthOut(
        healthy=problem is None,
        problem=problem,
        hint=hint,
        telegram_connected=connected,
        channel_enabled=channel_enabled,
        failures_24h=len(failures),
        last_error=failures[0].error if failures else None,
        last_error_at=failures[0].occurred_at if failures else None,
    )
