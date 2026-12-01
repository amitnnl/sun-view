"""Permission catalog and audit log endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUserContext, require_permission
from app.repositories.auth import AuditLogRepository
from app.schemas.common import SuccessResponse
from app.schemas.users import AuditLogRead, PermissionRead
from app.services.rbac_service import RoleService

permissions_router = APIRouter(prefix="/permissions", tags=["Permissions"])
audit_router = APIRouter(prefix="/audit-logs", tags=["Audit Logs"])


@permissions_router.get("", response_model=SuccessResponse[List[PermissionRead]])
async def list_permissions(
    module: Optional[str] = Query(default=None),
    _: CurrentUserContext = Depends(require_permission("roles:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[PermissionRead]]:
    perms = await RoleService(db).list_permissions(module=module)
    return SuccessResponse(data=[PermissionRead.model_validate(p) for p in perms])


@audit_router.get("", response_model=SuccessResponse[List[AuditLogRead]])
async def list_audit_logs(
    entity_type: Optional[str] = Query(default=None),
    action: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: CurrentUserContext = Depends(require_permission("audit_logs:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[AuditLogRead]]:
    items, meta = await AuditLogRepository(db).list_logs(
        organization_id=ctx.user.organization_id,
        entity_type=entity_type,
        action=action,
        page=page,
        page_size=page_size,
    )
    return SuccessResponse(
        data=[AuditLogRead.model_validate(item) for item in items],
        meta=meta,
    )
