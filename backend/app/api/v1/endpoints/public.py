"""Public-facing REST endpoints for Hotel Sun Plaza Website & WordPress Bridge."""

from datetime import date, time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, EmailStr, Field, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import ConflictError, NotFoundError
from app.core.rate_limit import enforce_auth_rate_limit
from app.models.auth import Branch, Property, User
from app.models.hotel import Guest, RatePlan, RoomType
from app.models.restaurant import MenuItem, RestaurantOutlet
from app.schemas.common import SuccessResponse
from app.schemas.hotel import (
    AvailableRoomQuote,
    GuestCreate,
    ReservationCreate,
    ReservationRoomInput,
)
from app.schemas.restaurant import TableReservationCreate
from app.services.hotel_booking_service import ReservationService
from app.services.hotel_inventory_service import GuestService
from app.services.restaurant_service import RestaurantService

router = APIRouter(prefix="/public", tags=["Public Website & WordPress Bridge"])


class PublicReservationRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    mobile_number: str = Field(min_length=6, max_length=30)
    email: Optional[EmailStr] = None
    room_type_id: Optional[int] = None
    room_id: Optional[int] = None
    check_in_date: date
    check_out_date: date
    adults: int = Field(default=2, ge=1, le=12)
    children: int = Field(default=0, ge=0, le=10)
    special_requests: Optional[str] = Field(default=None, max_length=500)
    idempotency_key: Optional[str] = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def validate_dates(self) -> "PublicReservationRequest":
        if self.check_out_date <= self.check_in_date:
            raise ValueError("check_out_date must be after check_in_date")
        return self


class PublicTableReservationRequest(BaseModel):
    outlet_id: Optional[int] = None
    customer_name: str = Field(min_length=2, max_length=150)
    customer_phone: str = Field(min_length=6, max_length=30)
    customer_email: Optional[EmailStr] = None
    party_size: int = Field(default=2, ge=1, le=50)
    reservation_date: date
    start_time: time
    end_time: time
    special_requests: Optional[str] = Field(default=None, max_length=500)


async def _active_property(db: AsyncSession, property_id: Optional[int]) -> Property:
    stmt = select(Property).where(Property.is_active.is_(True)).order_by(Property.id.asc())
    if property_id is not None:
        stmt = select(Property).where(Property.id == property_id, Property.is_active.is_(True))
    prop = (await db.execute(stmt)).scalars().first()
    if prop is None:
        raise NotFoundError("Active hotel property not configured.")
    return prop


async def _system_actor_id(db: AsyncSession, organization_id: int) -> int:
    user = (
        (
            await db.execute(
                select(User)
                .where(
                    User.organization_id == organization_id,
                    User.is_active.is_(True),
                    User.deleted_at.is_(None),
                )
                .order_by(User.is_super_admin.desc(), User.id.asc())
            )
        )
        .scalars()
        .first()
    )
    if user is None:
        raise NotFoundError("System booking actor not found.")
    return user.id


