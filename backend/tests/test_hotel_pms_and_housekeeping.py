"""Integration & concurrency tests for Hotel PMS, Front Desk, Folios, and Housekeeping."""

import asyncio
import itertools
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.database import get_db
from app.main import create_app
from app.models import Base
from app.models.auth import AuditLog
from app.models.finance import TaxCategory
from app.seeds.seed_hotel import seed_default_taxes
from app.seeds.seed_rbac import SeedResult, seed_rbac_and_org


async def _login_headers(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


async def _bootstrap_hotel_setup(client: AsyncClient, db: AsyncSession, seed: SeedResult) -> dict:
    headers = await _login_headers(client, "admin@sunviewhotel.com", "AdminStrongPassword!123")
    tax_cat = (
        await db.execute(select(TaxCategory).where(TaxCategory.code == "HOTEL_ROOM"))
    ).scalar_one()

    amen = await client.post(
        "/api/v1/amenities",
        headers=headers,
        json={"name": "Ocean View Balcony", "category": "VIEW"},
    )
    assert amen.status_code == 201
    amen_id = amen.json()["data"]["id"]

    rt = await client.post(
        "/api/v1/room-types",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "code": "DLX",
            "name": "Deluxe King",
            "category": "DELUXE",
            "base_occupancy_adults": 2,
            "max_occupancy_adults": 3,
            "max_occupancy_children": 1,
            "max_total_occupancy": 3,
            "bed_configuration": "1 King Bed",
            "base_price": "5000.00",
            "extra_adult_charge": "1000.00",
            "extra_child_charge": "500.00",
            "tax_category_id": tax_cat.id,
        },
    )
    assert rt.status_code == 201
    rt_id = rt.json()["data"]["id"]

    rp = await client.post(
        "/api/v1/rate-plans",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "room_type_id": rt_id,
            "code": "DLX-CP",
            "name": "Deluxe Bed & Breakfast",
            "meal_plan": "CP",
            "base_nightly_rate": "5000.00",
        },
    )
    assert rp.status_code == 201
    rp_id = rp.json()["data"]["id"]

    sr = await client.post(
        "/api/v1/seasonal-rates",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "room_type_id": rt_id,
            "rate_plan_id": rp_id,
            "name": "December Peak",
            "start_date": "2026-12-20",
            "end_date": "2026-12-25",
            "adjustment_type": "PERCENT_MARKUP",
            "adjustment_value": "20.00",
            "priority": 100,
        },
    )
    assert sr.status_code == 201

    r1 = await client.post(
        "/api/v1/rooms",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "room_type_id": rt_id,
            "room_number": "201",
            "floor": "2",
            "amenity_ids": [amen_id],
        },
    )
    assert r1.status_code == 201
    room_id = r1.json()["data"]["id"]

    guest = await client.post(
        "/api/v1/guests",
        headers=headers,
        json={
            "full_name": "Rohan Sharma",
            "mobile_number": "+919820012345",
            "email": "rohan.sharma@sunviewhotel.com",
            "city": "Pune",
            "state": "Maharashtra",
            "country": "India",
        },
    )
    assert guest.status_code == 201
    guest_id = guest.json()["data"]["id"]

    return {
        "headers": headers,
        "room_type_id": rt_id,
        "rate_plan_id": rp_id,
        "room_id": room_id,
        "guest_id": guest_id,
    }


