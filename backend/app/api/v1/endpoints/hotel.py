"""Hotel PMS endpoints: Rooms, Rates, Availability, Reservations, Front Desk, and Folios."""

from datetime import date
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUserContext, require_permission
from app.schemas.common import SuccessResponse
from app.schemas.hotel import (
    AmenityCreate,
    AmenityRead,
    AvailableRoomQuote,
    CheckInRequest,
    CheckInResponse,
    CheckOutRequest,
    CheckOutResponse,
    FolioPaymentCreate,
    GuestCreate,
    GuestDocumentCreate,
    GuestDocumentRead,
    GuestFolioRead,
    GuestRead,
    GuestUpdate,
    RatePlanCreate,
    RatePlanRead,
    ReservationCancel,
    ReservationCreate,
    ReservationModify,
    ReservationRead,
    RoomChargeCreate,
    RoomCreate,
    RoomRead,
    RoomTypeCreate,
    RoomTypeRead,
    RoomTypeUpdate,
    RoomUpdate,
    SeasonalRateCreate,
    SeasonalRateRead,
)
from app.services.hotel_booking_service import FrontDeskService, ReservationService
from app.services.hotel_inventory_service import (
    GuestService,
    RatePricingService,
    RoomInventoryService,
)

router = APIRouter(tags=["Hotel PMS"])


def _default_prop(ctx: CurrentUserContext, property_id: Optional[int]) -> int:
    if property_id is not None:
        return property_id
    if ctx.user.default_property_id is not None:
        return ctx.user.default_property_id
    return 1


