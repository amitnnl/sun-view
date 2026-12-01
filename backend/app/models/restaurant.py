"""Domain 4 models: Restaurant Outlets, Areas, Tables, Reservations, Waitlists, Menu, Stations."""

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, PKType, SoftDeleteMixin, TimestampMixin, utc_now


class RestaurantOutlet(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "restaurant_outlets"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    branch_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("branches.id", ondelete="RESTRICT"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    outlet_type: Mapped[str] = mapped_column(String(24), nullable=False, default="RESTAURANT")
    operating_hours_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    service_charge_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00")
    )
    default_tax_category_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("tax_categories.id", ondelete="RESTRICT"), nullable=False
    )
    inventory_deduction_mode: Mapped[str] = mapped_column(
        String(24), nullable=False, default="ON_KOT_CONFIRM"
    )
    allow_negative_stock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    areas: Mapped[List["RestaurantArea"]] = relationship(
        back_populates="outlet", cascade="all, delete-orphan"
    )
    stations: Mapped[List["KitchenStation"]] = relationship(
        back_populates="outlet", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("property_id", "code", name="uq_ro_prop_code"),
        Index("idx_ro_branch", "branch_id", "is_active"),
        Base.__table_args__,
    )


class RestaurantArea(Base, TimestampMixin):
    __tablename__ = "restaurant_areas"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    outlet_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("restaurant_outlets.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    floor_layout_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    outlet: Mapped["RestaurantOutlet"] = relationship(back_populates="areas")
    tables: Mapped[List["RestaurantTable"]] = relationship(back_populates="area")

    __table_args__ = (
        UniqueConstraint("outlet_id", "name", name="uq_ra_outlet_name"),
        Index("idx_ra_outlet", "outlet_id", "is_active"),
        Base.__table_args__,
    )


class RestaurantTable(Base, TimestampMixin):
    __tablename__ = "restaurant_tables"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    outlet_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("restaurant_outlets.id", ondelete="RESTRICT"), nullable=False
    )
    area_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("restaurant_areas.id", ondelete="RESTRICT"), nullable=False
    )
    table_number: Mapped[str] = mapped_column(String(20), nullable=False)
    seating_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    shape: Mapped[str] = mapped_column(String(16), nullable=False, default="SQUARE")
    pos_x: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pos_y: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    width: Mapped[int] = mapped_column(Integer, nullable=False, default=80)
    height: Mapped[int] = mapped_column(Integer, nullable=False, default=80)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="AVAILABLE")
    current_order_id: Mapped[Optional[int]] = mapped_column(PKType, nullable=True)
    assigned_waiter_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    occupied_since: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    area: Mapped["RestaurantArea"] = relationship(back_populates="tables")

    __table_args__ = (
        UniqueConstraint("outlet_id", "table_number", name="uq_rtbl_outlet_num"),
        Index("idx_rtbl_area_status", "area_id", "status"),
        Base.__table_args__,
    )


class TableReservation(Base, TimestampMixin):
    __tablename__ = "table_reservations"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    outlet_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("restaurant_outlets.id", ondelete="RESTRICT"), nullable=False
    )
    table_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("restaurant_tables.id", ondelete="SET NULL"), nullable=True
    )
    reservation_code: Mapped[str] = mapped_column(String(32), nullable=False)
    customer_name: Mapped[str] = mapped_column(String(150), nullable=False)
    customer_phone: Mapped[str] = mapped_column(String(30), nullable=False)
    customer_email: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    guest_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("guests.id", ondelete="SET NULL"), nullable=True
    )
    party_size: Mapped[int] = mapped_column(Integer, nullable=False)
    reservation_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="CONFIRMED")
    special_requests: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("outlet_id", "reservation_code", name="uq_tres_code"),
        Index(
            "idx_tres_overlap",
            "table_id",
            "reservation_date",
            "status",
            "start_time",
            "end_time",
        ),
        Base.__table_args__,
    )


