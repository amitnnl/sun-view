"""System management endpoints: Properties, Branches, Notifications, Settings & Global Search."""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.core.permissions import CurrentUserContext, get_current_user, require_permission
from app.core.security import utc_now
from app.models.auth import Branch, Property
from app.models.finance import Invoice
from app.models.hotel import Guest, Reservation, Room
from app.models.pos import Order
from app.models.system import Notification, Setting
from app.schemas.common import OrmSchema, SuccessResponse

router = APIRouter(tags=["System & Configuration"])


class PropertyRead(OrmSchema):
    id: int
    organization_id: int
    code: str
    name: str
    legal_entity_name: str
    gstin: Optional[str]
    state_code: str
    address_line1: str
    city: str
    state: str
    country: str
    postal_code: str
    phone: str
    email: str
    timezone: str
    checkin_time: str
    checkout_time: str
    is_active: bool


class PropertyUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    legal_entity_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    gstin: Optional[str] = Field(default=None, max_length=15)
    state_code: Optional[str] = Field(default=None, max_length=5)
    phone: Optional[str] = Field(default=None, max_length=30)
    email: Optional[str] = Field(default=None, max_length=150)
    timezone: Optional[str] = Field(default=None, max_length=64)
    checkin_time: Optional[str] = Field(default=None, max_length=8)
    checkout_time: Optional[str] = Field(default=None, max_length=8)


class BranchRead(OrmSchema):
    id: int
    property_id: int
    code: str
    name: str
    is_main_branch: bool
    is_active: bool


class NotificationRead(OrmSchema):
    id: int
    property_id: Optional[int]
    event_type: str
    title: str
    body: str
    status: str
    read_at: Optional[Any]


class SettingRead(OrmSchema):
    id: int
    property_id: Optional[int]
    outlet_id: Optional[int]
    setting_key: str
    setting_value: Dict[str, Any]


class SettingUpsert(BaseModel):
    property_id: Optional[int] = None
    outlet_id: Optional[int] = None
    setting_key: str = Field(min_length=2, max_length=100)
    setting_value: Dict[str, Any]


class GlobalSearchHit(BaseModel):
    kind: str
    id: int
    title: str
    subtitle: str
    href: str


@router.get("/properties", response_model=SuccessResponse[List[PropertyRead]])
async def list_properties(
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[PropertyRead]]:
    rows = (
        (
            await db.execute(
                select(Property)
                .where(Property.organization_id == ctx.user.organization_id)
                .order_by(Property.id.asc())
            )
        )
        .scalars()
        .all()
    )
    return SuccessResponse(data=[PropertyRead.model_validate(r) for r in rows])


