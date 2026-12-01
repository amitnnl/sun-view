"""RBAC services for Users, Roles, and Permission Management."""

from typing import List, Optional, Tuple

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.security import hash_password, utc_now
from app.models.auth import Role, RolePermission, User, UserRole
from app.repositories.auth import (
    AuditLogRepository,
    PermissionRepository,
    RoleRepository,
    UserRepository,
)
from app.schemas.common import PaginationMeta
from app.schemas.users import (
    RoleCreate,
    RoleRead,
    RoleUpdate,
    UserCreate,
    UserRead,
    UserRoleAssignment,
    UserUpdate,
)
from app.services.audit_service import AuditService


def _serialize_user(user: User) -> UserRead:
    roles = [ur.role.slug for ur in user.user_roles if ur.role and ur.role.is_active]
    return UserRead(
        id=user.id,
        organization_id=user.organization_id,
        default_property_id=user.default_property_id,
        default_branch_id=user.default_branch_id,
        employee_code=user.employee_code,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        is_active=user.is_active,
        is_super_admin=user.is_super_admin,
        failed_login_attempts=user.failed_login_attempts,
        locked_until=user.locked_until,
        last_login_at=user.last_login_at,
        roles=roles,
        created_at=user.created_at,
    )


def _serialize_role(role: Role) -> RoleRead:
    perms = sorted({rp.permission.code for rp in role.role_permissions if rp.permission})
    return RoleRead(
        id=role.id,
        organization_id=role.organization_id,
        slug=role.slug,
        name=role.name,
        description=role.description,
        is_system=role.is_system,
        is_active=role.is_active,
        permissions=perms,
    )


