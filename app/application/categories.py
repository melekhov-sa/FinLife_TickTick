"""
Category use cases - business logic for category operations

Статьи (категории) для доходов и расходов
"""
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.infrastructure.eventlog.repository import EventLogRepository
from app.infrastructure.db.models import CategoryInfo, EventLog
from app.domain.category import (
    Category,
    DEBT_CATEGORY_FOR,
)
from app.readmodels.projectors.categories import CategoriesProjector


class EnsureDebtCategoriesUseCase:
    """Статья под операцию по долгу — создать, если её ещё нет.

    Платёж по долгу теперь можно завести прямо расходом или доходом, и
    этой операции нужна статья: иначе она уйдёт в «Прочие» и в бюджете
    возврат долга будет не отличить от неразобранного.

    Статьи обычные, не системные: их можно переименовать, скрыть и
    планировать, как любую другую строку. Создаём по первому
    использованию — у тех, кто долгами не пользуется, лишних строк в
    бюджете не появится.
    """

    def __init__(self, db: Session):
        self.db = db
        self.create_use_case = CreateCategoryUseCase(db)

    def execute(self, account_id: int, category_type: str,
                actor_user_id: int | None = None) -> int:
        """Вернуть id статьи для операции такого типа (создав при нужде)."""
        title = DEBT_CATEGORY_FOR.get(category_type)
        if title is None:
            raise CategoryValidationError(
                "Статья по долгу бывает только у дохода или расхода"
            )

        existing = self.db.query(CategoryInfo).filter(
            CategoryInfo.account_id == account_id,
            CategoryInfo.title == title,
            CategoryInfo.category_type == category_type,
        ).order_by(CategoryInfo.is_archived).first()   # живая важнее архивной
        if existing:
            return existing.category_id

        return self.create_use_case.execute(
            account_id=account_id,
            title=title,
            category_type=category_type,
            is_system=False,
            actor_user_id=actor_user_id,
        )


class CreateCategoryUseCase:
    """Use case: Создать новую категорию (статью)"""

    def __init__(self, db: Session):
        self.db = db
        self.event_repo = EventLogRepository(db)

    def execute(
        self,
        account_id: int,
        title: str,
        category_type: str,
        parent_id: int | None = None,
        is_system: bool = False,
        actor_user_id: int | None = None
    ) -> int:
        """
        Создать категорию

        Args:
            account_id: ID аккаунта
            title: Название категории
            category_type: INCOME или EXPENSE
            parent_id: ID родительской категории
            is_system: Системная категория (нельзя изменить/удалить)
            actor_user_id: Кто создаёт

        Returns:
            category_id: ID созданной категории
        """
        # Родитель — своя статья того же типа (как и при правке): иначе
        # подстатью можно было повесить под чужую статью.
        if parent_id is not None:
            parent = self.db.query(CategoryInfo).filter(
                CategoryInfo.category_id == parent_id,
                CategoryInfo.account_id == account_id,
                CategoryInfo.category_type == category_type,
            ).first()
            if not parent:
                raise CategoryValidationError(f"Родительская категория #{parent_id} не найдена")
            # Статьи — два уровня: статья и подстатья. Третий уровень не
            # показывали ни Статистика, ни список операций.
            if parent.parent_id is not None:
                raise CategoryValidationError("Подстатью нельзя вложить в подстатью")

        category_id = self._generate_category_id()

        event_payload = Category.create(
            account_id=account_id,
            category_id=category_id,
            title=title,
            category_type=category_type,
            parent_id=parent_id,
            is_system=is_system
        )

        self.event_repo.append_event(
            account_id=account_id,
            event_type="category_created",
            payload=event_payload,
            actor_user_id=actor_user_id,
            idempotency_key=f"category-create-{account_id}-{category_id}"
        )

        self._run_projectors(account_id)

        return category_id

    def _generate_category_id(self) -> int:
        """Генерировать ID из event_log (source of truth)"""
        max_id_from_events = (
            self.db.query(
                func.max(
                    func.cast(EventLog.payload_json['category_id'], CategoryInfo.category_id.type)
                )
            )
            .filter(EventLog.event_type == 'category_created')
            .scalar() or 0
        )
        return max_id_from_events + 1

    def _run_projectors(self, account_id: int):
        projector = CategoriesProjector(self.db)
        projector.run(account_id, event_types=["category_created"])


class CategoryValidationError(ValueError):
    """Ошибка валидации категории"""
    pass


