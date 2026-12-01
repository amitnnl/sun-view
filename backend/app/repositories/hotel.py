"""Repositories for Hotel PMS and Housekeeping domains."""

from datetime import date
from decimal import Decimal
from typing import List, Optional, Sequence, Tuple

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.hotel import (
    Amenity,
    Guest,
    GuestDocument,
    GuestFolio,
    RatePlan,
    Reservation,
    ReservationRoom,
    Room,
    RoomAmenity,
    RoomNightAllocation,
    RoomType,
    SeasonalRate,
)
from app.models.housekeeping import HousekeepingTask, MaintenanceRequest
from app.repositories.base import BaseRepository
from app.schemas.common import PaginationMeta


class RoomRepository(BaseRepository[Room]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, Room)

    async def list_rooms(
        self,
        *,
        property_id: int,
        floor: Optional[str] = None,
        category: Optional[str] = None,
        status: Optional[str] = None,
        min_price: Optional[Decimal] = None,
        max_price: Optional[Decimal] = None,
        search: Optional[str] = None,
    ) -> Sequence[Room]:
        stmt = (
            select(Room)
            .join(RoomType, Room.room_type_id == RoomType.id)
            .options(
                selectinload(Room.room_type),
                selectinload(Room.room_amenities).selectinload(RoomAmenity.amenity),
            )
            .where(Room.property_id == property_id, Room.deleted_at.is_(None))
            .order_by(Room.floor.asc(), Room.room_number.asc())
        )
        if floor:
            stmt = stmt.where(Room.floor == floor)
        if category:
            stmt = stmt.where(RoomType.category == category)
        if status:
            stmt = stmt.where(Room.status == status)
        if search:
            like = f"%{search.strip()}%"
            stmt = stmt.where(or_(Room.room_number.ilike(like), RoomType.name.ilike(like)))
        if min_price is not None:
            stmt = stmt.where(
                or_(
                    and_(
                        Room.base_price_override.is_not(None), Room.base_price_override >= min_price
                    ),
                    and_(Room.base_price_override.is_(None), RoomType.base_price >= min_price),
                )
            )
        if max_price is not None:
            stmt = stmt.where(
                or_(
                    and_(
                        Room.base_price_override.is_not(None), Room.base_price_override <= max_price
                    ),
                    and_(Room.base_price_override.is_(None), RoomType.base_price <= max_price),
                )
            )
        return (await self.db.execute(stmt)).scalars().unique().all()

    async def get_room_detail(self, room_id: int) -> Optional[Room]:
        stmt = (
            select(Room)
            .options(
                selectinload(Room.room_type),
                selectinload(Room.room_amenities).selectinload(RoomAmenity.amenity),
            )
            .where(Room.id == room_id, Room.deleted_at.is_(None))
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def lock_rooms_for_update(self, room_ids: List[int]) -> Sequence[Room]:
        if not room_ids:
            return []
        stmt = (
            select(Room)
            .where(Room.id.in_(sorted(set(room_ids))), Room.deleted_at.is_(None))
            .order_by(Room.id.asc())
            .with_for_update()
        )
        return (await self.db.execute(stmt)).scalars().all()


class GuestRepository(BaseRepository[Guest]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, Guest)

    async def list_guests(
        self,
        *,
        organization_id: int,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[Sequence[Guest], PaginationMeta]:
        stmt = (
            select(Guest)
            .where(Guest.organization_id == organization_id, Guest.deleted_at.is_(None))
            .order_by(Guest.created_at.desc(), Guest.id.desc())
        )
        if search:
            like = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Guest.full_name.ilike(like),
                    Guest.mobile_number.ilike(like),
                    Guest.email.ilike(like),
                    Guest.guest_code.ilike(like),
                )
            )
        return await self.paginate(stmt, page=page, page_size=page_size)

    async def get_guest(self, guest_id: int, organization_id: int) -> Optional[Guest]:
        stmt = (
            select(Guest)
            .options(selectinload(Guest.documents))
            .where(
                Guest.id == guest_id,
                Guest.organization_id == organization_id,
                Guest.deleted_at.is_(None),
            )
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_documents(self, guest_id: int) -> Sequence[GuestDocument]:
        stmt = (
            select(GuestDocument)
            .where(GuestDocument.guest_id == guest_id, GuestDocument.deleted_at.is_(None))
            .order_by(GuestDocument.created_at.desc())
        )
        return (await self.db.execute(stmt)).scalars().all()


class ReservationRepository(BaseRepository[Reservation]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, Reservation)

    async def get_detail(self, reservation_id: int) -> Optional[Reservation]:
        stmt = (
            select(Reservation)
            .options(
                selectinload(Reservation.rooms).selectinload(ReservationRoom.room_type),
                selectinload(Reservation.rooms).selectinload(ReservationRoom.room),
                selectinload(Reservation.guests),
                selectinload(Reservation.primary_guest),
                selectinload(Reservation.folio),
            )
            .where(Reservation.id == reservation_id)
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def list_reservations(
        self,
        *,
        property_id: int,
        status: Optional[str] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[Sequence[Reservation], PaginationMeta]:
        stmt = (
            select(Reservation)
            .options(selectinload(Reservation.rooms))
            .where(Reservation.property_id == property_id)
            .order_by(Reservation.check_in_date.asc(), Reservation.id.desc())
        )
        if status:
            stmt = stmt.where(Reservation.status == status)
        if date_from:
            stmt = stmt.where(Reservation.check_out_date > date_from)
        if date_to:
            stmt = stmt.where(Reservation.check_in_date < date_to)
        if search:
            like = f"%{search.strip()}%"
            stmt = stmt.where(Reservation.booking_ref.ilike(like))
        return await self.paginate(stmt, page=page, page_size=page_size)

    async def find_allocated_room_ids(
        self,
        *,
        property_id: int,
        check_in: date,
        check_out: date,
        exclude_reservation_id: Optional[int] = None,
    ) -> set[int]:
        stmt = select(RoomNightAllocation.room_id).where(
            RoomNightAllocation.property_id == property_id,
            RoomNightAllocation.stay_date >= check_in,
            RoomNightAllocation.stay_date < check_out,
        )
        if exclude_reservation_id is not None:
            stmt = stmt.join(
                ReservationRoom,
                RoomNightAllocation.reservation_room_id == ReservationRoom.id,
            ).where(ReservationRoom.reservation_id != exclude_reservation_id)
        rows = (await self.db.execute(stmt)).scalars().all()
        return set(rows)


class FolioRepository(BaseRepository[GuestFolio]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, GuestFolio)

    async def get_detail(self, folio_id: int, *, lock: bool = False) -> Optional[GuestFolio]:
        stmt = (
            select(GuestFolio)
            .options(selectinload(GuestFolio.transactions))
            .where(GuestFolio.id == folio_id)
        )
        if lock:
            stmt = stmt.with_for_update()
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_by_reservation(
        self, reservation_id: int, *, lock: bool = False
    ) -> Optional[GuestFolio]:
        stmt = (
            select(GuestFolio)
            .options(selectinload(GuestFolio.transactions))
            .where(GuestFolio.reservation_id == reservation_id)
        )
        if lock:
            stmt = stmt.with_for_update()
        return (await self.db.execute(stmt)).scalar_one_or_none()


class HousekeepingRepository(BaseRepository[HousekeepingTask]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, HousekeepingTask)

    async def list_tasks(
        self,
        *,
        property_id: int,
        status: Optional[str] = None,
        assigned_to: Optional[int] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[Sequence[HousekeepingTask], PaginationMeta]:
        stmt = (
            select(HousekeepingTask)
            .where(HousekeepingTask.property_id == property_id)
            .order_by(HousekeepingTask.created_at.desc(), HousekeepingTask.id.desc())
        )
        if status:
            stmt = stmt.where(HousekeepingTask.status == status)
        if assigned_to is not None:
            stmt = stmt.where(HousekeepingTask.assigned_to == assigned_to)
        return await self.paginate(stmt, page=page, page_size=page_size)

    async def list_maintenance(
        self,
        *,
        property_id: int,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[Sequence[MaintenanceRequest], PaginationMeta]:
        stmt = (
            select(MaintenanceRequest)
            .where(MaintenanceRequest.property_id == property_id)
            .order_by(MaintenanceRequest.created_at.desc(), MaintenanceRequest.id.desc())
        )
        if status:
            stmt = stmt.where(MaintenanceRequest.status == status)
        count_stmt = select(MaintenanceRequest.id).where(
            MaintenanceRequest.property_id == property_id
        )
        _ = count_stmt
        repo = BaseRepository(self.db, MaintenanceRequest)
        return await repo.paginate(stmt, page=page, page_size=page_size)


async def list_amenities_for_org(db: AsyncSession, organization_id: int) -> Sequence[Amenity]:
    stmt = (
        select(Amenity)
        .where(Amenity.organization_id == organization_id)
        .order_by(Amenity.name.asc())
    )
    return (await db.execute(stmt)).scalars().all()


async def list_rate_plans(
    db: AsyncSession, property_id: int, room_type_id: Optional[int] = None
) -> Sequence[RatePlan]:
    stmt = (
        select(RatePlan)
        .where(RatePlan.property_id == property_id, RatePlan.deleted_at.is_(None))
        .order_by(RatePlan.id.asc())
    )
    if room_type_id is not None:
        stmt = stmt.where(RatePlan.room_type_id == room_type_id)
    return (await db.execute(stmt)).scalars().all()


async def list_seasonal_rates(
    db: AsyncSession, property_id: int, room_type_id: Optional[int] = None
) -> Sequence[SeasonalRate]:
    stmt = (
        select(SeasonalRate)
        .where(SeasonalRate.property_id == property_id, SeasonalRate.is_active.is_(True))
        .order_by(SeasonalRate.priority.desc(), SeasonalRate.start_date.asc())
    )
    if room_type_id is not None:
        stmt = stmt.where(SeasonalRate.room_type_id == room_type_id)
    return (await db.execute(stmt)).scalars().all()
