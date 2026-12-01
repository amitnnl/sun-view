"""Integration tests for Inventory, Recipes, Wastage, Transfers & Procurement."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auth import Branch
from app.models.finance import TaxCategory
from app.models.inventory import StockMovement
from app.seeds.seed_rbac import SeedResult


async def _login_headers(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


@pytest.mark.asyncio
async def test_procurement_po_grn_stock_batches_and_vendor_payment(
    client: AsyncClient, seeded_db: tuple[AsyncSession, SeedResult]
) -> None:
    _, seed = seeded_db
    headers = await _login_headers(client, "admin@sunviewhotel.com", "AdminStrongPassword!123")

    # Create category & expiry-tracked inventory item
    cat_resp = await client.post(
        "/api/v1/inventory/categories",
        headers=headers,
        json={"name": "Fresh Produce", "category_type": "FOOD"},
    )
    assert cat_resp.status_code == 201
    cat_id = cat_resp.json()["data"]["id"]

    item_resp = await client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={
            "category_id": cat_id,
            "sku": "ING-TOM-01",
            "name": "Roma Tomatoes",
            "unit_of_measure": "KG",
            "reorder_level": "15.000",
            "reorder_quantity": "30.000",
            "standard_cost": "40.0000",
            "track_expiry": True,
        },
    )
    assert item_resp.status_code == 201
    item_id = item_resp.json()["data"]["id"]

    # Create supplier
    sup_resp = await client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={
            "code": "SUP-FARM",
            "name": "Green Valley Farms",
            "contact_person": "Rohan Rao",
            "phone": "9876543210",
            "email": "orders@greenvalleyfarms.com",
            "gstin": "27AABCU9603R1ZM",
            "payment_terms_days": 15,
        },
    )
    assert sup_resp.status_code == 201
    sup_id = sup_resp.json()["data"]["id"]

    # Create & approve PO for 20 KG @ 45.00 + 5% tax
    today = date.today()
    po_resp = await client.post(
        "/api/v1/purchase-orders",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "supplier_id": sup_id,
            "order_date": today.isoformat(),
            "expected_delivery_date": (today + timedelta(days=2)).isoformat(),
            "items": [
                {
                    "inventory_item_id": item_id,
                    "ordered_quantity": "20.000",
                    "unit_price": "45.0000",
                    "tax_rate": "5.0000",
                }
            ],
        },
    )
    assert po_resp.status_code == 201
    po_data = po_resp.json()["data"]
    assert po_data["status"] == "DRAFT"
    assert Decimal(po_data["subtotal"]) == Decimal("900.00")
    assert Decimal(po_data["tax_amount"]) == Decimal("45.00")
    assert Decimal(po_data["grand_total"]) == Decimal("945.00")
    po_id = po_data["id"]
    po_item_id = po_data["items"][0]["id"]

    approve_resp = await client.post(f"/api/v1/purchase-orders/{po_id}/approve", headers=headers)
    assert approve_resp.status_code == 200
    assert approve_resp.json()["data"]["status"] == "APPROVED"

    # Partial GRN 1: 8 KG expiring in 3 days (triggers expiry & low-stock alerts: 8 <= 15)
    grn1_resp = await client.post(
        "/api/v1/goods-received-notes",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "purchase_order_id": po_id,
            "supplier_id": sup_id,
            "supplier_invoice_no": "GV-101",
            "received_date": today.isoformat(),
            "items": [
                {
                    "purchase_order_item_id": po_item_id,
                    "inventory_item_id": item_id,
                    "received_quantity": "8.000",
                    "unit_cost": "45.0000",
                    "batch_number": "BATCH-TOM-A",
                    "expiry_date": (today + timedelta(days=3)).isoformat(),
                }
            ],
        },
    )
    assert grn1_resp.status_code == 201
    grn1_id = grn1_resp.json()["data"]["id"]

    po_list = (
        await client.get(f"/api/v1/purchase-orders?property_id={seed.property_id}", headers=headers)
    ).json()["data"]
    po_after_1 = next(p for p in po_list if p["id"] == po_id)
    assert po_after_1["status"] == "PARTIALLY_RECEIVED"

    alerts = (
        await client.get(
            f"/api/v1/inventory/alerts?property_id={seed.property_id}&branch_id={seed.branch_id}&expiry_days=7",
            headers=headers,
        )
    ).json()["data"]
    assert any(x["inventory_item_id"] == item_id for x in alerts["low_stock_items"])
    assert any(b["batch_number"] == "BATCH-TOM-A" for b in alerts["expiring_batches"])

    # Partial GRN 2: remaining 12 KG @ 50.00 -> PO becomes RECEIVED & avg cost updates
    # Weighted avg = (8 * 45 + 12 * 50) / 20 = (360 + 600) / 20 = 48.0000
    grn2_resp = await client.post(
        "/api/v1/goods-received-notes",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "purchase_order_id": po_id,
            "supplier_id": sup_id,
            "supplier_invoice_no": "GV-102",
            "received_date": today.isoformat(),
            "items": [
                {
                    "purchase_order_item_id": po_item_id,
                    "inventory_item_id": item_id,
                    "received_quantity": "12.000",
                    "unit_cost": "50.0000",
                    "batch_number": "BATCH-TOM-B",
                    "expiry_date": (today + timedelta(days=20)).isoformat(),
                }
            ],
        },
    )
    assert grn2_resp.status_code == 201

    po_list_2 = (
        await client.get(f"/api/v1/purchase-orders?property_id={seed.property_id}", headers=headers)
    ).json()["data"]
    assert next(p for p in po_list_2 if p["id"] == po_id)["status"] == "RECEIVED"

    stock = (
        await client.get(
            f"/api/v1/inventory/stock?property_id={seed.property_id}&branch_id={seed.branch_id}",
            headers=headers,
        )
    ).json()["data"]
    tom_stock = next(s for s in stock if s["inventory_item_id"] == item_id)
    assert Decimal(tom_stock["quantity_on_hand"]) == Decimal("20.000")
    assert Decimal(tom_stock["average_unit_cost"]) == Decimal("48.0000")

    # Vendor payment
    vp_resp = await client.post(
        "/api/v1/vendor-payments",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "supplier_id": sup_id,
            "purchase_order_id": po_id,
            "grn_id": grn1_id,
            "payment_date": today.isoformat(),
            "amount": "360.00",
            "payment_method": "BANK_TRANSFER",
            "reference_no": "UTR-998877",
        },
    )
    assert vp_resp.status_code == 201
    assert Decimal(vp_resp.json()["data"]["amount"]) == Decimal("360.00")


@pytest.mark.asyncio
async def test_wastage_negative_stock_guard_and_interbranch_transfer(
    client: AsyncClient, seeded_db: tuple[AsyncSession, SeedResult]
) -> None:
    db_session, seed = seeded_db
    headers = await _login_headers(client, "admin@sunviewhotel.com", "AdminStrongPassword!123")

    # Create a second branch directly for inter-branch transfer testing
    branch_2 = Branch(
        property_id=seed.property_id,
        code="KITCH-2",
        name="Banquet Kitchen",
    )
    db_session.add(branch_2)
    await db_session.commit()
    await db_session.refresh(branch_2)

    cat_id = (
        await client.post(
            "/api/v1/inventory/categories",
            headers=headers,
            json={"name": "Dry Store", "category_type": "FOOD"},
        )
    ).json()["data"]["id"]
    item_id = (
        await client.post(
            "/api/v1/inventory/items",
            headers=headers,
            json={
                "category_id": cat_id,
                "sku": "DRY-RICE-01",
                "name": "Basmati Rice",
                "unit_of_measure": "KG",
                "reorder_level": "10.000",
                "reorder_quantity": "25.000",
                "standard_cost": "90.0000",
            },
        )
    ).json()["data"]["id"]

    # Negative stock guard when branch has 0 stock
    bad_adj = await client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "inventory_item_id": item_id,
            "adjustment_type": "WASTAGE",
            "quantity_delta": "-2.000",
            "reason": "Spilled bag check",
        },
    )
    assert bad_adj.status_code == 400
    assert bad_adj.json()["error"]["code"] == "INSUFFICIENT_STOCK"

    # Physical count +15 KG
    add_adj = await client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "inventory_item_id": item_id,
            "adjustment_type": "PHYSICAL_COUNT",
            "quantity_delta": "15.000",
            "reason": "Opening physical inventory count",
        },
    )
    assert add_adj.status_code == 201

    # Record 1.5 KG wastage -> 13.500 KG remaining
    wastage_adj = await client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "inventory_item_id": item_id,
            "adjustment_type": "WASTAGE",
            "quantity_delta": "-1.500",
            "reason": "Moisture damage on sack",
        },
    )
    assert wastage_adj.status_code == 201

    # Dispatch inter-branch transfer of 5.000 KG to branch_2
    tr_resp = await client.post(
        "/api/v1/inventory/transfers",
        headers=headers,
        json={
            "from_branch_id": seed.branch_id,
            "to_branch_id": branch_2.id,
            "items": [{"inventory_item_id": item_id, "quantity": "5.000"}],
        },
    )
    assert tr_resp.status_code == 201
    tr_data = tr_resp.json()["data"]
    assert tr_data["status"] == "DISPATCHED"

    # Source branch now has 8.500 KG; destination still 0 until received
    src_stock = (
        await client.get(
            f"/api/v1/inventory/stock?property_id={seed.property_id}&branch_id={seed.branch_id}",
            headers=headers,
        )
    ).json()["data"]
    assert Decimal(
        next(s for s in src_stock if s["inventory_item_id"] == item_id)["quantity_on_hand"]
    ) == Decimal("8.500")

    rcv_resp = await client.post(
        f"/api/v1/inventory/transfers/{tr_data['id']}/receive", headers=headers
    )
    assert rcv_resp.status_code == 200
    assert rcv_resp.json()["data"]["status"] == "RECEIVED"

    dst_stock = (
        await client.get(
            f"/api/v1/inventory/stock?property_id={seed.property_id}&branch_id={branch_2.id}",
            headers=headers,
        )
    ).json()["data"]
    assert Decimal(
        next(s for s in dst_stock if s["inventory_item_id"] == item_id)["quantity_on_hand"]
    ) == Decimal("5.000")


@pytest.mark.asyncio
async def test_recipe_deduction_on_kot_idempotency_and_cancellation_reversal(
    client: AsyncClient, seeded_db: tuple[AsyncSession, SeedResult]
) -> None:
    db_session, seed = seeded_db
    headers = await _login_headers(client, "admin@sunviewhotel.com", "AdminStrongPassword!123")
    fb_tax = (
        await db_session.execute(select(TaxCategory).where(TaxCategory.code == "RESTAURANT_FB"))
    ).scalar_one()

    # Setup outlet, station, table, menu category & item
    outlet = (
        await client.post(
            "/api/v1/outlets",
            headers=headers,
            json={
                "property_id": seed.property_id,
                "branch_id": seed.branch_id,
                "code": "INV-BISTRO",
                "name": "Inv Bistro",
                "service_charge_percent": "0.00",
                "default_tax_category_id": fb_tax.id,
            },
        )
    ).json()["data"]
    area = (
        await client.post(
            f"/api/v1/outlets/{outlet['id']}/areas",
            headers=headers,
            json={"outlet_id": outlet["id"], "name": "Indoor"},
        )
    ).json()["data"]
    station = (
        await client.post(
            f"/api/v1/outlets/{outlet['id']}/stations",
            headers=headers,
            json={"outlet_id": outlet["id"], "code": "HOT", "name": "Hot Kitchen"},
        )
    ).json()["data"]
    table = (
        await client.post(
            "/api/v1/tables",
            headers=headers,
            json={
                "outlet_id": outlet["id"],
                "area_id": area["id"],
                "table_number": "R1",
                "seating_capacity": 4,
            },
        )
    ).json()["data"]
    menu_cat = (
        await client.post(
            "/api/v1/menu/categories",
            headers=headers,
            json={"outlet_id": outlet["id"], "name": "Mains"},
        )
    ).json()["data"]
    pasta = (
        await client.post(
            "/api/v1/menu/items",
            headers=headers,
            json={
                "outlet_id": outlet["id"],
                "category_id": menu_cat["id"],
                "kitchen_station_id": station["id"],
                "sku": "PST-01",
                "name": "Truffle Pasta",
                "selling_price": "450.00",
                "tax_category_id": fb_tax.id,
            },
        )
    ).json()["data"]

    # Create inventory ingredient & seed 10.000 KG stock
    inv_cat = (
        await client.post(
            "/api/v1/inventory/categories",
            headers=headers,
            json={"name": "Pasta & Dairy", "category_type": "FOOD"},
        )
    ).json()["data"]
    flour = (
        await client.post(
            "/api/v1/inventory/items",
            headers=headers,
            json={
                "category_id": inv_cat["id"],
                "sku": "ING-FLOUR",
                "name": "Semolina Flour",
                "unit_of_measure": "KG",
                "standard_cost": "80.0000",
            },
        )
    ).json()["data"]

    await client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "inventory_item_id": flour["id"],
            "adjustment_type": "PHYSICAL_COUNT",
            "quantity_delta": "10.000",
            "reason": "Opening stock for pasta test",
        },
    )

    # Link recipe: 1 portion uses 0.2500 KG + 20% wastage = 0.3000 KG per portion
    rec_resp = await client.post(
        "/api/v1/inventory/recipes",
        headers=headers,
        json={
            "outlet_id": outlet["id"],
            "menu_item_id": pasta["id"],
            "yield_quantity": "1.00",
            "items": [
                {
                    "inventory_item_id": flour["id"],
                    "quantity": "0.2500",
                    "wastage_factor_percent": "20.00",
                }
            ],
        },
    )
    assert rec_resp.status_code == 201

    # Place POS order for 2 portions -> requires 0.600 KG flour
    order_resp = await client.post(
        "/api/v1/orders",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "outlet_id": outlet["id"],
            "table_id": table["id"],
            "order_type": "DINE_IN",
            "guest_count": 2,
            "items": [{"menu_item_id": pasta["id"], "quantity": "2.00"}],
        },
    )
    assert order_resp.status_code == 201
    order_id = order_resp.json()["data"]["id"]

    # Confirm KOT -> triggers ON_KOT_CONFIRM deduction (-0.600 KG => 9.400 KG)
    kot_resp = await client.post(
        f"/api/v1/orders/{order_id}/kot",
        headers=headers,
        json={"idempotency_key": "kot-inv-001"},
    )
    assert kot_resp.status_code == 200

    # Retry KOT with same idempotency key -> no duplicate deduction!
    kot_retry = await client.post(
        f"/api/v1/orders/{order_id}/kot",
        headers=headers,
        json={"idempotency_key": "kot-inv-001"},
    )
    assert kot_retry.status_code == 200

    stock_after_kot = (
        await client.get(
            f"/api/v1/inventory/stock?property_id={seed.property_id}&branch_id={seed.branch_id}",
            headers=headers,
        )
    ).json()["data"]
    flour_bal = next(s for s in stock_after_kot if s["inventory_item_id"] == flour["id"])
    assert Decimal(flour_bal["quantity_on_hand"]) == Decimal("9.400")

    # Cancel entire order -> triggers reversal back to 10.000 KG
    cancel_resp = await client.post(
        f"/api/v1/orders/{order_id}/cancel",
        headers=headers,
        json={"reason": "Guest changed mind before prep"},
    )
    assert cancel_resp.status_code == 200

    stock_after_cancel = (
        await client.get(
            f"/api/v1/inventory/stock?property_id={seed.property_id}&branch_id={seed.branch_id}",
            headers=headers,
        )
    ).json()["data"]
    flour_bal_2 = next(s for s in stock_after_cancel if s["inventory_item_id"] == flour["id"])
    assert Decimal(flour_bal_2["quantity_on_hand"]) == Decimal("10.000")

    # Verify audit trail has both SALE_DEDUCTION and ORDER_CANCEL_REVERSAL movements
    movements = (
        (
            await db_session.execute(
                select(StockMovement)
                .where(StockMovement.inventory_item_id == flour["id"])
                .order_by(StockMovement.id.asc())
            )
        )
        .scalars()
        .all()
    )
    assert [m.movement_type for m in movements] == [
        "ADJUSTMENT_ADD",
        "SALE_DEDUCTION",
        "ORDER_CANCEL_REVERSAL",
    ]