class TableWaitlist(Base):
    __tablename__ = "table_waitlists"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    outlet_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("restaurant_outlets.id", ondelete="RESTRICT"), nullable=False
    )
    customer_name: Mapped[str] = mapped_column(String(150), nullable=False)
    customer_phone: Mapped[str] = mapped_column(String(30), nullable=False)
    party_size: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_wait_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="WAITING")
    table_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("restaurant_tables.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    seated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("idx_tw_outlet_status", "outlet_id", "status", "joined_at"),
        Base.__table_args__,
    )


class KitchenStation(Base, TimestampMixin):
    __tablename__ = "kitchen_stations"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    outlet_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("restaurant_outlets.id", ondelete="RESTRICT"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    printer_identifier: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    outlet: Mapped["RestaurantOutlet"] = relationship(back_populates="stations")

    __table_args__ = (
        UniqueConstraint("outlet_id", "code", name="uq_ks_outlet_code"),
        Index("idx_ks_outlet", "outlet_id", "is_active"),
        Base.__table_args__,
    )


class MenuCategory(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "menu_categories"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    outlet_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("restaurant_outlets.id", ondelete="RESTRICT"), nullable=False
    )
    parent_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("menu_categories.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    items: Mapped[List["MenuItem"]] = relationship(back_populates="category")

    __table_args__ = (
        UniqueConstraint("outlet_id", "name", name="uq_mc_outlet_name"),
        Index("idx_mc_outlet_sort", "outlet_id", "is_active", "sort_order"),
        Base.__table_args__,
    )


class MenuItem(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "menu_items"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    outlet_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("restaurant_outlets.id", ondelete="RESTRICT"), nullable=False
    )
    category_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("menu_categories.id", ondelete="RESTRICT"), nullable=False
    )
    kitchen_station_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("kitchen_stations.id", ondelete="RESTRICT"), nullable=False
    )
    sku: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    image_file_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("files.id", ondelete="SET NULL"), nullable=True
    )
    selling_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    cost_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    tax_category_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("tax_categories.id", ondelete="RESTRICT"), nullable=False
    )
    is_tax_inclusive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    dietary_type: Mapped[str] = mapped_column(String(16), nullable=False, default="VEG")
    prep_time_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    category: Mapped["MenuCategory"] = relationship(back_populates="items")
    variants: Mapped[List["MenuVariant"]] = relationship(
        back_populates="menu_item", cascade="all, delete-orphan"
    )
    item_addons: Mapped[List["MenuItemAddon"]] = relationship(
        back_populates="menu_item", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("outlet_id", "sku", name="uq_mi_outlet_sku"),
        Index("idx_mi_outlet_cat", "outlet_id", "category_id", "is_available", "is_active"),
        Base.__table_args__,
    )


class MenuVariant(Base, TimestampMixin):
    __tablename__ = "menu_variants"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    menu_item_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("menu_items.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    sku_suffix: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    selling_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    cost_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    menu_item: Mapped["MenuItem"] = relationship(back_populates="variants")

    __table_args__ = (
        UniqueConstraint("menu_item_id", "name", name="uq_mv_item_name"),
        Index("idx_mv_item", "menu_item_id"),
        Base.__table_args__,
    )


class MenuAddon(Base, TimestampMixin):
    __tablename__ = "menu_addons"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    outlet_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("restaurant_outlets.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    addon_type: Mapped[str] = mapped_column(String(20), nullable=False, default="PAID_ADDON")
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    tax_category_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("tax_categories.id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    __table_args__ = (
        UniqueConstraint("outlet_id", "name", name="uq_ma_outlet_name"),
        Index("idx_ma_outlet", "outlet_id", "is_active"),
        Base.__table_args__,
    )


class MenuItemAddon(Base):
    __tablename__ = "menu_item_addons"

    menu_item_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("menu_items.id", ondelete="CASCADE"), primary_key=True
    )
    menu_addon_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("menu_addons.id", ondelete="CASCADE"), primary_key=True
    )
    max_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=5)

    menu_item: Mapped["MenuItem"] = relationship(back_populates="item_addons")
    addon: Mapped["MenuAddon"] = relationship()

    __table_args__ = (
        Index("idx_mia_addon", "menu_addon_id"),
        Base.__table_args__,
    )
