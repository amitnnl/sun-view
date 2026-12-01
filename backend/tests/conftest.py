"""Shared pytest fixtures for async FastAPI & SQLAlchemy integration testing."""

import os
import secrets
from typing import AsyncGenerator

import pytest_asyncio
from cryptography.fernet import Fernet
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Set deterministic test environment before importing Settings-dependent modules
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("JWT_SECRET_KEY", secrets.token_hex(32))
os.environ.setdefault("PII_ENCRYPTION_KEY", Fernet.generate_key().decode("utf-8"))
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "15")
os.environ.setdefault("REFRESH_TOKEN_EXPIRE_DAYS", "7")
os.environ.setdefault("MAX_FAILED_LOGIN_ATTEMPTS", "5")
os.environ.setdefault("ACCOUNT_LOCKOUT_MINUTES", "15")

from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import reset_rate_limiter
from app.main import create_app
from app.models import Base
from app.seeds.seed_hotel import seed_default_taxes
from app.seeds.seed_rbac import SeedResult, seed_rbac_and_org

get_settings.cache_clear()


@pytest_asyncio.fixture()
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    reset_rate_limiter()
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest_asyncio.fixture()
async def seeded_db(db_session: AsyncSession) -> tuple[AsyncSession, SeedResult]:
    result = await seed_rbac_and_org(
        db_session,
        admin_email="admin@sunviewhotel.com",
        admin_password="AdminStrongPassword!123",
    )
    await seed_default_taxes(db_session, organization_id=result.organization_id)
    await db_session.commit()
    return db_session, result


@pytest_asyncio.fixture()
async def client(
    seeded_db: tuple[AsyncSession, SeedResult],
) -> AsyncGenerator[AsyncClient, None]:
    session, _ = seeded_db
    app = create_app(skip_lifespan_validation=True)

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield session

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