@router.get("/property", response_model=SuccessResponse[Dict[str, Any]])
async def get_public_property_overview(
    property_id: Optional[int] = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[Dict[str, Any]]:
    """Return public Hotel Sun Plaza rooms, rates, contact details, and dining highlights."""
    prop = await _active_property(db, property_id)
    room_types = (
        (
            await db.execute(
                select(RoomType)
                .where(RoomType.property_id == prop.id, RoomType.is_active.is_(True))
                .order_by(RoomType.base_price.asc())
            )
        )
        .scalars()
        .all()
    )
    outlets = (
        (
            await db.execute(
                select(RestaurantOutlet)
                .where(
                    RestaurantOutlet.property_id == prop.id,
                    RestaurantOutlet.is_active.is_(True),
                )
                .order_by(RestaurantOutlet.id.asc())
            )
        )
        .scalars()
        .all()
    )
    outlet_ids = [o.id for o in outlets]
    menu_items: List[MenuItem] = []
    if outlet_ids:
        menu_items = (
            (
                await db.execute(
                    select(MenuItem)
                    .where(
                        MenuItem.outlet_id.in_(outlet_ids),
                        MenuItem.is_available.is_(True),
                        MenuItem.is_active.is_(True),
                    )
                    .order_by(MenuItem.id.asc())
                    .limit(12)
                )
            )
            .scalars()
            .all()
        )

    return SuccessResponse(
        data={
            "property": {
                "id": prop.id,
                "name": prop.name,
                "legal_entity_name": prop.legal_entity_name,
                "address_line1": prop.address_line1,
                "city": prop.city,
                "state": prop.state,
                "postal_code": prop.postal_code,
                "country": prop.country,
                "phone": prop.phone,
                "email": prop.email,
                "checkin_time": prop.checkin_time,
                "checkout_time": prop.checkout_time,
            },
            "room_types": [
                {
                    "id": rt.id,
                    "code": rt.code,
                    "name": rt.name,
                    "category": rt.category,
                    "bed_configuration": rt.bed_configuration,
                    "max_total_occupancy": rt.max_total_occupancy,
                    "base_price": str(rt.base_price),
                    "description": rt.description,
                }
                for rt in room_types
            ],
            "outlets": [
                {
                    "id": o.id,
                    "code": o.code,
                    "name": o.name,
                    "outlet_type": o.outlet_type,
                    "operating_hours": o.operating_hours_json,
                }
                for o in outlets
            ],
            "featured_menu": [
                {
                    "id": m.id,
                    "outlet_id": m.outlet_id,
                    "name": m.name,
                    "dietary_type": m.dietary_type,
                    "selling_price": str(m.selling_price),
                    "description": m.description,
                }
                for m in menu_items
            ],
        }
    )


@router.get("/availability", response_model=SuccessResponse[List[AvailableRoomQuote]])
async def get_public_availability(
    check_in_date: date = Query(...),
    check_out_date: date = Query(...),
    property_id: Optional[int] = Query(default=None),
    room_type_id: Optional[int] = Query(default=None),
    adults: int = Query(default=1, ge=1, le=12),
    children: int = Query(default=0, ge=0, le=10),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[AvailableRoomQuote]]:
    prop = await _active_property(db, property_id)
    quotes = await ReservationService(db).search_availability(
        property_id=prop.id,
        check_in=check_in_date,
        check_out=check_out_date,
        room_type_id=room_type_id,
        adults=adults,
        children=children,
    )
    return SuccessResponse(data=quotes)


@router.post(
    "/reservations",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[Dict[str, Any]],
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def create_public_reservation(
    payload: PublicReservationRequest,
    property_id: Optional[int] = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[Dict[str, Any]]:
    """Create a live website / WordPress reservation in MySQL with overlap locking."""
    prop = await _active_property(db, property_id)
    branch = (
        (
            await db.execute(
                select(Branch)
                .where(Branch.property_id == prop.id, Branch.is_active.is_(True))
                .order_by(Branch.is_main_branch.desc(), Branch.id.asc())
            )
        )
        .scalars()
        .first()
    )
    if branch is None:
        raise NotFoundError("Property branch not configured.")

    actor_id = await _system_actor_id(db, prop.organization_id)
    quotes = await ReservationService(db).search_availability(
        property_id=prop.id,
        check_in=payload.check_in_date,
        check_out=payload.check_out_date,
        room_type_id=payload.room_type_id,
        adults=payload.adults,
        children=payload.children,
    )
    chosen = next(
        (q for q in quotes if payload.room_id is None or q.room_id == payload.room_id), None
    )
    if chosen is None:
        raise ConflictError(
            "No rooms available for the selected category and dates.",
            code="NO_ROOMS_AVAILABLE",
        )

    rate_plan = (
        (
            await db.execute(
                select(RatePlan)
                .where(
                    RatePlan.property_id == prop.id,
                    RatePlan.room_type_id == chosen.room_type_id,
                    RatePlan.is_active.is_(True),
                )
                .order_by(RatePlan.id.asc())
            )
        )
        .scalars()
        .first()
    )
    if rate_plan is None:
        raise NotFoundError("Active rate plan not configured for room category.")

    # Match existing guest by mobile number or create new profile
    guest = (
        (
            await db.execute(
                select(Guest).where(
                    Guest.organization_id == prop.organization_id,
                    Guest.mobile_number == payload.mobile_number.strip(),
                    Guest.deleted_at.is_(None),
                )
            )
        )
        .scalars()
        .first()
    )
    if guest is None:
        guest_read = await GuestService(db).create_guest(
            organization_id=prop.organization_id,
            property_id=prop.id,
            payload=GuestCreate(
                full_name=payload.full_name.strip(),
                mobile_number=payload.mobile_number.strip(),
                email=payload.email,
            ),
        )
        guest_id = guest_read.id
    else:
        guest_id = guest.id

    res = await ReservationService(db).create_reservation(
        payload=ReservationCreate(
            property_id=prop.id,
            branch_id=branch.id,
            primary_guest_id=guest_id,
            booking_type="ONLINE",
            booking_source="WEBSITE",
            check_in_date=payload.check_in_date,
            check_out_date=payload.check_out_date,
            rooms=[
                ReservationRoomInput(
                    room_type_id=chosen.room_type_id,
                    room_id=chosen.room_id,
                    rate_plan_id=rate_plan.id,
                    adults=payload.adults,
                    children=payload.children,
                )
            ],
            special_requests=payload.special_requests,
            idempotency_key=payload.idempotency_key,
        ),
        organization_id=prop.organization_id,
        actor_id=actor_id,
    )

    return SuccessResponse(
        data={
            "booking_ref": res.booking_ref,
            "status": res.status,
            "room_number": chosen.room_number,
            "room_type_name": chosen.room_type_name,
            "check_in_date": res.check_in_date.isoformat(),
            "check_out_date": res.check_out_date.isoformat(),
            "estimated_total": str(res.estimated_total),
        }
    )


@router.post(
    "/table-reservations",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[Dict[str, Any]],
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def create_public_table_reservation(
    payload: PublicTableReservationRequest,
    property_id: Optional[int] = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[Dict[str, Any]]:
    """Book a dining table from the public website or WordPress widget."""
    prop = await _active_property(db, property_id)
    outlet_stmt = select(RestaurantOutlet).where(
        RestaurantOutlet.property_id == prop.id, RestaurantOutlet.is_active.is_(True)
    )
    if payload.outlet_id is not None:
        outlet_stmt = outlet_stmt.where(RestaurantOutlet.id == payload.outlet_id)
    outlet = (await db.execute(outlet_stmt.order_by(RestaurantOutlet.id.asc()))).scalars().first()
    if outlet is None:
        raise NotFoundError("Active restaurant outlet not found.")

    actor_id = await _system_actor_id(db, prop.organization_id)
    tr = await RestaurantService(db).create_table_reservation(
        payload=TableReservationCreate(
            outlet_id=outlet.id,
            customer_name=payload.customer_name.strip(),
            customer_phone=payload.customer_phone.strip(),
            customer_email=payload.customer_email,
            party_size=payload.party_size,
            reservation_date=payload.reservation_date,
            start_time=payload.start_time,
            end_time=payload.end_time,
            special_requests=payload.special_requests,
        ),
        actor_id=actor_id,
    )
    return SuccessResponse(
        data={
            "reservation_code": tr.reservation_code,
            "outlet_name": outlet.name,
            "reservation_date": tr.reservation_date.isoformat(),
            "start_time": tr.start_time.strftime("%H:%M"),
            "party_size": tr.party_size,
            "status": tr.status,
        }
    )