@pytest.mark.asyncio
async def test_reservation_anti_overlap_modify_and_cancel(
    client: AsyncClient,
    seeded_db: tuple[AsyncSession, SeedResult],
) -> None:
    db, seed = seeded_db
    ctx = await _bootstrap_hotel_setup(client, db, seed)
    headers = ctx["headers"]

    # Search availability across seasonal date boundary (Dec 19 normal 5000 + Dec 20 peak 6000)
    avail = await client.get(
        "/api/v1/availability",
        headers=headers,
        params={
            "property_id": seed.property_id,
            "check_in_date": "2026-12-19",
            "check_out_date": "2026-12-21",
        },
    )
    assert avail.status_code == 200
    quote = avail.json()["data"][0]
    assert Decimal(quote["subtotal"]) == Decimal("11000.00")
    assert Decimal(quote["tax_amount"]) == Decimal("1320.00")  # 12% GST on <= 7500 slabs

    # Create booking Dec 19..21
    b1 = await client.post(
        "/api/v1/reservations",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "primary_guest_id": ctx["guest_id"],
            "check_in_date": "2026-12-19",
            "check_out_date": "2026-12-21",
            "rooms": [
                {
                    "room_type_id": ctx["room_type_id"],
                    "room_id": ctx["room_id"],
                    "rate_plan_id": ctx["rate_plan_id"],
                    "adults": 2,
                    "children": 0,
                }
            ],
        },
    )
    assert b1.status_code == 201
    res_id = b1.json()["data"]["id"]

    # Overlapping booking Dec 20..22 must fail with 409 RESERVATION_OVERLAP
    overlap = await client.post(
        "/api/v1/reservations",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "primary_guest_id": ctx["guest_id"],
            "check_in_date": "2026-12-20",
            "check_out_date": "2026-12-22",
            "rooms": [
                {
                    "room_type_id": ctx["room_type_id"],
                    "room_id": ctx["room_id"],
                    "rate_plan_id": ctx["rate_plan_id"],
                }
            ],
        },
    )
    assert overlap.status_code == 409
    assert overlap.json()["error"]["code"] == "RESERVATION_OVERLAP"

    # Back-to-back Dec 21..23 succeeds
    b2 = await client.post(
        "/api/v1/reservations",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "primary_guest_id": ctx["guest_id"],
            "check_in_date": "2026-12-21",
            "check_out_date": "2026-12-23",
            "rooms": [
                {
                    "room_type_id": ctx["room_type_id"],
                    "room_id": ctx["room_id"],
                    "rate_plan_id": ctx["rate_plan_id"],
                }
            ],
        },
    )
    assert b2.status_code == 201

    # Cancel b1 -> releases Dec 19..21 so a new booking on Dec 19..21 succeeds
    cancel = await client.post(
        f"/api/v1/reservations/{res_id}/cancel",
        headers=headers,
        json={"reason": "Guest rescheduled trip"},
    )
    assert cancel.status_code == 200
    assert cancel.json()["data"]["status"] == "CANCELLED"

    b3 = await client.post(
        "/api/v1/reservations",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "primary_guest_id": ctx["guest_id"],
            "check_in_date": "2026-12-19",
            "check_out_date": "2026-12-21",
            "rooms": [
                {
                    "room_type_id": ctx["room_type_id"],
                    "room_id": ctx["room_id"],
                    "rate_plan_id": ctx["rate_plan_id"],
                }
            ],
        },
    )
    assert b3.status_code == 201


@pytest.mark.asyncio
async def test_concurrent_reservation_requests_only_one_succeeds(tmp_path, monkeypatch) -> None:
    db_file = tmp_path / "concurrent_res.db"
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_file.as_posix()}",
        connect_args={"timeout": 30},
        poolclass=NullPool,
        echo=False,
    )

    @event.listens_for(engine.sync_engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, _record) -> None:
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA busy_timeout=5000")
        cur.close()

    async with engine.begin() as conn:
        await conn.exec_driver_sql("PRAGMA journal_mode=WAL")
        await conn.run_sync(Base.metadata.create_all)

    # SQLite lacks SELECT ... FOR UPDATE on document_sequences; provide unique refs
    # so both concurrent requests race directly into room_night_allocations.
    from app.services.sequence_service import DocumentSequenceService

    seq_counter = itertools.count(1)

    async def _fake_next_number(
        db, *, doc_type: str, default_prefix: str = "DOC-", **kwargs
    ) -> str:
        return f"{default_prefix}{next(seq_counter):06d}"

    monkeypatch.setattr(DocumentSequenceService, "next_number", staticmethod(_fake_next_number))

    session_factory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )

    async with session_factory() as setup_db:
        seed = await seed_rbac_and_org(
            setup_db,
            admin_email="admin@sunviewhotel.com",
            admin_password="AdminStrongPassword!123",
        )
        await seed_default_taxes(setup_db, organization_id=seed.organization_id)
        await setup_db.commit()

    app = create_app(skip_lifespan_validation=True)

    async def _override_get_db():
        async with session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        async with session_factory() as s:
            ctx = await _bootstrap_hotel_setup(ac, s, seed)

        payload = {
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "primary_guest_id": ctx["guest_id"],
            "check_in_date": "2026-12-10",
            "check_out_date": "2026-12-12",
            "rooms": [
                {
                    "room_type_id": ctx["room_type_id"],
                    "room_id": ctx["room_id"],
                    "rate_plan_id": ctx["rate_plan_id"],
                }
            ],
        }
        r_a, r_b = await asyncio.gather(
            ac.post("/api/v1/reservations", headers=ctx["headers"], json=payload),
            ac.post("/api/v1/reservations", headers=ctx["headers"], json=payload),
        )
        statuses = sorted([r_a.status_code, r_b.status_code])
        assert statuses == [201, 409]

    await engine.dispose()


