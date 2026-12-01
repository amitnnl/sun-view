"""Pydantic v2 schemas for POS Orders, KOT Generation, and financially isolated KDS DTOs."""

from datetime import datetime
from decimal import Decimal
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import OrmSchema


class OrderModifierInput(BaseModel):
    menu_addon_id: int
    quantity: int = Field(default=1, ge=1, le=20)


class OrderItemInput(BaseModel):
    menu_item_id: int
    menu_variant_id: Optional[int] = None
    quantity: Decimal = Field(default=Decimal("1.00"), gt=Decimal("0.00"))
    special_instructions: Optional[str] = Field(default=None, max_length=255)
    modifiers: List[OrderModifierInput] = Field(default_factory=list)


class OrderCreate(BaseModel):
    property_id: int
    outlet_id: int
    order_type: Literal["DINE_IN", "TAKEAWAY", "ROOM_SERVICE"]
    table_id: Optional[int] = None
    reservation_id: Optional[int] = None
    room_id: Optional[int] = None
    guest_count: int = Field(default=1, ge=1, le=100)
    waiter_id: Optional[int] = None
    customer_name: Optional[str] = Field(default=None, max_length=150)
    customer_phone: Optional[str] = Field(default=None, max_length=30)
    pickup_time: Optional[datetime] = None
    special_instructions: Optional[str] = Field(default=None, max_length=500)
    items: List[OrderItemInput] = Field(default_factory=list)
    idempotency_key: Optional[str] = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def validate_order_type_targets(self) -> "OrderCreate":
        if self.order_type == "DINE_IN" and self.table_id is None:
            raise ValueError("table_id is required for DINE_IN orders")
        if self.order_type == "ROOM_SERVICE" and self.reservation_id is None:
            raise ValueError("reservation_id is required for ROOM_SERVICE orders")
        return self


class OrderItemsAddRequest(BaseModel):
    items: List[OrderItemInput] = Field(min_length=1)


class OrderItemQtyUpdate(BaseModel):
    quantity: Decimal = Field(gt=Decimal("0.00"))
    special_instructions: Optional[str] = Field(default=None, max_length=255)


class OrderDiscountRequest(BaseModel):
    discount_amount: Decimal = Field(ge=Decimal("0.00"))
    reason: Optional[str] = Field(default=None, max_length=255)


class OrderSplitRequest(BaseModel):
    item_ids: List[int] = Field(min_length=1)
    target_table_id: Optional[int] = None


class OrderTransferRequest(BaseModel):
    target_table_id: int


class OrderMergeRequest(BaseModel):
    source_order_id: int


class OrderCancelRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)
    item_id: Optional[int] = None


class KotGenerateRequest(BaseModel):
    priority: Literal["NORMAL", "HIGH", "RUSH"] = "NORMAL"
    idempotency_key: str = Field(min_length=4, max_length=64)


class OrderItemModifierRead(OrmSchema):
    id: int
    menu_addon_id: int
    name_snapshot: str
    quantity: int
    unit_price: Decimal
    total_price: Decimal


class OrderItemRead(OrmSchema):
    id: int
    menu_item_id: int
    menu_variant_id: Optional[int]
    kitchen_station_id: int
    item_name_snapshot: str
    variant_name_snapshot: Optional[str]
    quantity: Decimal
    unit_price: Decimal
    modifiers_total: Decimal
    taxable_amount: Decimal
    cgst_amount: Decimal
    sgst_amount: Decimal
    igst_amount: Decimal
    cess_amount: Decimal
    line_total: Decimal
    special_instructions: Optional[str]
    kot_status: str
    modifiers: List[OrderItemModifierRead] = Field(default_factory=list)


class OrderRead(OrmSchema):
    id: int
    property_id: int
    outlet_id: int
    order_number: str
    order_type: str
    status: str
    table_id: Optional[int]
    reservation_id: Optional[int]
    room_id: Optional[int]
    guest_folio_id: Optional[int]
    posted_to_folio_at: Optional[datetime]
    guest_count: int
    waiter_id: Optional[int]
    customer_name: Optional[str]
    customer_phone: Optional[str]
    pickup_time: Optional[datetime]
    subtotal: Decimal
    discount_amount: Decimal
    service_charge_amount: Decimal
    tax_amount: Decimal
    round_off: Decimal
    grand_total: Decimal
    special_instructions: Optional[str]
    items: List[OrderItemRead] = Field(default_factory=list)
    created_at: datetime


# --- Financially Isolated KDS Schemas (Zero prices, taxes, or totals!) ---
class KitchenTicketItemRead(BaseModel):
    id: int
    order_item_id: int
    item_name: str
    variant_name: Optional[str]
    modifiers: List[str] = Field(default_factory=list)
    quantity: Decimal
    status: str
    prep_notes: Optional[str]
    ready_at: Optional[datetime]


class KitchenTicketRead(BaseModel):
    id: int
    outlet_id: int
    order_id: int
    kitchen_station_id: int
    ticket_number: str
    status: str
    priority: str
    table_label: Optional[str]
    accepted_at: Optional[datetime]
    preparing_at: Optional[datetime]
    ready_at: Optional[datetime]
    served_at: Optional[datetime]
    created_at: datetime
    items: List[KitchenTicketItemRead] = Field(default_factory=list)
