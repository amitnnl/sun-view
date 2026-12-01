"""Pydantic v2 schemas for GST Taxes, Discounts, Invoices, Payments, Refunds, Expenses & BI."""

import re
from datetime import date, datetime
from decimal import Decimal
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import OrmSchema

PaymentMethodLiteral = Literal[
    "CASH",
    "CREDIT_CARD",
    "DEBIT_CARD",
    "UPI",
    "BANK_TRANSFER",
    "DIGITAL_WALLET",
    "ONLINE_GATEWAY",
    "CORPORATE_CREDIT",
]


# --- Tax Categories, Rates & Discounts ---
class TaxRateCreate(BaseModel):
    tax_category_id: int
    name: str = Field(min_length=2, max_length=100)
    cgst_rate: Decimal = Field(default=Decimal("0.0000"), ge=Decimal("0.0000"))
    sgst_rate: Decimal = Field(default=Decimal("0.0000"), ge=Decimal("0.0000"))
    igst_rate: Decimal = Field(default=Decimal("0.0000"), ge=Decimal("0.0000"))
    cess_rate: Decimal = Field(default=Decimal("0.0000"), ge=Decimal("0.0000"))
    min_unit_price: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    max_unit_price: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"))
    effective_from: date
    effective_to: Optional[date] = None


class TaxRateRead(OrmSchema):
    id: int
    tax_category_id: int
    name: str
    cgst_rate: Decimal
    sgst_rate: Decimal
    igst_rate: Decimal
    cess_rate: Decimal
    min_unit_price: Decimal
    max_unit_price: Optional[Decimal]
    effective_from: date
    effective_to: Optional[date]
    is_active: bool


class TaxCategoryCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    sac_hsn_code: str = Field(min_length=4, max_length=16)
    description: Optional[str] = Field(default=None, max_length=255)


class TaxCategoryRead(OrmSchema):
    id: int
    organization_id: int
    code: str
    name: str
    sac_hsn_code: str
    description: Optional[str]
    is_active: bool
    tax_rates: List[TaxRateRead] = Field(default_factory=list)


