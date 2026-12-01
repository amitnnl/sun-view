"""Integration tests for system properties, settings, notifications, search, and folio list."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.seeds.seed_rbac import SeedResult


@pytest.mark.asyncio
async def test_properties_settings_and_global_search(
    client: AsyncClient, seeded_db: tuple[AsyncSession, SeedResult]
) -> None:
    _, seed = seeded_db
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@sunviewhotel.com", "password": "AdminStrongPassword!123"},
    )
    assert login_resp.status_code == 200
    headers = {"Authorization": f"Bearer {login_resp.json()['data']['access_token']}"}

    props = (await client.get("/api/v1/properties", headers=headers)).json()["data"]
    assert len(props) >= 1
    assert props[0]["id"] == seed.property_id

    branches = (
        await client.get(f"/api/v1/branches?property_id={seed.property_id}", headers=headers)
    ).json()["data"]
    assert len(branches) >= 1

    # Upsert and read back system setting
    put_resp = await client.put(
        "/api/v1/system/settings",
        headers=headers,
        json={
            "property_id": seed.property_id,
            "setting_key": "inventory_deduction_mode",
            "setting_value": {"mode": "ON_KOT_CONFIRM"},
        },
    )
    assert put_resp.status_code == 200
    settings_rows = (
        await client.get(f"/api/v1/system/settings?property_id={seed.property_id}", headers=headers)
    ).json()["data"]
    assert any(s["setting_key"] == "inventory_deduction_mode" for s in settings_rows)

    # Create a guest and locate them via global search
    g_resp = await client.post(
        "/api/v1/guests",
        headers=headers,
        json={"full_name": "Kiran Searchable", "mobile_number": "9811223344"},
    )
    assert g_resp.status_code == 201
    hits = (
        await client.get(f"/api/v1/search?q=Kiran&property_id={seed.property_id}", headers=headers)
    ).json()["data"]
    assert any(h["kind"] == "GUEST" and "Kiran" in h["title"] for h in hits)

    folios_resp = await client.get(
        f"/api/v1/guest-folios?property_id={seed.property_id}", headers=headers
    )
    assert folios_resp.status_code == 200
