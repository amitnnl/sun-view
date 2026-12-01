"""Housekeeping & Maintenance endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUserContext, require_permission
from app.schemas.common import SuccessResponse
from app.schemas.housekeeping import (
    HousekeepingTaskCreate,
    HousekeepingTaskRead,
    HousekeepingTaskStatusUpdate,
    MaintenanceRequestCreate,
    MaintenanceRequestRead,
    MaintenanceRequestUpdate,
    RoomInspectionCreate,
    RoomInspectionRead,
)
from app.services.housekeeping_service import HousekeepingService

router = APIRouter(tags=["Housekeeping & Maintenance"])


def _default_prop(ctx: CurrentUserContext, property_id: Optional[int]) -> int:
    return property_id if property_id is not None else (ctx.user.default_property_id or 1)


@router.get("/housekeeping/tasks", response_model=SuccessResponse[List[HousekeepingTaskRead]])
async def list_tasks(
    property_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    assigned_to: Optional[int] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: CurrentUserContext = Depends(require_permission("housekeeping:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[HousekeepingTaskRead]]:
    items, meta = await HousekeepingService(db).list_tasks(
        property_id=_default_prop(ctx, property_id),
        status=status_filter,
        assigned_to=assigned_to,
        page=page,
        page_size=page_size,
    )
    return SuccessResponse(data=items, meta=meta)


@router.post(
    "/housekeeping/tasks",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[HousekeepingTaskRead],
)
async def create_task(
    payload: HousekeepingTaskCreate,
    ctx: CurrentUserContext = Depends(require_permission("housekeeping:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[HousekeepingTaskRead]:
    task = await HousekeepingService(db).create_task(payload=payload, actor_id=ctx.user.id)
    return SuccessResponse(data=task)


@router.patch(
    "/housekeeping/tasks/{task_id}/status", response_model=SuccessResponse[HousekeepingTaskRead]
)
async def update_task_status(
    task_id: int,
    payload: HousekeepingTaskStatusUpdate,
    ctx: CurrentUserContext = Depends(require_permission("housekeeping:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[HousekeepingTaskRead]:
    task = await HousekeepingService(db).update_task_status(
        task_id=task_id, payload=payload, actor_id=ctx.user.id
    )
    return SuccessResponse(data=task)


@router.post(
    "/housekeeping/inspections",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[RoomInspectionRead],
)
async def inspect_room(
    payload: RoomInspectionCreate,
    ctx: CurrentUserContext = Depends(require_permission("housekeeping:approve")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[RoomInspectionRead]:
    inspection = await HousekeepingService(db).inspect_room(
        payload=payload,
        actor_id=ctx.user.id,
        organization_id=ctx.user.organization_id,
    )
    return SuccessResponse(data=inspection)


@router.get("/maintenance", response_model=SuccessResponse[List[MaintenanceRequestRead]])
async def list_maintenance(
    property_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: CurrentUserContext = Depends(require_permission("maintenance:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[MaintenanceRequestRead]]:
    items, meta = await HousekeepingService(db).list_maintenance(
        property_id=_default_prop(ctx, property_id),
        status=status_filter,
        page=page,
        page_size=page_size,
    )
    return SuccessResponse(data=items, meta=meta)


@router.post(
    "/maintenance",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[MaintenanceRequestRead],
)
async def create_maintenance(
    payload: MaintenanceRequestCreate,
    ctx: CurrentUserContext = Depends(require_permission("maintenance:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[MaintenanceRequestRead]:
    req = await HousekeepingService(db).create_maintenance(payload=payload, actor_id=ctx.user.id)
    return SuccessResponse(data=req)


@router.patch(
    "/maintenance/{request_id_pk}", response_model=SuccessResponse[MaintenanceRequestRead]
)
async def update_maintenance(
    request_id_pk: int,
    payload: MaintenanceRequestUpdate,
    _: CurrentUserContext = Depends(require_permission("maintenance:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[MaintenanceRequestRead]:
    req = await HousekeepingService(db).update_maintenance(
        request_id_pk=request_id_pk, payload=payload
    )
    return SuccessResponse(data=req)
