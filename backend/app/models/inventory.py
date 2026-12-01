"""Domain 7 models: Inventory, Batches, Recipes, Suppliers, POs, GRNs, Transfers & Movements."""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, PKType, SoftDeleteMixin, TimestampMixin, utc_now


class InventoryCategory(Base, TimestampMixin):
    __tablename__ = "inventory_categories"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    parent_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("inventory_categories.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category_type: Mapped[str] = mapped_column(String(32), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    __table_args__ = (
        UniqueConstraint("organization_id", "name", name="uq_ic_org_name"),
        Index("idx_ic_org", "organization_id", "category_type"),
        Base.__table_args__,
    )


class InventoryItem(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "inventory_items"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    category_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("inventory_categories.id", ondelete="RESTRICT"), nullable=False
    )
    sku: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    unit_of_measure: Mapped[str] = mapped_column(String(16), nullable=False)
    reorder_level: Mapped[Decimal] = mapped_column(
        Numeric(12, 3), nullable=False, default=Decimal("0.000")
    )
    reorder_quantity: Mapped[Decimal] = mapped_column(
        Numeric(12, 3), nullable=False, default=Decimal("0.000")
    )
    standard_cost: Mapped[Decimal] = mapped_column(
        Numeric(14, 4), nullable=False, default=Decimal("0.0000")
    )
    track_expiry: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    __table_args__ = (
        UniqueConstraint("organization_id", "sku", name="uq_ii_org_sku"),
        Index("idx_ii_cat", "category_id", "is_active"),
        Base.__table_args__,
    )


class StockBalance(Base):
    __tablename__ = "stock_balances"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    branch_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("branches.id", ondelete="RESTRICT"), nullable=False
    )
    inventory_item_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("inventory_items.id", ondelete="RESTRICT"), nullable=False
    )
    quantity_on_hand: Mapped[Decimal] = mapped_column(
        Numeric(12, 3), nullable=False, default=Decimal("0.000")
    )
    reserved_quantity: Mapped[Decimal] = mapped_column(
        Numeric(12, 3), nullable=False, default=Decimal("0.000")
    )
    average_unit_cost: Mapped[Decimal] = mapped_column(
        Numeric(14, 4), nullable=False, default=Decimal("0.0000")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    __table_args__ = (
        UniqueConstraint("branch_id", "inventory_item_id", name="uq_sb_branch_item"),
        Index("idx_sb_prop", "property_id", "quantity_on_hand"),
        Base.__table_args__,
    )


class InventoryBatch(Base):
    __tablename__ = "inventory_batches"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    branch_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("branches.id", ondelete="RESTRICT"), nullable=False
    )
    inventory_item_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("inventory_items.id", ondelete="RESTRICT"), nullable=False
    )
    batch_number: Mapped[str] = mapped_column(String(64), nullable=False)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    received_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    remaining_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    grn_id: Mapped[Optional[int]] = mapped_column(PKType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "branch_id", "inventory_item_id", "batch_number", name="uq_ib_branch_item_batch"
        ),
        Index("idx_ib_expiry", "branch_id", "expiry_date", "remaining_quantity"),
        Base.__table_args__,
    )


class Supplier(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    contact_person: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    gstin: Mapped[Optional[str]] = mapped_column(String(15), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    payment_terms_days: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_sup_org_code"),
        Index("idx_sup_org_name", "organization_id", "name", "is_active"),
        Base.__table_args__,
    )


class PurchaseOrder(Base, TimestampMixin):
    __tablename__ = "purchase_orders"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    branch_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("branches.id", ondelete="RESTRICT"), nullable=False
    )
    supplier_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False
    )
    po_number: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="DRAFT")
    order_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_delivery_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    grand_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    approved_by: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    items: Mapped[List["PurchaseOrderItem"]] = relationship(
        back_populates="purchase_order", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("property_id", "po_number", name="uq_po_num"),
        Index("idx_po_sup_status", "supplier_id", "status", "order_date"),
        Base.__table_args__,
    )


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    purchase_order_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False
    )
    inventory_item_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("inventory_items.id", ondelete="RESTRICT"), nullable=False
    )
    ordered_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    received_quantity: Mapped[Decimal] = mapped_column(
        Numeric(12, 3), nullable=False, default=Decimal("0.000")
    )
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    tax_rate: Mapped[Decimal] = mapped_column(
        Numeric(6, 4), nullable=False, default=Decimal("0.0000")
    )
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    purchase_order: Mapped["PurchaseOrder"] = relationship(back_populates="items")

    __table_args__ = (
        UniqueConstraint("purchase_order_id", "inventory_item_id", name="uq_poi_po_item"),
        Index("idx_poi_item", "inventory_item_id"),
        Base.__table_args__,
    )


