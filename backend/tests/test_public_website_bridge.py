"""Integration tests for Hotel Sun Plaza public website & WordPress bridge endpoints."""

from datetime import date, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.seeds.seed_demo import seed_demo_operations
from app.seeds.seed_rbac import SeedResult


@pytest.mark.asyncio
async def test_public_property_availability_and_online_booking(
    client: AsyncClient, seeded_db: tuple[AsyncSession, SeedResult]
) -> None:
    db_session, seed = seeded_db
    await seed_demo_operations(
        db_session,
        organization_id=seed.organization_id,
        property_id=seed.property_id,
        branch_id=seed.branch_id,
    )
    await db_session.commit()

    overview = await client.get("/api/v1/public/property")
    assert overview.status_code == 200
    data = overview.json()["data"]
    assert data["property"]["name"] == "Hotel Sun Plaza"
    assert data["property"]["city"] == "Narnaul"
    assert len(data["room_types"]) == 3
    assert len(data["featured_menu"]) >= 1

    ci = (date.today() + timedelta(days=5)).isoformat()
    co = (date.today() + timedelta(days=7)).isoformat()
    avail = await client.get(f"/api/v1/public/availability?check_in_date={ci}&check_out_date={co}")
    assert avail.status_code == 200
    assert len(avail.json()["data"]) == 5

    # Book Deluxe Room via public website / WordPress bridge
    book_resp = await client.post(
        "/api/v1/public/reservations",
        json={
            "full_name": "Neha Yadav",
            "mobile_number": "9812345678",
            "email": "neha.yadav@hotelsunplaza.in",
            "check_in_date": ci,
            "check_out_date": co,
            "adults": 2,
            "idempotency_key": "pub-web-001",
        },
    )
    assert book_resp.status_code == 201
    bdata = book_resp.json()["data"]
    assert bdata["status"] == "CONFIRMED"
    assert bdata["booking_ref"].startswith("BK-")

    # Availability drops by 1 room
    avail_after = await client.get(
        f"/api/v1/public/availability?check_in_date={ci}&check_out_date={co}"
    )
    assert len(avail_after.json()["data"]) == 4

    # Public dining table reservation
    tbl_resp = await client.post(
        "/api/v1/public/table-reservations",
        json={
            "customer_name": "Amit Gupta",
            "customer_phone": "9811122233",
            "party_size": 4,
            "reservation_date": ci,
            "start_time": "19:30:00",
            "end_time": "21:00:00",
        },
    )
    assert tbl_resp.status_code == 201
    assert tbl_resp.json()["data"]["status"] == "CONFIRMED"
