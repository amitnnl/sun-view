"""Domain 6 models: Taxes, Discounts, Invoices, Payments, Refunds, Expenses, Cash Registers."""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    CHAR,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, PKType, TimestampMixin, utc_now


class TaxCategory(Base, TimestampMixin):
    __tablename__ = "tax_categories"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    sac_hsn_code: Mapped[str] = mapped_column(String(16), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    tax_rates: Mapped[List["TaxRate"]] = relationship(
        back_populates="tax_category", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_tc_org_code"),
        Index("idx_tc_org", "organization_id", "is_active"),
        Base.__table_args__,
    )


class TaxRate(Base):
    __tablename__ = "tax_rates"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    tax_category_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("tax_categories.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    cgst_rate: Mapped[Decimal] = mapped_column(
        Numeric(6, 4), nullable=False, default=Decimal("0.0000")
    )
    sgst_rate: Mapped[Decimal] = mapped_column(
        Numeric(6, 4), nullable=False, default=Decimal("0.0000")
    )
    igst_rate: Mapped[Decimal] = mapped_column(
        Numeric(6, 4), nullable=False, default=Decimal("0.0000")
    )
    cess_rate: Mapped[Decimal] = mapped_column(
        Numeric(6, 4), nullable=False, default=Decimal("0.0000")
    )
    min_unit_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    max_unit_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    tax_category: Mapped["TaxCategory"] = relationship(back_populates="tax_rates")

    __table_args__ = (
        Index("idx_tr_lookup", "tax_category_id", "is_active", "effective_from", "effective_to"),
        Base.__table_args__,
    )


class Discount(Base, TimestampMixin):
    __tablename__ = "discounts"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    property_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="CASCADE"), nullable=True
    )
    code: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    applies_to: Mapped[str] = mapped_column(String(20), nullable=False, default="BOTH")
    discount_type: Mapped[str] = mapped_column(String(20), nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    max_discount_cap: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    min_order_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    requires_approval: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    valid_from: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    valid_to: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_disc_org_code"),
        Index("idx_disc_active", "organization_id", "applies_to", "is_active"),
        Base.__table_args__,
    )


class Invoice(Base, TimestampMixin):
    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    branch_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("branches.id", ondelete="RESTRICT"), nullable=False
    )
    outlet_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("restaurant_outlets.id", ondelete="SET NULL"), nullable=True
    )
    invoice_number: Mapped[str] = mapped_column(String(40), nullable=False)
    invoice_type: Mapped[str] = mapped_column(String(24), nullable=False)
    guest_folio_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("guest_folios.id", ondelete="RESTRICT"), nullable=True
    )
    order_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("orders.id", ondelete="RESTRICT"), nullable=True
    )
    guest_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("guests.id", ondelete="SET NULL"), nullable=True
    )
    split_group_id: Mapped[Optional[str]] = mapped_column(CHAR(36), nullable=True)
    customer_name: Mapped[str] = mapped_column(String(150), nullable=False)
    customer_phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    customer_email: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    customer_address: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    customer_gstin: Mapped[Optional[str]] = mapped_column(String(15), nullable=True)
    place_of_supply_state_code: Mapped[str] = mapped_column(String(5), nullable=False)
    is_interstate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    taxable_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    service_charge_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    cgst_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    sgst_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    igst_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    cess_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    round_off: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), nullable=False, default=Decimal("0.00")
    )
    grand_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    balance_due: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payment_status: Mapped[str] = mapped_column(String(24), nullable=False, default="UNPAID")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ISSUED")
    void_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    voided_by: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    pdf_file_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("files.id", ondelete="SET NULL"), nullable=True
    )
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    issued_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    items: Mapped[List["InvoiceItem"]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan"
    )
    allocations: Mapped[List["PaymentAllocation"]] = relationship(back_populates="invoice")

    __table_args__ = (
        UniqueConstraint("property_id", "invoice_number", name="uq_inv_prop_num"),
        Index("idx_inv_prop_date", "property_id", "issued_at", "payment_status"),
        Index("idx_inv_folio", "guest_folio_id"),
        Index("idx_inv_order", "order_id"),
        Base.__table_args__,
    )


