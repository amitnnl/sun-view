"""Domain 5 models: POS Orders, Order Items, Modifiers, Kitchen Tickets (KOT/KDS), Print Logs."""

from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, PKType, TimestampMixin, utc_now


class Order(Base, TimestampMixin):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    outlet_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("restaurant_outlets.id", ondelete="RESTRICT"), nullable=False
    )
    order_number: Mapped[str] = mapped_column(String(32), nullable=False)
    order_type: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="OPEN")
    table_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("restaurant_tables.id", ondelete="SET NULL"), nullable=True
    )
    reservation_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("reservations.id", ondelete="RESTRICT"), nullable=True
    )
    room_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("rooms.id", ondelete="SET NULL"), nullable=True
    )
    guest_folio_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("guest_folios.id", ondelete="RESTRICT"), nullable=True
    )
    posted_to_folio_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    guest_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("guests.id", ondelete="SET NULL"), nullable=True
    )
    customer_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    customer_phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    pickup_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    guest_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    waiter_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    discount_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("discounts.id", ondelete="SET NULL"), nullable=True
    )
    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    service_charge_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    round_off: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), nullable=False, default=Decimal("0.00")
    )
    grand_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    special_instructions: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    cancelled_by: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    items: Mapped[List["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    tickets: Mapped[List["KitchenTicket"]] = relationship(back_populates="order")
    status_history: Mapped[List["OrderStatusHistory"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("outlet_id", "order_number", name="uq_ord_num"),
        UniqueConstraint("outlet_id", "idempotency_key", name="uq_ord_idem"),
        Index("idx_ord_outlet_status", "outlet_id", "status", "created_at"),
        Index("idx_ord_table", "table_id", "status"),
        Index("idx_ord_folio", "guest_folio_id"),
        Base.__table_args__,
    )


class OrderItem(Base, TimestampMixin):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    menu_item_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("menu_items.id", ondelete="RESTRICT"), nullable=False
    )
    menu_variant_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("menu_variants.id", ondelete="SET NULL"), nullable=True
    )
    kitchen_station_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("kitchen_stations.id", ondelete="RESTRICT"), nullable=False
    )
    item_name_snapshot: Mapped[str] = mapped_column(String(150), nullable=False)
    variant_name_snapshot: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    modifiers_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    tax_category_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("tax_categories.id", ondelete="RESTRICT"), nullable=False
    )
    taxable_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    cgst_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    sgst_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    igst_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    cess_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    special_instructions: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    kot_status: Mapped[str] = mapped_column(String(24), nullable=False, default="NEW")
    inventory_deducted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    cancelled_by: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    order: Mapped["Order"] = relationship(back_populates="items")
    modifiers: Mapped[List["OrderItemModifier"]] = relationship(
        back_populates="order_item", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_oi_order", "order_id", "kot_status"),
        Base.__table_args__,
    )


class OrderItemModifier(Base):
    __tablename__ = "order_item_modifiers"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    order_item_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("order_items.id", ondelete="CASCADE"), nullable=False
    )
    menu_addon_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("menu_addons.id", ondelete="RESTRICT"), nullable=False
    )
    name_snapshot: Mapped[str] = mapped_column(String(100), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    total_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )

    order_item: Mapped["OrderItem"] = relationship(back_populates="modifiers")

    __table_args__ = (
        Index("idx_oim_oi", "order_item_id"),
        Base.__table_args__,
    )


class KitchenTicket(Base, TimestampMixin):
    __tablename__ = "kitchen_tickets"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    outlet_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("restaurant_outlets.id", ondelete="RESTRICT"), nullable=False
    )
    order_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False
    )
    kitchen_station_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("kitchen_stations.id", ondelete="RESTRICT"), nullable=False
    )
    ticket_number: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="NORMAL")
    table_label: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(64), nullable=False)
    accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    accepted_by: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    preparing_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ready_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    served_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    order: Mapped["Order"] = relationship(back_populates="tickets")
    items: Mapped[List["KitchenTicketItem"]] = relationship(
        back_populates="ticket", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("outlet_id", "ticket_number", name="uq_kt_num"),
        UniqueConstraint("outlet_id", "idempotency_key", name="uq_kt_idem"),
        Index("idx_kt_kds_board", "outlet_id", "kitchen_station_id", "status", "created_at"),
        Base.__table_args__,
    )


class KitchenTicketItem(Base):
    __tablename__ = "kitchen_ticket_items"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    kitchen_ticket_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("kitchen_tickets.id", ondelete="CASCADE"), nullable=False
    )
    order_item_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("order_items.id", ondelete="RESTRICT"), nullable=False
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    prep_notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    ready_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    ticket: Mapped["KitchenTicket"] = relationship(back_populates="items")
    order_item: Mapped["OrderItem"] = relationship()

    __table_args__ = (
        UniqueConstraint("kitchen_ticket_id", "order_item_id", name="uq_kti_ticket_item"),
        Index("idx_kti_ticket", "kitchen_ticket_id"),
        Base.__table_args__,
    )


class OrderStatusHistory(Base):
    __tablename__ = "order_status_history"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    from_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    event_action: Mapped[str] = mapped_column(String(64), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    changed_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    order: Mapped["Order"] = relationship(back_populates="status_history")

    __table_args__ = (
        Index("idx_osh_order_time", "order_id", "changed_at"),
        Base.__table_args__,
    )


class KotPrintLog(Base):
    __tablename__ = "kot_print_logs"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    kitchen_ticket_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("kitchen_tickets.id", ondelete="CASCADE"), nullable=False
    )
    print_type: Mapped[str] = mapped_column(String(20), nullable=False, default="INITIAL")
    printer_identifier: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    printed_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    printed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    __table_args__ = (
        Index("idx_kpl_kt", "kitchen_ticket_id", "printed_at"),
        Base.__table_args__,
    )
