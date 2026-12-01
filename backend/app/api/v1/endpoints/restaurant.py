"""Restaurant endpoints: Outlets, Areas, Stations, Floor Map, Reservations, Waitlist, and Menu."""

from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUserContext, require_permission
from app.schemas.common import SuccessResponse
from app.schemas.restaurant import (
    AreaCreate,
    AreaRead,
    KitchenStationCreate,
    KitchenStationRead,
    MenuAddonCreate,
    MenuAddonRead,
    MenuCategoryCreate,
    MenuCategoryRead,
    MenuItemCreate,
    MenuItemRead,
    MenuItemUpdate,
    OutletCreate,
    OutletRead,
    TableCreate,
    TableRead,
    TableReservationCreate,
    TableReservationRead,
    TableReservationStatusUpdate,
    TableUpdate,
    WaitlistCreate,
    WaitlistRead,
)
from app.services.restaurant_service import RestaurantService

router = APIRouter(tags=["Restaurant & Menu"])


def _default_prop(ctx: CurrentUserContext, property_id: Optional[int]) -> int:
    return property_id if property_id is not None else (ctx.user.default_property_id or 1)


@router.get("/outlets", response_model=SuccessResponse[List[OutletRead]])
async def list_outlets(
    property_id: Optional[int] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permission("restaurant:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[OutletRead]]:
    return SuccessResponse(
        data=await RestaurantService(db).list_outlets(_default_prop(ctx, property_id))
    )


@router.post(
    "/outlets",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[OutletRead],
)
async def create_outlet(
    payload: OutletCreate,
    _: CurrentUserContext = Depends(require_permission("restaurant:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[OutletRead]:
    return SuccessResponse(data=await RestaurantService(db).create_outlet(payload))


@router.get("/outlets/{outlet_id}/areas", response_model=SuccessResponse[List[AreaRead]])
async def list_areas(
    outlet_id: int,
    _: CurrentUserContext = Depends(require_permission("restaurant:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[AreaRead]]:
    return SuccessResponse(data=await RestaurantService(db).list_areas(outlet_id))


@router.post(
    "/outlets/{outlet_id}/areas",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[AreaRead],
)
async def create_area(
    outlet_id: int,
    payload: AreaCreate,
    _: CurrentUserContext = Depends(require_permission("restaurant:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[AreaRead]:
    return SuccessResponse(
        data=await RestaurantService(db).create_area(
            payload.model_copy(update={"outlet_id": outlet_id})
        )
    )


@router.get(
    "/outlets/{outlet_id}/stations",
    response_model=SuccessResponse[List[KitchenStationRead]],
)
async def list_stations(
    outlet_id: int,
    _: CurrentUserContext = Depends(require_permission("restaurant:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[KitchenStationRead]]:
    return SuccessResponse(data=await RestaurantService(db).list_stations(outlet_id))


@router.post(
    "/outlets/{outlet_id}/stations",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[KitchenStationRead],
)
async def create_station(
    outlet_id: int,
    payload: KitchenStationCreate,
    _: CurrentUserContext = Depends(require_permission("restaurant:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[KitchenStationRead]:
    return SuccessResponse(
        data=await RestaurantService(db).create_station(
            payload.model_copy(update={"outlet_id": outlet_id})
        )
    )


# --- Tables ---
@router.get("/tables", response_model=SuccessResponse[List[TableRead]])
async def list_tables(
    outlet_id: int = Query(...),
    area_id: Optional[int] = Query(default=None),
    _: CurrentUserContext = Depends(require_permission("tables:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[TableRead]]:
    return SuccessResponse(
        data=await RestaurantService(db).list_tables(outlet_id=outlet_id, area_id=area_id)
    )


@router.post(
    "/tables",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[TableRead],
)
async def create_table(
    payload: TableCreate,
    _: CurrentUserContext = Depends(require_permission("tables:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[TableRead]:
    return SuccessResponse(data=await RestaurantService(db).create_table(payload))


@router.patch("/tables/{table_id}", response_model=SuccessResponse[TableRead])
async def update_table(
    table_id: int,
    payload: TableUpdate,
    _: CurrentUserContext = Depends(require_permission("tables:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[TableRead]:
    return SuccessResponse(
        data=await RestaurantService(db).update_table(table_id=table_id, payload=payload)
    )


# --- Table Reservations & Waitlist ---
@router.get("/table-reservations", response_model=SuccessResponse[List[TableReservationRead]])
async def list_table_reservations(
    outlet_id: int = Query(...),
    reservation_date: Optional[date] = Query(default=None),
    _: CurrentUserContext = Depends(require_permission("table_reservations:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[TableReservationRead]]:
    return SuccessResponse(
        data=await RestaurantService(db).list_table_reservations(
            outlet_id=outlet_id, reservation_date=reservation_date
        )
    )


@router.post(
    "/table-reservations",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[TableReservationRead],
)
async def create_table_reservation(
    payload: TableReservationCreate,
    ctx: CurrentUserContext = Depends(require_permission("table_reservations:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[TableReservationRead]:
    return SuccessResponse(
        data=await RestaurantService(db).create_table_reservation(
            payload=payload, actor_id=ctx.user.id
        )
    )


@router.patch(
    "/table-reservations/{reservation_id}/status",
    response_model=SuccessResponse[TableReservationRead],
)
async def update_table_reservation_status(
    reservation_id: int,
    payload: TableReservationStatusUpdate,
    _: CurrentUserContext = Depends(require_permission("table_reservations:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[TableReservationRead]:
    return SuccessResponse(
        data=await RestaurantService(db).update_table_reservation_status(
            reservation_id=reservation_id, payload=payload
        )
    )


@router.get("/table-waitlists", response_model=SuccessResponse[List[WaitlistRead]])
async def list_waitlist(
    outlet_id: int = Query(...),
    _: CurrentUserContext = Depends(require_permission("table_reservations:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[WaitlistRead]]:
    return SuccessResponse(data=await RestaurantService(db).list_waitlist(outlet_id))


@router.post(
    "/table-waitlists",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[WaitlistRead],
)
async def add_to_waitlist(
    payload: WaitlistCreate,
    _: CurrentUserContext = Depends(require_permission("table_reservations:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[WaitlistRead]:
    return SuccessResponse(data=await RestaurantService(db).add_to_waitlist(payload))


# --- Menu ---
@router.get("/menu/categories", response_model=SuccessResponse[List[MenuCategoryRead]])
async def list_menu_categories(
    outlet_id: int = Query(...),
    _: CurrentUserContext = Depends(require_permission("menu:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[MenuCategoryRead]]:
    return SuccessResponse(data=await RestaurantService(db).list_categories(outlet_id))


@router.post(
    "/menu/categories",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[MenuCategoryRead],
)
async def create_menu_category(
    payload: MenuCategoryCreate,
    _: CurrentUserContext = Depends(require_permission("menu:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[MenuCategoryRead]:
    return SuccessResponse(data=await RestaurantService(db).create_category(payload))


@router.post(
    "/menu/addons",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[MenuAddonRead],
)
async def create_menu_addon(
    payload: MenuAddonCreate,
    _: CurrentUserContext = Depends(require_permission("menu:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[MenuAddonRead]:
    return SuccessResponse(data=await RestaurantService(db).create_addon(payload))


@router.get("/menu/items", response_model=SuccessResponse[List[MenuItemRead]])
async def list_menu_items(
    outlet_id: int = Query(...),
    category_id: Optional[int] = Query(default=None),
    available_only: bool = Query(default=False),
    _: CurrentUserContext = Depends(require_permission("menu:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[MenuItemRead]]:
    return SuccessResponse(
        data=await RestaurantService(db).list_menu_items(
            outlet_id=outlet_id, category_id=category_id, available_only=available_only
        )
    )


@router.post(
    "/menu/items",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[MenuItemRead],
)
async def create_menu_item(
    payload: MenuItemCreate,
    _: CurrentUserContext = Depends(require_permission("menu:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[MenuItemRead]:
    return SuccessResponse(data=await RestaurantService(db).create_menu_item(payload))


@router.patch("/menu/items/{item_id}", response_model=SuccessResponse[MenuItemRead])
async def update_menu_item(
    item_id: int,
    payload: MenuItemUpdate,
    _: CurrentUserContext = Depends(require_permission("menu:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[MenuItemRead]:
    return SuccessResponse(
        data=await RestaurantService(db).update_menu_item(item_id=item_id, payload=payload)
    )
