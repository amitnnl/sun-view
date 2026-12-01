"""Domain 3 models: Housekeeping Tasks, Room Inspections, and Maintenance Requests."""

from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, PKType, TimestampMixin, utc_now


class HousekeepingTask(Base, TimestampMixin):
    __tablename__ = "housekeeping_tasks"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    room_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("rooms.id", ondelete="RESTRICT"), nullable=False
    )
    task_type: Mapped[str] = mapped_column(String(24), nullable=False, default="CHECKOUT_CLEAN")
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="NORMAL")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="PENDING")
    assigned_to: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    assigned_by: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    scheduled_for: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    inspection: Mapped[Optional["RoomInspection"]] = relationship(
        back_populates="task", uselist=False
    )

    __table_args__ = (
        Index("idx_hk_prop_status", "property_id", "status", "priority"),
        Index("idx_hk_room", "room_id", "created_at"),
        Index("idx_hk_staff", "assigned_to", "status"),
        Base.__table_args__,
    )


class RoomInspection(Base):
    __tablename__ = "room_inspections"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    room_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("rooms.id", ondelete="RESTRICT"), nullable=False
    )
    housekeeping_task_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("housekeeping_tasks.id", ondelete="SET NULL"), nullable=True
    )
    inspector_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    result: Mapped[str] = mapped_column(String(20), nullable=False)
    checklist_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    remarks: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    inspected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    task: Mapped[Optional["HousekeepingTask"]] = relationship(back_populates="inspection")

    __table_args__ = (
        UniqueConstraint("housekeeping_task_id", name="uq_insp_task"),
        Index("idx_insp_room_time", "room_id", "inspected_at"),
        Base.__table_args__,
    )


class MaintenanceRequest(Base, TimestampMixin):
    __tablename__ = "maintenance_requests"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    room_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("rooms.id", ondelete="SET NULL"), nullable=True
    )
    location_label: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="MEDIUM")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="OPEN")
    blocks_room_sale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reported_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    assigned_to: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index("idx_mr_prop_status", "property_id", "status", "priority"),
        Index("idx_mr_room", "room_id", "status"),
        Base.__table_args__,
    )