class UserService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.roles = RoleRepository(db)

    async def list_users(
        self,
        *,
        organization_id: int,
        search: Optional[str] = None,
        is_active: Optional[bool] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[List[UserRead], PaginationMeta]:
        items, meta = await self.users.list_users(
            organization_id=organization_id,
            search=search,
            is_active=is_active,
            page=page,
            page_size=page_size,
        )
        return [_serialize_user(u) for u in items], meta

    async def get_user(self, *, user_id: int, organization_id: int) -> UserRead:
        user = await self.users.get_with_roles(user_id, organization_id)
        if user is None:
            raise NotFoundError("User not found.", code="USER_NOT_FOUND")
        return _serialize_user(user)

    async def create_user(
        self,
        *,
        organization_id: int,
        payload: UserCreate,
        actor_id: int,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> UserRead:
        normalized_email = payload.email.lower().strip()
        existing = await self.users.get_by_email(normalized_email)
        if existing is not None:
            raise ConflictError("A user with this email already exists.", code="EMAIL_EXISTS")

        user = User(
            organization_id=organization_id,
            default_property_id=payload.default_property_id,
            default_branch_id=payload.default_branch_id,
            employee_code=payload.employee_code,
            full_name=payload.full_name.strip(),
            email=normalized_email,
            phone=payload.phone,
            password_hash=hash_password(payload.password),
            is_active=payload.is_active,
        )
        self.users.add(user)
        await self.db.flush()

        await self._replace_user_roles(
            user_id=user.id,
            organization_id=organization_id,
            assignments=payload.role_assignments,
            actor_id=actor_id,
        )
        await AuditService.record(
            self.db,
            organization_id=organization_id,
            user_id=actor_id,
            action="USER_CREATED",
            entity_type="user",
            entity_id=str(user.id),
            after_state={
                "email": user.email,
                "roles": [a.role_id for a in payload.role_assignments],
            },
            ip_address=ip_address,
            request_id=request_id,
        )
        await self.db.commit()
        created = await self.users.get_with_roles(user.id, organization_id)
        assert created is not None
        return _serialize_user(created)

    async def update_user(
        self,
        *,
        user_id: int,
        organization_id: int,
        payload: UserUpdate,
        actor_id: int,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> UserRead:
        user = await self.users.get_with_roles(user_id, organization_id)
        if user is None:
            raise NotFoundError("User not found.", code="USER_NOT_FOUND")

        before = {"is_active": user.is_active, "full_name": user.full_name}

        if payload.full_name is not None:
            user.full_name = payload.full_name.strip()
        if payload.phone is not None:
            user.phone = payload.phone
        if payload.employee_code is not None:
            user.employee_code = payload.employee_code
        if payload.default_property_id is not None:
            user.default_property_id = payload.default_property_id
        if payload.default_branch_id is not None:
            user.default_branch_id = payload.default_branch_id
        if payload.is_active is not None:
            if user.id == actor_id and not payload.is_active:
                raise ValidationDomainError("You cannot deactivate your own account.")
            user.is_active = payload.is_active
            if not payload.is_active:
                user.token_version += 1
        if payload.unlock_account:
            user.failed_login_attempts = 0
            user.locked_until = None
        if payload.role_assignments is not None:
            await self._replace_user_roles(
                user_id=user.id,
                organization_id=organization_id,
                assignments=payload.role_assignments,
                actor_id=actor_id,
            )
            user.token_version += 1

        await AuditService.record(
            self.db,
            organization_id=organization_id,
            user_id=actor_id,
            action="USER_UPDATED",
            entity_type="user",
            entity_id=str(user.id),
            before_state=before,
            after_state={"is_active": user.is_active, "full_name": user.full_name},
            ip_address=ip_address,
            request_id=request_id,
        )
        await self.db.commit()
        updated = await self.users.get_with_roles(user.id, organization_id)
        assert updated is not None
        return _serialize_user(updated)

    async def soft_delete_user(
        self,
        *,
        user_id: int,
        organization_id: int,
        actor_id: int,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> None:
        user = await self.users.get_with_roles(user_id, organization_id)
        if user is None:
            raise NotFoundError("User not found.", code="USER_NOT_FOUND")
        if user.id == actor_id:
            raise ValidationDomainError("You cannot delete your own account.")
        if user.is_super_admin:
            raise ValidationDomainError("Super admin accounts cannot be deleted via API.")

        user.deleted_at = utc_now()
        user.is_active = False
        user.token_version += 1
        await AuditService.record(
            self.db,
            organization_id=organization_id,
            user_id=actor_id,
            action="USER_DELETED",
            entity_type="user",
            entity_id=str(user.id),
            ip_address=ip_address,
            request_id=request_id,
        )
        await self.db.commit()

    async def _replace_user_roles(
        self,
        *,
        user_id: int,
        organization_id: int,
        assignments: List[UserRoleAssignment],
        actor_id: int,
    ) -> None:
        role_ids = {a.role_id for a in assignments}
        if role_ids:
            valid_roles = (
                (
                    await self.db.execute(
                        select(Role).where(
                            Role.organization_id == organization_id,
                            Role.id.in_(role_ids),
                        )
                    )
                )
                .scalars()
                .all()
            )
            if len(valid_roles) != len(role_ids):
                raise ValidationDomainError("One or more specified roles do not exist.")

        await self.db.execute(delete(UserRole).where(UserRole.user_id == user_id))
        for item in assignments:
            self.db.add(
                UserRole(
                    user_id=user_id,
                    role_id=item.role_id,
                    property_id=item.property_id,
                    branch_id=item.branch_id,
                    assigned_by=actor_id,
                )
            )
        await self.db.flush()


class RoleService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.roles = RoleRepository(db)
        self.permissions = PermissionRepository(db)
        self.audit_logs = AuditLogRepository(db)

    async def list_roles(self, organization_id: int) -> List[RoleRead]:
        roles = await self.roles.list_roles(organization_id)
        return [_serialize_role(r) for r in roles]

    async def create_role(
        self,
        *,
        organization_id: int,
        payload: RoleCreate,
        actor_id: int,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> RoleRead:
        existing = await self.roles.get_by_slug(organization_id, payload.slug)
        if existing is not None:
            raise ConflictError("Role slug already exists.", code="ROLE_EXISTS")

        perms = await self.permissions.get_by_codes(payload.permission_codes)
        if len(perms) != len(set(payload.permission_codes)):
            raise ValidationDomainError("One or more permission codes are invalid.")

        role = Role(
            organization_id=organization_id,
            slug=payload.slug,
            name=payload.name.strip(),
            description=payload.description,
            is_system=False,
            is_active=payload.is_active,
        )
        self.roles.add(role)
        await self.db.flush()

        for perm in perms:
            self.db.add(RolePermission(role_id=role.id, permission_id=perm.id, granted_by=actor_id))

        await AuditService.record(
            self.db,
            organization_id=organization_id,
            user_id=actor_id,
            action="ROLE_CREATED",
            entity_type="role",
            entity_id=str(role.id),
            after_state={"slug": role.slug, "permissions": payload.permission_codes},
            ip_address=ip_address,
            request_id=request_id,
        )
        await self.db.commit()
        created = await self.roles.get_with_permissions(role.id, organization_id)
        assert created is not None
        return _serialize_role(created)

    async def update_role(
        self,
        *,
        role_id: int,
        organization_id: int,
        payload: RoleUpdate,
        actor_id: int,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> RoleRead:
        role = await self.roles.get_with_permissions(role_id, organization_id)
        if role is None:
            raise NotFoundError("Role not found.", code="ROLE_NOT_FOUND")
        if payload.name is not None:
            role.name = payload.name.strip()
        if payload.description is not None:
            role.description = payload.description
        if payload.is_active is not None:
            if role.is_system and not payload.is_active:
                raise ValidationDomainError("System roles cannot be deactivated.")
            role.is_active = payload.is_active

        await AuditService.record(
            self.db,
            organization_id=organization_id,
            user_id=actor_id,
            action="ROLE_UPDATED",
            entity_type="role",
            entity_id=str(role.id),
            ip_address=ip_address,
            request_id=request_id,
        )
        await self.db.commit()
        updated = await self.roles.get_with_permissions(role.id, organization_id)
        assert updated is not None
        return _serialize_role(updated)

    async def replace_role_permissions(
        self,
        *,
        role_id: int,
        organization_id: int,
        permission_codes: List[str],
        actor_id: int,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> RoleRead:
        role = await self.roles.get_with_permissions(role_id, organization_id)
        if role is None:
            raise NotFoundError("Role not found.", code="ROLE_NOT_FOUND")

        unique_codes = sorted(set(permission_codes))
        perms = await self.permissions.get_by_codes(unique_codes)
        if len(perms) != len(unique_codes):
            raise ValidationDomainError("One or more permission codes are invalid.")

        before_codes = sorted({rp.permission.code for rp in role.role_permissions if rp.permission})
        await self.db.execute(delete(RolePermission).where(RolePermission.role_id == role.id))
        for perm in perms:
            self.db.add(RolePermission(role_id=role.id, permission_id=perm.id, granted_by=actor_id))

        await AuditService.record(
            self.db,
            organization_id=organization_id,
            user_id=actor_id,
            action="ROLE_PERMISSIONS_UPDATED",
            entity_type="role",
            entity_id=str(role.id),
            before_state={"permissions": before_codes},
            after_state={"permissions": unique_codes},
            ip_address=ip_address,
            request_id=request_id,
        )
        await self.db.commit()
        updated = await self.roles.get_with_permissions(role.id, organization_id)
        assert updated is not None
        return _serialize_role(updated)

    async def list_permissions(self, module: Optional[str] = None):
        return await self.permissions.list_all(module=module)