@pytest.mark.asyncio
async def test_guest_pii_document_masking_and_rbac(
    client: AsyncClient,
    seeded_db: tuple[AsyncSession, SeedResult],
) -> None:
    db, seed = seeded_db
    ctx = await _bootstrap_hotel_setup(client, db, seed)
    headers = ctx["headers"]

    add_doc = await client.post(
        f"/api/v1/guests/{ctx['guest_id']}/documents",
        headers=headers,
        json={
            "id_proof_type": "PASSPORT",
            "id_proof_number": "Z9876543",
            "issuing_country": "India",
        },
    )
    assert add_doc.status_code == 201
    assert add_doc.json()["data"]["id_proof_masked"] == "****6543"
    assert add_doc.json()["data"]["id_proof_number_plain"] is None

    # Default read keeps number masked
    masked_list = await client.get(f"/api/v1/guests/{ctx['guest_id']}/documents", headers=headers)
    assert masked_list.status_code == 200
    assert masked_list.json()["data"][0]["id_proof_number_plain"] is None

    # Authorized reveal decrypts & audits
    revealed = await client.get(
        f"/api/v1/guests/{ctx['guest_id']}/documents",
        headers=headers,
        params={"reveal": True},
    )
    assert revealed.status_code == 200
    assert revealed.json()["data"][0]["id_proof_number_plain"] == "Z9876543"

    logs = (
        (await db.execute(select(AuditLog).where(AuditLog.action == "GUEST_SENSITIVE_ID_VIEWED")))
        .scalars()
        .all()
    )
    assert len(logs) == 1


