"""User management endpoints protected by RBAC permissions."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUserContext, require_permission
from app.schemas.common import MessageResponse, SuccessResponse
from app.schemas.users import UserCreate, UserRead, UserUpdate
from app.services.rbac_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=SuccessResponse[List[UserRead]])
async def list_users(
    search: Optional[str] = Query(default=None),
    is_active: Optional[bool] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: CurrentUserContext = Depends(require_permission("users:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[UserRead]]:
    items, meta = await UserService(db).list_users(
        organization_id=ctx.user.organization_id,
        search=search,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )
    return SuccessResponse(data=items, meta=meta)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=SuccessResponse[UserRead])
async def create_user(
    payload: UserCreate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permission("users:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[UserRead]:
    user = await UserService(db).create_user(
        organization_id=ctx.user.organization_id,
        payload=payload,
        actor_id=ctx.user.id,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )
    return SuccessResponse(data=user)


@router.get("/{user_id}", response_model=SuccessResponse[UserRead])
async def get_user(
    user_id: int,
    ctx: CurrentUserContext = Depends(require_permission("users:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[UserRead]:
    user = await UserService(db).get_user(user_id=user_id, organization_id=ctx.user.organization_id)
    return SuccessResponse(data=user)


@router.patch("/{user_id}", response_model=SuccessResponse[UserRead])
async def update_user(
    user_id: int,
    payload: UserUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permission("users:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[UserRead]:
    user = await UserService(db).update_user(
        user_id=user_id,
        organization_id=ctx.user.organization_id,
        payload=payload,
        actor_id=ctx.user.id,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )
    return SuccessResponse(data=user)


@router.delete("/{user_id}", response_model=SuccessResponse[MessageResponse])
async def delete_user(
    user_id: int,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permission("users:delete")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[MessageResponse]:
    await UserService(db).soft_delete_user(
        user_id=user_id,
        organization_id=ctx.user.organization_id,
        actor_id=ctx.user.id,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )
    return SuccessResponse(data=MessageResponse(message="User deleted successfully."))
