"""Idempotent RBAC, organization, property, branch, and bootstrap admin seeder."""

from dataclasses import dataclass
from typing import Dict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import DEFAULT_ROLES, SYSTEM_PERMISSIONS
from app.core.security import hash_password
from app.models.auth import (
    Branch,
    Organization,
    Permission,
    Property,
    Role,
    RolePermission,
    User,
    UserRole,
)


@dataclass
class SeedResult:
    organization_id: int
    property_id: int
    branch_id: int
    roles_by_slug: Dict[str, Role]


async def seed_rbac_and_org(
    db: AsyncSession,
    *,
    admin_email: str | None = None,
    admin_password: str | None = None,
) -> SeedResult:
    """Idempotently seed permissions, default organization/property/branch, and 11 roles."""
    # 1. Upsert global permissions
    existing_perms = {p.code: p for p in (await db.execute(select(Permission))).scalars().all()}
    for module, action, description in SYSTEM_PERMISSIONS:
        code = f"{module}:{action}"
        if code not in existing_perms:
            perm = Permission(
                code=code,
                module=module,
                action=action,
                description=description,
            )
            db.add(perm)
            existing_perms[code] = perm
    await db.flush()

    # 2. Ensure default organization, property, and branch
    org = (
        await db.execute(select(Organization).where(Organization.code == "SUNVIEW"))
    ).scalar_one_or_none()
    if org is None:
        org = Organization(
            code="SUNVIEW",
            name="Hotel Sun Plaza Hospitality Group",
            legal_name="Hotel Sun Plaza Pvt. Ltd.",
            base_currency="INR",
            is_active=True,
        )
        db.add(org)
        await db.flush()

    prop = (
        await db.execute(
            select(Property).where(Property.organization_id == org.id, Property.code == "SV-MAIN")
        )
    ).scalar_one_or_none()
    if prop is None:
        prop = Property(
            organization_id=org.id,
            code="SV-MAIN",
            name="Hotel Sun Plaza",
            legal_entity_name="Hotel Sun Plaza Narnaul",
            state_code="06",
            address_line1="On Delhi State Highway No. 26, Sun Plaza Mall, 2nd Floor, Mahavir Chowk",
            city="Narnaul",
            state="Haryana",
            country="India",
            postal_code="123001",
            phone="+91 94682 94700",
            email="hotelsunplazannl@gmail.com",
            timezone="Asia/Kolkata",
        )
        db.add(prop)
        await db.flush()

    branch = (
        await db.execute(select(Branch).where(Branch.property_id == prop.id, Branch.code == "MAIN"))
    ).scalar_one_or_none()
    if branch is None:
        branch = Branch(
            property_id=prop.id,
            code="MAIN",
            name="Main Property Branch",
            is_main_branch=True,
        )
        db.add(branch)
        await db.flush()

    # 3. Upsert the 11 system roles and their default permissions
    existing_roles = {
        r.slug: r
        for r in (await db.execute(select(Role).where(Role.organization_id == org.id)))
        .scalars()
        .all()
    }
    for slug, (name, description, perm_codes) in DEFAULT_ROLES.items():
        role = existing_roles.get(slug)
        if role is None:
            role = Role(
                organization_id=org.id,
                slug=slug,
                name=name,
                description=description,
                is_system=True,
                is_active=True,
            )
            db.add(role)
            await db.flush()
            existing_roles[slug] = role

        current_perm_ids = set(
            (
                await db.execute(
                    select(RolePermission.permission_id).where(RolePermission.role_id == role.id)
                )
            )
            .scalars()
            .all()
        )
        for code in perm_codes:
            perm = existing_perms[code]
            if perm.id not in current_perm_ids:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))

    # 4. Optionally seed bootstrap Super Admin when explicit credentials are provided via CLI/env
    if admin_email and admin_password:
        normalized = admin_email.lower().strip()
        admin = (
            await db.execute(select(User).where(User.email == normalized))
        ).scalar_one_or_none()
        if admin is None:
            admin = User(
                organization_id=org.id,
                default_property_id=prop.id,
                default_branch_id=branch.id,
                employee_code="EMP-0001",
                full_name="System Super Admin",
                email=normalized,
                password_hash=hash_password(admin_password),
                is_active=True,
                is_super_admin=True,
            )
            db.add(admin)
            await db.flush()
            db.add(
                UserRole(
                    user_id=admin.id,
                    role_id=existing_roles["super_admin"].id,
                    property_id=prop.id,
                    branch_id=branch.id,
                )
            )

    await db.flush()
    return SeedResult(
        organization_id=org.id,
        property_id=prop.id,
        branch_id=branch.id,
        roles_by_slug=existing_roles,
    )
