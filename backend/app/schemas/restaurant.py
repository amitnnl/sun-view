"""Pydantic v2 schemas for Restaurant Outlets, Floor Map, Table Reservations, and Menu."""

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, EmailStr, Field, model_validator

from app.schemas.common import OrmSchema

TableStatusLiteral = Literal[
    "AVAILABLE",
    "RESERVED",
    "OCCUPIED",
    "ORDER_PLACED",
    "WAITING_FOR_FOOD",
    "BILL_REQUESTED",
    "CLEANING",
    "OUT_OF_SERVICE",
]


# --- Outlets, Areas & Stations ---
class OutletCreate(BaseModel):
    property_id: int
    branch_id: int
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=150)
    outlet_type: Literal["RESTAURANT", "CAFE", "BAR", "BANQUET", "ROOM_SERVICE", "BAKERY"] = (
        "RESTAURANT"
    )
    operating_hours_json: Dict[str, Any] = Field(
        default_factory=lambda: {"open": "07:00", "close": "23:00"}
    )
    service_charge_percent: Decimal = Field(
        default=Decimal("0.00"), ge=Decimal("0.00"), le=Decimal("100.00")
    )
    default_tax_category_id: int
    inventory_deduction_mode: Literal["ON_KOT_CONFIRM", "ON_BILL_FINALIZE"] = "ON_KOT_CONFIRM"
    allow_negative_stock: bool = False


class OutletRead(OrmSchema):
    id: int
    property_id: int
    branch_id: int
    code: str
    name: str
    outlet_type: str
    operating_hours_json: Dict[str, Any]
    service_charge_percent: Decimal
    default_tax_category_id: int
    inventory_deduction_mode: str
    allow_negative_stock: bool
    is_active: bool


class AreaCreate(BaseModel):
    outlet_id: int
    name: str = Field(min_length=2, max_length=100)
    floor_layout_json: Optional[Dict[str, Any]] = None
    sort_order: int = 0


class AreaRead(OrmSchema):
    id: int
    outlet_id: int
    name: str
    floor_layout_json: Optional[Dict[str, Any]]
    sort_order: int
    is_active: bool


class KitchenStationCreate(BaseModel):
    outlet_id: int
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=100)
    printer_identifier: Optional[str] = Field(default=None, max_length=120)


class KitchenStationRead(OrmSchema):
    id: int
    outlet_id: int
    code: str
    name: str
    printer_identifier: Optional[str]
    is_active: bool


# --- Tables & Floor Map ---
class TableCreate(BaseModel):
    outlet_id: int
    area_id: int
    table_number: str = Field(min_length=1, max_length=20)
    seating_capacity: int = Field(default=4, ge=1, le=50)
    shape: Literal["SQUARE", "ROUND", "RECTANGLE"] = "SQUARE"
    pos_x: int = 0
    pos_y: int = 0
    width: int = 80
    height: int = 80


class TableUpdate(BaseModel):
    area_id: Optional[int] = None
    seating_capacity: Optional[int] = Field(default=None, ge=1, le=50)
    shape: Optional[Literal["SQUARE", "ROUND", "RECTANGLE"]] = None
    pos_x: Optional[int] = None
    pos_y: Optional[int] = None
    width: Optional[int] = None
    height: Optional[int] = None
    status: Optional[TableStatusLiteral] = None
    assigned_waiter_id: Optional[int] = None
    is_active: Optional[bool] = None


class TableRead(OrmSchema):
    id: int
    outlet_id: int
    area_id: int
    table_number: str
    seating_capacity: int
    shape: str
    pos_x: int
    pos_y: int
    width: int
    height: int
    status: str
    current_order_id: Optional[int]
    assigned_waiter_id: Optional[int]
    occupied_since: Optional[datetime]
    current_guest_count: Optional[int] = None
    current_bill_amount: Optional[Decimal] = None
    is_active: bool


# --- Table Reservations & Waitlist ---
class TableReservationCreate(BaseModel):
    outlet_id: int
    table_id: Optional[int] = None
    customer_name: str = Field(min_length=2, max_length=150)
    customer_phone: str = Field(min_length=6, max_length=30)
    customer_email: Optional[EmailStr] = None
    guest_id: Optional[int] = None
    party_size: int = Field(ge=1, le=50)
    reservation_date: date
    start_time: time
    end_time: time
    special_requests: Optional[str] = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def check_times(self) -> "TableReservationCreate":
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be strictly after start_time")
        return self