class DiscountCreate(BaseModel):
    property_id: Optional[int] = None
    code: Optional[str] = Field(default=None, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    applies_to: Literal["HOTEL", "RESTAURANT", "BOTH"] = "BOTH"
    discount_type: Literal["PERCENTAGE", "FIXED_AMOUNT"]
    value: Decimal = Field(gt=Decimal("0.00"))
    max_discount_cap: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"))
    min_order_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    requires_approval: bool = False


class DiscountRead(OrmSchema):
    id: int
    organization_id: int
    property_id: Optional[int]
    code: Optional[str]
    name: str
    applies_to: str
    discount_type: str
    value: Decimal
    max_discount_cap: Optional[Decimal]
    min_order_amount: Decimal
    requires_approval: bool
    is_active: bool


# --- Invoices & Split Billing ---
class SplitGuestGroup(BaseModel):
    customer_name: str = Field(min_length=2, max_length=150)
    customer_gstin: Optional[str] = Field(default=None, max_length=15)
    order_item_ids: List[int] = Field(min_length=1)


class InvoiceGenerateRequest(BaseModel):
    property_id: int
    branch_id: int
    guest_folio_id: Optional[int] = None
    order_id: Optional[int] = None
    split_mode: Literal["SINGLE", "EQUAL", "BY_ITEMS", "BY_GUEST"] = "SINGLE"
    split_count: int = Field(default=2, ge=2, le=20)
    item_groups: List[List[int]] = Field(default_factory=list)
    guest_groups: List[SplitGuestGroup] = Field(default_factory=list)
    customer_name: Optional[str] = Field(default=None, max_length=150)
    customer_phone: Optional[str] = Field(default=None, max_length=30)
    customer_email: Optional[str] = Field(default=None, max_length=150)
    customer_address: Optional[str] = Field(default=None, max_length=300)
    customer_gstin: Optional[str] = Field(default=None, max_length=15)
    place_of_supply_state_code: Optional[str] = Field(default=None, max_length=5)

    @model_validator(mode="after")
    def validate_source(self) -> "InvoiceGenerateRequest":
        if bool(self.guest_folio_id) == bool(self.order_id):
            raise ValueError("Provide exactly one of guest_folio_id or order_id")
        if self.guest_folio_id and self.split_mode != "SINGLE":
            raise ValueError("Split modes apply only to POS order invoices")
        if self.split_mode == "BY_ITEMS" and not self.item_groups:
            raise ValueError("item_groups is required for BY_ITEMS split_mode")
        if self.split_mode == "BY_GUEST" and not self.guest_groups:
            raise ValueError("guest_groups is required for BY_GUEST split_mode")
        return self


class InvoiceVoidRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class InvoiceItemRead(OrmSchema):
    id: int
    source_type: str
    source_id: Optional[int]
    description: str
    sac_hsn_code: str
    quantity: Decimal
    unit_price: Decimal
    discount_amount: Decimal
    taxable_amount: Decimal
    cgst_rate: Decimal
    cgst_amount: Decimal
    sgst_rate: Decimal
    sgst_amount: Decimal
    igst_rate: Decimal
    igst_amount: Decimal
    cess_amount: Decimal
    line_total: Decimal


class InvoiceRead(OrmSchema):
    id: int
    property_id: int
    branch_id: int
    outlet_id: Optional[int]
    invoice_number: str
    invoice_type: str
    guest_folio_id: Optional[int]
    order_id: Optional[int]
    guest_id: Optional[int]
    split_group_id: Optional[str]
    customer_name: str
    customer_gstin: Optional[str]
    place_of_supply_state_code: str
    is_interstate: bool
    taxable_amount: Decimal
    discount_amount: Decimal
    service_charge_amount: Decimal
    cgst_total: Decimal
    sgst_total: Decimal
    igst_total: Decimal
    cess_total: Decimal
    round_off: Decimal
    grand_total: Decimal
    paid_amount: Decimal
    balance_due: Decimal
    payment_status: str
    status: str
    issued_at: datetime
    items: List[InvoiceItemRead] = Field(default_factory=list)


# --- Payments & Refunds ---
class PaymentAllocationInput(BaseModel):
    invoice_id: int
    amount: Decimal = Field(gt=Decimal("0.00"))


class PaymentCreate(BaseModel):
    property_id: int
    branch_id: int
    guest_id: Optional[int] = None
    reservation_id: Optional[int] = None
    guest_folio_id: Optional[int] = None
    payment_method: PaymentMethodLiteral
    amount: Decimal = Field(gt=Decimal("0.00"))
    gateway_name: Optional[str] = Field(default=None, max_length=64)
    external_reference: Optional[str] = Field(default=None, max_length=120)
    card_last4: Optional[str] = Field(default=None, pattern=r"^\d{4}$")
    cash_register_id: Optional[int] = None
    allocations: List[PaymentAllocationInput] = Field(default_factory=list)
    idempotency_key: str = Field(min_length=4, max_length=64)
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("external_reference")
    @classmethod
    def reject_raw_card_pan(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and re.search(
            r"(?<!\d)\d{13,19}(?!\d)", v.replace(" ", "").replace("-", "")
        ):
            raise ValueError("Raw card numbers (PAN) must never be stored.")
        return v


class PaymentAllocationRead(OrmSchema):
    id: int
    payment_id: int
    invoice_id: int
    allocated_amount: Decimal
    allocated_at: datetime


class PaymentRead(OrmSchema):
    id: int
    property_id: int
    branch_id: int
    payment_number: str
    guest_id: Optional[int]
    reservation_id: Optional[int]
    guest_folio_id: Optional[int]
    payment_method: str
    amount: Decimal
    refunded_amount: Decimal
    currency: str
    external_reference: Optional[str]
    card_last4: Optional[str]
    status: str
    received_at: datetime
    allocations: List[PaymentAllocationRead] = Field(default_factory=list)


class RefundCreate(BaseModel):
    property_id: int
    payment_id: int
    invoice_id: Optional[int] = None
    amount: Decimal = Field(gt=Decimal("0.00"))
    refund_method: Literal["CASH", "ORIGINAL_SOURCE", "UPI", "BANK_TRANSFER", "CREDIT_NOTE"]
    external_reference: Optional[str] = Field(default=None, max_length=120)
    reason: str = Field(min_length=3, max_length=500)
    idempotency_key: str = Field(min_length=4, max_length=64)


class RefundRead(OrmSchema):
    id: int
    property_id: int
    payment_id: int
    invoice_id: Optional[int]
    refund_number: str
    amount: Decimal
    refund_method: str
    reason: str
    status: str
    approved_by: int
    processed_by: int
    refunded_at: datetime


# --- Expenses & Cash Registers ---
class ExpenseCreate(BaseModel):
    property_id: int
    branch_id: int
    outlet_id: Optional[int] = None
    category: str = Field(min_length=2, max_length=100)
    vendor_name: Optional[str] = Field(default=None, max_length=150)
    expense_date: date
    amount: Decimal = Field(ge=Decimal("0.00"))
    tax_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    payment_method: Literal["CASH", "BANK_TRANSFER", "UPI", "CARD", "CHEQUE"]
    reference_no: Optional[str] = Field(default=None, max_length=100)
    description: Optional[str] = Field(default=None, max_length=500)


class ExpenseRead(OrmSchema):
    id: int
    property_id: int
    branch_id: int
    outlet_id: Optional[int]
    expense_number: str
    category: str
    vendor_name: Optional[str]
    expense_date: date
    amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    payment_method: str
    reference_no: Optional[str]
    description: Optional[str]
    created_at: datetime


class CashRegisterOpenRequest(BaseModel):
    property_id: int
    branch_id: int
    outlet_id: Optional[int] = None
    register_name: str = Field(min_length=2, max_length=100)
    opening_balance: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))


