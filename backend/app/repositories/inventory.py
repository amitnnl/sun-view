"""Repositories for Inventory, Stock Balances, Movements, Suppliers, POs, and Recipes."""

from typing import Optional, Sequence, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.inventory import (
    InventoryCategory,
    InventoryItem,
    PurchaseOrder,
    Recipe,
    StockBalance,
    StockMovement,
    Supplier,
)
from app.repositories.base import BaseRepository
from app.schemas.common import PaginationMeta


class InventoryItemRepository(BaseRepository[InventoryItem]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, InventoryItem)

    async def list_items(
        self, *, organization_id: int, category_id: Optional[int] = None
    ) -> Sequence[InventoryItem]:
        stmt = (
            select(InventoryItem)
            .where(
                InventoryItem.organization_id == organization_id,
                InventoryItem.deleted_at.is_(None),
            )
            .order_by(InventoryItem.name.asc())
        )
        if category_id is not None:
            stmt = stmt.where(InventoryItem.category_id == category_id)
        return (await self.db.execute(stmt)).scalars().all()


class PurchaseOrderRepository(BaseRepository[PurchaseOrder]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, PurchaseOrder)

    async def get_detail(self, po_id: int, *, lock: bool = False) -> Optional[PurchaseOrder]:
        stmt = (
            select(PurchaseOrder)
            .options(selectinload(PurchaseOrder.items))
            .where(PurchaseOrder.id == po_id)
        )
        if lock:
            stmt = stmt.with_for_update()
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def list_pos(self, *, property_id: int) -> Sequence[PurchaseOrder]:
        stmt = (
            select(PurchaseOrder)
            .options(selectinload(PurchaseOrder.items))
            .where(PurchaseOrder.property_id == property_id)
            .order_by(PurchaseOrder.order_date.desc(), PurchaseOrder.id.desc())
        )
        return (await self.db.execute(stmt)).scalars().unique().all()


class StockMovementRepository(BaseRepository[StockMovement]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, StockMovement)

    async def list_movements(
        self,
        *,
        property_id: int,
        branch_id: Optional[int] = None,
        inventory_item_id: Optional[int] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[Sequence[StockMovement], PaginationMeta]:
        stmt = (
            select(StockMovement)
            .where(StockMovement.property_id == property_id)
            .order_by(StockMovement.created_at.desc(), StockMovement.id.desc())
        )
        if branch_id is not None:
            stmt = stmt.where(StockMovement.branch_id == branch_id)
        if inventory_item_id is not None:
            stmt = stmt.where(StockMovement.inventory_item_id == inventory_item_id)
        return await self.paginate(stmt, page=page, page_size=page_size)


async def list_inventory_categories(
    db: AsyncSession, organization_id: int
) -> Sequence[InventoryCategory]:
    stmt = (
        select(InventoryCategory)
        .where(InventoryCategory.organization_id == organization_id)
        .order_by(InventoryCategory.name.asc())
    )
    return (await db.execute(stmt)).scalars().all()


async def list_suppliers(db: AsyncSession, organization_id: int) -> Sequence[Supplier]:
    stmt = (
        select(Supplier)
        .where(Supplier.organization_id == organization_id, Supplier.deleted_at.is_(None))
        .order_by(Supplier.name.asc())
    )
    return (await db.execute(stmt)).scalars().all()


async def list_recipes_for_outlet(db: AsyncSession, outlet_id: int) -> Sequence[Recipe]:
    stmt = (
        select(Recipe)
        .options(selectinload(Recipe.items))
        .where(Recipe.outlet_id == outlet_id, Recipe.is_active.is_(True))
        .order_by(Recipe.id.desc())
    )
    return (await db.execute(stmt)).scalars().unique().all()


async def get_or_lock_stock_balance(
    db: AsyncSession, *, property_id: int, branch_id: int, inventory_item_id: int
) -> StockBalance:
    stmt = (
        select(StockBalance)
        .where(
            StockBalance.branch_id == branch_id,
            StockBalance.inventory_item_id == inventory_item_id,
        )
        .with_for_update()
    )
    bal = (await db.execute(stmt)).scalar_one_or_none()
    if bal is None:
        bal = StockBalance(
            property_id=property_id,
            branch_id=branch_id,
            inventory_item_id=inventory_item_id,
        )
        db.add(bal)
        await db.flush()
    return bal
