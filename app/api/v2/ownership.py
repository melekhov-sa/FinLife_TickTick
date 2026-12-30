"""Ссылки из запроса — только на свои записи.

Пользователей несколько (владелец и ~10 доверенных), у каждого свои
категории дел и статьи бюджета. Если сервер принимает id из запроса как есть,
можно подставить чужой: запись сохранится с чужой категорией, а экран, который
ищет категорию по id, покажет её название и эмодзи. Поэтому каждый id,
указывающий на запись пользователя, проверяется здесь: чужой или
несуществующий — 400, пусто (None или 0) — можно.
"""
from collections.abc import Iterable

from sqlalchemy.orm import Session

from app.api.v2.parsing import bad_input
from app.infrastructure.db.models import CategoryInfo, SharedList, WalletBalance, WorkCategory, YearGoalModel


def own_work_category(db: Session, account_id: int, category_id: int | None) -> None:
    """Категория дел (задачи, события, привычки) — своя или пусто."""
    if not category_id:  # None или 0 — «без категории»
        return
    exists = db.query(WorkCategory.category_id).filter(
        WorkCategory.category_id == category_id,
        WorkCategory.account_id == account_id,
    ).first()
    if not exists:
        raise bad_input("Категория не найдена")


def own_fin_category(db: Session, account_id: int, category_id: int | None) -> None:
    """Статья бюджета (операции, плановые, подписки) — своя или пусто."""
    if not category_id:  # None или 0 — «без категории»
        return
    exists = db.query(CategoryInfo.category_id).filter(
        CategoryInfo.category_id == category_id,
        CategoryInfo.account_id == account_id,
    ).first()
    if not exists:
        raise bad_input("Статья не найдена")


def own_fin_categories(db: Session, account_id: int, category_ids: Iterable[int]) -> None:
    """Несколько статей сразу — одним запросом."""
    ids = {i for i in category_ids if i}
    if not ids:
        return
    found = {
        r[0] for r in db.query(CategoryInfo.category_id).filter(
            CategoryInfo.category_id.in_(ids),
            CategoryInfo.account_id == account_id,
        ).all()
    }
    if found != ids:
        raise bad_input("Статья не найдена")


def own_list(db: Session, account_id: int, list_id: int | None) -> None:
    """Список (поездка и т.п.), к которому привязывают задачу или операцию."""
    if not list_id:
        return
    exists = db.query(SharedList.id).filter(
        SharedList.id == list_id,
        SharedList.account_id == account_id,
    ).first()
    if not exists:
        raise bad_input("Список не найден")


def own_wallets(db: Session, account_id: int, wallet_ids: Iterable[int | None]) -> None:
    """Кошельки из запроса — все свои (пустые пропускаем)."""
    ids = {i for i in wallet_ids if i}
    if not ids:
        return
    found = {
        r[0] for r in db.query(WalletBalance.wallet_id).filter(
            WalletBalance.wallet_id.in_(ids),
            WalletBalance.account_id == account_id,
        ).all()
    }
    if found != ids:
        raise bad_input("Кошелёк не найден")


def own_year_goal(db: Session, account_id: int, goal_id: int | None) -> None:
    """Цель года для задачи — своя цель-«задачи» или пусто."""
    if not goal_id:
        return
    exists = db.query(YearGoalModel.id).filter(
        YearGoalModel.id == goal_id,
        YearGoalModel.account_id == account_id,
        YearGoalModel.kind == "tasks",
    ).first()
    if not exists:
        raise bad_input("Цель года не найдена")
