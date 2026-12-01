"""Restaurant configuration, floor plan, table reservations, waitlist, and menu services."""

from datetime import date
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.security import utc_now
from app.models.pos import Order
from app.models.restaurant import (
    KitchenStation,
    MenuAddon,
    MenuCategory,
    MenuItem,
    MenuItemAddon,
    MenuVariant,
    RestaurantArea,
    RestaurantOutlet,
    RestaurantTable,
    TableReservation,
    TableWaitlist,
)
from app.repositories.restaurant import (
    OutletRepository,
    TableRepository,
    list_menu_items_for_outlet,
    list_table_reservations_for_outlet,
)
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
from app.services.sequence_service import DocumentSequenceService


class RestaurantService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.outlets = OutletRepository(db)
        self.tables = TableRepository(db)

    # --- Outlets, Areas & Stations ---
    async def list_outlets(self, property_id: int) -> List[OutletRead]:
        items = await self.outlets.list_outlets(property_id)
        return [OutletRead.model_validate(o) for o in items]

    async def create_outlet(self, payload: OutletCreate) -> OutletRead:
        existing = (
            await self.db.execute(
                select(RestaurantOutlet).where(
                    RestaurantOutlet.property_id == payload.property_id,
                    RestaurantOutlet.code == payload.code.strip().upper(),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError("Outlet code already exists.", code="OUTLET_EXISTS")

        outlet = RestaurantOutlet(
            property_id=payload.property_id,
            branch_id=payload.branch_id,
            code=payload.code.strip().upper(),
            name=payload.name.strip(),
            outlet_type=payload.outlet_type,
            operating_hours_json=payload.operating_hours_json,
            service_charge_percent=payload.service_charge_percent,
            default_tax_category_id=payload.default_tax_category_id,
            inventory_deduction_mode=payload.inventory_deduction_mode,
            allow_negative_stock=payload.allow_negative_stock,
        )
        self.db.add(outlet)
        await self.db.commit()
        await self.db.refresh(outlet)
        return OutletRead.model_validate(outlet)

    async def list_areas(self, outlet_id: int) -> List[AreaRead]:
        rows = (
            (
                await self.db.execute(
                    select(RestaurantArea)
                    .where(
                        RestaurantArea.outlet_id == outlet_id, RestaurantArea.is_active.is_(True)
                    )
                    .order_by(RestaurantArea.sort_order.asc())
                )
            )
            .scalars()
            .all()
        )
        return [AreaRead.model_validate(a) for a in rows]

    async def create_area(self, payload: AreaCreate) -> AreaRead:
        area = RestaurantArea(
            outlet_id=payload.outlet_id,
            name=payload.name.strip(),
            floor_layout_json=payload.floor_layout_json,
            sort_order=payload.sort_order,
        )
        self.db.add(area)
        await self.db.commit()
        await self.db.refresh(area)
        return AreaRead.model_validate(area)

    async def list_stations(self, outlet_id: int) -> List[KitchenStationRead]:
        rows = (
            (
                await self.db.execute(
                    select(KitchenStation)
                    .where(
                        KitchenStation.outlet_id == outlet_id, KitchenStation.is_active.is_(True)
                    )
                    .order_by(KitchenStation.id.asc())
                )
            )
            .scalars()
            .all()
        )
        return [KitchenStationRead.model_validate(s) for s in rows]

    async def create_station(self, payload: KitchenStationCreate) -> KitchenStationRead:
        station = KitchenStation(
            outlet_id=payload.outlet_id,
            code=payload.code.strip().upper(),
            name=payload.name.strip(),
            printer_identifier=payload.printer_identifier,
        )
        self.db.add(station)
        await self.db.commit()
        await self.db.refresh(station)
        return KitchenStationRead.model_validate(station)

    # --- Tables & Floor Map ---
    async def list_tables(
        self, *, outlet_id: int, area_id: Optional[int] = None
    ) -> List[TableRead]:
        tables = await self.tables.list_tables(outlet_id=outlet_id, area_id=area_id)
        order_ids = [t.current_order_id for t in tables if t.current_order_id is not None]
        orders_map: dict[int, Order] = {}
        if order_ids:
            orders = (
                (await self.db.execute(select(Order).where(Order.id.in_(order_ids))))
                .scalars()
                .all()
            )
            orders_map = {o.id: o for o in orders}

        result: List[TableRead] = []
        for t in tables:
            dto = TableRead.model_validate(t)
            if t.current_order_id and t.current_order_id in orders_map:
                ord_obj = orders_map[t.current_order_id]
                dto.current_guest_count = ord_obj.guest_count
                dto.current_bill_amount = Decimal(ord_obj.grand_total)
            result.append(dto)
        return result

    async def create_table(self, payload: TableCreate) -> TableRead:
        existing = (
            await self.db.execute(
                select(RestaurantTable).where(
                    RestaurantTable.outlet_id == payload.outlet_id,
                    RestaurantTable.table_number == payload.table_number.strip(),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError("Table number already exists in outlet.", code="TABLE_EXISTS")

        tbl = RestaurantTable(
            outlet_id=payload.outlet_id,
            area_id=payload.area_id,
            table_number=payload.table_number.strip(),
            seating_capacity=payload.seating_capacity,
            shape=payload.shape,
            pos_x=payload.pos_x,
            pos_y=payload.pos_y,
            width=payload.width,
            height=payload.height,
        )
        self.db.add(tbl)
        await self.db.commit()
        await self.db.refresh(tbl)
        return TableRead.model_validate(tbl)

    async def update_table(self, *, table_id: int, payload: TableUpdate) -> TableRead:
        tbl = await self.tables.get_by_id(table_id)
        if tbl is None:
            raise NotFoundError("Table not found.", code="TABLE_NOT_FOUND")
        for field, val in payload.model_dump(exclude_unset=True).items():
            setattr(tbl, field, val)
        await self.db.commit()
        await self.db.refresh(tbl)
        return TableRead.model_validate(tbl)

    # --- Table Reservations & Waitlist ---
    async def list_table_reservations(
        self, *, outlet_id: int, reservation_date: Optional[date] = None
    ) -> List[TableReservationRead]:
        rows = await list_table_reservations_for_outlet(
            self.db, outlet_id=outlet_id, reservation_date=reservation_date
        )
        return [TableReservationRead.model_validate(r) for r in rows]

    async def create_table_reservation(
        self, *, payload: TableReservationCreate, actor_id: int
    ) -> TableReservationRead:
        outlet = await self.outlets.get_by_id(payload.outlet_id)
        if outlet is None:
            raise NotFoundError("Outlet not found.", code="OUTLET_NOT_FOUND")

        if payload.table_id is not None:
            tbl = await self.tables.lock_table(payload.table_id)
            if tbl is None or tbl.outlet_id != payload.outlet_id:
                raise NotFoundError("Table not found for outlet.", code="TABLE_NOT_FOUND")
            if payload.party_size > tbl.seating_capacity:
                raise ValidationDomainError(
                    f"Party size ({payload.party_size}) exceeds table capacity "
                    f"({tbl.seating_capacity})."
                )
            # Check overlapping slots under table lock
            overlapping = (
                await self.db.execute(
                    select(TableReservation).where(
                        TableReservation.table_id == payload.table_id,
                        TableReservation.reservation_date == payload.reservation_date,
                        TableReservation.status.in_(["PENDING", "CONFIRMED", "SEATED"]),
                        TableReservation.start_time < payload.end_time,
                        TableReservation.end_time > payload.start_time,
                    )
                )
            ).scalar_one_or_none()
            if overlapping is not None:
                raise ConflictError(
                    "Table is already reserved during the requested time slot.",
                    code="TABLE_RESERVATION_OVERLAP",
                )

        code = await DocumentSequenceService.next_number(
            self.db,
            property_id=outlet.property_id,
            doc_type="BOOKING",
            default_prefix="TBL-",
            padding=5,
        )
        res = TableReservation(
            outlet_id=payload.outlet_id,
            table_id=payload.table_id,
            reservation_code=code,
            customer_name=payload.customer_name.strip(),
            customer_phone=payload.customer_phone.strip(),
            customer_email=payload.customer_email,
            guest_id=payload.guest_id,
            party_size=payload.party_size,
            reservation_date=payload.reservation_date,
            start_time=payload.start_time,
            end_time=payload.end_time,
            status="CONFIRMED",
            special_requests=payload.special_requests,
            created_by=actor_id,
        )
        self.db.add(res)
        await self.db.commit()
        await self.db.refresh(res)
        return TableReservationRead.model_validate(res)

    async def update_table_reservation_status(
        self, *, reservation_id: int, payload: TableReservationStatusUpdate
    ) -> TableReservationRead:
        res = (
            await self.db.execute(
                select(TableReservation).where(TableReservation.id == reservation_id)
            )
        ).scalar_one_or_none()
        if res is None:
            raise NotFoundError("Table reservation not found.")
        if payload.table_id is not None:
            res.table_id = payload.table_id
        res.status = payload.status
        if payload.status == "SEATED" and res.table_id is not None:
            tbl = await self.tables.lock_table(res.table_id)
            if tbl is not None:
                tbl.status = "OCCUPIED"
                tbl.occupied_since = utc_now()
        await self.db.commit()
        await self.db.refresh(res)
        return TableReservationRead.model_validate(res)

    async def add_to_waitlist(self, payload: WaitlistCreate) -> WaitlistRead:
        entry = TableWaitlist(
            outlet_id=payload.outlet_id,
            customer_name=payload.customer_name.strip(),
            customer_phone=payload.customer_phone.strip(),
            party_size=payload.party_size,
            estimated_wait_minutes=payload.estimated_wait_minutes,
            notes=payload.notes,
        )
        self.db.add(entry)
        await self.db.commit()
        await self.db.refresh(entry)
        return WaitlistRead.model_validate(entry)

    async def list_waitlist(self, outlet_id: int) -> List[WaitlistRead]:
        rows = (
            (
                await self.db.execute(
                    select(TableWaitlist)
                    .where(TableWaitlist.outlet_id == outlet_id, TableWaitlist.status == "WAITING")
                    .order_by(TableWaitlist.joined_at.asc())
                )
            )
            .scalars()
            .all()
        )
        return [WaitlistRead.model_validate(w) for w in rows]

    # --- Menu Categories, Items, Variants & Add-ons ---
    async def list_categories(self, outlet_id: int) -> List[MenuCategoryRead]:
        rows = (
            (
                await self.db.execute(
                    select(MenuCategory)
                    .where(MenuCategory.outlet_id == outlet_id, MenuCategory.deleted_at.is_(None))
                    .order_by(MenuCategory.sort_order.asc(), MenuCategory.name.asc())
                )
            )
            .scalars()
            .all()
        )
        return [MenuCategoryRead.model_validate(c) for c in rows]

    async def create_category(self, payload: MenuCategoryCreate) -> MenuCategoryRead:
        cat = MenuCategory(
            outlet_id=payload.outlet_id,
            parent_id=payload.parent_id,
            name=payload.name.strip(),
            description=payload.description,
            sort_order=payload.sort_order,
        )
        self.db.add(cat)
        await self.db.commit()
        await self.db.refresh(cat)
        return MenuCategoryRead.model_validate(cat)

    async def create_addon(self, payload: MenuAddonCreate) -> MenuAddonRead:
        addon = MenuAddon(
            outlet_id=payload.outlet_id,
            name=payload.name.strip(),
            addon_type=payload.addon_type,
            price=payload.price,
            tax_category_id=payload.tax_category_id,
        )
        self.db.add(addon)
        await self.db.commit()
        await self.db.refresh(addon)
        return MenuAddonRead.model_validate(addon)

    async def list_menu_items(
        self,
        *,
        outlet_id: int,
        category_id: Optional[int] = None,
        available_only: bool = False,
    ) -> List[MenuItemRead]:
        items = await list_menu_items_for_outlet(
            self.db, outlet_id=outlet_id, category_id=category_id, available_only=available_only
        )
        return [MenuItemRead.model_validate(i) for i in items]

    async def create_menu_item(self, payload: MenuItemCreate) -> MenuItemRead:
        existing = (
            await self.db.execute(
                select(MenuItem).where(
                    MenuItem.outlet_id == payload.outlet_id,
                    MenuItem.sku == payload.sku.strip().upper(),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError("Menu item SKU already exists in outlet.", code="MENU_SKU_EXISTS")

        item = MenuItem(
            outlet_id=payload.outlet_id,
            category_id=payload.category_id,
            kitchen_station_id=payload.kitchen_station_id,
            sku=payload.sku.strip().upper(),
            name=payload.name.strip(),
            description=payload.description,
            selling_price=payload.selling_price,
            cost_price=payload.cost_price,
            tax_category_id=payload.tax_category_id,
            is_tax_inclusive=payload.is_tax_inclusive,
            dietary_type=payload.dietary_type,
            prep_time_minutes=payload.prep_time_minutes,
            is_available=payload.is_available,
        )
        self.db.add(item)
        await self.db.flush()

        for v in payload.variants:
            self.db.add(
                MenuVariant(
                    menu_item_id=item.id,
                    name=v.name.strip(),
                    sku_suffix=v.sku_suffix,
                    selling_price=v.selling_price,
                    cost_price=v.cost_price,
                    is_default=v.is_default,
                )
            )
        for aid in set(payload.addon_ids):
            self.db.add(MenuItemAddon(menu_item_id=item.id, menu_addon_id=aid))

        await self.db.commit()
        items = await list_menu_items_for_outlet(self.db, outlet_id=payload.outlet_id)
        created = next(i for i in items if i.id == item.id)
        return MenuItemRead.model_validate(created)

    async def update_menu_item(self, *, item_id: int, payload: MenuItemUpdate) -> MenuItemRead:
        item = (
            await self.db.execute(
                select(MenuItem).where(MenuItem.id == item_id, MenuItem.deleted_at.is_(None))
            )
        ).scalar_one_or_none()
        if item is None:
            raise NotFoundError("Menu item not found.", code="MENU_ITEM_NOT_FOUND")
        for field, val in payload.model_dump(exclude_unset=True).items():
            setattr(item, field, val)
        await self.db.commit()
        items = await list_menu_items_for_outlet(self.db, outlet_id=item.outlet_id)
        updated = next(i for i in items if i.id == item.id)
        return MenuItemRead.model_validate(updated)
