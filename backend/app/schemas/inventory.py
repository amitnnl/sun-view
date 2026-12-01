"""Pydantic v2 schemas for Inventory, Stock Balances, Recipes, Suppliers, POs, GRNs & Transfers."""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional

from pydantic import BaseModel, EmailStr, Field, model_validator

from app.schemas.common import OrmSchema

InventoryCategoryTypeLiteral = Literal[
    "FOOD",
    "BEVERAGE",
    "RESTAURANT_CONSUMABLE",
    "HOTEL_AMENITY",
    "CLEANING_SUPPLY",
    "KITCHEN_SUPPLY",
    "GENERAL_STORE",
]

UomLiteral = Literal["KG", "GRAM", "LITER", "ML", "PIECE", "PACK", "BOTTLE", "BOX", "DOZEN"]


class InventoryCategoryCreate(BaseModel):
    parent_id: Optional[int] = None
    name: str = Field(min_length=2, max_length=100)
    category_type: InventoryCategoryTypeLiteral


class InventoryCategoryRead(OrmSchema):
    id: int
    organization_id: int
    parent_id: Optional[int]
    name: str
    category_type: str
    is_active: bool


class InventoryItemCreate(BaseModel):
    category_id: int
    sku: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=150)
    unit_of_measure: UomLiteral
    reorder_level: Decimal = Field(default=Decimal("0.000"), ge=Decimal("0.000"))
    reorder_quantity: Decimal = Field(default=Decimal("0.000"), ge=Decimal("0.000"))
    standard_cost: Decimal = Field(default=Decimal("0.0000"), ge=Decimal("0.0000"))
    track_expiry: bool = False


class InventoryItemRead(OrmSchema):
    id: int
    organization_id: int
    category_id: int
    sku: str
    name: str
    unit_of_measure: str
    reorder_level: Decimal
    reorder_quantity: Decimal
    standard_cost: Decimal
    track_expiry: bool
    is_active: bool


class StockBalanceRead(OrmSchema):
    id: int
    property_id: int
    branch_id: int
    inventory_item_id: int
    quantity_on_hand: Decimal
    reserved_quantity: Decimal
    average_unit_cost: Decimal
    item_name: Optional[str] = None
    sku: Optional[str] = None
    unit_of_measure: Optional[str] = None
    reorder_level: Optional[Decimal] = None


class StockMovementRead(OrmSchema):
    id: int
    property_id: int
    branch_id: int
    inventory_item_id: int
    batch_id: Optional[int]
    movement_type: str
    reference_type: str
    reference_id: int
    quantity_change: Decimal
    balance_after: Decimal
    unit_cost: Decimal
    notes: Optional[str]
    created_at: datetime


class InventoryAdjustmentCreate(BaseModel):
    property_id: int
    branch_id: int
    inventory_item_id: int
    batch_id: Optional[int] = None
    adjustment_type: Literal["PHYSICAL_COUNT", "WASTAGE", "EXPIRY", "DAMAGE", "INTERNAL_USE"]
    quantity_delta: Decimal
    reason: str = Field(min_length=3, max_length=500)


class InventoryAdjustmentRead(OrmSchema):
    id: int
    property_id: int
    branch_id: int
    inventory_item_id: int
    adjustment_type: str
    quantity_delta: Decimal
    reason: str
    created_at: datetime


class StockTransferItemInput(BaseModel):
    inventory_item_id: int
    quantity: Decimal = Field(gt=Decimal("0.000"))


class StockTransferCreate(BaseModel):
    from_branch_id: int
    to_branch_id: int
    items: List[StockTransferItemInput] = Field(min_length=1)

    @model_validator(mode="after")
    def check_branches(self) -> "StockTransferCreate":
        if self.from_branch_id == self.to_branch_id:
            raise ValueError("from_branch_id and to_branch_id must differ")
        return self


class StockTransferRead(OrmSchema):
    id: int
    organization_id: int
    from_branch_id: int
    to_branch_id: int
    transfer_number: str
    status: str
    dispatched_at: Optional[datetime]
    received_at: Optional[datetime]
    created_at: datetime


# --- Suppliers, POs, GRNs, Vendor Payments ---
class SupplierCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=150)
    contact_person: Optional[str] = Field(default=None, max_length=120)
    phone: str = Field(min_length=6, max_length=30)
    email: Optional[EmailStr] = None
    gstin: Optional[str] = Field(default=None, max_length=15)
    address: Optional[str] = Field(default=None, max_length=255)
    payment_terms_days: int = Field(default=30, ge=0, le=365)


