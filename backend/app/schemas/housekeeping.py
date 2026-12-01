"""Pydantic v2 schemas for Housekeeping & Maintenance management."""

from datetime import datetime
from typing import Any, Dict, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.common import OrmSchema


class HousekeepingTaskCreate(BaseModel):
    property_id: int
    room_id: int
    task_type: Literal["CHECKOUT_CLEAN", "STAYOVER_CLEAN", "DEEP_CLEAN", "TURNDOWN"] = (
        "CHECKOUT_CLEAN"
    )
    priority: Literal["LOW", "NORMAL", "HIGH", "URGENT"] = "NORMAL"
    assigned_to: Optional[int] = None
    scheduled_for: Optional[datetime] = None
    notes: Optional[str] = Field(default=None, max_length=500)


class HousekeepingTaskStatusUpdate(BaseModel):
    status: Literal["ASSIGNED", "IN_PROGRESS", "COMPLETED", "CANCELLED"]
    assigned_to: Optional[int] = None
    notes: Optional[str] = Field(default=None, max_length=500)


class HousekeepingTaskRead(OrmSchema):
    id: int
    property_id: int
    room_id: int
    task_type: str
    priority: str
    status: str
    assigned_to: Optional[int]
    assigned_by: Optional[int]
    scheduled_for: Optional[datetime]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    notes: Optional[str]
    created_at: datetime


class RoomInspectionCreate(BaseModel):
    housekeeping_task_id: int
    result: Literal["APPROVED", "REJECTED"]
    checklist_json: Optional[Dict[str, Any]] = None
    remarks: Optional[str] = Field(default=None, max_length=500)


class RoomInspectionRead(OrmSchema):
    id: int
    property_id: int
    room_id: int
    housekeeping_task_id: Optional[int]
    inspector_id: int
    result: str
    checklist_json: Optional[Dict[str, Any]]
    remarks: Optional[str]
    inspected_at: datetime


class MaintenanceRequestCreate(BaseModel):
    property_id: int
    room_id: Optional[int] = None
    location_label: Optional[str] = Field(default=None, max_length=120)
    title: str = Field(min_length=3, max_length=150)
    description: str = Field(min_length=3)
    priority: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"
    blocks_room_sale: bool = False
    assigned_to: Optional[int] = None


class MaintenanceRequestUpdate(BaseModel):
    status: Optional[
        Literal["OPEN", "ASSIGNED", "IN_PROGRESS", "RESOLVED", "CLOSED", "CANCELLED"]
    ] = None
    priority: Optional[Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]] = None
    assigned_to: Optional[int] = None
    blocks_room_sale: Optional[bool] = None
    resolution_notes: Optional[str] = None


class MaintenanceRequestRead(OrmSchema):
    id: int
    property_id: int
    room_id: Optional[int]
    location_label: Optional[str]
    title: str
    description: str
    priority: str
    status: str
    blocks_room_sale: bool
    reported_by: int
    assigned_to: Optional[int]
    resolved_at: Optional[datetime]
    resolution_notes: Optional[str]
    created_at: datetime
