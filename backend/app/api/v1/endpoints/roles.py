"""Role and centralized permission assignment endpoints."""

from typing import List

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUserContext, require_permission
from app.schemas.common import SuccessResponse
from app.schemas.users import RoleCreate, RolePermissionsUpdate, RoleRead, RoleUpdate
from app.services.rbac_service import RoleService

router = APIRouter(prefix="/roles", tags=["Roles"])


@router.get("", response_model=SuccessResponse[List[RoleRead]])
async def list_roles(
    ctx: CurrentUserContext = Depends(require_permission("roles:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[RoleRead]]:
    roles = await RoleService(db).list_roles(ctx.user.organization_id)
    return SuccessResponse(data=roles)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=SuccessResponse[RoleRead])
async def create_role(
    payload: RoleCreate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permission("roles:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[RoleRead]:
    role = await RoleService(db).create_role(
        organization_id=ctx.user.organization_id,
        payload=payload,
        actor_id=ctx.user.id,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )
    return SuccessResponse(data=role)


@router.patch("/{role_id}", response_model=SuccessResponse[RoleRead])
async def update_role(
    role_id: int,
    payload: RoleUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permission("roles:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[RoleRead]:
    role = await RoleService(db).update_role(
        role_id=role_id,
        organization_id=ctx.user.organization_id,
        payload=payload,
        actor_id=ctx.user.id,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )
    return SuccessResponse(data=role)


@router.put("/{role_id}/permissions", response_model=SuccessResponse[RoleRead])
async def replace_role_permissions(
    role_id: int,
    payload: RolePermissionsUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permission("roles:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[RoleRead]:
    role = await RoleService(db).replace_role_permissions(
        role_id=role_id,
        organization_id=ctx.user.organization_id,
        permission_codes=payload.permission_codes,
        actor_id=ctx.user.id,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )
    return SuccessResponse(data=role)
