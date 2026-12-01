"""Repositories for Users, Roles, Permissions, Refresh Tokens, and Audit Logs."""

from datetime import datetime
from typing import List, Optional, Sequence, Tuple

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.auth import (
    AuditLog,
    LoginAttempt,
    Permission,
    RefreshToken,
    Role,
    RolePermission,
    User,
    UserRole,
)
from app.repositories.base import BaseRepository
from app.schemas.common import PaginationMeta


class UserRepository(BaseRepository[User]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, User)

    async def get_by_email(self, email: str) -> Optional[User]:
        stmt = (
            select(User)
            .options(
                selectinload(User.user_roles)
                .selectinload(UserRole.role)
                .selectinload(Role.role_permissions)
                .selectinload(RolePermission.permission)
            )
            .where(User.email == email.lower().strip(), User.deleted_at.is_(None))
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_with_roles(self, user_id: int, organization_id: int) -> Optional[User]:
        stmt = (
            select(User)
            .options(selectinload(User.user_roles).selectinload(UserRole.role))
            .where(
                User.id == user_id,
                User.organization_id == organization_id,
                User.deleted_at.is_(None),
            )
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def list_users(
        self,
        *,
        organization_id: int,
        search: Optional[str] = None,
        is_active: Optional[bool] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[Sequence[User], PaginationMeta]:
        stmt = (
            select(User)
            .options(selectinload(User.user_roles).selectinload(UserRole.role))
            .where(User.organization_id == organization_id, User.deleted_at.is_(None))
            .order_by(User.created_at.desc(), User.id.desc())
        )
        if is_active is not None:
            stmt = stmt.where(User.is_active == is_active)
        if search:
            like = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    User.full_name.ilike(like),
                    User.email.ilike(like),
                    User.employee_code.ilike(like),
                )
            )
        return await self.paginate(stmt, page=page, page_size=page_size)


class RoleRepository(BaseRepository[Role]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, Role)

    async def get_with_permissions(self, role_id: int, organization_id: int) -> Optional[Role]:
        stmt = (
            select(Role)
            .options(selectinload(Role.role_permissions).selectinload(RolePermission.permission))
            .where(Role.id == role_id, Role.organization_id == organization_id)
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_by_slug(self, organization_id: int, slug: str) -> Optional[Role]:
        stmt = select(Role).where(Role.organization_id == organization_id, Role.slug == slug)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def list_roles(self, organization_id: int) -> Sequence[Role]:
        stmt = (
            select(Role)
            .options(selectinload(Role.role_permissions).selectinload(RolePermission.permission))
            .where(Role.organization_id == organization_id)
            .order_by(Role.id.asc())
        )
        return (await self.db.execute(stmt)).scalars().unique().all()


class PermissionRepository(BaseRepository[Permission]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, Permission)

    async def list_all(self, module: Optional[str] = None) -> Sequence[Permission]:
        stmt = select(Permission).order_by(Permission.module.asc(), Permission.action.asc())
        if module:
            stmt = stmt.where(Permission.module == module)
        return (await self.db.execute(stmt)).scalars().all()

    async def get_by_codes(self, codes: List[str]) -> Sequence[Permission]:
        if not codes:
            return []
        stmt = select(Permission).where(Permission.code.in_(codes))
        return (await self.db.execute(stmt)).scalars().all()


class RefreshTokenRepository(BaseRepository[RefreshToken]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, RefreshToken)

    async def get_by_hash(self, token_hash: str) -> Optional[RefreshToken]:
        stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def revoke_family(self, token_family_id: str, revoked_at: datetime) -> None:
        stmt = (
            update(RefreshToken)
            .where(
                RefreshToken.token_family_id == token_family_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
        )
        await self.db.execute(stmt)

    async def revoke_all_for_user(self, user_id: int, revoked_at: datetime) -> None:
        stmt = (
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=revoked_at)
        )
        await self.db.execute(stmt)


class LoginAttemptRepository(BaseRepository[LoginAttempt]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, LoginAttempt)


class AuditLogRepository(BaseRepository[AuditLog]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, AuditLog)

    async def list_logs(
        self,
        *,
        organization_id: int,
        entity_type: Optional[str] = None,
        action: Optional[str] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[Sequence[AuditLog], PaginationMeta]:
        stmt = (
            select(AuditLog)
            .where(AuditLog.organization_id == organization_id)
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        )
        if entity_type:
            stmt = stmt.where(AuditLog.entity_type == entity_type)
        if action:
            stmt = stmt.where(AuditLog.action == action)
        return await self.paginate(stmt, page=page, page_size=page_size)
