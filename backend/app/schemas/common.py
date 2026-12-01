"""Common Pydantic response envelopes and pagination schemas."""

from typing import Generic, List, Optional, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class OrmSchema(BaseModel):
    """Base schema supporting SQLAlchemy ORM attribute extraction."""

    model_config = ConfigDict(from_attributes=True)


class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int


class SuccessResponse(BaseModel, Generic[T]):
    success: bool = True
    data: T
    meta: Optional[PaginationMeta] = None


class MessageResponse(BaseModel):
    message: str


class PaginatedList(BaseModel, Generic[T]):
    items: List[T]
    meta: PaginationMeta
