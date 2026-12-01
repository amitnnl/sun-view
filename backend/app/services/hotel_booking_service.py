"""Hotel PMS booking, availability, check-in/out, and guest folio transactional services."""

import hashlib
from datetime import date, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import HUNDRED, ZERO, round_money
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.security import utc_now
from app.models.finance import TaxCategory
from app.models.hotel import (
    CheckinRecord,
    CheckoutRecord,
    FolioTransaction,
    Guest,
    GuestFolio,
    RatePlan,
    Reservation,
    ReservationGuest,
    ReservationRoom,
    Room,
    RoomCharge,
    RoomNightAllocation,
    RoomType,
    SeasonalRate,
)
from app.models.housekeeping import HousekeepingTask
from app.repositories.hotel import FolioRepository, ReservationRepository, RoomRepository
from app.schemas.common import PaginationMeta
from app.schemas.hotel import (
    AvailableRoomQuote,
    CheckInRequest,
    CheckInResponse,
    CheckOutRequest,
    CheckOutResponse,
    FolioPaymentCreate,
    GuestFolioRead,
    ReservationCancel,
    ReservationCreate,
    ReservationModify,
    ReservationRead,
    ReservationRoomInput,
    RoomChargeCreate,
)
from app.services.audit_service import AuditService
from app.services.hotel_inventory_service import validate_guest_occupancy
from app.services.sequence_service import DocumentSequenceService
from app.services.tax_helper import calculate_gst_for_amount


def _iter_stay_dates(check_in: date, check_out: date) -> List[date]:
    nights = (check_out - check_in).days
    return [check_in + timedelta(days=offset) for offset in range(nights)]


def _apply_seasonal_rule(base: Decimal, rule: SeasonalRate) -> Decimal:
    if rule.adjustment_type == "FIXED_PRICE" and rule.override_price is not None:
        return round_money(rule.override_price)
    if rule.adjustment_type == "PERCENT_MARKUP":
        return round_money(base + (base * rule.adjustment_value / HUNDRED))
    if rule.adjustment_type == "PERCENT_DISCOUNT":
        discounted = base - (base * rule.adjustment_value / HUNDRED)
        return round_money(max(ZERO, discounted))
    return round_money(base)


