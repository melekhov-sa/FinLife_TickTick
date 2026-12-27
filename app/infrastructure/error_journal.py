"""Журнал ошибок и медленных запросов — то, что видно в Настройках.

Источники ошибок (колонка error_events.source):
- backend  — необработанное исключение в обработчике запроса (middleware);
- frontend — ошибка в браузере / PWA на iPhone (POST /api/v2/system/client-errors);
- job      — сбой фоновой задачи планировщика (logging-обработчик JournalHandler).

Раньше всё, кроме первого, уходило в stdout (docker logs), куда никто не
смотрит, или не уходило никуда — ошибки на iPhone не видел никто.

Запись «глухая»: сбой самой записи (например, недоступна база) глушится —
журнал не имеет права превратить одну ошибку в две. Одинаковые ошибки
подряд не дублируются: задача, падающая каждые 2 минуты, иначе забила бы
журнал за сутки 720 строками.
"""
from __future__ import annotations

import logging
import queue
import threading
import time
from typing import Callable

logger = logging.getLogger(__name__)

DEDUPE_SECONDS = 600          # одинаковая ошибка — не чаще раза в 10 минут
ALERT_EVERY_SECONDS = 86400   # оповещение о сбое задачи — раз в сутки на задачу
SLOW_REQUEST_MS = 500         # порог «медленного» запроса
SLOW_PER_HOUR_MAX = 300       # предохранитель: не больше стольких записей в час

_lock = threading.Lock()
_recent: dict[tuple, float] = {}
_alerted: dict[str, float] = {}
_slow_window: list[float] = []
_local = threading.local()    # защита от рекурсии: запись → лог → запись


def route_template(scope: dict) -> str:
    """Шаблон маршрута запроса: /api/v2/share/{slug}, а не /api/v2/share/abc.

    FastAPI кладёт в scope["route"] маршрут с путём относительно его
    роутера («/share/{slug}» — без префикса /api/v2, с версии 0.16x
    роутеры вложенные). Префикс восстанавливаем из самого адреса: отрезаем
    от него столько сегментов, сколько их в относительном шаблоне. С
    плоскими маршрутами (старый FastAPI) получается тот же результат.
    """
    url = scope.get("path", "") or ""
    rel = getattr(scope.get("route"), "path", None)
    if not rel:
        return url  # маршрут не найден (404) или пустой путь роутера
    n = rel.rstrip("/").count("/")
    parts = url.rstrip("/").split("/")
    prefix = "/".join(parts[: len(parts) - n]) if n else url.rstrip("/")
    return prefix + rel


def _reset_for_tests() -> None:
    drain()
    with _lock:
        _recent.clear()
        _alerted.clear()
        _slow_window.clear()


# ── запись из запроса — в фоне ────────────────────────────────────────────
# Журнал пишется своим соединением с базой, а запрос держит своё, пока ответ
# не отправлен (зависимость get_db закрывается после ответа). Если middleware
# ждёт запись, у запроса два соединения сразу — и пачка запросов при открытии
# приложения (~20 разом) выбирала весь пул: 15 запросов держали по соединению
# и ждали шестнадцатое 30 с, остальные падали с «QueuePool limit … timed out»
# (27.12). Поэтому middleware только ставит запись в очередь, а пишет один
# фоновый поток — по очереди, одним соединением и уже не за счёт запросов.

_QUEUE_MAX = 1000
_queue: queue.Queue[Callable[[], object]] = queue.Queue(maxsize=_QUEUE_MAX)
_worker: threading.Thread | None = None
_worker_lock = threading.Lock()


def submit(job: Callable[[], object]) -> None:
    """Выполнить запись в журнал в фоновом потоке, не дожидаясь её."""
    global _worker
    with _worker_lock:
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_work, name="error-journal", daemon=True)
            _worker.start()
    try:
        _queue.put_nowait(job)
    except queue.Full:  # база недоступна, а ошибки сыплются — лишнее теряем
        logger.warning("журнал: очередь записи переполнена, запись пропущена")


def _work() -> None:
    while True:
        job = _queue.get()
        try:
            job()
        except Exception:  # noqa: BLE001 — сбой записи не роняет поток
            logger.warning("журнал: запись не удалась", exc_info=True)
        finally:
            _queue.task_done()


def drain() -> None:
    """Дождаться, пока очередь записи опустеет (тесты)."""
    _queue.join()


