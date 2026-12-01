"""Integration tests for Unified GST Billing, Split Bills, Payments, Refunds, Registers, and BI."""

from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import utc_now
from app.models.finance import Payment, TaxCategory
from app.seeds.seed_rbac import SeedResult


async def _login_headers(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


async def _setup_pos_order(client: AsyncClient, db: AsyncSession, seed: SeedResult) -> dict:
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
                "code": "FIN-CAFE",
                "name": "Fin Cafe",
                "service_charge_percent": "0.00",
                "default_tax_category_id": fb_tax.id,
            },
        )
    ).json()["data"]
    area = (
        await client.post(
            f"/api/v1/outlets/{outlet['id']}/areas",
            headers=headers,
            json={"outlet_id": outlet["id"], "name": "Deck"},
        )
    ).json()["data"]
    station = (
        await client.post(
            f"/api/v1/outlets/{outlet['id']}/stations",
            headers=headers,
            json={"outlet_id": outlet["id"], "code": "GRILL", "name": "Grill"},
        )
    ).json()["data"]
    table = (
        await client.post(
            "/api/v1/tables",
            headers=headers,
            json={
                "outlet_id": outlet["id"],
                "area_id": area["id"],
                "table_number": "D1",
                "seating_capacity": 4,
            },
        )
    ).json()["data"]
    cat = (
        await client.post(
            "/api/v1/menu/categories",
            headers=headers,
            json={"outlet_id": outlet["id"], "name": "Bowls"},
        )
    ).json()["data"]
    # 100.00 + 5% GST = 105.00
    bowl = (
        await client.post(
            "/api/v1/menu/items",
            headers=headers,
            json={
                "outlet_id": outlet["id"],
                "category_id": cat["id"],
                "kitchen_station_id": station["id"],
                "sku": "BWL-1",
                "name": "Artisan Bowl",
                "selling_price": "100.00",
                "tax_category_id": fb_tax.id,
            },
        )
    ).json()["data"]

    order = (
        await client.post(
            "/api/v1/orders",
            headers=headers,
            json={
                "property_id": seed.property_id,
                "outlet_id": outlet["id"],
                "order_type": "DINE_IN",
                "table_id": table["id"],
                "items": [{"menu_item_id": bowl["id"], "quantity": "1.00"}],
            },
        )
    ).json()["data"]

    return {
        "headers": headers,
        "outlet_id": outlet["id"],
        "table_id": table["id"],
        "order": order,
        "bowl_id": bowl["id"],
    }