class ReservationService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.reservations = ReservationRepository(db)
        self.rooms = RoomRepository(db)

    async def _compute_nightly_quotes(
        self,
        *,
        property_id: int,
        room_type: RoomType,
        rate_plan: RatePlan,
        check_in: date,
        check_out: date,
        adults: int,
        children: int,
        is_interstate: bool = False,
    ) -> Tuple[Dict[str, Decimal], Decimal, Decimal, Decimal]:
        stay_dates = _iter_stay_dates(check_in, check_out)
        seasonal_rows = (
            (
                await self.db.execute(
                    select(SeasonalRate)
                    .where(
                        SeasonalRate.property_id == property_id,
                        SeasonalRate.room_type_id == room_type.id,
                        SeasonalRate.is_active.is_(True),
                        SeasonalRate.start_date <= stay_dates[-1],
                        SeasonalRate.end_date >= stay_dates[0],
                    )
                    .order_by(SeasonalRate.priority.desc(), SeasonalRate.id.desc())
                )
            )
            .scalars()
            .all()
        )

        extra_adults = max(0, adults - room_type.base_occupancy_adults)
        extra_per_night = round_money(
            Decimal(extra_adults) * room_type.extra_adult_charge
            + Decimal(children) * room_type.extra_child_charge
        )

        breakdown: Dict[str, Decimal] = {}
        subtotal = ZERO
        tax_total = ZERO

        for stay_date in stay_dates:
            nightly = rate_plan.base_nightly_rate
            dow_bit = 1 << stay_date.weekday()
            for rule in seasonal_rows:
                if rule.rate_plan_id is not None and rule.rate_plan_id != rate_plan.id:
                    continue
                if rule.start_date <= stay_date <= rule.end_date and (
                    rule.day_of_week_mask & dow_bit
                ):
                    nightly = _apply_seasonal_rule(nightly, rule)
                    break

            nightly_with_extra = round_money(nightly + extra_per_night)
            gst = await calculate_gst_for_amount(
                self.db,
                tax_category_id=room_type.tax_category_id,
                unit_price=nightly_with_extra,
                taxable_amount=nightly_with_extra,
                as_of_date=stay_date,
                is_interstate=is_interstate,
            )
            breakdown[stay_date.isoformat()] = nightly_with_extra
            subtotal = round_money(subtotal + nightly_with_extra)
            tax_total = round_money(tax_total + gst.total_tax)

        return breakdown, subtotal, extra_per_night, tax_total

    async def search_availability(
        self,
        *,
        property_id: int,
        check_in: date,
        check_out: date,
        room_type_id: Optional[int] = None,
        adults: int = 1,
        children: int = 0,
    ) -> List[AvailableRoomQuote]:
        if check_out <= check_in:
            raise ValidationDomainError("check_out_date must be strictly after check_in_date.")

        allocated_ids = await self.reservations.find_allocated_room_ids(
            property_id=property_id, check_in=check_in, check_out=check_out
        )
        all_rooms = await self.rooms.list_rooms(property_id=property_id)

        quotes: List[AvailableRoomQuote] = []
        for room in all_rooms:
            if not room.is_active or room.id in allocated_ids:
                continue
            if room.status in {"OUT_OF_SERVICE", "UNDER_MAINTENANCE"}:
                continue
            if room_type_id is not None and room.room_type_id != room_type_id:
                continue

            rt = room.room_type
            if (adults + children) > rt.max_total_occupancy:
                continue

            plan = (
                await self.db.execute(
                    select(RatePlan)
                    .where(
                        RatePlan.room_type_id == rt.id,
                        RatePlan.is_active.is_(True),
                        RatePlan.deleted_at.is_(None),
                    )
                    .order_by(RatePlan.id.asc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if plan is None:
                continue

            breakdown, subtotal, _, tax = await self._compute_nightly_quotes(
                property_id=property_id,
                room_type=rt,
                rate_plan=plan,
                check_in=check_in,
                check_out=check_out,
                adults=adults,
                children=children,
            )
            quotes.append(
                AvailableRoomQuote(
                    room_id=room.id,
                    room_number=room.room_number,
                    floor=room.floor,
                    room_type_id=rt.id,
                    room_type_name=rt.name,
                    category=rt.category,
                    max_total_occupancy=rt.max_total_occupancy,
                    nightly_breakdown=breakdown,
                    subtotal=subtotal,
                    tax_amount=tax,
                    total_estimate=round_money(subtotal + tax),
                )
            )
        return quotes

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
    ) -> Tuple[List[ReservationRead], PaginationMeta]:
        items, meta = await self.reservations.list_reservations(
            property_id=property_id,
            status=status,
            date_from=date_from,
            date_to=date_to,
            search=search,
            page=page,
            page_size=page_size,
        )
        return [ReservationRead.model_validate(r) for r in items], meta

    async def get_reservation(self, reservation_id: int) -> ReservationRead:
        res = await self.reservations.get_detail(reservation_id)
        if res is None:
            raise NotFoundError("Reservation not found.", code="RESERVATION_NOT_FOUND")
        return ReservationRead.model_validate(res)

    async def create_reservation(
        self,
        *,
        payload: ReservationCreate,
        organization_id: int,
        actor_id: int,
        commit: bool = True,
    ) -> Reservation:
        if payload.idempotency_key:
            existing = (
                await self.db.execute(
                    select(Reservation).where(
                        Reservation.property_id == payload.property_id,
                        Reservation.idempotency_key == payload.idempotency_key,
                    )
                )
            ).scalar_one_or_none()
            if existing is not None:
                loaded = await self.reservations.get_detail(existing.id)
                assert loaded is not None
                return loaded

        guest = (
            await self.db.execute(
                select(Guest).where(
                    Guest.id == payload.primary_guest_id,
                    Guest.organization_id == organization_id,
                    Guest.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if guest is None:
            raise NotFoundError("Primary guest not found.", code="GUEST_NOT_FOUND")

        room_ids = [r.room_id for r in payload.rooms]
        if len(room_ids) != len(set(room_ids)):
            raise ValidationDomainError("Duplicate room_id in reservation request.")

        locked_rooms = {r.id: r for r in await self.rooms.lock_rooms_for_update(room_ids)}
        if len(locked_rooms) != len(room_ids):
            raise NotFoundError("One or more requested rooms do not exist.", code="ROOM_NOT_FOUND")

        conflicting_ids = await self.reservations.find_allocated_room_ids(
            property_id=payload.property_id,
            check_in=payload.check_in_date,
            check_out=payload.check_out_date,
        )
        for rid in room_ids:
            room = locked_rooms[rid]
            if room.property_id != payload.property_id or not room.is_active:
                raise ValidationDomainError(f"Room {room.room_number} is unavailable for property.")
            if room.status in {"OUT_OF_SERVICE", "UNDER_MAINTENANCE"}:
                raise ConflictError(
                    f"Room {room.room_number} is {room.status}.",
                    code="ROOM_OUT_OF_SERVICE",
                )
            if rid in conflicting_ids:
                raise ConflictError(
                    f"Room {room.room_number} is already reserved for selected dates.",
                    code="RESERVATION_OVERLAP",
                )

        booking_ref = await DocumentSequenceService.next_number(
            self.db,
            property_id=payload.property_id,
            doc_type="BOOKING",
            default_prefix="BK-",
            padding=6,
        )

        res = Reservation(
            property_id=payload.property_id,
            branch_id=payload.branch_id,
            booking_ref=booking_ref,
            primary_guest_id=guest.id,
            booking_type=payload.booking_type,
            booking_source=payload.booking_source,
            status="CONFIRMED",
            check_in_date=payload.check_in_date,
            check_out_date=payload.check_out_date,
            total_adults=sum(r.adults for r in payload.rooms),
            total_children=sum(r.children for r in payload.rooms),
            discount_amount=round_money(payload.discount_amount),
            advance_paid=round_money(payload.advance_paid),
            special_requests=payload.special_requests,
            idempotency_key=payload.idempotency_key,
            created_by=actor_id,
        )
        self.db.add(res)
        await self.db.flush()

        self.db.add(ReservationGuest(reservation_id=res.id, guest_id=guest.id, is_primary=True))
        for extra_gid in set(payload.additional_guest_ids) - {guest.id}:
            self.db.add(
                ReservationGuest(reservation_id=res.id, guest_id=extra_gid, is_primary=False)
            )

        subtotal = ZERO
        tax_total = ZERO
        await self._allocate_rooms_for_reservation(
            res=res,
            room_inputs=payload.rooms,
            locked_rooms=locked_rooms,
            check_in=payload.check_in_date,
            check_out=payload.check_out_date,
        )

        # Recompute totals from allocated night rows
        alloc_rows = (
            (
                await self.db.execute(
                    select(RoomNightAllocation)
                    .join(
                        ReservationRoom,
                        RoomNightAllocation.reservation_room_id == ReservationRoom.id,
                    )
                    .where(ReservationRoom.reservation_id == res.id)
                )
            )
            .scalars()
            .all()
        )
        subtotal = round_money(sum((a.nightly_price for a in alloc_rows), ZERO))
        # Calculate tax per room stay
        for rr_input in payload.rooms:
            rt = (
                await self.db.execute(select(RoomType).where(RoomType.id == rr_input.room_type_id))
            ).scalar_one()
            rp = (
                await self.db.execute(select(RatePlan).where(RatePlan.id == rr_input.rate_plan_id))
            ).scalar_one()
            _, _, _, room_tax = await self._compute_nightly_quotes(
                property_id=payload.property_id,
                room_type=rt,
                rate_plan=rp,
                check_in=payload.check_in_date,
                check_out=payload.check_out_date,
                adults=rr_input.adults,
                children=rr_input.children,
            )
            tax_total = round_money(tax_total + room_tax)

        res.estimated_subtotal = subtotal
        res.estimated_tax = tax_total
        res.estimated_total = round_money(max(ZERO, subtotal - res.discount_amount) + tax_total)

        await AuditService.record(
            self.db,
            organization_id=organization_id,
            property_id=payload.property_id,
            user_id=actor_id,
            action="RESERVATION_CREATED",
            entity_type="reservation",
            entity_id=str(res.id),
            after_state={"booking_ref": res.booking_ref, "rooms": room_ids},
        )
        if commit:
            await self.db.commit()
        loaded = await self.reservations.get_detail(res.id)
        assert loaded is not None
        return loaded

    async def _allocate_rooms_for_reservation(
        self,
        *,
        res: Reservation,
        room_inputs: List[ReservationRoomInput],
        locked_rooms: Dict[int, Room],
        check_in: date,
        check_out: date,
    ) -> None:
        nights = max(1, (check_out - check_in).days)
        for item in room_inputs:
            room = locked_rooms[item.room_id]
            rt = (
                await self.db.execute(select(RoomType).where(RoomType.id == item.room_type_id))
            ).scalar_one_or_none()
            rp = (
                await self.db.execute(select(RatePlan).where(RatePlan.id == item.rate_plan_id))
            ).scalar_one_or_none()
            if rt is None or rp is None:
                raise NotFoundError("Room type or rate plan not found.")
            if room.room_type_id != rt.id:
                raise ValidationDomainError(
                    f"Room {room.room_number} does not belong to room_type_id={rt.id}."
                )
            validate_guest_occupancy(
                adults=item.adults,
                children=item.children,
                max_adults=rt.max_occupancy_adults,
                max_children=rt.max_occupancy_children,
                max_total=rt.max_total_occupancy,
            )

            breakdown, subtotal, extra_per_night, _ = await self._compute_nightly_quotes(
                property_id=res.property_id,
                room_type=rt,
                rate_plan=rp,
                check_in=check_in,
                check_out=check_out,
                adults=item.adults,
                children=item.children,
            )
            avg_rate = round_money(subtotal / Decimal(nights))
            rr = ReservationRoom(
                reservation_id=res.id,
                room_type_id=rt.id,
                room_id=room.id,
                rate_plan_id=rp.id,
                check_in_date=check_in,
                check_out_date=check_out,
                adults=item.adults,
                children=item.children,
                nightly_rate=avg_rate,
                extra_person_charge=round_money(extra_per_night * Decimal(nights)),
                status="RESERVED",
            )
            self.db.add(rr)
            await self.db.flush()

            for date_str, price in breakdown.items():
                self.db.add(
                    RoomNightAllocation(
                        property_id=res.property_id,
                        room_id=room.id,
                        reservation_room_id=rr.id,
                        stay_date=date.fromisoformat(date_str),
                        nightly_price=price,
                    )
                )
            room_number = room.room_number
            try:
                await self.db.flush()
            except IntegrityError as exc:
                await self.db.rollback()
                raise ConflictError(
                    f"Room {room_number} is already reserved for overlapping dates.",
                    code="RESERVATION_OVERLAP",
                ) from exc

    async def modify_reservation(
        self,
        *,
        reservation_id: int,
        payload: ReservationModify,
        organization_id: int,
        actor_id: int,
    ) -> ReservationRead:
        res = await self.reservations.get_detail(reservation_id)
        if res is None:
            raise NotFoundError("Reservation not found.", code="RESERVATION_NOT_FOUND")
        if res.status not in {"PENDING", "CONFIRMED"}:
            raise ValidationDomainError("Only PENDING or CONFIRMED reservations can be modified.")

        new_ci = payload.check_in_date or res.check_in_date
        new_co = payload.check_out_date or res.check_out_date
        if new_co <= new_ci:
            raise ValidationDomainError("check_out_date must be strictly after check_in_date.")

        if payload.special_requests is not None:
            res.special_requests = payload.special_requests

        room_inputs = payload.rooms or [
            ReservationRoomInput(
                room_type_id=rr.room_type_id,
                room_id=rr.room_id,  # type: ignore[arg-type]
                rate_plan_id=rr.rate_plan_id,
                adults=rr.adults,
                children=rr.children,
            )
            for rr in res.rooms
            if rr.room_id is not None
        ]

        room_ids = [r.room_id for r in room_inputs]
        locked_rooms = {r.id: r for r in await self.rooms.lock_rooms_for_update(room_ids)}
        conflicting_ids = await self.reservations.find_allocated_room_ids(
            property_id=res.property_id,
            check_in=new_ci,
            check_out=new_co,
            exclude_reservation_id=res.id,
        )
        for rid in room_ids:
            if rid in conflicting_ids:
                raise ConflictError(
                    "Modified dates conflict with an existing reservation.",
                    code="RESERVATION_OVERLAP",
                )

        # Release old room allocations & rebuild atomically
        existing_rr_ids = [rr.id for rr in res.rooms]
        if existing_rr_ids:
            await self.db.execute(
                delete(RoomNightAllocation).where(
                    RoomNightAllocation.reservation_room_id.in_(existing_rr_ids)
                )
            )
            await self.db.execute(
                delete(ReservationRoom).where(ReservationRoom.reservation_id == res.id)
            )
            await self.db.flush()

        res.check_in_date = new_ci
        res.check_out_date = new_co
        res.total_adults = sum(r.adults for r in room_inputs)
        res.total_children = sum(r.children for r in room_inputs)

        await self._allocate_rooms_for_reservation(
            res=res,
            room_inputs=room_inputs,
            locked_rooms=locked_rooms,
            check_in=new_ci,
            check_out=new_co,
        )

        await AuditService.record(
            self.db,
            organization_id=organization_id,
            property_id=res.property_id,
            user_id=actor_id,
            action="RESERVATION_MODIFIED",
            entity_type="reservation",
            entity_id=str(res.id),
            after_state={"check_in": new_ci.isoformat(), "check_out": new_co.isoformat()},
        )
        await self.db.commit()
        updated = await self.reservations.get_detail(res.id)
        assert updated is not None
        return ReservationRead.model_validate(updated)

    async def cancel_reservation(
        self,
        *,
        reservation_id: int,
        payload: ReservationCancel,
        organization_id: int,
        actor_id: int,
    ) -> ReservationRead:
        res = await self.reservations.get_detail(reservation_id)
        if res is None:
            raise NotFoundError("Reservation not found.", code="RESERVATION_NOT_FOUND")
        if res.status in {"CHECKED_IN", "CHECKED_OUT", "CANCELLED"}:
            raise ValidationDomainError(f"Cannot cancel reservation in status {res.status}.")

        rr_ids = [rr.id for rr in res.rooms]
        if rr_ids:
            await self.db.execute(
                delete(RoomNightAllocation).where(
                    RoomNightAllocation.reservation_room_id.in_(rr_ids)
                )
            )
        for rr in res.rooms:
            rr.status = "CANCELLED"

        res.status = "CANCELLED"
        res.cancellation_reason = payload.reason
        res.cancelled_at = utc_now()
        res.cancelled_by = actor_id

        await AuditService.record(
            self.db,
            organization_id=organization_id,
            property_id=res.property_id,
            user_id=actor_id,
            action="RESERVATION_CANCELLED",
            entity_type="reservation",
            entity_id=str(res.id),
            reason=payload.reason,
        )
        await self.db.commit()
        updated = await self.reservations.get_detail(res.id)
        assert updated is not None
        return ReservationRead.model_validate(updated)


class FrontDeskService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.reservations = ReservationRepository(db)
        self.rooms = RoomRepository(db)
        self.folios = FolioRepository(db)

    @staticmethod
    async def recalculate_folio(db: AsyncSession, folio: GuestFolio) -> GuestFolio:
        await db.flush()
        txns = (
            (
                await db.execute(
                    select(FolioTransaction).where(FolioTransaction.guest_folio_id == folio.id)
                )
            )
            .scalars()
            .all()
        )
        charges = ZERO
        taxes = ZERO
        discounts = ZERO
        payments = ZERO
        for t in txns:
            if t.transaction_type in {"CHARGE", "ADJUSTMENT_DEBIT"}:
                charges = round_money(charges + t.base_amount)
                taxes = round_money(taxes + t.tax_amount)
            elif t.transaction_type in {"DISCOUNT", "ADJUSTMENT_CREDIT"}:
                discounts = round_money(discounts + abs(t.net_amount))
            elif t.transaction_type == "PAYMENT":
                payments = round_money(payments + abs(t.net_amount))
            elif t.transaction_type == "REFUND":
                payments = round_money(payments - abs(t.net_amount))

        folio.total_charges = charges
        folio.total_taxes = taxes
        folio.total_discounts = discounts
        folio.total_payments = payments
        folio.balance_due = round_money((charges + taxes) - discounts - payments)
        await db.flush()
        return folio

    async def _default_service_tax_category_id(self, organization_id: int) -> int:
        preferred = (
            await self.db.execute(
                select(TaxCategory)
                .where(
                    TaxCategory.organization_id == organization_id,
                    TaxCategory.code == "HOTEL_SERVICES",
                    TaxCategory.is_active.is_(True),
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if preferred is not None:
            return preferred.id

        cat = (
            await self.db.execute(
                select(TaxCategory)
                .where(
                    TaxCategory.organization_id == organization_id, TaxCategory.is_active.is_(True)
                )
                .order_by(TaxCategory.id.asc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if cat is None:
            raise ValidationDomainError("No active tax category configured for organization.")
        return cat.id

    async def check_in(
        self,
        *,
        payload: CheckInRequest,
        organization_id: int,
        actor_id: int,
    ) -> CheckInResponse:
        res_service = ReservationService(self.db)
        if payload.walk_in_booking is not None:
            walk_in_payload = payload.walk_in_booking.model_copy(
                update={"booking_type": "WALK_IN", "booking_source": "WALK_IN"}
            )
            res = await res_service.create_reservation(
                payload=walk_in_payload,
                organization_id=organization_id,
                actor_id=actor_id,
                commit=False,
            )
        else:
            assert payload.reservation_id is not None
            res = await self.reservations.get_detail(payload.reservation_id)
            if res is None:
                raise NotFoundError("Reservation not found.", code="RESERVATION_NOT_FOUND")

        if res.status not in {"CONFIRMED", "PENDING"}:
            raise ValidationDomainError(f"Reservation in status {res.status} cannot be checked in.")

        room_ids = [rr.room_id for rr in res.rooms if rr.room_id is not None]
        if not room_ids:
            raise ValidationDomainError("All reservation rooms must be assigned before check-in.")

        locked_rooms = await self.rooms.lock_rooms_for_update(room_ids)
        for room in locked_rooms:
            if room.status in {"OCCUPIED", "OUT_OF_SERVICE", "UNDER_MAINTENANCE"}:
                raise ConflictError(
                    f"Room {room.room_number} is currently {room.status}.",
                    code="ROOM_NOT_READY_FOR_CHECKIN",
                )
            room.status = "OCCUPIED"

        for rr in res.rooms:
            rr.status = "CHECKED_IN"
        res.status = "CHECKED_IN"

        slip_number = await DocumentSequenceService.next_number(
            self.db,
            property_id=res.property_id,
            doc_type="CHECKIN_SLIP",
            default_prefix="CHK-",
            padding=6,
        )
        now = utc_now()
        checkin = CheckinRecord(
            reservation_id=res.id,
            property_id=res.property_id,
            checked_in_at=now,
            checked_in_by=actor_id,
            id_verified=payload.id_verified,
            security_deposit_amount=round_money(payload.security_deposit_amount),
            early_checkin_fee=round_money(payload.early_checkin_fee),
            key_cards_issued=payload.key_cards_issued,
            slip_number=slip_number,
            notes=payload.notes,
        )
        self.db.add(checkin)

        folio_number = await DocumentSequenceService.next_number(
            self.db,
            property_id=res.property_id,
            doc_type="FOLIO",
            default_prefix="FOL-",
            padding=6,
        )
        folio = GuestFolio(
            property_id=res.property_id,
            reservation_id=res.id,
            guest_id=res.primary_guest_id,
            folio_number=folio_number,
            status="OPEN",
            opened_at=now,
        )
        self.db.add(folio)
        await self.db.flush()

        # Post room tariff nights from allocations into room_charges & folio_transactions
        for rr in res.rooms:
            rt = (
                await self.db.execute(select(RoomType).where(RoomType.id == rr.room_type_id))
            ).scalar_one()
            allocs = (
                (
                    await self.db.execute(
                        select(RoomNightAllocation).where(
                            RoomNightAllocation.reservation_room_id == rr.id
                        )
                    )
                )
                .scalars()
                .all()
            )
            for alloc in allocs:
                gst = await calculate_gst_for_amount(
                    self.db,
                    tax_category_id=rt.tax_category_id,
                    unit_price=alloc.nightly_price,
                    taxable_amount=alloc.nightly_price,
                    as_of_date=alloc.stay_date,
                )
                room_label = rr.room.room_number if rr.room else str(rr.room_id)
                rc = RoomCharge(
                    property_id=res.property_id,
                    reservation_id=res.id,
                    reservation_room_id=rr.id,
                    charge_type="ROOM_TARIFF",
                    charge_date=alloc.stay_date,
                    description=f"Room {room_label} tariff ({alloc.stay_date})",
                    quantity=Decimal("1.00"),
                    unit_price=alloc.nightly_price,
                    tax_category_id=rt.tax_category_id,
                    tax_amount=gst.total_tax,
                    total_amount=round_money(alloc.nightly_price + gst.total_tax),
                    posted_by=actor_id,
                    idempotency_key=f"tariff:{rr.id}:{alloc.stay_date.isoformat()}",
                )
                self.db.add(rc)
                await self.db.flush()
                self.db.add(
                    FolioTransaction(
                        guest_folio_id=folio.id,
                        property_id=res.property_id,
                        transaction_type="CHARGE",
                        source_type="ROOM_CHARGE",
                        source_id=rc.id,
                        description=rc.description,
                        base_amount=alloc.nightly_price,
                        tax_amount=gst.total_tax,
                        net_amount=rc.total_amount,
                        posted_by=actor_id,
                    )
                )

        if payload.early_checkin_fee > ZERO:
            tax_cat_id = await self._default_service_tax_category_id(organization_id)
            await self._create_charge_on_folio(
                folio=folio,
                reservation=res,
                charge_type="EARLY_CHECKIN",
                description="Early check-in charge",
                quantity=Decimal("1.00"),
                unit_price=payload.early_checkin_fee,
                tax_category_id=tax_cat_id,
                actor_id=actor_id,
                idempotency_key=f"early_checkin:{res.id}",
            )

        total_advance = round_money(res.advance_paid + payload.advance_payment_received)
        if total_advance > ZERO:
            res.advance_paid = total_advance
            self.db.add(
                FolioTransaction(
                    guest_folio_id=folio.id,
                    property_id=res.property_id,
                    transaction_type="PAYMENT",
                    source_type="PAYMENT",
                    source_id=res.id,
                    description="Advance payment / check-in collection",
                    base_amount=total_advance,
                    tax_amount=ZERO,
                    net_amount=-total_advance,
                    posted_by=actor_id,
                )
            )

        await self.recalculate_folio(self.db, folio)
        await AuditService.record(
            self.db,
            organization_id=organization_id,
            property_id=res.property_id,
            user_id=actor_id,
            action="GUEST_CHECKED_IN",
            entity_type="reservation",
            entity_id=str(res.id),
            after_state={"slip_number": slip_number, "folio_number": folio_number},
        )
        await self.db.commit()

        return CheckInResponse(
            reservation_id=res.id,
            booking_ref=res.booking_ref,
            slip_number=slip_number,
            guest_folio_id=folio.id,
            folio_number=folio_number,
            checked_in_at=now,
            room_ids=room_ids,
        )

    async def _create_charge_on_folio(
        self,
        *,
        folio: GuestFolio,
        reservation: Reservation,
        charge_type: str,
        description: str,
        quantity: Decimal,
        unit_price: Decimal,
        tax_category_id: int,
        actor_id: int,
        reservation_room_id: Optional[int] = None,
        charge_date: Optional[date] = None,
        idempotency_key: Optional[str] = None,
    ) -> RoomCharge:
        cdate = charge_date or utc_now().date()
        base = round_money(quantity * unit_price)
        gst = await calculate_gst_for_amount(
            self.db,
            tax_category_id=tax_category_id,
            unit_price=unit_price,
            taxable_amount=base,
            as_of_date=cdate,
        )
        rc = RoomCharge(
            property_id=reservation.property_id,
            reservation_id=reservation.id,
            reservation_room_id=reservation_room_id,
            charge_type=charge_type,
            charge_date=cdate,
            description=description,
            quantity=quantity,
            unit_price=round_money(unit_price),
            tax_category_id=tax_category_id,
            tax_amount=gst.total_tax,
            total_amount=round_money(base + gst.total_tax),
            posted_by=actor_id,
            idempotency_key=idempotency_key,
        )
        self.db.add(rc)
        await self.db.flush()
        self.db.add(
            FolioTransaction(
                guest_folio_id=folio.id,
                property_id=reservation.property_id,
                transaction_type="CHARGE",
                source_type="ROOM_CHARGE",
                source_id=rc.id,
                description=description,
                base_amount=base,
                tax_amount=gst.total_tax,
                net_amount=rc.total_amount,
                posted_by=actor_id,
            )
        )
        return rc

    async def post_room_charge(
        self,
        *,
        payload: RoomChargeCreate,
        organization_id: int,
        actor_id: int,
    ) -> GuestFolioRead:
        res = await self.reservations.get_detail(payload.reservation_id)
        if res is None:
            raise NotFoundError("Reservation not found.", code="RESERVATION_NOT_FOUND")
        if res.status != "CHECKED_IN":
            raise ValidationDomainError("Charges can only be posted to CHECKED_IN stays.")

        folio = await self.folios.get_by_reservation(res.id, lock=True)
        if folio is None or folio.status != "OPEN":
            raise ValidationDomainError("Open guest folio not found.")

        if payload.idempotency_key:
            existing = (
                await self.db.execute(
                    select(RoomCharge).where(
                        RoomCharge.property_id == res.property_id,
                        RoomCharge.idempotency_key == payload.idempotency_key,
                    )
                )
            ).scalar_one_or_none()
            if existing is not None:
                refreshed = await self.folios.get_detail(folio.id)
                assert refreshed is not None
                return GuestFolioRead.model_validate(refreshed)

        tax_cat_id = payload.tax_category_id or await self._default_service_tax_category_id(
            organization_id
        )
        await self._create_charge_on_folio(
            folio=folio,
            reservation=res,
            charge_type=payload.charge_type,
            description=payload.description,
            quantity=payload.quantity,
            unit_price=payload.unit_price,
            tax_category_id=tax_cat_id,
            actor_id=actor_id,
            reservation_room_id=payload.reservation_room_id,
            charge_date=payload.charge_date,
            idempotency_key=payload.idempotency_key,
        )
        await self.recalculate_folio(self.db, folio)
        await self.db.commit()
        updated = await self.folios.get_detail(folio.id)
        assert updated is not None
        return GuestFolioRead.model_validate(updated)

    async def post_folio_payment(
        self,
        *,
        folio_id: int,
        payload: FolioPaymentCreate,
        actor_id: int,
    ) -> GuestFolioRead:
        folio = await self.folios.get_detail(folio_id, lock=True)
        if folio is None:
            raise NotFoundError("Guest folio not found.", code="FOLIO_NOT_FOUND")
        if folio.status == "SETTLED":
            raise ValidationDomainError("Folio is already settled.")

        # Idempotent source_id derived deterministically across processes via SHA-256
        digest = hashlib.sha256(payload.idempotency_key.encode("utf-8")).hexdigest()[:12]
        source_id = int(digest, 16)
        existing = (
            await self.db.execute(
                select(FolioTransaction).where(
                    FolioTransaction.guest_folio_id == folio.id,
                    FolioTransaction.source_type == "PAYMENT",
                    FolioTransaction.source_id == source_id,
                    FolioTransaction.transaction_type == "PAYMENT",
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            amt = round_money(payload.amount)
            self.db.add(
                FolioTransaction(
                    guest_folio_id=folio.id,
                    property_id=folio.property_id,
                    transaction_type="PAYMENT",
                    source_type="PAYMENT",
                    source_id=source_id,
                    description=payload.description,
                    base_amount=amt,
                    tax_amount=ZERO,
                    net_amount=-amt,
                    posted_by=actor_id,
                )
            )
            await self.recalculate_folio(self.db, folio)
            await self.db.commit()

        updated = await self.folios.get_detail(folio.id)
        assert updated is not None
        return GuestFolioRead.model_validate(updated)

    async def get_folio(self, folio_id: int) -> GuestFolioRead:
        folio = await self.folios.get_detail(folio_id)
        if folio is None:
            raise NotFoundError("Guest folio not found.", code="FOLIO_NOT_FOUND")
        return GuestFolioRead.model_validate(folio)

    async def check_out(
        self,
        *,
        payload: CheckOutRequest,
        organization_id: int,
        actor_id: int,
        can_override_balance: bool,
    ) -> CheckOutResponse:
        res = await self.reservations.get_detail(payload.reservation_id)
        if res is None:
            raise NotFoundError("Reservation not found.", code="RESERVATION_NOT_FOUND")
        if res.status != "CHECKED_IN":
            raise ValidationDomainError("Only CHECKED_IN reservations can be checked out.")

        folio = await self.folios.get_by_reservation(res.id, lock=True)
        if folio is None:
            raise NotFoundError("Guest folio not found.", code="FOLIO_NOT_FOUND")

        if payload.late_checkout_fee > ZERO:
            tax_cat_id = await self._default_service_tax_category_id(organization_id)
            await self._create_charge_on_folio(
                folio=folio,
                reservation=res,
                charge_type="LATE_CHECKOUT",
                description="Late check-out charge",
                quantity=Decimal("1.00"),
                unit_price=payload.late_checkout_fee,
                tax_category_id=tax_cat_id,
                actor_id=actor_id,
                idempotency_key=f"late_checkout:{res.id}",
            )

        if payload.settlement_payment_amount > ZERO:
            amt = round_money(payload.settlement_payment_amount)
            self.db.add(
                FolioTransaction(
                    guest_folio_id=folio.id,
                    property_id=res.property_id,
                    transaction_type="PAYMENT",
                    source_type="PAYMENT",
                    source_id=900000000 + res.id,
                    description="Check-out settlement payment",
                    base_amount=amt,
                    tax_amount=ZERO,
                    net_amount=-amt,
                    posted_by=actor_id,
                )
            )

        await self.recalculate_folio(self.db, folio)

        if folio.balance_due > ZERO:
            if not payload.credit_exception_approved or not can_override_balance:
                raise ValidationDomainError(
                    f"Checkout blocked: folio has an unpaid balance of {folio.balance_due}.",
                    code="OUTSTANDING_FOLIO_BALANCE",
                    details={"folio_id": folio.id, "balance_due": str(folio.balance_due)},
                )
            if not payload.credit_approval_reason:
                raise ValidationDomainError(
                    "credit_approval_reason is required when approving unpaid checkout."
                )

        now = utc_now()
        folio.status = "CLOSED_WITH_CREDIT" if folio.balance_due > ZERO else "SETTLED"
        folio.closed_at = now

        checkout = CheckoutRecord(
            reservation_id=res.id,
            property_id=res.property_id,
            guest_folio_id=folio.id,
            checked_out_at=now,
            checked_out_by=actor_id,
            late_checkout_fee=round_money(payload.late_checkout_fee),
            outstanding_balance_at_checkout=folio.balance_due,
            credit_exception_approved=payload.credit_exception_approved,
            credit_approved_by=actor_id if payload.credit_exception_approved else None,
            credit_approval_reason=payload.credit_approval_reason,
        )
        self.db.add(checkout)

        # Release any remaining future nights (for early checkout)
        rr_ids = [rr.id for rr in res.rooms]
        if rr_ids:
            await self.db.execute(
                delete(RoomNightAllocation).where(
                    RoomNightAllocation.reservation_room_id.in_(rr_ids),
                    RoomNightAllocation.stay_date >= now.date(),
                )
            )
        for rr in res.rooms:
            rr.status = "CHECKED_OUT"
        res.status = "CHECKED_OUT"

        room_ids = [rr.room_id for rr in res.rooms if rr.room_id is not None]
        locked_rooms = await self.rooms.lock_rooms_for_update(room_ids)
        hk_task_ids: List[int] = []
        for room in locked_rooms:
            room.status = "DIRTY"
            room.housekeeping_status = "DIRTY"
            task = HousekeepingTask(
                property_id=res.property_id,
                room_id=room.id,
                task_type="CHECKOUT_CLEAN",
                priority="HIGH",
                status="PENDING",
                notes=f"Auto-created on checkout of {res.booking_ref}",
            )
            self.db.add(task)
            await self.db.flush()
            hk_task_ids.append(task.id)

        await AuditService.record(
            self.db,
            organization_id=organization_id,
            property_id=res.property_id,
            user_id=actor_id,
            action="CHECKOUT_CREDIT_OVERRIDE"
            if payload.credit_exception_approved
            else "GUEST_CHECKED_OUT",
            entity_type="reservation",
            entity_id=str(res.id),
            after_state={"balance_due": str(folio.balance_due), "hk_tasks": hk_task_ids},
            reason=payload.credit_approval_reason,
        )
        await self.db.commit()

        return CheckOutResponse(
            reservation_id=res.id,
            booking_ref=res.booking_ref,
            guest_folio_id=folio.id,
            checked_out_at=now,
            outstanding_balance_at_checkout=folio.balance_due,
            credit_exception_approved=payload.credit_exception_approved,
            housekeeping_task_ids=hk_task_ids,
        )
