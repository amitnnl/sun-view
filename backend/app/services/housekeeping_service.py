"""Housekeeping & Maintenance services: cleaning workflow, inspections, and repairs."""

from typing import List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.security import utc_now
from app.models.hotel import Room
from app.models.housekeeping import HousekeepingTask, MaintenanceRequest, RoomInspection
from app.repositories.hotel import HousekeepingRepository
from app.schemas.common import PaginationMeta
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
from app.services.audit_service import AuditService


class HousekeepingService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = HousekeepingRepository(db)

    async def list_tasks(
        self,
        *,
        property_id: int,
        status: Optional[str] = None,
        assigned_to: Optional[int] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[List[HousekeepingTaskRead], PaginationMeta]:
        items, meta = await self.repo.list_tasks(
            property_id=property_id,
            status=status,
            assigned_to=assigned_to,
            page=page,
            page_size=page_size,
        )
        return [HousekeepingTaskRead.model_validate(t) for t in items], meta

    async def create_task(
        self,
        *,
        payload: HousekeepingTaskCreate,
        actor_id: int,
    ) -> HousekeepingTaskRead:
        room = (
            await self.db.execute(
                select(Room).where(
                    Room.id == payload.room_id,
                    Room.property_id == payload.property_id,
                    Room.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if room is None:
            raise NotFoundError("Room not found.", code="ROOM_NOT_FOUND")

        task = HousekeepingTask(
            property_id=payload.property_id,
            room_id=payload.room_id,
            task_type=payload.task_type,
            priority=payload.priority,
            status="ASSIGNED" if payload.assigned_to else "PENDING",
            assigned_to=payload.assigned_to,
            assigned_by=actor_id if payload.assigned_to else None,
            scheduled_for=payload.scheduled_for,
            notes=payload.notes,
        )
        self.db.add(task)
        if room.status == "AVAILABLE":
            room.status = "DIRTY"
        room.housekeeping_status = "DIRTY"
        await self.db.commit()
        await self.db.refresh(task)
        return HousekeepingTaskRead.model_validate(task)

    async def update_task_status(
        self,
        *,
        task_id: int,
        payload: HousekeepingTaskStatusUpdate,
        actor_id: int,
    ) -> HousekeepingTaskRead:
        task = await self.repo.get_by_id(task_id)
        if task is None:
            raise NotFoundError("Housekeeping task not found.", code="TASK_NOT_FOUND")

        room = (
            await self.db.execute(select(Room).where(Room.id == task.room_id).with_for_update())
        ).scalar_one()

        now = utc_now()
        if payload.assigned_to is not None:
            task.assigned_to = payload.assigned_to
            task.assigned_by = actor_id
        if payload.notes is not None:
            task.notes = payload.notes

        if payload.status == "IN_PROGRESS":
            task.status = "IN_PROGRESS"
            if task.started_at is None:
                task.started_at = now
            room.housekeeping_status = "IN_PROGRESS"
            if room.status != "OCCUPIED":
                room.status = "CLEANING_IN_PROGRESS"
        elif payload.status == "COMPLETED":
            if task.started_at is None:
                task.started_at = now
            task.status = "COMPLETED"
            task.completed_at = now
            room.housekeeping_status = "CLEAN"
        elif payload.status == "ASSIGNED":
            task.status = "ASSIGNED"
        elif payload.status == "CANCELLED":
            task.status = "CANCELLED"

        await self.db.commit()
        await self.db.refresh(task)
        return HousekeepingTaskRead.model_validate(task)

    async def inspect_room(
        self,
        *,
        payload: RoomInspectionCreate,
        actor_id: int,
        organization_id: int,
        request_id: Optional[str] = None,
    ) -> RoomInspectionRead:
        task = await self.repo.get_by_id(payload.housekeeping_task_id)
        if task is None:
            raise NotFoundError("Housekeeping task not found.", code="TASK_NOT_FOUND")
        if task.status not in {"COMPLETED", "INSPECTED"}:
            raise ValidationDomainError("Task must be COMPLETED before supervisor inspection.")

        existing = (
            await self.db.execute(
                select(RoomInspection).where(RoomInspection.housekeeping_task_id == task.id)
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError("This housekeeping task has already been inspected.")

        room = (
            await self.db.execute(select(Room).where(Room.id == task.room_id).with_for_update())
        ).scalar_one()

        inspection = RoomInspection(
            property_id=task.property_id,
            room_id=task.room_id,
            housekeeping_task_id=task.id,
            inspector_id=actor_id,
            result=payload.result,
            checklist_json=payload.checklist_json,
            remarks=payload.remarks,
        )
        self.db.add(inspection)

        if payload.result == "APPROVED":
            task.status = "INSPECTED"
            room.housekeeping_status = "INSPECTED"
            if room.status in {"DIRTY", "CLEANING_IN_PROGRESS", "INSPECTED"}:
                room.status = "AVAILABLE"
        else:
            task.status = "PENDING"
            task.completed_at = None
            room.housekeeping_status = "DIRTY"
            if room.status != "OCCUPIED":
                room.status = "DIRTY"

        await AuditService.record(
            self.db,
            organization_id=organization_id,
            property_id=task.property_id,
            user_id=actor_id,
            action=f"ROOM_INSPECTION_{payload.result}",
            entity_type="room",
            entity_id=str(room.id),
            after_state={"room_status": room.status, "hk_status": room.housekeeping_status},
            reason=payload.remarks,
            request_id=request_id,
        )
        await self.db.commit()
        await self.db.refresh(inspection)
        return RoomInspectionRead.model_validate(inspection)

    async def list_maintenance(
        self,
        *,
        property_id: int,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[List[MaintenanceRequestRead], PaginationMeta]:
        items, meta = await self.repo.list_maintenance(
            property_id=property_id, status=status, page=page, page_size=page_size
        )
        return [MaintenanceRequestRead.model_validate(m) for m in items], meta

    async def create_maintenance(
        self,
        *,
        payload: MaintenanceRequestCreate,
        actor_id: int,
    ) -> MaintenanceRequestRead:
        room = None
        if payload.room_id is not None:
            room = (
                await self.db.execute(
                    select(Room)
                    .where(
                        Room.id == payload.room_id,
                        Room.property_id == payload.property_id,
                        Room.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if room is None:
                raise NotFoundError("Room not found.", code="ROOM_NOT_FOUND")
            if payload.blocks_room_sale:
                if room.status == "OCCUPIED":
                    raise ValidationDomainError(
                        "Cannot mark an occupied room as UNDER_MAINTENANCE."
                    )
                room.status = "UNDER_MAINTENANCE"

        req = MaintenanceRequest(
            property_id=payload.property_id,
            room_id=payload.room_id,
            location_label=payload.location_label,
            title=payload.title.strip(),
            description=payload.description.strip(),
            priority=payload.priority,
            status="ASSIGNED" if payload.assigned_to else "OPEN",
            blocks_room_sale=payload.blocks_room_sale,
            reported_by=actor_id,
            assigned_to=payload.assigned_to,
        )
        self.db.add(req)
        await self.db.commit()
        await self.db.refresh(req)
        return MaintenanceRequestRead.model_validate(req)

    async def update_maintenance(
        self,
        *,
        request_id_pk: int,
        payload: MaintenanceRequestUpdate,
    ) -> MaintenanceRequestRead:
        req = (
            await self.db.execute(
                select(MaintenanceRequest).where(MaintenanceRequest.id == request_id_pk)
            )
        ).scalar_one_or_none()
        if req is None:
            raise NotFoundError("Maintenance request not found.", code="MAINTENANCE_NOT_FOUND")

        if payload.priority is not None:
            req.priority = payload.priority
        if payload.assigned_to is not None:
            req.assigned_to = payload.assigned_to
        if payload.resolution_notes is not None:
            req.resolution_notes = payload.resolution_notes
        if payload.blocks_room_sale is not None:
            req.blocks_room_sale = payload.blocks_room_sale

        if payload.status is not None:
            req.status = payload.status
            if payload.status in {"RESOLVED", "CLOSED"}:
                req.resolved_at = utc_now()
                if req.room_id is not None and req.blocks_room_sale:
                    room = (
                        await self.db.execute(
                            select(Room).where(Room.id == req.room_id).with_for_update()
                        )
                    ).scalar_one_or_none()
                    if room and room.status == "UNDER_MAINTENANCE":
                        room.status = "DIRTY"

        await self.db.commit()
        await self.db.refresh(req)
        return MaintenanceRequestRead.model_validate(req)