@router.patch("/properties/{property_id}", response_model=SuccessResponse[PropertyRead])
async def update_property(
    property_id: int,
    payload: PropertyUpdate,
    ctx: CurrentUserContext = Depends(require_permission("settings:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[PropertyRead]:
    prop = (
        await db.execute(
            select(Property).where(
                Property.id == property_id, Property.organization_id == ctx.user.organization_id
            )
        )
    ).scalar_one_or_none()
    if prop is None:
        raise NotFoundError("Property not found.")
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(prop, k, v)
    await db.commit()
    await db.refresh(prop)
    return SuccessResponse(data=PropertyRead.model_validate(prop))


@router.get("/branches", response_model=SuccessResponse[List[BranchRead]])
async def list_branches(
    property_id: Optional[int] = Query(default=None),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[BranchRead]]:
    pid = property_id if property_id is not None else (ctx.user.default_property_id or 1)
    rows = (
        (
            await db.execute(
                select(Branch).where(Branch.property_id == pid).order_by(Branch.id.asc())
            )
        )
        .scalars()
        .all()
    )
    return SuccessResponse(data=[BranchRead.model_validate(r) for r in rows])


@router.get("/notifications", response_model=SuccessResponse[List[NotificationRead]])
async def list_notifications(
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[NotificationRead]]:
    rows = (
        (
            await db.execute(
                select(Notification)
                .where(
                    Notification.organization_id == ctx.user.organization_id,
                    or_(Notification.user_id.is_(None), Notification.user_id == ctx.user.id),
                )
                .order_by(Notification.id.desc())
                .limit(20)
            )
        )
        .scalars()
        .all()
    )
    return SuccessResponse(data=[NotificationRead.model_validate(r) for r in rows])


@router.post("/notifications/{notification_id}/read", response_model=SuccessResponse[dict])
async def mark_notification_read(
    notification_id: int,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[dict]:
    notif = (
        await db.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.organization_id == ctx.user.organization_id,
            )
        )
    ).scalar_one_or_none()
    if notif is not None:
        notif.read_at = utc_now()
        notif.status = "READ"
        await db.commit()
    return SuccessResponse(data={"read": True})


@router.get("/system/settings", response_model=SuccessResponse[List[SettingRead]])
async def list_settings(
    property_id: Optional[int] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permission("settings:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[SettingRead]]:
    stmt = select(Setting).where(Setting.organization_id == ctx.user.organization_id)
    if property_id is not None:
        stmt = stmt.where(or_(Setting.property_id.is_(None), Setting.property_id == property_id))
    rows = (await db.execute(stmt.order_by(Setting.setting_key.asc()))).scalars().all()
    return SuccessResponse(data=[SettingRead.model_validate(r) for r in rows])


@router.put("/system/settings", response_model=SuccessResponse[SettingRead])
async def upsert_setting(
    payload: SettingUpsert,
    ctx: CurrentUserContext = Depends(require_permission("settings:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[SettingRead]:
    stmt = select(Setting).where(
        Setting.organization_id == ctx.user.organization_id,
        Setting.property_id == payload.property_id,
        Setting.outlet_id == payload.outlet_id,
        Setting.setting_key == payload.setting_key,
    )
    row = (await db.execute(stmt)).scalar_one_or_none()
    if row is None:
        row = Setting(
            organization_id=ctx.user.organization_id,
            property_id=payload.property_id,
            outlet_id=payload.outlet_id,
            setting_key=payload.setting_key,
            setting_value=payload.setting_value,
            updated_by=ctx.user.id,
        )
        db.add(row)
    else:
        row.setting_value = payload.setting_value
        row.updated_by = ctx.user.id
    await db.commit()
    await db.refresh(row)
    return SuccessResponse(data=SettingRead.model_validate(row))


@router.get("/search", response_model=SuccessResponse[List[GlobalSearchHit]])
async def global_search(
    q: str = Query(min_length=2, max_length=60),
    property_id: Optional[int] = Query(default=None),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[GlobalSearchHit]]:
    term = f"%{q.strip()}%"
    pid = property_id if property_id is not None else (ctx.user.default_property_id or 1)
    hits: List[GlobalSearchHit] = []

    if ctx.has_permission("rooms:view"):
        rooms = (
            (
                await db.execute(
                    select(Room)
                    .where(Room.property_id == pid, Room.room_number.ilike(term))
                    .limit(5)
                )
            )
            .scalars()
            .all()
        )
        for r in rooms:
            hits.append(
                GlobalSearchHit(
                    kind="ROOM",
                    id=r.id,
                    title=f"Room {r.room_number}",
                    subtitle=f"Floor {r.floor_number} • {r.status}",
                    href=f"/hotel/rooms/{r.id}",
                )
            )

    if ctx.has_permission("reservations:view"):
        res_rows = (
            (
                await db.execute(
                    select(Reservation)
                    .where(Reservation.property_id == pid, Reservation.booking_ref.ilike(term))
                    .limit(5)
                )
            )
            .scalars()
            .all()
        )
        for r in res_rows:
            hits.append(
                GlobalSearchHit(
                    kind="RESERVATION",
                    id=r.id,
                    title=r.booking_ref,
                    subtitle=f"{r.check_in_date} -> {r.check_out_date} ({r.status})",
                    href="/hotel/reservations",
                )
            )

    if ctx.has_permission("guests:view"):
        guests = (
            (
                await db.execute(
                    select(Guest)
                    .where(
                        Guest.organization_id == ctx.user.organization_id,
                        or_(
                            Guest.full_name.ilike(term),
                            Guest.mobile_number.ilike(term),
                            Guest.guest_code.ilike(term),
                        ),
                    )
                    .limit(5)
                )
            )
            .scalars()
            .all()
        )
        for g in guests:
            hits.append(
                GlobalSearchHit(
                    kind="GUEST",
                    id=g.id,
                    title=g.full_name,
                    subtitle=f"{g.guest_code} • {g.mobile_number}",
                    href=f"/hotel/guests/{g.id}",
                )
            )

    if ctx.has_permission("pos:view"):
        orders = (
            (
                await db.execute(
                    select(Order)
                    .where(Order.property_id == pid, Order.order_number.ilike(term))
                    .limit(5)
                )
            )
            .scalars()
            .all()
        )
        for o in orders:
            hits.append(
                GlobalSearchHit(
                    kind="ORDER",
                    id=o.id,
                    title=o.order_number,
                    subtitle=f"{o.order_type} • ₹{o.grand_total} ({o.status})",
                    href="/pos",
                )
            )

    if ctx.has_permission("invoices:view"):
        invoices = (
            (
                await db.execute(
                    select(Invoice)
                    .where(Invoice.property_id == pid, Invoice.invoice_number.ilike(term))
                    .limit(5)
                )
            )
            .scalars()
            .all()
        )
        for inv in invoices:
            hits.append(
                GlobalSearchHit(
                    kind="INVOICE",
                    id=inv.id,
                    title=inv.invoice_number,
                    subtitle=f"{inv.source_type} • ₹{inv.grand_total} ({inv.status})",
                    href="/finance/invoices",
                )
            )

    return SuccessResponse(data=hits)