class UpdateCategoryUseCase:
    """Use case: Обновить категорию (переименовать, сменить parent)"""

    def __init__(self, db: Session):
        self.db = db
        self.event_repo = EventLogRepository(db)

    def execute(
        self,
        category_id: int,
        account_id: int,
        title: str | None = None,
        parent_id: int | None = ...,  # sentinel: ... means "not provided"
        actor_user_id: int | None = None
    ) -> None:
        category = self.db.query(CategoryInfo).filter(
            CategoryInfo.category_id == category_id,
            CategoryInfo.account_id == account_id
        ).first()

        if not category:
            raise CategoryValidationError(f"Категория #{category_id} не найдена")

        if category.is_system:
            raise CategoryValidationError("Нельзя редактировать системную категорию")

        if category.is_archived:
            raise CategoryValidationError("Нельзя редактировать архивированную категорию")

        changes = {}

        if title is not None:
            title = title.strip()
            if not title:
                raise CategoryValidationError("Название категории не может быть пустым")
            changes["title"] = title

        if parent_id is not ...:
            # Validate parent_id if set
            if parent_id is not None:
                parent = self.db.query(CategoryInfo).filter(
                    CategoryInfo.category_id == parent_id,
                    CategoryInfo.account_id == account_id,
                    CategoryInfo.category_type == category.category_type
                ).first()
                if not parent:
                    raise CategoryValidationError(f"Родительская категория #{parent_id} не найдена")
                if parent.category_id == category_id:
                    raise CategoryValidationError("Категория не может быть своим родителем")
                # Два уровня: родитель — статья верхнего уровня, а у самой
                # статьи не должно быть подстатей (иначе они уйдут на третий).
                if parent.parent_id is not None:
                    raise CategoryValidationError("Подстатью нельзя вложить в подстатью")
                has_children = self.db.query(CategoryInfo).filter(
                    CategoryInfo.account_id == account_id,
                    CategoryInfo.parent_id == category_id,
                ).first()
                if has_children:
                    raise CategoryValidationError(
                        "У статьи есть подстатьи — её нельзя сделать подстатьёй"
                    )
            changes["parent_id"] = parent_id

        if not changes:
            return  # Нечего менять

        event_payload = Category.update(category_id, **changes)

        self.event_repo.append_event(
            account_id=account_id,
            event_type="category_updated",
            payload=event_payload,
            actor_user_id=actor_user_id
        )


        projector = CategoriesProjector(self.db)
        projector.run(account_id, event_types=["category_updated"])


class ArchiveCategoryUseCase:
    """Use case: Архивировать категорию"""

    def __init__(self, db: Session):
        self.db = db
        self.event_repo = EventLogRepository(db)

    def execute(
        self,
        category_id: int,
        account_id: int,
        actor_user_id: int | None = None
    ) -> None:
        """Архивировать категорию"""
        category = self.db.query(CategoryInfo).filter(
            CategoryInfo.category_id == category_id,
            CategoryInfo.account_id == account_id
        ).first()

        if not category:
            raise CategoryValidationError(f"Категория #{category_id} не найдена")

        if category.is_system:
            raise CategoryValidationError("Нельзя архивировать системную категорию")

        if category.is_archived:
            raise CategoryValidationError("Категория уже архивирована")

        event_payload = Category.archive(category_id)

        self.event_repo.append_event(
            account_id=account_id,
            event_type="category_archived",
            payload=event_payload,
            actor_user_id=actor_user_id,
            idempotency_key=f"category-archive-{account_id}-{category_id}"
        )

        self._run_projectors(account_id)

    def _run_projectors(self, account_id: int):
        projector = CategoriesProjector(self.db)
        projector.run(account_id, event_types=["category_archived"])


class UnarchiveCategoryUseCase:
    """Use case: Восстановить категорию из архива"""

    def __init__(self, db: Session):
        self.db = db
        self.event_repo = EventLogRepository(db)

    def execute(
        self,
        category_id: int,
        account_id: int,
        actor_user_id: int | None = None
    ) -> None:
        """Восстановить категорию из архива"""
        category = self.db.query(CategoryInfo).filter(
            CategoryInfo.category_id == category_id,
            CategoryInfo.account_id == account_id
        ).first()

        if not category:
            raise CategoryValidationError(f"Категория #{category_id} не найдена")

        if category.is_system:
            raise CategoryValidationError("Системная категория не может быть в архиве")

        if not category.is_archived:
            raise CategoryValidationError("Категория не архивирована")

        event_payload = Category.unarchive(category_id)

        self.event_repo.append_event(
            account_id=account_id,
            event_type="category_unarchived",
            payload=event_payload,
            actor_user_id=actor_user_id,
            idempotency_key=f"category-unarchive-{account_id}-{category_id}"
        )

        self._run_projectors(account_id)

    def _run_projectors(self, account_id: int):
        projector = CategoriesProjector(self.db)
        projector.run(account_id, event_types=["category_unarchived"])