class GoodsReceivedNote(Base):
    __tablename__ = "goods_received_notes"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    branch_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("branches.id", ondelete="RESTRICT"), nullable=False
    )
    purchase_order_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("purchase_orders.id", ondelete="RESTRICT"), nullable=True
    )
    supplier_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False
    )
    grn_number: Mapped[str] = mapped_column(String(40), nullable=False)
    supplier_invoice_no: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    received_date: Mapped[date] = mapped_column(Date, nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    received_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    items: Mapped[List["GoodsReceivedNoteItem"]] = relationship(
        back_populates="grn", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("property_id", "grn_number", name="uq_grn_num"),
        Index("idx_grn_po", "purchase_order_id"),
        Index("idx_grn_sup_date", "supplier_id", "received_date"),
        Base.__table_args__,
    )


class GoodsReceivedNoteItem(Base):
    __tablename__ = "goods_received_note_items"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    grn_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("goods_received_notes.id", ondelete="CASCADE"), nullable=False
    )
    purchase_order_item_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("purchase_order_items.id", ondelete="SET NULL"), nullable=True
    )
    inventory_item_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("inventory_items.id", ondelete="RESTRICT"), nullable=False
    )
    received_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    batch_number: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    grn: Mapped["GoodsReceivedNote"] = relationship(back_populates="items")

    __table_args__ = (
        Index("idx_grni_grn", "grn_id"),
        Base.__table_args__,
    )


class VendorPayment(Base):
    __tablename__ = "vendor_payments"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    supplier_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False
    )
    purchase_order_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("purchase_orders.id", ondelete="SET NULL"), nullable=True
    )
    grn_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("goods_received_notes.id", ondelete="SET NULL"), nullable=True
    )
    payment_number: Mapped[str] = mapped_column(String(40), nullable=False)
    payment_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(24), nullable=False)
    reference_no: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    paid_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    __table_args__ = (
        UniqueConstraint("property_id", "payment_number", name="uq_vp_num"),
        Index("idx_vp_sup_date", "supplier_id", "payment_date"),
        Base.__table_args__,
    )


class Recipe(Base, TimestampMixin):
    __tablename__ = "recipes"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    outlet_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("restaurant_outlets.id", ondelete="RESTRICT"), nullable=False
    )
    menu_item_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("menu_items.id", ondelete="CASCADE"), nullable=False
    )
    menu_variant_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("menu_variants.id", ondelete="CASCADE"), nullable=True
    )
    yield_quantity: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("1.00")
    )
    instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    items: Mapped[List["RecipeItem"]] = relationship(
        back_populates="recipe", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("menu_item_id", "menu_variant_id", name="uq_rec_item_variant"),
        Index("idx_rec_outlet", "outlet_id", "is_active"),
        Base.__table_args__,
    )


class RecipeItem(Base):
    __tablename__ = "recipe_items"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    recipe_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False
    )
    inventory_item_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("inventory_items.id", ondelete="RESTRICT"), nullable=False
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    wastage_factor_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00")
    )

    recipe: Mapped["Recipe"] = relationship(back_populates="items")

    __table_args__ = (
        UniqueConstraint("recipe_id", "inventory_item_id", name="uq_reci_rec_item"),
        Index("idx_reci_item", "inventory_item_id"),
        Base.__table_args__,
    )


class StockMovement(Base):
    __tablename__ = "stock_movements"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    branch_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("branches.id", ondelete="RESTRICT"), nullable=False
    )
    inventory_item_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("inventory_items.id", ondelete="RESTRICT"), nullable=False
    )
    batch_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("inventory_batches.id", ondelete="SET NULL"), nullable=True
    )
    movement_type: Mapped[str] = mapped_column(String(28), nullable=False)
    reference_type: Mapped[str] = mapped_column(String(50), nullable=False)
    reference_id: Mapped[int] = mapped_column(PKType, nullable=False)
    quantity_change: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    balance_after: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "branch_id",
            "movement_type",
            "reference_type",
            "reference_id",
            "inventory_item_id",
            name="uq_sm_idempotent",
        ),
        Index("idx_sm_item_time", "branch_id", "inventory_item_id", "created_at"),
        Index("idx_sm_ref", "reference_type", "reference_id"),
        Base.__table_args__,
    )


class InventoryAdjustment(Base):
    __tablename__ = "inventory_adjustments"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    branch_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("branches.id", ondelete="RESTRICT"), nullable=False
    )
    inventory_item_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("inventory_items.id", ondelete="RESTRICT"), nullable=False
    )
    batch_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("inventory_batches.id", ondelete="SET NULL"), nullable=True
    )
    adjustment_type: Mapped[str] = mapped_column(String(24), nullable=False)
    quantity_delta: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    approved_by: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    __table_args__ = (
        Index("idx_ia_branch_time", "branch_id", "adjustment_type", "created_at"),
        Base.__table_args__,
    )


class StockTransfer(Base):
    __tablename__ = "stock_transfers"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    from_branch_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("branches.id", ondelete="RESTRICT"), nullable=False
    )
    to_branch_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("branches.id", ondelete="RESTRICT"), nullable=False
    )
    transfer_number: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="DRAFT")
    dispatched_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    received_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    received_by: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    items: Mapped[List["StockTransferItem"]] = relationship(
        back_populates="transfer", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("organization_id", "transfer_number", name="uq_st_num"),
        Index("idx_st_branches", "from_branch_id", "to_branch_id", "status"),
        Base.__table_args__,
    )


class StockTransferItem(Base):
    __tablename__ = "stock_transfer_items"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    stock_transfer_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("stock_transfers.id", ondelete="CASCADE"), nullable=False
    )
    inventory_item_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("inventory_items.id", ondelete="RESTRICT"), nullable=False
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)

    transfer: Mapped["StockTransfer"] = relationship(back_populates="items")

    __table_args__ = (
        UniqueConstraint("stock_transfer_id", "inventory_item_id", name="uq_sti_st_item"),
        Base.__table_args__,
    )
