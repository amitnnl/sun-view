"""Security, SQLi, RBAC isolation, rate-limiting, concurrency & demo seed tests."""

import asyncio
import itertools
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import reset_rate_limiter
from app.main import create_app
from app.models.base import Base
from app.models.finance import Payment
from app.models.pos import KitchenTicket
from app.seeds.seed_demo import seed_demo_operations
from app.seeds.seed_hotel import seed_default_taxes
from app.seeds.seed_rbac import SeedResult, seed_rbac_and_org


async def _login_headers(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


@pytest.mark.asyncio
async def test_security_headers_and_sqli_resistance(
    client: AsyncClient, seeded_db: tuple[AsyncSession, SeedResult]
) -> None:
    db_session, seed = seeded_db
    await seed_demo_operations(
        db_session,
        organization_id=seed.organization_id,
        property_id=seed.property_id,
        branch_id=seed.branch_id,
    )
    # Run twice to prove demo seeder is 100% idempotent
    await seed_demo_operations(
        db_session,
        organization_id=seed.organization_id,
        property_id=seed.property_id,
        branch_id=seed.branch_id,
    )
    await db_session.commit()

    headers = await _login_headers(client, "admin@sunviewhotel.com", "AdminStrongPassword!123")
    health = await client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.headers.get("X-Content-Type-Options") == "nosniff"
    assert health.headers.get("X-Frame-Options") == "DENY"
    assert health.headers.get("X-Request-ID", "").startswith("req_")

    # SQL injection payload on search endpoints must be safely parameterized
    sqli = "' OR '1'='1'; DROP TABLE users;--"
    search_resp = await client.get(f"/api/v1/search?q={sqli}", headers=headers)
    assert search_resp.status_code == 200
    assert search_resp.json()["data"] == []

    guests_resp = await client.get(f"/api/v1/guests?search={sqli}", headers=headers)
    assert guests_resp.status_code == 200
    assert guests_resp.json()["data"] == []


@pytest.mark.asyncio
async def test_rbac_role_isolation_and_kds_zero_financials(
    client: AsyncClient, seeded_db: tuple[AsyncSession, SeedResult]
) -> None:
    db_session, seed = seeded_db
    admin_headers = await _login_headers(
        client, "admin@sunviewhotel.com", "AdminStrongPassword!123"
    )
    await seed_demo_operations(
        db_session,
        organization_id=seed.organization_id,
        property_id=seed.property_id,
        branch_id=seed.branch_id,
    )
    await db_session.commit()

    kitchen_role_id = seed.roles_by_slug["kitchen_staff"].id
    u_resp = await client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "full_name": "Chef Vikram",
            "email": "chef.vikram@sunviewhotel.com",
            "password": "ChefPassword!123",
            "default_property_id": seed.property_id,
            "default_branch_id": seed.branch_id,
            "role_assignments": [{"role_id": kitchen_role_id, "property_id": seed.property_id}],
        },
    )
    assert u_resp.status_code == 201
    chef_headers = await _login_headers(client, "chef.vikram@sunviewhotel.com", "ChefPassword!123")

    # Chef CANNOT read financial reports, guest folios, or invoices
    assert (await client.get("/api/v1/reports", headers=chef_headers)).status_code == 403
    assert (await client.get("/api/v1/guest-folios", headers=chef_headers)).status_code == 403
    assert (await client.get("/api/v1/invoices", headers=chef_headers)).status_code == 403

    outlets = (await client.get("/api/v1/outlets", headers=admin_headers)).json()["data"]
    kds_resp = await client.get(
        f"/api/v1/kitchen/tickets?outlet_id={outlets[0]['id']}", headers=chef_headers
    )
    assert kds_resp.status_code == 200


