"""CLI entry point to run idempotent RBAC & organization seeding."""

import asyncio
import os
import sys

from app.core.config import get_settings
from app.core.database import close_engine, get_session_factory, init_engine
from app.seeds.seed_demo import seed_demo_operations
from app.seeds.seed_hotel import seed_default_taxes
from app.seeds.seed_rbac import seed_rbac_and_org


async def main() -> None:
    settings = get_settings()
    settings.validate_security_settings()
    init_engine(settings.DATABASE_URL)

    admin_email = os.getenv("BOOTSTRAP_ADMIN_EMAIL") or settings.BOOTSTRAP_ADMIN_EMAIL or None
    admin_password = (
        os.getenv("BOOTSTRAP_ADMIN_PASSWORD") or settings.BOOTSTRAP_ADMIN_PASSWORD or None
    )
    with_demo = "--with-demo" in sys.argv or os.getenv("SEED_DEMO", "").lower() == "true"

    factory = get_session_factory()
    async with factory() as session:
        result = await seed_rbac_and_org(
            session,
            admin_email=admin_email,
            admin_password=admin_password,
        )
        await seed_default_taxes(session, organization_id=result.organization_id)
        if with_demo:
            await seed_demo_operations(
                session,
                organization_id=result.organization_id,
                property_id=result.property_id,
                branch_id=result.branch_id,
            )
        await session.commit()
        print(
            f"Seeded org_id={result.organization_id}, property_id={result.property_id}, "
            f"branch_id={result.branch_id}, roles={len(result.roles_by_slug)}"
        )

    await close_engine()


if __name__ == "__main__":
    asyncio.run(main())