# --- Amenities & Room Types ---
@router.get("/amenities", response_model=SuccessResponse[List[AmenityRead]])
async def list_amenities(
    ctx: CurrentUserContext = Depends(require_permission("rooms:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[AmenityRead]]:
    items = await RoomInventoryService(db).list_amenities(ctx.user.organization_id)
    return SuccessResponse(data=items)


@router.post(
    "/amenities", status_code=status.HTTP_201_CREATED, response_model=SuccessResponse[AmenityRead]
)
async def create_amenity(
    payload: AmenityCreate,
    ctx: CurrentUserContext = Depends(require_permission("rooms:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[AmenityRead]:
    item = await RoomInventoryService(db).create_amenity(
        organization_id=ctx.user.organization_id, payload=payload
    )
    return SuccessResponse(data=item)


@router.get("/room-types", response_model=SuccessResponse[List[RoomTypeRead]])
async def list_room_types(
    property_id: Optional[int] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permission("rooms:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[RoomTypeRead]]:
    items = await RoomInventoryService(db).list_room_types(_default_prop(ctx, property_id))
    return SuccessResponse(data=items)


@router.post(
    "/room-types", status_code=status.HTTP_201_CREATED, response_model=SuccessResponse[RoomTypeRead]
)
async def create_room_type(
    payload: RoomTypeCreate,
    _: CurrentUserContext = Depends(require_permission("rooms:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[RoomTypeRead]:
    item = await RoomInventoryService(db).create_room_type(payload)
    return SuccessResponse(data=item)


@router.patch("/room-types/{room_type_id}", response_model=SuccessResponse[RoomTypeRead])
async def update_room_type(
    room_type_id: int,
    payload: RoomTypeUpdate,
    _: CurrentUserContext = Depends(require_permission("rooms:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[RoomTypeRead]:
    item = await RoomInventoryService(db).update_room_type(
        room_type_id=room_type_id, payload=payload
    )
    return SuccessResponse(data=item)


# --- Rooms ---
@router.get("/rooms", response_model=SuccessResponse[List[RoomRead]])
async def list_rooms(
    property_id: Optional[int] = Query(default=None),
    floor: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    min_price: Optional[Decimal] = Query(default=None),
    max_price: Optional[Decimal] = Query(default=None),
    search: Optional[str] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permission("rooms:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[RoomRead]]:
    items = await RoomInventoryService(db).list_rooms(
        property_id=_default_prop(ctx, property_id),
        floor=floor,
        category=category,
        status=status_filter,
        min_price=min_price,
        max_price=max_price,
        search=search,
    )
    return SuccessResponse(data=items)


@router.post(
    "/rooms", status_code=status.HTTP_201_CREATED, response_model=SuccessResponse[RoomRead]
)
async def create_room(
    payload: RoomCreate,
    _: CurrentUserContext = Depends(require_permission("rooms:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[RoomRead]:
    item = await RoomInventoryService(db).create_room(payload)
    return SuccessResponse(data=item)


@router.get("/rooms/{room_id}", response_model=SuccessResponse[RoomRead])
async def get_room(
    room_id: int,
    _: CurrentUserContext = Depends(require_permission("rooms:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[RoomRead]:
    return SuccessResponse(data=await RoomInventoryService(db).get_room(room_id))


@router.patch("/rooms/{room_id}", response_model=SuccessResponse[RoomRead])
async def update_room(
    room_id: int,
    payload: RoomUpdate,
    _: CurrentUserContext = Depends(require_permission("rooms:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[RoomRead]:
    return SuccessResponse(
        data=await RoomInventoryService(db).update_room(room_id=room_id, payload=payload)
    )


# --- Rate Plans & Seasonal Rates ---
@router.get("/rate-plans", response_model=SuccessResponse[List[RatePlanRead]])
async def list_rate_plans(
    property_id: Optional[int] = Query(default=None),
    room_type_id: Optional[int] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permission("rooms:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[RatePlanRead]]:
    items = await RatePricingService(db).list_rate_plans(
        property_id=_default_prop(ctx, property_id), room_type_id=room_type_id
    )
    return SuccessResponse(data=items)


@router.post(
    "/rate-plans", status_code=status.HTTP_201_CREATED, response_model=SuccessResponse[RatePlanRead]
)
async def create_rate_plan(
    payload: RatePlanCreate,
    _: CurrentUserContext = Depends(require_permission("rooms:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[RatePlanRead]:
    return SuccessResponse(data=await RatePricingService(db).create_rate_plan(payload))


@router.get("/seasonal-rates", response_model=SuccessResponse[List[SeasonalRateRead]])
async def list_seasonal_rates(
    property_id: Optional[int] = Query(default=None),
    room_type_id: Optional[int] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permission("rooms:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[SeasonalRateRead]]:
    items = await RatePricingService(db).list_seasonal_rates(
        property_id=_default_prop(ctx, property_id), room_type_id=room_type_id
    )
    return SuccessResponse(data=items)


@router.post(
    "/seasonal-rates",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[SeasonalRateRead],
)
async def create_seasonal_rate(
    payload: SeasonalRateCreate,
    _: CurrentUserContext = Depends(require_permission("rooms:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[SeasonalRateRead]:
    return SuccessResponse(data=await RatePricingService(db).create_seasonal_rate(payload))


# --- Availability & Reservations ---
@router.get("/availability", response_model=SuccessResponse[List[AvailableRoomQuote]])
async def search_availability(
    check_in_date: date = Query(...),
    check_out_date: date = Query(...),
    property_id: Optional[int] = Query(default=None),
    room_type_id: Optional[int] = Query(default=None),
    adults: int = Query(default=1, ge=1),
    children: int = Query(default=0, ge=0),
    ctx: CurrentUserContext = Depends(require_permission("reservations:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[AvailableRoomQuote]]:
    quotes = await ReservationService(db).search_availability(
        property_id=_default_prop(ctx, property_id),
        check_in=check_in_date,
        check_out=check_out_date,
        room_type_id=room_type_id,
        adults=adults,
        children=children,
    )
    return SuccessResponse(data=quotes)


@router.get("/reservations", response_model=SuccessResponse[List[ReservationRead]])
async def list_reservations(
    property_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: CurrentUserContext = Depends(require_permission("reservations:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[ReservationRead]]:
    items, meta = await ReservationService(db).list_reservations(
        property_id=_default_prop(ctx, property_id),
        status=status_filter,
        date_from=date_from,
        date_to=date_to,
        search=search,
        page=page,
        page_size=page_size,
    )
    return SuccessResponse(data=items, meta=meta)


@router.post(
    "/reservations",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[ReservationRead],
)
async def create_reservation(
    payload: ReservationCreate,
    ctx: CurrentUserContext = Depends(require_permission("reservations:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[ReservationRead]:
    res = await ReservationService(db).create_reservation(
        payload=payload, organization_id=ctx.user.organization_id, actor_id=ctx.user.id
    )
    return SuccessResponse(data=ReservationRead.model_validate(res))


@router.get("/reservations/{reservation_id}", response_model=SuccessResponse[ReservationRead])
async def get_reservation(
    reservation_id: int,
    _: CurrentUserContext = Depends(require_permission("reservations:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[ReservationRead]:
    return SuccessResponse(data=await ReservationService(db).get_reservation(reservation_id))


@router.patch("/reservations/{reservation_id}", response_model=SuccessResponse[ReservationRead])
async def modify_reservation(
    reservation_id: int,
    payload: ReservationModify,
    ctx: CurrentUserContext = Depends(require_permission("reservations:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[ReservationRead]:
    res = await ReservationService(db).modify_reservation(
        reservation_id=reservation_id,
        payload=payload,
        organization_id=ctx.user.organization_id,
        actor_id=ctx.user.id,
    )
    return SuccessResponse(data=res)


@router.post(
    "/reservations/{reservation_id}/cancel", response_model=SuccessResponse[ReservationRead]
)
async def cancel_reservation(
    reservation_id: int,
    payload: ReservationCancel,
    ctx: CurrentUserContext = Depends(require_permission("reservations:cancel")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[ReservationRead]:
    res = await ReservationService(db).cancel_reservation(
        reservation_id=reservation_id,
        payload=payload,
        organization_id=ctx.user.organization_id,
        actor_id=ctx.user.id,
    )
    return SuccessResponse(data=res)


# --- Guests & Identity Documents ---
@router.get("/guests", response_model=SuccessResponse[List[GuestRead]])
async def list_guests(
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: CurrentUserContext = Depends(require_permission("guests:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[GuestRead]]:
    items, meta = await GuestService(db).list_guests(
        organization_id=ctx.user.organization_id,
        search=search,
        page=page,
        page_size=page_size,
    )
    return SuccessResponse(data=items, meta=meta)


@router.post(
    "/guests", status_code=status.HTTP_201_CREATED, response_model=SuccessResponse[GuestRead]
)
async def create_guest(
    payload: GuestCreate,
    property_id: Optional[int] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permission("guests:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[GuestRead]:
    guest = await GuestService(db).create_guest(
        organization_id=ctx.user.organization_id,
        property_id=_default_prop(ctx, property_id),
        payload=payload,
    )
    return SuccessResponse(data=guest)


@router.get("/guests/{guest_id}", response_model=SuccessResponse[GuestRead])
async def get_guest(
    guest_id: int,
    ctx: CurrentUserContext = Depends(require_permission("guests:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[GuestRead]:
    return SuccessResponse(
        data=await GuestService(db).get_guest(
            guest_id=guest_id, organization_id=ctx.user.organization_id
        )
    )


@router.patch("/guests/{guest_id}", response_model=SuccessResponse[GuestRead])
async def update_guest(
    guest_id: int,
    payload: GuestUpdate,
    ctx: CurrentUserContext = Depends(require_permission("guests:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[GuestRead]:
    return SuccessResponse(
        data=await GuestService(db).update_guest(
            guest_id=guest_id, organization_id=ctx.user.organization_id, payload=payload
        )
    )


@router.get("/guests/{guest_id}/stays", response_model=SuccessResponse[List[ReservationRead]])
async def get_guest_stays(
    guest_id: int,
    ctx: CurrentUserContext = Depends(require_permission("guests:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[ReservationRead]]:
    return SuccessResponse(
        data=await GuestService(db).get_stay_history(
            guest_id=guest_id, organization_id=ctx.user.organization_id
        )
    )


@router.post(
    "/guests/{guest_id}/documents",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[GuestDocumentRead],
)
async def add_guest_document(
    guest_id: int,
    payload: GuestDocumentCreate,
    ctx: CurrentUserContext = Depends(require_permission("guest_documents:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[GuestDocumentRead]:
    doc = await GuestService(db).add_document(
        guest_id=guest_id,
        organization_id=ctx.user.organization_id,
        payload=payload,
        actor_id=ctx.user.id,
    )
    return SuccessResponse(data=doc)


@router.get("/guests/{guest_id}/documents", response_model=SuccessResponse[List[GuestDocumentRead]])
async def list_guest_documents(
    guest_id: int,
    reveal: bool = Query(default=False),
    ctx: CurrentUserContext = Depends(require_permission("guests:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[GuestDocumentRead]]:
    can_reveal = reveal and ctx.has_permission("guest_documents:view_sensitive")
    docs = await GuestService(db).list_documents(
        guest_id=guest_id,
        organization_id=ctx.user.organization_id,
        reveal_sensitive=can_reveal,
        actor_id=ctx.user.id,
    )
    return SuccessResponse(data=docs)


# --- Front Desk Check-In / Check-Out & Folios ---
@router.post("/check-in", response_model=SuccessResponse[CheckInResponse])
async def check_in(
    payload: CheckInRequest,
    ctx: CurrentUserContext = Depends(require_permission("front_desk:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[CheckInResponse]:
    res = await FrontDeskService(db).check_in(
        payload=payload, organization_id=ctx.user.organization_id, actor_id=ctx.user.id
    )
    return SuccessResponse(data=res)


@router.post("/check-out", response_model=SuccessResponse[CheckOutResponse])
async def check_out(
    payload: CheckOutRequest,
    ctx: CurrentUserContext = Depends(require_permission("front_desk:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[CheckOutResponse]:
    res = await FrontDeskService(db).check_out(
        payload=payload,
        organization_id=ctx.user.organization_id,
        actor_id=ctx.user.id,
        can_override_balance=ctx.has_permission("checkout:override_balance"),
    )
    return SuccessResponse(data=res)


@router.get("/guest-folios", response_model=SuccessResponse[List[GuestFolioRead]])
async def list_guest_folios(
    property_id: Optional[int] = Query(default=None),
    reservation_id: Optional[int] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permission("folios:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[GuestFolioRead]]:
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload

    from app.models.hotel import GuestFolio

    pid = _default_prop(ctx, property_id)
    stmt = (
        select(GuestFolio)
        .options(selectinload(GuestFolio.transactions))
        .where(GuestFolio.property_id == pid)
        .order_by(GuestFolio.id.desc())
    )
    if reservation_id is not None:
        stmt = stmt.where(GuestFolio.reservation_id == reservation_id)
    rows = (await db.execute(stmt)).scalars().all()
    return SuccessResponse(data=[GuestFolioRead.model_validate(r) for r in rows])


@router.get("/guest-folios/{folio_id}", response_model=SuccessResponse[GuestFolioRead])
async def get_guest_folio(
    folio_id: int,
    _: CurrentUserContext = Depends(require_permission("folios:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[GuestFolioRead]:
    return SuccessResponse(data=await FrontDeskService(db).get_folio(folio_id))


@router.post("/guest-folios/{folio_id}/payments", response_model=SuccessResponse[GuestFolioRead])
async def post_folio_payment(
    folio_id: int,
    payload: FolioPaymentCreate,
    ctx: CurrentUserContext = Depends(require_permission("payments:manage_payments")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[GuestFolioRead]:
    folio = await FrontDeskService(db).post_folio_payment(
        folio_id=folio_id, payload=payload, actor_id=ctx.user.id
    )
    return SuccessResponse(data=folio)


@router.post(
    "/room-charges",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[GuestFolioRead],
)
async def post_room_charge(
    payload: RoomChargeCreate,
    ctx: CurrentUserContext = Depends(require_permission("folios:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[GuestFolioRead]:
    folio = await FrontDeskService(db).post_room_charge(
        payload=payload, organization_id=ctx.user.organization_id, actor_id=ctx.user.id
    )
    return SuccessResponse(data=folio)
