"""Hotel PMS services for Rooms, Room Types, Amenities, Guests, ID Docs, and Rate Plans."""

from typing import List, Optional, Tuple

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import decrypt_pii, encrypt_pii, mask_id_last4
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.security import utc_now
from app.models.hotel import (
    Amenity,
    Guest,
    GuestDocument,
    RatePlan,
    Reservation,
    Room,
    RoomAmenity,
    RoomType,
    SeasonalRate,
)
from app.repositories.hotel import (
    GuestRepository,
    RoomRepository,
    list_amenities_for_org,
    list_rate_plans,
    list_seasonal_rates,
)
from app.schemas.common import PaginationMeta
from app.schemas.hotel import (
    AmenityCreate,
    AmenityRead,
    GuestCreate,
    GuestDocumentCreate,
    GuestDocumentRead,
    GuestRead,
    GuestUpdate,
    RatePlanCreate,
    RatePlanRead,
    ReservationRead,
    RoomCreate,
    RoomRead,
    RoomTypeCreate,
    RoomTypeRead,
    RoomTypeUpdate,
    RoomUpdate,
    SeasonalRateCreate,
    SeasonalRateRead,
)
from app.services.audit_service import AuditService
from app.services.sequence_service import DocumentSequenceService


def _serialize_room(room: Room) -> RoomRead:
    rt = room.room_type
    eff_price = room.base_price_override if room.base_price_override is not None else rt.base_price
    amenities = [ra.amenity.name for ra in room.room_amenities if ra.amenity]
    return RoomRead(
        id=room.id,
        property_id=room.property_id,
        branch_id=room.branch_id,
        room_type_id=room.room_type_id,
        room_number=room.room_number,
        floor=room.floor,
        wing=room.wing,
        bed_configuration=room.bed_configuration or rt.bed_configuration,
        status=room.status,
        housekeeping_status=room.housekeeping_status,
        base_price_override=room.base_price_override,
        effective_base_price=eff_price,
        room_type_name=rt.name,
        category=rt.category,
        amenities=sorted(amenities),
        is_active=room.is_active,
    )