class SupplierRead(OrmSchema):
    id: int
    organization_id: int
    code: str
    name: str
    contact_person: Optional[str]
    phone: str
    email: Optional[str]
    gstin: Optional[str]
    payment_terms_days: int
    is_active: bool


class PurchaseOrderItemInput(BaseModel):
    inventory_item_id: int
    ordered_quantity: Decimal = Field(gt=Decimal("0.000"))
    unit_price: Decimal = Field(ge=Decimal("0.0000"))
    tax_rate: Decimal = Field(default=Decimal("0.0000"), ge=Decimal("0.0000"))


class PurchaseOrderCreate(BaseModel):
    property_id: int
    branch_id: int
    supplier_id: int
    order_date: date
    expected_delivery_date: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=500)
    items: List[PurchaseOrderItemInput] = Field(min_length=1)


class PurchaseOrderItemRead(OrmSchema):
    id: int
    inventory_item_id: int
    ordered_quantity: Decimal
    received_quantity: Decimal
    unit_price: Decimal
    tax_rate: Decimal
    line_total: Decimal


class PurchaseOrderRead(OrmSchema):
    id: int
    property_id: int
    branch_id: int
    supplier_id: int
    po_number: str
    status: str
    order_date: date
    expected_delivery_date: Optional[date]
    subtotal: Decimal
    tax_amount: Decimal
    grand_total: Decimal
    items: List[PurchaseOrderItemRead] = Field(default_factory=list)


class GrnItemInput(BaseModel):
    purchase_order_item_id: Optional[int] = None
    inventory_item_id: int
    received_quantity: Decimal = Field(gt=Decimal("0.000"))
    unit_cost: Decimal = Field(ge=Decimal("0.0000"))
    batch_number: Optional[str] = Field(default=None, max_length=64)
    expiry_date: Optional[date] = None


class GrnCreate(BaseModel):
    property_id: int
    branch_id: int
    purchase_order_id: Optional[int] = None
    supplier_id: int
    supplier_invoice_no: Optional[str] = Field(default=None, max_length=64)
    received_date: date
    notes: Optional[str] = Field(default=None, max_length=500)
    items: List[GrnItemInput] = Field(min_length=1)


class GrnRead(OrmSchema):
    id: int
    property_id: int
    branch_id: int
    purchase_order_id: Optional[int]
    supplier_id: int
    grn_number: str
    received_date: date
    total_amount: Decimal
    created_at: datetime


class VendorPaymentCreate(BaseModel):
    property_id: int
    supplier_id: int
    purchase_order_id: Optional[int] = None
    grn_id: Optional[int] = None
    payment_date: date
    amount: Decimal = Field(gt=Decimal("0.00"))
    payment_method: Literal["CASH", "BANK_TRANSFER", "UPI", "CHEQUE", "CARD"]
    reference_no: Optional[str] = Field(default=None, max_length=100)
    notes: Optional[str] = Field(default=None, max_length=500)


class VendorPaymentRead(OrmSchema):
    id: int
    property_id: int
    supplier_id: int
    payment_number: str
    payment_date: date
    amount: Decimal
    payment_method: str
    reference_no: Optional[str]


# --- Recipes ---
class RecipeItemInput(BaseModel):
    inventory_item_id: int
    quantity: Decimal = Field(gt=Decimal("0.0000"))
    wastage_factor_percent: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))


class RecipeCreate(BaseModel):
    outlet_id: int
    menu_item_id: int
    menu_variant_id: Optional[int] = None
    yield_quantity: Decimal = Field(default=Decimal("1.00"), gt=Decimal("0.00"))
    instructions: Optional[str] = None
    items: List[RecipeItemInput] = Field(min_length=1)


class RecipeItemRead(OrmSchema):
    id: int
    inventory_item_id: int
    quantity: Decimal
    wastage_factor_percent: Decimal


class RecipeRead(OrmSchema):
    id: int
    outlet_id: int
    menu_item_id: int
    menu_variant_id: Optional[int]
    yield_quantity: Decimal
    instructions: Optional[str]
    is_active: bool
    items: List[RecipeItemRead] = Field(default_factory=list)


class InventoryBatchAlert(OrmSchema):
    id: int
    branch_id: int
    inventory_item_id: int
    batch_number: str
    expiry_date: Optional[date]
    remaining_quantity: Decimal


class InventoryAlertsResponse(BaseModel):
    low_stock_items: List[StockBalanceRead]
    expiring_batches: List[InventoryBatchAlert]
