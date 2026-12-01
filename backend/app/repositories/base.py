"""Base repository utilities and pagination helpers."""

from math import ceil
from typing import Generic, Sequence, Tuple, Type, TypeVar

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Select

from app.schemas.common import PaginationMeta

ModelT = TypeVar("ModelT")


class BaseRepository(Generic[ModelT]):
    """Shared async SQLAlchemy CRUD and pagination helpers."""

    def __init__(self, db: AsyncSession, model: Type[ModelT]) -> None:
        self.db = db
        self.model = model

    async def get_by_id(self, record_id: int) -> ModelT | None:
        stmt = select(self.model).where(self.model.id == record_id)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def paginate(
        self,
        stmt: Select[Tuple[ModelT]],
        *,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[Sequence[ModelT], PaginationMeta]:
        page = max(1, page)
        page_size = min(max(1, page_size), 100)

        count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
        total = int((await self.db.execute(count_stmt)).scalar_one())

        paged_stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        items = (await self.db.execute(paged_stmt)).scalars().unique().all()

        total_pages = max(1, ceil(total / page_size)) if total > 0 else 1
        meta = PaginationMeta(
            page=page,
            page_size=page_size,
            total=total,
            total_pages=total_pages,
        )
        return items, meta

    def add(self, instance: ModelT) -> ModelT:
        self.db.add(instance)
        return instance

    async def flush(self) -> None:
        await self.db.flush()