@pytest.mark.asyncio
async def test_auth_login_rate_limiting(
    client: AsyncClient, seeded_db: tuple[AsyncSession, SeedResult], monkeypatch: pytest.MonkeyPatch
) -> None:
    reset_rate_limiter()
    monkeypatch.setenv("LOGIN_RATE_LIMIT_PER_MINUTE", "3")
    get_settings.cache_clear()
    try:
        for _ in range(3):
            r = await client.post(
                "/api/v1/auth/login",
                json={"email": "wrong@sunviewhotel.com", "password": "BadPassword!123"},
            )
            assert r.status_code == 401

        blocked = await client.post(
            "/api/v1/auth/login",
            json={"email": "wrong@sunviewhotel.com", "password": "BadPassword!123"},
        )
        assert blocked.status_code == 429
        assert blocked.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
    finally:
        get_settings.cache_clear()
        reset_rate_limiter()


@pytest.mark.asyncio
async def test_concurrent_kot_and_duplicate_payment_idempotency(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reset_rate_limiter()
    db_file = tmp_path / "concurrent_pos_pay.db"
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
        await seed_demo_operations(
            setup_db,
            organization_id=seed.organization_id,
            property_id=seed.property_id,
            branch_id=seed.branch_id,
        )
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
        headers = await _login_headers(ac, "admin@sunviewhotel.com", "AdminStrongPassword!123")
        outlets = (await ac.get("/api/v1/outlets", headers=headers)).json()["data"]
        outlet_id = outlets[0]["id"]
        tables = (await ac.get(f"/api/v1/tables?outlet_id={outlet_id}", headers=headers)).json()[
            "data"
        ]
        menu = (await ac.get(f"/api/v1/menu/items?outlet_id={outlet_id}", headers=headers)).json()[
            "data"
        ]

        order = (
            await ac.post(
                "/api/v1/orders",
                headers=headers,
                json={
                    "property_id": seed.property_id,
                    "outlet_id": outlet_id,
                    "order_type": "DINE_IN",
                    "table_id": tables[0]["id"],
                    "items": [{"menu_item_id": menu[0]["id"], "quantity": "2.00"}],
                    "idempotency_key": "conc-ord-1",
                },
            )
        ).json()["data"]

        # Fire 2 simultaneous KOT requests with identical key
        await asyncio.gather(
            ac.post(
                f"/api/v1/orders/{order['id']}/kot",
                headers=headers,
                json={"idempotency_key": "same-kot-key"},
            ),
            ac.post(
                f"/api/v1/orders/{order['id']}/kot",
                headers=headers,
                json={"idempotency_key": "same-kot-key"},
            ),
        )

        async with session_factory() as check_db:
            tickets = (
                (
                    await check_db.execute(
                        select(KitchenTicket).where(KitchenTicket.order_id == order["id"])
                    )
                )
                .scalars()
                .all()
            )
            assert len(tickets) == 1

        await ac.post(f"/api/v1/orders/{order['id']}/bill", headers=headers)
        invoices = (
            await ac.post(
                "/api/v1/invoices",
                headers=headers,
                json={
                    "property_id": seed.property_id,
                    "branch_id": seed.branch_id,
                    "order_id": order["id"],
                    "split_mode": "SINGLE",
                },
            )
        ).json()["data"]
        inv = invoices[0]

        pay_payload = {
            "property_id": seed.property_id,
            "branch_id": seed.branch_id,
            "payment_method": "UPI",
            "amount": inv["grand_total"],
            "external_reference": "UPI-CONC-123",
            "allocations": [{"invoice_id": inv["id"], "amount": inv["grand_total"]}],
            "idempotency_key": "same-pay-key-01",
        }
        p_resps = await asyncio.gather(
            ac.post("/api/v1/payments", headers=headers, json=pay_payload),
            ac.post("/api/v1/payments", headers=headers, json=pay_payload),
        )
        assert any(r.status_code in (200, 201) for r in p_resps)

        async with session_factory() as check_db:
            payments = (
                (
                    await check_db.execute(
                        select(Payment).where(Payment.external_reference == "UPI-CONC-123")
                    )
                )
                .scalars()
                .all()
            )
            assert len(payments) == 1
            assert Decimal(str(payments[0].amount)) == Decimal(str(inv["grand_total"]))

    await engine.dispose()