class TableReservationStatusUpdate(BaseModel):
    status: Literal["CONFIRMED", "SEATED", "COMPLETED", "CANCELLED", "NO_SHOW"]
    table_id: Optional[int] = None


class TableReservationRead(OrmSchema):
    id: int
    outlet_id: int
    table_id: Optional[int]
    reservation_code: str
    customer_name: str
    customer_phone: str
    party_size: int
    reservation_date: date
    start_time: time
    end_time: time
    status: str
    special_requests: Optional[str]


class WaitlistCreate(BaseModel):
    outlet_id: int
    customer_name: str = Field(min_length=2, max_length=150)
    customer_phone: str = Field(min_length=6, max_length=30)
    party_size: int = Field(ge=1, le=50)
    estimated_wait_minutes: Optional[int] = Field(default=None, ge=1)
    notes: Optional[str] = Field(default=None, max_length=255)


class WaitlistRead(OrmSchema):
    id: int
    outlet_id: int
    customer_name: str
    customer_phone: str
    party_size: int
    estimated_wait_minutes: Optional[int]
    status: str
    table_id: Optional[int]
    joined_at: datetime
    seated_at: Optional[datetime]


# --- Menu Categories, Items, Variants & Addons ---
class MenuCategoryCreate(BaseModel):
    outlet_id: int
    parent_id: Optional[int] = None
    name: str = Field(min_length=2, max_length=100)
    description: Optional[str] = Field(default=None, max_length=255)
    sort_order: int = 0


class MenuCategoryRead(OrmSchema):
    id: int
    outlet_id: int
    parent_id: Optional[int]
    name: str
    description: Optional[str]
    sort_order: int
    is_active: bool


class MenuVariantInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    sku_suffix: Optional[str] = Field(default=None, max_length=32)
    selling_price: Decimal = Field(ge=Decimal("0.00"))
    cost_price: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    is_default: bool = False


class MenuVariantRead(OrmSchema):
    id: int
    menu_item_id: int
    name: str
    sku_suffix: Optional[str]
    selling_price: Decimal
    cost_price: Decimal
    is_default: bool
    is_available: bool


class MenuAddonCreate(BaseModel):
    outlet_id: int
    name: str = Field(min_length=2, max_length=100)
    addon_type: Literal["MODIFIER", "PAID_ADDON"] = "PAID_ADDON"
    price: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    tax_category_id: Optional[int] = None


class MenuAddonRead(OrmSchema):
    id: int
    outlet_id: int
    name: str
    addon_type: str
    price: Decimal
    is_active: bool


class MenuItemCreate(BaseModel):
    outlet_id: int
    category_id: int
    kitchen_station_id: int
    sku: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=150)
    description: Optional[str] = None
    selling_price: Decimal = Field(ge=Decimal("0.00"))
    cost_price: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    tax_category_id: int
    is_tax_inclusive: bool = False
    dietary_type: Literal["VEG", "NON_VEG", "VEGAN", "EGG", "BEVERAGE"] = "VEG"
    prep_time_minutes: int = Field(default=15, ge=1, le=240)
    is_available: bool = True
    variants: List[MenuVariantInput] = Field(default_factory=list)
    addon_ids: List[int] = Field(default_factory=list)


class MenuItemUpdate(BaseModel):
    category_id: Optional[int] = None
    kitchen_station_id: Optional[int] = None
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    description: Optional[str] = None
    selling_price: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"))
    cost_price: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"))
    is_available: Optional[bool] = None
    is_active: Optional[bool] = None


class MenuItemRead(OrmSchema):
    id: int
    outlet_id: int
    category_id: int
    kitchen_station_id: int
    sku: str
    name: str
    description: Optional[str]
    selling_price: Decimal
    cost_price: Decimal
    tax_category_id: int
    is_tax_inclusive: bool
    dietary_type: str
    prep_time_minutes: int
    is_available: bool
    is_active: bool
    variants: List[MenuVariantRead] = Field(default_factory=list)