@pytest.mark.asyncio
async def test_checkin_folio_unpaid_checkout_guard_and_housekeeping_lifecycle(
    client: AsyncClient,
    seeded_db: tuple[AsyncSession, SeedResult],
) -> None:
    db, seed = seeded_db
    ctx = await _bootstrap_hotel_setup(client, db, seed)
    headers = ctx["headers"]

    # Walk-in check-in for 1 night (5000 + 12% GST = 5600) with 1000 advance
    ci = await client.post(
        "/api/v1/check-in",
        headers=headers,
        json={
            "walk_in_booking": {
                "property_id": seed.property_id,
                "branch_id": seed.branch_id,
                "primary_guest_id": ctx["guest_id"],
                "check_in_date": "2026-12-01",
                "check_out_date": "2026-12-02",
                "rooms": [
                    {
                        "room_type_id": ctx["room_type_id"],
                        "room_id": ctx["room_id"],
                        "rate_plan_id": ctx["rate_plan_id"],
                    }
                ],
            },
            "id_verified": True,
            "security_deposit_amount": "2000.00",
            "advance_payment_received": "1000.00",
        },
    )
    assert ci.status_code == 200
    res_id = ci.json()["data"]["reservation_id"]
    folio_id = ci.json()["data"]["guest_folio_id"]

    # Room is now OCCUPIED
    room_resp = await client.get(f"/api/v1/rooms/{ctx['room_id']}", headers=headers)
    assert room_resp.json()["data"]["status"] == "OCCUPIED"

    # Post Laundry charge -> verify folio balance_due updates
    charge = await client.post(
        "/api/v1/room-charges",
        headers=headers,
        json={
            "reservation_id": res_id,
            "charge_type": "LAUNDRY",
            "description": "Express Laundry",
            "quantity": "1.00",
            "unit_price": "500.00",
            "idempotency_key": "laundry-1",
        },
    )
    assert charge.status_code == 201
    balance_due = Decimal(charge.json()["data"]["balance_due"])
    # 5600 room - 1000 advance + 500 laundry + 90 GST (18%) = 5190.00
    assert balance_due == Decimal("5190.00")

    # Attempt checkout without clearing balance -> blocked!
    blocked_co = await client.post(
        "/api/v1/check-out",
        headers=headers,
        json={"reservation_id": res_id},
    )
    assert blocked_co.status_code == 400
    assert blocked_co.json()["error"]["code"] == "OUTSTANDING_FOLIO_BALANCE"

    # Pay remaining balance and check out cleanly
    pay = await client.post(
        f"/api/v1/guest-folios/{folio_id}/payments",
        headers=headers,
        json={"amount": str(balance_due), "idempotency_key": "pay-settle-1"},
    )
    assert pay.status_code == 200
    assert Decimal(pay.json()["data"]["balance_due"]) == Decimal("0.00")

    co = await client.post(
        "/api/v1/check-out",
        headers=headers,
        json={"reservation_id": res_id},
    )
    assert co.status_code == 200
    hk_task_id = co.json()["data"]["housekeeping_task_ids"][0]

    # Room is DIRTY -> housekeeping starts & completes -> supervisor approves -> room AVAILABLE
    room_dirty = await client.get(f"/api/v1/rooms/{ctx['room_id']}", headers=headers)
    assert room_dirty.json()["data"]["status"] == "DIRTY"

    s1 = await client.patch(
        f"/api/v1/housekeeping/tasks/{hk_task_id}/status",
        headers=headers,
        json={"status": "IN_PROGRESS"},
    )
    assert s1.status_code == 200
    s2 = await client.patch(
        f"/api/v1/housekeeping/tasks/{hk_task_id}/status",
        headers=headers,
        json={"status": "COMPLETED"},
    )
    assert s2.status_code == 200

    insp = await client.post(
        "/api/v1/housekeeping/inspections",
        headers=headers,
        json={"housekeeping_task_id": hk_task_id, "result": "APPROVED"},
    )
    assert insp.status_code == 201

    room_ready = await client.get(f"/api/v1/rooms/{ctx['room_id']}", headers=headers)
    assert room_ready.json()["data"]["status"] == "AVAILABLE"
    assert room_ready.json()["data"]["housekeeping_status"] == "INSPECTED"

    # Maintenance blocking sale marks room UNDER_MAINTENANCE and blocks reservation
    maint = await client.post(
        "/api/v1/maintenance",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "room_id": ctx["room_id"],
            "title": "AC Compressor Replacement",
            "description": "Cooling failure",
            "priority": "HIGH",
            "blocks_room_sale": True,
        },
    )
    assert maint.status_code == 201
    assert (await client.get(f"/api/v1/rooms/{ctx['room_id']}", headers=headers)).json()["data"][
        "status"
    ] == "UNDER_MAINTENANCE"

    blocked_res = await client.post(
        "/api/v1/reservations",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "primary_guest_id": ctx["guest_id"],
            "check_in_date": "2026-12-15",
            "check_out_date": "2026-12-16",
            "rooms": [
                {
                    "room_type_id": ctx["room_type_id"],
                    "room_id": ctx["room_id"],
                    "rate_plan_id": ctx["rate_plan_id"],
                }
            ],
        },
    )
    assert blocked_res.status_code == 409
    assert blocked_res.json()["error"]["code"] == "ROOM_OUT_OF_SERVICE"