class InvoiceItem(Base):
    __tablename__ = "invoice_items"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    invoice_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False
    )
    source_type: Mapped[str] = mapped_column(String(24), nullable=False)
    source_id: Mapped[Optional[int]] = mapped_column(PKType, nullable=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    sac_hsn_code: Mapped[str] = mapped_column(String(16), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    taxable_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    cgst_rate: Mapped[Decimal] = mapped_column(
        Numeric(6, 4), nullable=False, default=Decimal("0.0000")
    )
    cgst_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    sgst_rate: Mapped[Decimal] = mapped_column(
        Numeric(6, 4), nullable=False, default=Decimal("0.0000")
    )
    sgst_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    igst_rate: Mapped[Decimal] = mapped_column(
        Numeric(6, 4), nullable=False, default=Decimal("0.0000")
    )
    igst_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    cess_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    invoice: Mapped["Invoice"] = relationship(back_populates="items")

    __table_args__ = (
        Index("idx_ii_inv", "invoice_id"),
        Base.__table_args__,
    )


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    branch_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("branches.id", ondelete="RESTRICT"), nullable=False
    )
    payment_number: Mapped[str] = mapped_column(String(40), nullable=False)
    guest_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("guests.id", ondelete="SET NULL"), nullable=True
    )
    reservation_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("reservations.id", ondelete="SET NULL"), nullable=True
    )
    guest_folio_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("guest_folios.id", ondelete="SET NULL"), nullable=True
    )
    payment_method: Mapped[str] = mapped_column(String(24), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    refunded_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False, default="INR")
    gateway_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    external_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    card_last4: Mapped[Optional[str]] = mapped_column(CHAR(4), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="CAPTURED")
    idempotency_key: Mapped[str] = mapped_column(String(64), nullable=False)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    received_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    allocations: Mapped[List["PaymentAllocation"]] = relationship(
        back_populates="payment", cascade="all, delete-orphan"
    )
    refunds: Mapped[List["Refund"]] = relationship(back_populates="payment")

    __table_args__ = (
        UniqueConstraint("property_id", "payment_number", name="uq_pay_num"),
        UniqueConstraint("property_id", "idempotency_key", name="uq_pay_idem"),
        Index("idx_pay_prop_date", "property_id", "received_at", "payment_method"),
        Index("idx_pay_folio", "guest_folio_id"),
        Base.__table_args__,
    )


class PaymentAllocation(Base):
    __tablename__ = "payment_allocations"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    payment_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("payments.id", ondelete="RESTRICT"), nullable=False
    )
    invoice_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("invoices.id", ondelete="RESTRICT"), nullable=False
    )
    allocated_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    allocated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    allocated_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    payment: Mapped["Payment"] = relationship(back_populates="allocations")
    invoice: Mapped["Invoice"] = relationship(back_populates="allocations")

    __table_args__ = (
        Index("idx_pa_pay", "payment_id"),
        Index("idx_pa_inv", "invoice_id"),
        Base.__table_args__,
    )


class Refund(Base):
    __tablename__ = "refunds"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    payment_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("payments.id", ondelete="RESTRICT"), nullable=False
    )
    invoice_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True
    )
    refund_number: Mapped[str] = mapped_column(String(40), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    refund_method: Mapped[str] = mapped_column(String(24), nullable=False)
    external_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PROCESSED")
    idempotency_key: Mapped[str] = mapped_column(String(64), nullable=False)
    approved_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    processed_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    refunded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    payment: Mapped["Payment"] = relationship(back_populates="refunds")

    __table_args__ = (
        UniqueConstraint("property_id", "refund_number", name="uq_ref_num"),
        UniqueConstraint("property_id", "idempotency_key", name="uq_ref_idem"),
        Index("idx_ref_pay", "payment_id"),
        Index("idx_ref_prop_date", "property_id", "refunded_at"),
        Base.__table_args__,
    )


class Expense(Base, TimestampMixin):
    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    branch_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("branches.id", ondelete="RESTRICT"), nullable=False
    )
    outlet_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("restaurant_outlets.id", ondelete="SET NULL"), nullable=True
    )
    expense_number: Mapped[str] = mapped_column(String(40), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    vendor_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(24), nullable=False)
    reference_no: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    receipt_file_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("files.id", ondelete="SET NULL"), nullable=True
    )
    description: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    approved_by: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("property_id", "expense_number", name="uq_exp_num"),
        Index("idx_exp_prop_date", "property_id", "expense_date", "category"),
        Base.__table_args__,
    )


class CashRegister(Base):
    __tablename__ = "cash_registers"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    branch_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("branches.id", ondelete="RESTRICT"), nullable=False
    )
    outlet_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("restaurant_outlets.id", ondelete="SET NULL"), nullable=True
    )
    register_name: Mapped[str] = mapped_column(String(100), nullable=False)
    opened_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    closed_by: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="OPEN")
    opening_balance: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    expected_closing_balance: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    actual_closing_balance: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    variance_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    transactions: Mapped[List["CashRegisterTransaction"]] = relationship(
        back_populates="register", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_cr_status", "property_id", "branch_id", "status"),
        Base.__table_args__,
    )


class CashRegisterTransaction(Base):
    __tablename__ = "cash_register_transactions"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    cash_register_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("cash_registers.id", ondelete="RESTRICT"), nullable=False
    )
    transaction_type: Mapped[str] = mapped_column(String(24), nullable=False)
    payment_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("payments.id", ondelete="RESTRICT"), nullable=True
    )
    refund_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("refunds.id", ondelete="RESTRICT"), nullable=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    created_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    register: Mapped["CashRegister"] = relationship(back_populates="transactions")

    __table_args__ = (
        Index("idx_crt_reg_time", "cash_register_id", "created_at"),
        Base.__table_args__,
    )
