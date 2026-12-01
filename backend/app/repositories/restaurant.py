"""Repositories for Restaurant, Menu, POS Orders, and Kitchen Display System."""

from typing import Optional, Sequence, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.pos import KitchenTicket, KitchenTicketItem, Order, OrderItem
from app.models.restaurant import (
    MenuItem,
    RestaurantArea,
    RestaurantOutlet,
    RestaurantTable,
    TableReservation,
)
from app.repositories.base import BaseRepository
from app.schemas.common import PaginationMeta


class OutletRepository(BaseRepository[RestaurantOutlet]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, RestaurantOutlet)

    async def list_outlets(self, property_id: int) -> Sequence[RestaurantOutlet]:
        stmt = (
            select(RestaurantOutlet)
            .where(
                RestaurantOutlet.property_id == property_id, RestaurantOutlet.deleted_at.is_(None)
            )
            .order_by(RestaurantOutlet.id.asc())
        )
        return (await self.db.execute(stmt)).scalars().all()


class TableRepository(BaseRepository[RestaurantTable]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, RestaurantTable)

    async def list_tables(
        self, *, outlet_id: int, area_id: Optional[int] = None
    ) -> Sequence[RestaurantTable]:
        stmt = (
            select(RestaurantTable)
            .join(RestaurantArea, RestaurantTable.area_id == RestaurantArea.id)
            .where(RestaurantTable.outlet_id == outlet_id, RestaurantTable.is_active.is_(True))
            .order_by(RestaurantArea.sort_order.asc(), RestaurantTable.table_number.asc())
        )
        if area_id is not None:
            stmt = stmt.where(RestaurantTable.area_id == area_id)
        return (await self.db.execute(stmt)).scalars().all()

    async def lock_table(self, table_id: int) -> Optional[RestaurantTable]:
        stmt = select(RestaurantTable).where(RestaurantTable.id == table_id).with_for_update()
        return (await self.db.execute(stmt)).scalar_one_or_none()


class OrderRepository(BaseRepository[Order]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, Order)

    async def get_detail(self, order_id: int, *, lock: bool = False) -> Optional[Order]:
        stmt = (
            select(Order)
            .options(
                selectinload(Order.items).selectinload(OrderItem.modifiers),
                selectinload(Order.tickets),
            )
            .where(Order.id == order_id)
        )
        if lock:
            stmt = stmt.with_for_update()
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def list_orders(
        self,
        *,
        outlet_id: int,
        status: Optional[str] = None,
        order_type: Optional[str] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[Sequence[Order], PaginationMeta]:
        stmt = (
            select(Order)
            .options(selectinload(Order.items).selectinload(OrderItem.modifiers))
            .where(Order.outlet_id == outlet_id)
            .order_by(Order.created_at.desc(), Order.id.desc())
        )
        if status:
            stmt = stmt.where(Order.status == status)
        if order_type:
            stmt = stmt.where(Order.order_type == order_type)
        return await self.paginate(stmt, page=page, page_size=page_size)


class KitchenTicketRepository(BaseRepository[KitchenTicket]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, KitchenTicket)

    async def get_detail(self, ticket_id: int, *, lock: bool = False) -> Optional[KitchenTicket]:
        stmt = (
            select(KitchenTicket)
            .options(
                selectinload(KitchenTicket.items)
                .selectinload(KitchenTicketItem.order_item)
                .selectinload(OrderItem.modifiers)
            )
            .where(KitchenTicket.id == ticket_id)
        )
        if lock:
            stmt = stmt.with_for_update()
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def list_tickets(
        self,
        *,
        outlet_id: int,
        station_id: Optional[int] = None,
        status: Optional[str] = None,
        include_completed: bool = False,
    ) -> Sequence[KitchenTicket]:
        stmt = (
            select(KitchenTicket)
            .options(
                selectinload(KitchenTicket.items)
                .selectinload(KitchenTicketItem.order_item)
                .selectinload(OrderItem.modifiers)
            )
            .where(KitchenTicket.outlet_id == outlet_id)
            .order_by(KitchenTicket.created_at.asc(), KitchenTicket.id.asc())
        )
        if station_id is not None:
            stmt = stmt.where(KitchenTicket.kitchen_station_id == station_id)
        if status:
            stmt = stmt.where(KitchenTicket.status == status)
        elif not include_completed:
            stmt = stmt.where(
                KitchenTicket.status.in_(["PENDING", "ACCEPTED", "PREPARING", "READY"])
            )
        return (await self.db.execute(stmt)).scalars().unique().all()


async def list_menu_items_for_outlet(
    db: AsyncSession,
    *,
    outlet_id: int,
    category_id: Optional[int] = None,
    available_only: bool = False,
) -> Sequence[MenuItem]:
    stmt = (
        select(MenuItem)
        .options(selectinload(MenuItem.variants))
        .where(MenuItem.outlet_id == outlet_id, MenuItem.deleted_at.is_(None))
        .order_by(MenuItem.name.asc())
    )
    if category_id is not None:
        stmt = stmt.where(MenuItem.category_id == category_id)
    if available_only:
        stmt = stmt.where(MenuItem.is_available.is_(True), MenuItem.is_active.is_(True))
    return (await db.execute(stmt)).scalars().unique().all()


async def list_table_reservations_for_outlet(
    db: AsyncSession, *, outlet_id: int, reservation_date=None
) -> Sequence[TableReservation]:
    stmt = (
        select(TableReservation)
        .where(TableReservation.outlet_id == outlet_id)
        .order_by(TableReservation.reservation_date.asc(), TableReservation.start_time.asc())
    )
    if reservation_date is not None:
        stmt = stmt.where(TableReservation.reservation_date == reservation_date)
    return (await db.execute(stmt)).scalars().all()
