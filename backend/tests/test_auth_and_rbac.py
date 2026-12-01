"""Integration tests for Authentication, Lockout, Refresh Rotation, RBAC, and Audit Logs."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import DEFAULT_ROLES
from app.models.auth import AuditLog, RefreshToken
from app.seeds.seed_rbac import SeedResult


async def _login(client: AsyncClient, email: str, password: str) -> dict:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    return {"status": resp.status_code, "body": resp.json(), "cookies": resp.cookies}


@pytest.mark.asyncio
async def test_health_endpoint(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["database"] == "connected"
    assert "X-Request-ID" in resp.headers


@pytest.mark.asyncio
async def test_seeded_11_roles_and_permissions(client: AsyncClient) -> None:
    login = await _login(client, "admin@sunviewhotel.com", "AdminStrongPassword!123")
    assert login["status"] == 200
    token = login["body"]["data"]["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    roles_resp = await client.get("/api/v1/roles", headers=headers)
    assert roles_resp.status_code == 200
    slugs = {r["slug"] for r in roles_resp.json()["data"]}
    assert slugs == set(DEFAULT_ROLES.keys())
    assert len(slugs) == 11

    perms_resp = await client.get("/api/v1/permissions", headers=headers)
    assert perms_resp.status_code == 200
    assert len(perms_resp.json()["data"]) >= 50


@pytest.mark.asyncio
async def test_refresh_token_rotation_and_reuse_detection(
    client: AsyncClient,
    seeded_db: tuple[AsyncSession, SeedResult],
) -> None:
    db, _ = seeded_db
    login = await _login(client, "admin@sunviewhotel.com", "AdminStrongPassword!123")
    assert login["status"] == 200
    rt1 = login["body"]["data"]["refresh_token"]

    # First refresh rotates rt1 -> rt2
    r1 = await client.post("/api/v1/auth/refresh", json={"refresh_token": rt1})
    assert r1.status_code == 200
    rt2 = r1.json()["data"]["refresh_token"]
    assert rt2 != rt1

    # Replaying old rt1 must fail and revoke rt2's entire token family
    replay = await client.post("/api/v1/auth/refresh", json={"refresh_token": rt1})
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "TOKEN_REUSE_DETECTED"

    # Now rt2 must also be revoked (and presenting it is also logged)
    r2 = await client.post("/api/v1/auth/refresh", json={"refresh_token": rt2})
    assert r2.status_code == 401
    assert r2.json()["error"]["code"] == "TOKEN_REUSE_DETECTED"

    # Verify audit log recorded both reuse attempts
    logs = (
        (
            await db.execute(
                select(AuditLog).where(AuditLog.action == "REFRESH_TOKEN_REUSE_DETECTED")
            )
        )
        .scalars()
        .all()
    )
    assert len(logs) == 2


@pytest.mark.asyncio
async def test_account_lockout_after_failed_attempts(client: AsyncClient) -> None:
    # 5 failed logins trigger lockout
    for _ in range(5):
        res = await _login(client, "admin@sunviewhotel.com", "WrongPassword!")
        assert res["status"] == 401
        assert res["body"]["error"]["code"] == "INVALID_CREDENTIALS"

    # 6th attempt even with valid password is locked
    locked = await _login(client, "admin@sunviewhotel.com", "AdminStrongPassword!123")
    assert locked["status"] == 401
    assert locked["body"]["error"]["code"] == "ACCOUNT_LOCKED"


@pytest.mark.asyncio
async def test_rbac_enforcement_and_permission_update(
    client: AsyncClient,
    seeded_db: tuple[AsyncSession, SeedResult],
) -> None:
    _, seed = seeded_db
    admin_login = await _login(client, "admin@sunviewhotel.com", "AdminStrongPassword!123")
    admin_headers = {"Authorization": f"Bearer {admin_login['body']['data']['access_token']}"}

    kitchen_role_id = seed.roles_by_slug["kitchen_staff"].id

    # Admin creates a kitchen staff user
    create_resp = await client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "full_name": "Chef Arjun",
            "email": "chef.arjun@sunviewhotel.com",
            "password": "ChefPassword!123",
            "employee_code": "EMP-1002",
            "default_property_id": seed.property_id,
            "default_branch_id": seed.branch_id,
            "role_assignments": [{"role_id": kitchen_role_id, "property_id": seed.property_id}],
        },
    )
    assert create_resp.status_code == 201
    chef_id = create_resp.json()["data"]["id"]

    # Kitchen staff logs in
    chef_login = await _login(client, "chef.arjun@sunviewhotel.com", "ChefPassword!123")
    assert chef_login["status"] == 200
    chef_headers = {"Authorization": f"Bearer {chef_login['body']['data']['access_token']}"}

    # Kitchen staff can read /auth/me and sees only kds/menu permissions
    me_resp = await client.get("/api/v1/auth/me", headers=chef_headers)
    assert me_resp.status_code == 200
    perms = set(me_resp.json()["data"]["permissions"])
    assert perms == {"kds:view", "kds:edit", "menu:view"}

    # Kitchen staff is blocked from viewing users or audit logs
    denied_users = await client.get("/api/v1/users", headers=chef_headers)
    assert denied_users.status_code == 403
    assert denied_users.json()["error"]["code"] == "FORBIDDEN"

    # Admin creates a custom role and assigns permissions dynamically
    custom_role_resp = await client.post(
        "/api/v1/roles",
        headers=admin_headers,
        json={
            "slug": "shift_supervisor",
            "name": "Shift Supervisor",
            "permission_codes": ["users:view"],
        },
    )
    assert custom_role_resp.status_code == 201
    custom_role_id = custom_role_resp.json()["data"]["id"]

    # Admin updates chef's roles to include shift_supervisor (which also increments token_version)
    upd_user = await client.patch(
        f"/api/v1/users/{chef_id}",
        headers=admin_headers,
        json={"role_assignments": [{"role_id": custom_role_id}]},
    )
    assert upd_user.status_code == 200

    # Old chef access token must now be rejected due to token_version bump
    stale_token_resp = await client.get("/api/v1/users", headers=chef_headers)
    assert stale_token_resp.status_code == 401
    assert stale_token_resp.json()["error"]["code"] == "SESSION_REVOKED"

    # Re-login gives updated permissions
    chef_relogin = await _login(client, "chef.arjun@sunviewhotel.com", "ChefPassword!123")
    new_chef_headers = {"Authorization": f"Bearer {chef_relogin['body']['data']['access_token']}"}
    allowed_users = await client.get("/api/v1/users", headers=new_chef_headers)
    assert allowed_users.status_code == 200


@pytest.mark.asyncio
async def test_change_password_and_logout_revoke_sessions(
    client: AsyncClient,
    seeded_db: tuple[AsyncSession, SeedResult],
) -> None:
    db, _ = seeded_db
    login = await _login(client, "admin@sunviewhotel.com", "AdminStrongPassword!123")
    token = login["body"]["data"]["access_token"]
    rt = login["body"]["data"]["refresh_token"]
    headers = {"Authorization": f"Bearer {token}"}

    cp = await client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={
            "current_password": "AdminStrongPassword!123",
            "new_password": "NewAdminPassword!456",
        },
    )
    assert cp.status_code == 200

    # Old access token & refresh token both invalidated
    me_old = await client.get("/api/v1/auth/me", headers=headers)
    assert me_old.status_code == 401

    ref_old = await client.post("/api/v1/auth/refresh", json={"refresh_token": rt})
    assert ref_old.status_code == 401

    # Login with new password succeeds, then logout revokes family
    relogin = await _login(client, "admin@sunviewhotel.com", "NewAdminPassword!456")
    assert relogin["status"] == 200
    rt_new = relogin["body"]["data"]["refresh_token"]
    logout_resp = await client.post("/api/v1/auth/logout", json={"refresh_token": rt_new})
    assert logout_resp.status_code == 200

    row = (
        (await db.execute(select(RefreshToken).order_by(RefreshToken.id.desc()))).scalars().first()
    )
    assert row is not None and row.revoked_at is not None