class RoomInventoryService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.rooms = RoomRepository(db)

    async def list_amenities(self, organization_id: int) -> List[AmenityRead]:
        items = await list_amenities_for_org(self.db, organization_id)
        return [AmenityRead.model_validate(a) for a in items]

    async def create_amenity(self, *, organization_id: int, payload: AmenityCreate) -> AmenityRead:
        existing = (
            await self.db.execute(
                select(Amenity).where(
                    Amenity.organization_id == organization_id,
                    Amenity.name == payload.name.strip(),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError("Amenity already exists.", code="AMENITY_EXISTS")

        amenity = Amenity(
            organization_id=organization_id,
            name=payload.name.strip(),
            icon=payload.icon,
            category=payload.category,
        )
        self.db.add(amenity)
        await self.db.commit()
        await self.db.refresh(amenity)
        return AmenityRead.model_validate(amenity)

    async def list_room_types(self, property_id: int) -> List[RoomTypeRead]:
        stmt = (
            select(RoomType)
            .where(RoomType.property_id == property_id, RoomType.deleted_at.is_(None))
            .order_by(RoomType.base_price.asc())
        )
        items = (await self.db.execute(stmt)).scalars().all()
        return [RoomTypeRead.model_validate(rt) for rt in items]

    async def create_room_type(self, payload: RoomTypeCreate) -> RoomTypeRead:
        existing = (
            await self.db.execute(
                select(RoomType).where(
                    RoomType.property_id == payload.property_id,
                    RoomType.code == payload.code.strip().upper(),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError("Room type code already exists.", code="ROOM_TYPE_EXISTS")

        rt = RoomType(
            property_id=payload.property_id,
            code=payload.code.strip().upper(),
            name=payload.name.strip(),
            category=payload.category,
            base_occupancy_adults=payload.base_occupancy_adults,
            max_occupancy_adults=payload.max_occupancy_adults,
            max_occupancy_children=payload.max_occupancy_children,
            max_total_occupancy=payload.max_total_occupancy,
            bed_configuration=payload.bed_configuration,
            base_price=payload.base_price,
            extra_adult_charge=payload.extra_adult_charge,
            extra_child_charge=payload.extra_child_charge,
            tax_category_id=payload.tax_category_id,
            description=payload.description,
        )
        self.db.add(rt)
        await self.db.commit()
        await self.db.refresh(rt)
        return RoomTypeRead.model_validate(rt)

    async def update_room_type(self, *, room_type_id: int, payload: RoomTypeUpdate) -> RoomTypeRead:
        rt = (
            await self.db.execute(
                select(RoomType).where(RoomType.id == room_type_id, RoomType.deleted_at.is_(None))
            )
        ).scalar_one_or_none()
        if rt is None:
            raise NotFoundError("Room type not found.", code="ROOM_TYPE_NOT_FOUND")
        for field, val in payload.model_dump(exclude_unset=True).items():
            setattr(rt, field, val)
        await self.db.commit()
        await self.db.refresh(rt)
        return RoomTypeRead.model_validate(rt)

    async def list_rooms(self, **filters) -> List[RoomRead]:
        items = await self.rooms.list_rooms(**filters)
        return [_serialize_room(r) for r in items]

    async def get_room(self, room_id: int) -> RoomRead:
        room = await self.rooms.get_room_detail(room_id)
        if room is None:
            raise NotFoundError("Room not found.", code="ROOM_NOT_FOUND")
        return _serialize_room(room)

    async def create_room(self, payload: RoomCreate) -> RoomRead:
        existing = (
            await self.db.execute(
                select(Room).where(
                    Room.property_id == payload.property_id,
                    Room.room_number == payload.room_number.strip(),
                    Room.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError("Room number already exists.", code="ROOM_EXISTS")

        room = Room(
            property_id=payload.property_id,
            branch_id=payload.branch_id,
            room_type_id=payload.room_type_id,
            room_number=payload.room_number.strip(),
            floor=payload.floor.strip(),
            wing=payload.wing,
            bed_configuration=payload.bed_configuration,
            base_price_override=payload.base_price_override,
            description=payload.description,
        )
        self.db.add(room)
        await self.db.flush()

        for amenity_id in set(payload.amenity_ids):
            self.db.add(RoomAmenity(room_id=room.id, amenity_id=amenity_id))

        await self.db.commit()
        created = await self.rooms.get_room_detail(room.id)
        assert created is not None
        return _serialize_room(created)

    async def update_room(self, *, room_id: int, payload: RoomUpdate) -> RoomRead:
        room = await self.rooms.get_room_detail(room_id)
        if room is None:
            raise NotFoundError("Room not found.", code="ROOM_NOT_FOUND")

        data = payload.model_dump(exclude_unset=True)
        amenity_ids = data.pop("amenity_ids", None)
        for field, val in data.items():
            setattr(room, field, val)

        if amenity_ids is not None:
            await self.db.execute(delete(RoomAmenity).where(RoomAmenity.room_id == room.id))
            for aid in set(amenity_ids):
                self.db.add(RoomAmenity(room_id=room.id, amenity_id=aid))

        await self.db.commit()
        updated = await self.rooms.get_room_detail(room.id)
        assert updated is not None
        return _serialize_room(updated)


class RatePricingService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_rate_plans(
        self, *, property_id: int, room_type_id: Optional[int] = None
    ) -> List[RatePlanRead]:
        plans = await list_rate_plans(self.db, property_id, room_type_id)
        return [RatePlanRead.model_validate(p) for p in plans]

    async def create_rate_plan(self, payload: RatePlanCreate) -> RatePlanRead:
        existing = (
            await self.db.execute(
                select(RatePlan).where(
                    RatePlan.property_id == payload.property_id,
                    RatePlan.code == payload.code.strip().upper(),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError("Rate plan code already exists.", code="RATE_PLAN_EXISTS")

        plan = RatePlan(
            property_id=payload.property_id,
            room_type_id=payload.room_type_id,
            code=payload.code.strip().upper(),
            name=payload.name.strip(),
            meal_plan=payload.meal_plan,
            base_nightly_rate=payload.base_nightly_rate,
            is_tax_inclusive=payload.is_tax_inclusive,
            early_checkin_hourly_fee=payload.early_checkin_hourly_fee,
            late_checkout_hourly_fee=payload.late_checkout_hourly_fee,
            is_corporate=payload.is_corporate,
        )
        self.db.add(plan)
        await self.db.commit()
        await self.db.refresh(plan)
        return RatePlanRead.model_validate(plan)

    async def list_seasonal_rates(
        self, *, property_id: int, room_type_id: Optional[int] = None
    ) -> List[SeasonalRateRead]:
        rates = await list_seasonal_rates(self.db, property_id, room_type_id)
        return [SeasonalRateRead.model_validate(r) for r in rates]

    async def create_seasonal_rate(self, payload: SeasonalRateCreate) -> SeasonalRateRead:
        sr = SeasonalRate(
            property_id=payload.property_id,
            room_type_id=payload.room_type_id,
            rate_plan_id=payload.rate_plan_id,
            name=payload.name.strip(),
            start_date=payload.start_date,
            end_date=payload.end_date,
            day_of_week_mask=payload.day_of_week_mask,
            override_price=payload.override_price,
            adjustment_type=payload.adjustment_type,
            adjustment_value=payload.adjustment_value,
            priority=payload.priority,
        )
        self.db.add(sr)
        await self.db.commit()
        await self.db.refresh(sr)
        return SeasonalRateRead.model_validate(sr)


class GuestService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.guests = GuestRepository(db)

    async def list_guests(
        self,
        *,
        organization_id: int,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[List[GuestRead], PaginationMeta]:
        items, meta = await self.guests.list_guests(
            organization_id=organization_id, search=search, page=page, page_size=page_size
        )
        return [GuestRead.model_validate(g) for g in items], meta

    async def get_guest(self, *, guest_id: int, organization_id: int) -> GuestRead:
        guest = await self.guests.get_guest(guest_id, organization_id)
        if guest is None:
            raise NotFoundError("Guest not found.", code="GUEST_NOT_FOUND")
        return GuestRead.model_validate(guest)

    async def get_stay_history(
        self, *, guest_id: int, organization_id: int
    ) -> List[ReservationRead]:
        guest = await self.guests.get_guest(guest_id, organization_id)
        if guest is None:
            raise NotFoundError("Guest not found.", code="GUEST_NOT_FOUND")
        stmt = (
            select(Reservation)
            .where(Reservation.primary_guest_id == guest_id)
            .order_by(Reservation.check_in_date.desc())
        )
        rows = (await self.db.execute(stmt)).scalars().all()
        return [ReservationRead.model_validate(r) for r in rows]

    async def create_guest(
        self, *, organization_id: int, property_id: int, payload: GuestCreate
    ) -> GuestRead:
        guest_code = await DocumentSequenceService.next_number(
            self.db,
            property_id=property_id,
            doc_type="GUEST",
            default_prefix="GST-",
            padding=6,
        )
        guest = Guest(
            organization_id=organization_id,
            guest_code=guest_code,
            full_name=payload.full_name.strip(),
            mobile_number=payload.mobile_number.strip(),
            email=payload.email.lower().strip() if payload.email else None,
            address=payload.address,
            city=payload.city,
            state=payload.state,
            country=payload.country,
            nationality=payload.nationality,
            gstin=payload.gstin,
            company_name=payload.company_name,
            emergency_contact_name=payload.emergency_contact_name,
            emergency_contact_phone=payload.emergency_contact_phone,
            preferences=payload.preferences,
            is_vip=payload.is_vip,
        )
        self.guests.add(guest)
        await self.db.commit()
        await self.db.refresh(guest)
        return GuestRead.model_validate(guest)

    async def update_guest(
        self, *, guest_id: int, organization_id: int, payload: GuestUpdate
    ) -> GuestRead:
        guest = await self.guests.get_guest(guest_id, organization_id)
        if guest is None:
            raise NotFoundError("Guest not found.", code="GUEST_NOT_FOUND")
        for field, val in payload.model_dump(exclude_unset=True).items():
            if field == "email" and val is not None:
                val = val.lower().strip()
            setattr(guest, field, val)
        await self.db.commit()
        await self.db.refresh(guest)
        return GuestRead.model_validate(guest)

    async def add_document(
        self,
        *,
        guest_id: int,
        organization_id: int,
        payload: GuestDocumentCreate,
        actor_id: int,
    ) -> GuestDocumentRead:
        guest = await self.guests.get_guest(guest_id, organization_id)
        if guest is None:
            raise NotFoundError("Guest not found.", code="GUEST_NOT_FOUND")

        doc = GuestDocument(
            guest_id=guest.id,
            id_proof_type=payload.id_proof_type,
            id_proof_number_encrypted=encrypt_pii(payload.id_proof_number),
            id_proof_last4=mask_id_last4(payload.id_proof_number),
            issuing_country=payload.issuing_country,
            expiry_date=payload.expiry_date,
            verified_by=actor_id if payload.mark_verified else None,
            verified_at=utc_now() if payload.mark_verified else None,
        )
        self.db.add(doc)
        await AuditService.record(
            self.db,
            organization_id=organization_id,
            user_id=actor_id,
            action="GUEST_DOCUMENT_ADDED",
            entity_type="guest",
            entity_id=str(guest.id),
            after_state={"id_proof_type": doc.id_proof_type, "last4": doc.id_proof_last4},
        )
        await self.db.commit()
        await self.db.refresh(doc)
        return GuestDocumentRead(
            id=doc.id,
            guest_id=doc.guest_id,
            id_proof_type=doc.id_proof_type,
            id_proof_masked=f"****{doc.id_proof_last4}",
            issuing_country=doc.issuing_country,
            expiry_date=doc.expiry_date,
            verified_at=doc.verified_at,
        )

    async def list_documents(
        self,
        *,
        guest_id: int,
        organization_id: int,
        reveal_sensitive: bool,
        actor_id: int,
    ) -> List[GuestDocumentRead]:
        guest = await self.guests.get_guest(guest_id, organization_id)
        if guest is None:
            raise NotFoundError("Guest not found.", code="GUEST_NOT_FOUND")
        docs = await self.guests.get_documents(guest_id)
        if reveal_sensitive and docs:
            await AuditService.record(
                self.db,
                organization_id=organization_id,
                user_id=actor_id,
                action="GUEST_SENSITIVE_ID_VIEWED",
                entity_type="guest",
                entity_id=str(guest.id),
                after_state={"document_count": len(docs)},
            )
            await self.db.commit()

        results: List[GuestDocumentRead] = []
        for d in docs:
            plain = decrypt_pii(d.id_proof_number_encrypted) if reveal_sensitive else None
            results.append(
                GuestDocumentRead(
                    id=d.id,
                    guest_id=d.guest_id,
                    id_proof_type=d.id_proof_type,
                    id_proof_masked=f"****{d.id_proof_last4}",
                    id_proof_number_plain=plain,
                    issuing_country=d.issuing_country,
                    expiry_date=d.expiry_date,
                    verified_at=d.verified_at,
                )
            )
        return results


def validate_guest_occupancy(
    *, adults: int, children: int, max_adults: int, max_children: int, max_total: int
) -> None:
    if adults > max_adults or children > max_children or (adults + children) > max_total:
        raise ValidationDomainError(
            "Guest count exceeds room type maximum occupancy.",
            code="OCCUPANCY_EXCEEDED",
        )