class CashRegisterCloseRequest(BaseModel):
    actual_closing_balance: Decimal = Field(ge=Decimal("0.00"))
    notes: Optional[str] = Field(default=None, max_length=500)


class CashRegisterRead(OrmSchema):
    id: int
    property_id: int
    branch_id: int
    outlet_id: Optional[int]
    register_name: str
    status: str
    opening_balance: Decimal
    expected_closing_balance: Optional[Decimal]
    actual_closing_balance: Optional[Decimal]
    variance_amount: Optional[Decimal]
    opened_at: datetime
    closed_at: Optional[datetime]


# --- Business Intelligence Reports ---
class HotelKpiReport(BaseModel):
    total_rooms: int
    available_rooms: int
    occupied_rooms: int
    reserved_rooms: int
    out_of_service_rooms: int
    occupancy_percentage: Decimal
    average_daily_rate: Decimal
    revpar: Decimal
    todays_checkins: int
    todays_checkouts: int
    upcoming_reservations: int


class BestSellingItem(BaseModel):
    menu_item_id: int
    item_name: str
    quantity_sold: Decimal
    revenue: Decimal


class RestaurantKpiReport(BaseModel):
    todays_sales: Decimal
    total_orders: int
    dine_in_sales: Decimal
    takeaway_sales: Decimal
    room_service_sales: Decimal
    average_order_value: Decimal
    active_tables: int
    pending_kitchen_orders: int
    best_selling_items: List[BestSellingItem] = Field(default_factory=list)


class FinancialKpiReport(BaseModel):
    total_revenue: Decimal
    room_revenue: Decimal
    restaurant_revenue: Decimal
    other_revenue: Decimal
    tax_collected: Decimal
    total_expenses: Decimal
    outstanding_receivables: Decimal
    total_refunds: Decimal
    net_operating_performance: Decimal
    payment_mode_breakdown: Dict[str, Decimal] = Field(default_factory=dict)


class ExecutiveKpiReport(BaseModel):
    date_from: date
    date_to: date
    hotel: HotelKpiReport
    restaurant: RestaurantKpiReport
    financial: FinancialKpiReport
