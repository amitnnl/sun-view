"""Idempotent realistic operational demo seed script (Hotel, Restaurant, Inventory)."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.finance import TaxCategory
from app.models.hotel import Guest, RatePlan, Room, RoomType
from app.models.inventory import (
    InventoryCategory,
    InventoryItem,
    StockBalance,
    Supplier,
)
from app.models.restaurant import (
    KitchenStation,
    MenuCategory,
    MenuItem,
    RestaurantArea,
    RestaurantOutlet,
    RestaurantTable,
)


async def seed_demo_operations(
    session: AsyncSession,
    *,
    organization_id: int,
    property_id: int,
    branch_id: int,
) -> None:
    """Populate realistic sample hotel rooms, dining outlets, menus & stock idempotently."""
    room_tax = (
        await session.execute(
            select(TaxCategory).where(
                TaxCategory.organization_id == organization_id, TaxCategory.code == "HOTEL_ROOM"
            )
        )
    ).scalar_one_or_none()
    fb_tax = (
        await session.execute(
            select(TaxCategory).where(
                TaxCategory.organization_id == organization_id, TaxCategory.code == "RESTAURANT_FB"
            )
        )
    ).scalar_one_or_none()
    if room_tax is None or fb_tax is None:
        return

    # 1. Room Types, Rate Plans & Physical Rooms (Hotel Sun Plaza Narnaul)
    rt = (
        await session.execute(
            select(RoomType).where(RoomType.property_id == property_id, RoomType.code == "DLX")
        )
    ).scalar_one_or_none()
    if rt is None:
        rt = RoomType(
            property_id=property_id,
            code="DLX",
            name="Deluxe Room",
            category="DELUXE",
            bed_configuration="1 King / Twin Plush Bed • Wi-Fi • Mini-bar",
            base_price=Decimal("2800.00"),
            tax_category_id=room_tax.id,
            description=(
                "Contemporary room with plush bedding, Wi-Fi, flat-screen TV, desk & mini-bar."
            ),
        )
        rt_exec = RoomType(
            property_id=property_id,
            code="EXEC",
            name="Executive Room",
            category="EXECUTIVE",
            bed_configuration="1 King Bed • Ergonomic Workspace • Lounge Seating",
            base_price=Decimal("3600.00"),
            tax_category_id=room_tax.id,
            description=(
                "Enhanced corporate comfort with ergonomic workstation & cozy seating."
            ),
        )
        rt_suite = RoomType(
            property_id=property_id,
            code="SUITE",
            name="Plaza Suite",
            category="SUITE",
            bed_configuration="Separate Living Room + King Bedroom • Soaking Tub",
            base_price=Decimal("5200.00"),
            tax_category_id=room_tax.id,
            description=(
                "Spacious suite with separate living area, dual TVs & soaking tub."
            ),
        )
        session.add_all([rt, rt_exec, rt_suite])
        await session.flush()

        session.add_all(
            [
                RatePlan(
                    property_id=property_id,
                    room_type_id=rt.id,
                    code="EP-DLX",
                    name="Room Only (EP)",
                    meal_plan="EP",
                    base_nightly_rate=Decimal("2800.00"),
                ),
                RatePlan(
                    property_id=property_id,
                    room_type_id=rt_exec.id,
                    code="CP-EXEC",
                    name="Breakfast Included (CP)",
                    meal_plan="CP",
                    base_nightly_rate=Decimal("3900.00"),
                ),
                RatePlan(
                    property_id=property_id,
                    room_type_id=rt_suite.id,
                    code="CP-SUITE",
                    name="Suite Breakfast (CP)",
                    meal_plan="CP",
                    base_nightly_rate=Decimal("5600.00"),
                ),
            ]
        )
        for num, floor, rtype_id in [
            ("101", "1", rt.id),
            ("102", "1", rt.id),
            ("201", "2", rt_exec.id),
            ("202", "2", rt_exec.id),
            ("301", "3", rt_suite.id),
        ]:
            session.add(
                Room(
                    property_id=property_id,
                    branch_id=branch_id,
                    room_type_id=rtype_id,
                    room_number=num,
                    floor=floor,
                )
            )

    # 2. Sample Guest
    guest = (
        await session.execute(
            select(Guest).where(
                Guest.organization_id == organization_id, Guest.guest_code == "GST-DEMO-01"
            )
        )
    ).scalar_one_or_none()
    if guest is None:
        session.add(
            Guest(
                organization_id=organization_id,
                guest_code="GST-DEMO-01",
                full_name="Aarav Sharma",
                mobile_number="9820098200",
                email="aarav.sharma@sunviewhotel.com",
                city="Mumbai",
                state="Maharashtra",
                is_vip=True,
            )
        )

    # 3. Sample Restaurant Outlet, Stations, Areas, Tables & Menu (Hotel Sun Plaza)
    outlet = (
        await session.execute(
            select(RestaurantOutlet).where(
                RestaurantOutlet.property_id == property_id, RestaurantOutlet.code == "VERANDAH"
            )
        )
    ).scalar_one_or_none()
    if outlet is None:
        outlet = RestaurantOutlet(
            property_id=property_id,
            branch_id=branch_id,
            code="VERANDAH",
            name="Sun Plaza Multi-Cuisine Restaurant",
            outlet_type="RESTAURANT",
            operating_hours_json={"open": "07:00", "close": "23:00"},
            service_charge_percent=Decimal("0.00"),
            default_tax_category_id=fb_tax.id,
        )
        session.add(outlet)
        await session.flush()

        area = RestaurantArea(outlet_id=outlet.id, name="Family Dining Hall")
        area_banquet = RestaurantArea(outlet_id=outlet.id, name="Plaza Party & Conference Hall")
        station = KitchenStation(outlet_id=outlet.id, code="MAIN", name="Main Kitchen")
        m_cat = MenuCategory(outlet_id=outlet.id, name="Chef Signature Mains")
        session.add_all([area, area_banquet, station, m_cat])
        await session.flush()

        for idx in range(1, 5):
            session.add(
                RestaurantTable(
                    outlet_id=outlet.id,
                    area_id=area.id,
                    table_number=f"T{idx}",
                    seating_capacity=4,
                    pos_x=idx * 90,
                    pos_y=60,
                )
            )
        session.add_all(
            [
                MenuItem(
                    outlet_id=outlet.id,
                    category_id=m_cat.id,
                    kitchen_station_id=station.id,
                    sku="SIG-001",
                    name="Paneer Lababdar (Pure Veg)",
                    selling_price=Decimal("325.00"),
                    tax_category_id=fb_tax.id,
                    dietary_type="VEG",
                    description="Rich creamy tomato-cashew gravy with cottage cheese.",
                ),
                MenuItem(
                    outlet_id=outlet.id,
                    category_id=m_cat.id,
                    kitchen_station_id=station.id,
                    sku="SIG-002",
                    name="Dal Sun Plaza Tadka",
                    selling_price=Decimal("265.00"),
                    tax_category_id=fb_tax.id,
                    dietary_type="VEG",
                    description="Slow-simmered yellow & black lentils tempered with desi ghee.",
                ),
                MenuItem(
                    outlet_id=outlet.id,
                    category_id=m_cat.id,
                    kitchen_station_id=station.id,
                    sku="SIG-003",
                    name="Smoked Butter Chicken",
                    selling_price=Decimal("445.00"),
                    tax_category_id=fb_tax.id,
                    dietary_type="NON_VEG",
                    description="Tandoor-charred chicken simmered in velvety makhani sauce.",
                ),
            ]
        )

    # 4. Sample Inventory & Supplier
    sup = (
        await session.execute(
            select(Supplier).where(
                Supplier.organization_id == organization_id, Supplier.code == "SUP-DEMO"
            )
        )
    ).scalar_one_or_none()
    if sup is None:
        session.add(
            Supplier(
                organization_id=organization_id,
                code="SUP-DEMO",
                name="Metro Culinary Supplies",
                phone="9819098190",
            )
        )

    inv_cat = (
        await session.execute(
            select(InventoryCategory).where(
                InventoryCategory.organization_id == organization_id,
                InventoryCategory.name == "Kitchen Staples",
            )
        )
    ).scalar_one_or_none()
    if inv_cat is None:
        inv_cat = InventoryCategory(
            organization_id=organization_id,
            name="Kitchen Staples",
            category_type="FOOD",
        )
        session.add(inv_cat)
        await session.flush()

        ing = InventoryItem(
            organization_id=organization_id,
            category_id=inv_cat.id,
            sku="ING-BUTTER",
            name="Cultured Butter",
            unit_of_measure="KG",
            reorder_level=Decimal("5.000"),
            standard_cost=Decimal("450.0000"),
        )
        session.add(ing)
        await session.flush()
        session.add(
            StockBalance(
                property_id=property_id,
                branch_id=branch_id,
                inventory_item_id=ing.id,
                quantity_on_hand=Decimal("25.000"),
                average_unit_cost=Decimal("450.0000"),
            )
        )