def _seen_recently(store: dict, key, window: float) -> bool:
    now = time.monotonic()
    with _lock:
        last = store.get(key)
        if last is not None and now - last < window:
            return True
        store[key] = now
        if len(store) > 500:  # не копим ключи бесконечно
            for k in [k for k, t in store.items() if now - t >= window]:
                del store[k]
        return False


def _default_session_factory():
    from app.infrastructure.db.session import get_session_factory
    return get_session_factory()


def record_error(
    source: str,
    method: str,
    path: str,
    message: str,
    *,
    session_factory: Callable | None = None,
) -> bool:
    """Записать ошибку. True — записана; False — дубль или сбой записи."""
    if getattr(_local, "busy", False):
        return False
    if _seen_recently(_recent, (source, method, path, message[:300]), DEDUPE_SECONDS):
        return False
    _local.busy = True
    try:
        from app.infrastructure.db.models import ErrorEventModel

        factory = session_factory or _default_session_factory()
        with factory() as db:
            db.add(ErrorEventModel(
                source=source[:20],
                method=method[:10],
                path=path[:255],
                message=message[:4000],
            ))
            db.commit()
        return True
    except Exception:  # noqa: BLE001 — намеренно глухо
        logger.warning("не удалось записать ошибку в журнал", exc_info=False)
        return False
    finally:
        _local.busy = False


def record_slow_request(
    method: str,
    path: str,
    duration_ms: int,
    status: int,
    *,
    detail: str | None = None,
    session_factory: Callable | None = None,
) -> bool:
    """Записать медленный запрос (вызывать только для > SLOW_REQUEST_MS).

    detail — разбивка времени (request_stats.describe).
    """
    now = time.monotonic()
    with _lock:
        _slow_window[:] = [t for t in _slow_window if now - t < 3600]
        if len(_slow_window) >= SLOW_PER_HOUR_MAX:
            return False
        _slow_window.append(now)
    try:
        from app.infrastructure.db.models import SlowRequestModel

        factory = session_factory or _default_session_factory()
        with factory() as db:
            db.add(SlowRequestModel(
                method=method[:10],
                path=path[:255],
                duration_ms=int(duration_ms),
                status=int(status),
                detail=detail[:200] if detail else None,
            ))
            db.commit()
        return True
    except Exception:  # noqa: BLE001
        logger.warning("не удалось записать медленный запрос", exc_info=False)
        return False


def alert_admins(title: str, text: str, *, session_factory: Callable | None = None) -> None:
    """Короткое сообщение администраторам в Telegram (если бот подключён)."""
    try:
        from app.infrastructure.db.models import User
        from app.infrastructure.telegram import send_tg

        factory = session_factory or _default_session_factory()
        with factory() as db:
            admin_ids = [u.id for u in db.query(User).filter(User.is_admin.is_(True)).all()]
            for uid in admin_ids:
                send_tg(db, uid, f"⚠️ <b>{title}</b>\n{text}", kind="system_alert")
    except Exception:  # noqa: BLE001
        logger.warning("не удалось отправить оповещение администратору", exc_info=False)


class JournalHandler(logging.Handler):
    """ERROR-записи логгера → журнал (source=job) + оповещение раз в сутки.

    Все задачи планировщика и так ловят свои исключения и пишут
    logger.exception(...) — обработчик подхватывает это, не переписывая задачи.
    """

    def __init__(self, source: str = "job", *, session_factory: Callable | None = None,
                 alert: Callable[[str, str], None] | None = None) -> None:
        super().__init__(level=logging.ERROR)
        self.source = source
        self.session_factory = session_factory
        self.alert = alert if alert is not None else (
            lambda title, text: alert_admins(title, text, session_factory=self.session_factory)
        )

    def emit(self, record: logging.LogRecord) -> None:
        try:
            text = record.getMessage()
            exc = record.exc_info[1] if record.exc_info else None
            if exc is not None:
                text = f"{text}: {type(exc).__name__}: {exc}"
            name = (record.funcName or record.name).removeprefix("_run_")
            written = record_error(self.source, "JOB", name, text,
                                   session_factory=self.session_factory)
            if written and not _seen_recently(_alerted, name, ALERT_EVERY_SECONDS):
                self.alert("Сбой фоновой задачи", f"{name}: {text[:300]}")
        except Exception:  # noqa: BLE001 — обработчик лога не роняет задачу
            pass
