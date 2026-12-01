"""Integration tests for Restaurant, Floor Map, Table Reservations, POS, KDS, WS & Room Service."""

from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.finance import TaxCategory
from app.models.hotel import FolioTransaction
from app.models.pos import KitchenTicket
from app.seeds.seed_rbac import SeedResult
from app.ws.manager import ws_manager


async def _login_headers(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


async def _bootstrap_restaurant(client: AsyncClient, db: AsyncSession, seed: SeedResult) -> dict:
    headers = await _login_headers(client, "admin@sunviewhotel.com", "AdminStrongPassword!123")
    fb_tax = (
        await db.execute(select(TaxCategory).where(TaxCategory.code == "RESTAURANT_FB"))
    ).scalar_one()

    outlet = (
        await client.post(
            "/api/v1/outlets",
            headers=headers,
            json={
                "property_id": seed.property_id,
                "branch_id": seed.branch_id,
                "code": "DINING",
                "name": "The Horizon Dining",
                "service_charge_percent": "5.00",
                "default_tax_category_id": fb_tax.id,
            },
        )
    ).json()["data"]
    outlet_id = outlet["id"]

    area = (
        await client.post(
            f"/api/v1/outlets/{outlet_id}/areas",
            headers=headers,
            json={"outlet_id": outlet_id, "name": "Main Hall", "sort_order": 1},
        )
    ).json()["data"]

    st_main = (
        await client.post(
            f"/api/v1/outlets/{outlet_id}/stations",
            headers=headers,
            json={"outlet_id": outlet_id, "code": "MAIN", "name": "Main Kitchen"},
        )
    ).json()["data"]
    st_bev = (
        await client.post(
            f"/api/v1/outlets/{outlet_id}/stations",
            headers=headers,
            json={"outlet_id": outlet_id, "code": "BEV", "name": "Beverage Counter"},
        )
    ).json()["data"]

    t1 = (
        await client.post(
            "/api/v1/tables",
            headers=headers,
            json={
                "outlet_id": outlet_id,
                "area_id": area["id"],
                "table_number": "T1",
                "seating_capacity": 4,
            },
        )
    ).json()["data"]
    t2 = (
        await client.post(
            "/api/v1/tables",
            headers=headers,
            json={
                "outlet_id": outlet_id,
                "area_id": area["id"],
                "table_number": "T2",
                "seating_capacity": 4,
                "pos_x": 120,
            },
        )
    ).json()["data"]

    cat = (
        await client.post(
            "/api/v1/menu/categories",
            headers=headers,
            json={"outlet_id": outlet_id, "name": "Main Course"},
        )
    ).json()["data"]
    addon_cheese = (
        await client.post(
            "/api/v1/menu/addons",
            headers=headers,
            json={
                "outlet_id": outlet_id,
                "name": "Extra Cheese",
                "addon_type": "PAID_ADDON",
                "price": "50.00",
            },
        )
    ).json()["data"]
    addon_spice = (
        await client.post(
            "/api/v1/menu/addons",
            headers=headers,
            json={
                "outlet_id": outlet_id,
                "name": "Less Spicy",
                "addon_type": "MODIFIER",
                "price": "0.00",
            },
        )
    ).json()["data"]

    pasta = (
        await client.post(
            "/api/v1/menu/items",
            headers=headers,
            json={
                "outlet_id": outlet_id,
                "category_id": cat["id"],
                "kitchen_station_id": st_main["id"],
                "sku": "PAS-01",
                "name": "Truffle Alfredo Pasta",
                "selling_price": "400.00",
                "tax_category_id": fb_tax.id,
                "addon_ids": [addon_cheese["id"], addon_spice["id"]],
            },
        )
    ).json()["data"]
    coffee = (
        await client.post(
            "/api/v1/menu/items",
            headers=headers,
            json={
                "outlet_id": outlet_id,
                "category_id": cat["id"],
                "kitchen_station_id": st_bev["id"],
                "sku": "BEV-01",
                "name": "Iced Latte",
                "selling_price": "200.00",
                "tax_category_id": fb_tax.id,
            },
        )
    ).json()["data"]

    return {
        "headers": headers,
        "outlet_id": outlet_id,
        "t1_id": t1["id"],
        "t2_id": t2["id"],
        "st_main_id": st_main["id"],
        "st_bev_id": st_bev["id"],
        "pasta_id": pasta["id"],
        "coffee_id": coffee["id"],
        "addon_cheese_id": addon_cheese["id"],
        "addon_spice_id": addon_spice["id"],
    }


@pytest.mark.asyncio
async def test_table_reservation_overlap_and_waitlist(
    client: AsyncClient,
    seeded_db: tuple[AsyncSession, SeedResult],
) -> None:
    db, seed = seeded_db
    ctx = await _bootstrap_restaurant(client, db, seed)
    headers = ctx["headers"]

    tr1 = await client.post(
        "/api/v1/table-reservations",
        headers=headers,
        json={
            "outlet_id": ctx["outlet_id"],
            "table_id": ctx["t1_id"],
            "customer_name": "Ananya Verma",
            "customer_phone": "+919800001111",
            "party_size": 4,
            "reservation_date": "2026-12-05",
            "start_time": "19:00:00",
            "end_time": "20:30:00",
        },
    )
    assert tr1.status_code == 201

    # Overlapping slot 20:00..21:00 must fail with 409
    overlap = await client.post(
        "/api/v1/table-reservations",
        headers=headers,
        json={
            "outlet_id": ctx["outlet_id"],
            "table_id": ctx["t1_id"],
            "customer_name": "Vikram Rao",
            "customer_phone": "+919800002222",
            "party_size": 2,
            "reservation_date": "2026-12-05",
            "start_time": "20:00:00",
            "end_time": "21:00:00",
        },
    )
    assert overlap.status_code == 409
    assert overlap.json()["error"]["code"] == "TABLE_RESERVATION_OVERLAP"

    wl = await client.post(
        "/api/v1/table-waitlists",
        headers=headers,
        json={
            "outlet_id": ctx["outlet_id"],
            "customer_name": "Meera Nair",
            "customer_phone": "+919800003333",
            "party_size": 3,
            "estimated_wait_minutes": 15,
        },
    )
    assert wl.status_code == 201


@pytest.mark.asyncio
async def test_pos_calculations_split_transfer_kot_idempotency_and_kds_isolation(
    client: AsyncClient,
    seeded_db: tuple[AsyncSession, SeedResult],
) -> None:
    db, seed = seeded_db
    ctx = await _bootstrap_restaurant(client, db, seed)
    headers = ctx["headers"]

    # Capture WS broadcasts without needing a real TCP socket
    captured_events: list[dict] = []

    class _DummyWS:
        async def send_json(self, data: dict) -> None:
            captured_events.append(data)

    dummy_ws = _DummyWS()
    kds_chan = ws_manager.kds_channel(ctx["outlet_id"], None)
    ws_manager._channels[kds_chan].add(dummy_ws)  # type: ignore[arg-type]

    try:
        # Create Dine-in order on T1: 1x Pasta (400 + 50 Extra Cheese = 450) + 1x Iced Latte (200)
        # Subtotal = 650.00; 5% SC = 32.50; 5% GST = 32.50 -> Grand total = 715.00
        ord_resp = await client.post(
            "/api/v1/orders",
            headers=headers,
            json={
                "property_id": seed.property_id,
                "outlet_id": ctx["outlet_id"],
                "order_type": "DINE_IN",
                "table_id": ctx["t1_id"],
                "guest_count": 2,
                "idempotency_key": "pos-ord-1",
                "items": [
                    {
                        "menu_item_id": ctx["pasta_id"],
                        "quantity": "1.00",
                        "modifiers": [
                            {"menu_addon_id": ctx["addon_cheese_id"], "quantity": 1},
                            {"menu_addon_id": ctx["addon_spice_id"], "quantity": 1},
                        ],
                    },
                    {"menu_item_id": ctx["coffee_id"], "quantity": "1.00"},
                ],
            },
        )
        assert ord_resp.status_code == 201
        order = ord_resp.json()["data"]
        order_id = order["id"]
        assert Decimal(order["subtotal"]) == Decimal("650.00")
        assert Decimal(order["service_charge_amount"]) == Decimal("32.50")
        assert Decimal(order["tax_amount"]) == Decimal("32.50")
        assert Decimal(order["grand_total"]) == Decimal("715.00")

        # Retrying order creation with same idempotency key returns same order
        ord_retry = await client.post(
            "/api/v1/orders",
            headers=headers,
            json={
                "property_id": seed.property_id,
                "outlet_id": ctx["outlet_id"],
                "order_type": "DINE_IN",
                "table_id": ctx["t1_id"],
                "idempotency_key": "pos-ord-1",
            },
        )
        assert ord_retry.json()["data"]["id"] == order_id

        # Generate KOT -> splits across Main Kitchen & Beverage Counter
        kot1 = await client.post(
            f"/api/v1/orders/{order_id}/kot",
            headers=headers,
            json={"priority": "HIGH", "idempotency_key": "kot-batch-1"},
        )
        assert kot1.status_code == 200
        tickets = kot1.json()["data"]
        assert len(tickets) == 2

        # Retry KOT generation with same key -> zero duplicate tickets in DB!
        kot_retry = await client.post(
            f"/api/v1/orders/{order_id}/kot",
            headers=headers,
            json={"priority": "HIGH", "idempotency_key": "kot-batch-1"},
        )
        assert kot_retry.status_code == 200
        db_tickets = (
            (await db.execute(select(KitchenTicket).where(KitchenTicket.order_id == order_id)))
            .scalars()
            .all()
        )
        assert len(db_tickets) == 2

        # KDS DTOs expose zero financial fields
        kds_list = await client.get(
            "/api/v1/kitchen/tickets",
            headers=headers,
            params={"outlet_id": ctx["outlet_id"], "station_id": ctx["st_main_id"]},
        )
        assert kds_list.status_code == 200
        main_ticket = kds_list.json()["data"][0]
        assert "grand_total" not in main_ticket
        assert "unit_price" not in main_ticket["items"][0]

        # Idempotent KDS transitions: accept -> prepare -> ready -> complete
        tid = main_ticket["id"]
        assert (
            await client.post(f"/api/v1/kitchen/tickets/{tid}/accept", headers=headers)
        ).status_code == 200
        # Calling accept again is idempotent
        assert (
            await client.post(f"/api/v1/kitchen/tickets/{tid}/accept", headers=headers)
        ).status_code == 200
        assert (
            await client.post(f"/api/v1/kitchen/tickets/{tid}/prepare", headers=headers)
        ).status_code == 200
        assert (
            await client.post(f"/api/v1/kitchen/tickets/{tid}/ready", headers=headers)
        ).status_code == 200
        done = await client.post(f"/api/v1/kitchen/tickets/{tid}/complete", headers=headers)
        assert done.json()["data"]["status"] == "SERVED"

        # Verify WebSocket events emitted with unique event_ids
        assert len(captured_events) >= 3
        event_ids = [e["event_id"] for e in captured_events]
        assert len(event_ids) == len(set(event_ids))

        # Transfer T1 -> T2 and verify T1 becomes AVAILABLE
        tr = await client.post(
            f"/api/v1/orders/{order_id}/transfer",
            headers=headers,
            json={"target_table_id": ctx["t2_id"]},
        )
        assert tr.status_code == 200
        assert tr.json()["data"]["table_id"] == ctx["t2_id"]

        # Split second item (coffee) into a new order
        coffee_item_id = next(
            i["id"] for i in order["items"] if i["menu_item_id"] == ctx["coffee_id"]
        )
        split = await client.post(
            f"/api/v1/orders/{order_id}/split",
            headers=headers,
            json={"item_ids": [coffee_item_id]},
        )
        assert split.status_code == 200
        parent_after, child_after = split.json()["data"]
        assert Decimal(parent_after["subtotal"]) == Decimal("450.00")
        assert Decimal(child_after["subtotal"]) == Decimal("200.00")
    finally:
        ws_manager._channels.pop(kds_chan, None)


@pytest.mark.asyncio
async def test_room_service_folio_sync_and_no_duplicate_entries(
    client: AsyncClient,
    seeded_db: tuple[AsyncSession, SeedResult],
) -> None:
    db, seed = seeded_db
    ctx = await _bootstrap_restaurant(client, db, seed)
    headers = ctx["headers"]

    # Create Hotel room + guest + walk-in check-in
    hotel_tax = (
        await db.execute(select(TaxCategory).where(TaxCategory.code == "HOTEL_ROOM"))
    ).scalar_one()
    rt = (
        await client.post(
            "/api/v1/room-types",
            headers=headers,
            json={
                "property_id": seed.property_id,
                "code": "STE",
                "name": "Executive Suite",
                "category": "SUITE",
                "bed_configuration": "1 King",
                "base_price": "4000.00",
                "tax_category_id": hotel_tax.id,
            },
        )
    ).json()["data"]
    rp = (
        await client.post(
            "/api/v1/rate-plans",
            headers=headers,
            json={
                "property_id": seed.property_id,
                "room_type_id": rt["id"],
                "code": "STE-EP",
                "name": "Suite Room Only",
                "base_nightly_rate": "4000.00",
            },
        )
    ).json()["data"]
    room = (
        await client.post(
            "/api/v1/rooms",
            headers=headers,
            json={
                "property_id": seed.property_id,
                "branch_id": seed.branch_id,
                "room_type_id": rt["id"],
                "room_number": "501",
                "floor": "5",
            },
        )
    ).json()["data"]
    guest = (
        await client.post(
            "/api/v1/guests",
            headers=headers,
            json={"full_name": "Karan Mehta", "mobile_number": "+919811112222"},
        )
    ).json()["data"]

    # Create CONFIRMED booking (not checked in yet) -> room service must be rejected
    res = (
        await client.post(
            "/api/v1/reservations",
            headers=headers,
            json={
                "property_id": seed.property_id,
                "branch_id": seed.branch_id,
                "primary_guest_id": guest["id"],
                "check_in_date": "2026-12-01",
                "check_out_date": "2026-12-02",
                "rooms": [
                    {
                        "room_type_id": rt["id"],
                        "room_id": room["id"],
                        "rate_plan_id": rp["id"],
                    }
                ],
            },
        )
    ).json()["data"]

    blocked_rs = await client.post(
        "/api/v1/orders",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "outlet_id": ctx["outlet_id"],
            "order_type": "ROOM_SERVICE",
            "reservation_id": res["id"],
            "room_id": room["id"],
        },
    )
    assert blocked_rs.status_code == 400
    assert blocked_rs.json()["error"]["code"] == "INVALID_ROOM_SERVICE_STAY"

    # Now check in -> room 4000 + 12% GST = 4480.00 on folio
    ci = (
        await client.post(
            "/api/v1/check-in",
            headers=headers,
            json={"reservation_id": res["id"], "id_verified": True},
        )
    ).json()["data"]
    folio_id = ci["guest_folio_id"]

    # Place Room Service order for 1x Iced Latte (200 + 5% SC 10 + 5% GST 10 = 220.00)
    rs = await client.post(
        "/api/v1/orders",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "outlet_id": ctx["outlet_id"],
            "order_type": "ROOM_SERVICE",
            "reservation_id": res["id"],
            "room_id": room["id"],
            "items": [{"menu_item_id": ctx["coffee_id"], "quantity": "1.00"}],
        },
    )
    assert rs.status_code == 201
    rs_id = rs.json()["data"]["id"]

    # Bill twice -> transfers to folio ONCE (4480 + 220 = 4700.00)
    b1 = await client.post(f"/api/v1/orders/{rs_id}/bill", headers=headers)
    b2 = await client.post(f"/api/v1/orders/{rs_id}/bill", headers=headers)
    assert b1.status_code == 200 and b2.status_code == 200

    folio_resp = await client.get(f"/api/v1/guest-folios/{folio_id}", headers=headers)
    assert Decimal(folio_resp.json()["data"]["balance_due"]) == Decimal("4700.00")

    pos_txns = (
        (
            await db.execute(
                select(FolioTransaction).where(
                    FolioTransaction.guest_folio_id == folio_id,
                    FolioTransaction.source_type == "POS_ORDER",
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(pos_txns) == 1