@pytest.mark.asyncio
async def test_gst_split_equal_reconciliation_and_interstate_pdf(
    client: AsyncClient,
    seeded_db: tuple[AsyncSession, SeedResult],
) -> None:
    db, seed = seeded_db
    ctx = await _setup_pos_order(client, db, seed)
    headers = ctx["headers"]
    order_id = ctx["order"]["id"]

    # Split 105.00 into 8 equal parts: 7 x 13.13 + 13.09 = 105.00 exact reconciliation
    split_resp = await client.post(
        "/api/v1/invoices",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "order_id": order_id,
            "split_mode": "EQUAL",
            "split_count": 8,
            "place_of_supply_state_code": "29",  # Interstate vs Property state_code "27" -> IGST
        },
    )
    assert split_resp.status_code == 201
    splits = split_resp.json()["data"]
    assert len(splits) == 8
    assert sum(Decimal(s["grand_total"]) for s in splits) == Decimal("105.00")
    assert all(s["is_interstate"] is True for s in splits)
    assert sum(Decimal(s["igst_total"]) for s in splits) == Decimal("5.00")
    assert all(Decimal(s["cgst_total"]) == Decimal("0.00") for s in splits)

    # Download PDF for first invoice
    pdf_resp = await client.get(f"/api/v1/invoices/{splits[0]['id']}/pdf", headers=headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")


@pytest.mark.asyncio
async def test_payments_idempotency_pan_block_cash_register_and_refunds(
    client: AsyncClient,
    seeded_db: tuple[AsyncSession, SeedResult],
) -> None:
    db, seed = seeded_db
    ctx = await _setup_pos_order(client, db, seed)
    headers = ctx["headers"]

    inv_resp = await client.post(
        "/api/v1/invoices",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "order_id": ctx["order"]["id"],
            "split_mode": "SINGLE",
        },
    )
    assert inv_resp.status_code == 201
    inv = inv_resp.json()["data"][0]
    inv_id = inv["id"]
    # Intra-state default ("27" == "27") -> CGST 2.50 + SGST 2.50
    assert Decimal(inv["cgst_total"]) == Decimal("2.50")
    assert Decimal(inv["sgst_total"]) == Decimal("2.50")
    assert Decimal(inv["grand_total"]) == Decimal("105.00")

    # Open Cash Register with 1000.00 float
    reg_resp = await client.post(
        "/api/v1/cash-registers/open",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "outlet_id": ctx["outlet_id"],
            "register_name": "POS-Reg-1",
            "opening_balance": "1000.00",
        },
    )
    assert reg_resp.status_code == 201
    reg_id = reg_resp.json()["data"]["id"]

    # Raw card number (PAN) in external_reference must be rejected
    bad_pan = await client.post(
        "/api/v1/payments",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "payment_method": "CREDIT_CARD",
            "amount": "50.00",
            "external_reference": "4111111111111111",
            "idempotency_key": "pay-pan-bad",
        },
    )
    assert bad_pan.status_code == 422

    # Partial payment 1: 45.00 CASH (retried twice with same idempotency_key -> no duplicate!)
    cash_payload = {
        "property_id": seed.property_id,
        "branch_id": seed.branch_id,
        "payment_method": "CASH",
        "amount": "45.00",
        "cash_register_id": reg_id,
        "allocations": [{"invoice_id": inv_id, "amount": "45.00"}],
        "idempotency_key": "pay-cash-1",
    }
    p1 = await client.post("/api/v1/payments", headers=headers, json=cash_payload)
    p1_retry = await client.post("/api/v1/payments", headers=headers, json=cash_payload)
    assert p1.status_code == 201
    assert p1_retry.status_code == 201
    assert p1.json()["data"]["id"] == p1_retry.json()["data"]["id"]

    # Partial payment 2: 60.00 UPI -> Invoice PAID & Table transitions to CLEANING
    p2 = await client.post(
        "/api/v1/payments",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "payment_method": "UPI",
            "amount": "60.00",
            "external_reference": "UTR-99887766",
            "allocations": [{"invoice_id": inv_id, "amount": "60.00"}],
            "idempotency_key": "pay-upi-2",
        },
    )
    assert p2.status_code == 201
    upi_pay_id = p2.json()["data"]["id"]

    inv_after = (await client.get(f"/api/v1/invoices/{inv_id}", headers=headers)).json()["data"]
    assert inv_after["payment_status"] == "PAID"
    assert Decimal(inv_after["balance_due"]) == Decimal("0.00")

    # Voiding a paid invoice is blocked
    void_fail = await client.post(
        f"/api/v1/invoices/{inv_id}/void",
        headers=headers,
        json={"reason": "Customer requested void"},
    )
    assert void_fail.status_code == 400
    assert void_fail.json()["error"]["code"] == "CANNOT_VOID_PAID_INVOICE"

    # Close register: 1000 opening + 45 cash = 1045 expected; actual 1040 -> variance -5.00
    close_reg = await client.post(
        f"/api/v1/cash-registers/{reg_id}/close",
        headers=headers,
        json={"actual_closing_balance": "1040.00"},
    )
    assert close_reg.status_code == 200
    assert Decimal(close_reg.json()["data"]["expected_closing_balance"]) == Decimal("1045.00")
    assert Decimal(close_reg.json()["data"]["variance_amount"]) == Decimal("-5.00")

    # Refund exceeding payment amount fails; valid partial refund 20.00 succeeds
    bad_ref = await client.post(
        "/api/v1/refunds",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "payment_id": upi_pay_id,
            "invoice_id": inv_id,
            "amount": "80.00",
            "refund_method": "UPI",
            "reason": "Overcharge test",
            "idempotency_key": "ref-bad",
        },
    )
    assert bad_ref.status_code == 400
    assert bad_ref.json()["error"]["code"] == "REFUND_EXCEEDS_PAYMENT"

    good_ref = await client.post(
        "/api/v1/refunds",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "payment_id": upi_pay_id,
            "invoice_id": inv_id,
            "amount": "20.00",
            "refund_method": "UPI",
            "reason": "Item quality goodwill credit",
            "idempotency_key": "ref-good-1",
        },
    )
    assert good_ref.status_code == 201
    pay_rows = (await db.execute(select(Payment).where(Payment.id == upi_pay_id))).scalar_one()
    assert pay_rows.status == "PARTIALLY_REFUNDED"
    assert pay_rows.refunded_amount == Decimal("20.00")


@pytest.mark.asyncio
async def test_live_bi_kpis_expenses_and_exports(
    client: AsyncClient,
    seeded_db: tuple[AsyncSession, SeedResult],
) -> None:
    db, seed = seeded_db
    ctx = await _setup_pos_order(client, db, seed)
    headers = ctx["headers"]

    await client.post(
        "/api/v1/invoices",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "order_id": ctx["order"]["id"],
            "split_mode": "SINGLE",
        },
    )
    today_utc = utc_now().date().isoformat()
    exp = await client.post(
        "/api/v1/expenses",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "outlet_id": ctx["outlet_id"],
            "category": "Utilities",
            "expense_date": today_utc,
            "amount": "30.00",
            "tax_amount": "0.00",
            "payment_method": "CASH",
        },
    )
    assert exp.status_code == 201

    rep = await client.get(
        "/api/v1/reports",
        headers=headers,
        params={
            "property_id": seed.property_id,
            "date_from": today_utc,
            "date_to": today_utc,
        },
    )
    assert rep.status_code == 200
    data = rep.json()["data"]
    assert data["restaurant"]["total_orders"] == 1
    assert Decimal(data["financial"]["restaurant_revenue"]) == Decimal("100.00")
    assert Decimal(data["financial"]["tax_collected"]) == Decimal("5.00")
    assert Decimal(data["financial"]["total_expenses"]) == Decimal("30.00")
    assert Decimal(data["financial"]["net_operating_performance"]) == Decimal("70.00")

    csv_resp = await client.get("/api/v1/reports/export", headers=headers, params={"format": "csv"})
    assert csv_resp.status_code == 200
    assert b"restaurant_revenue" in csv_resp.content

    xlsx_resp = await client.get(
        "/api/v1/reports/export", headers=headers, params={"format": "xlsx"}
    )
    assert xlsx_resp.status_code == 200
    assert xlsx_resp.content.startswith(b"PK")

    pdf_resp = await client.get("/api/v1/reports/export", headers=headers, params={"format": "pdf"})
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF-")
