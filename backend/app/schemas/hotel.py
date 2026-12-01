"""Pydantic v2 schemas for Hotel PMS (Rooms, Guests, Rates, Reservations, Front Desk, Folios)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, EmailStr, Field, model_validator

from app.schemas.common import OrmSchema

RoomCategoryLiteral = Literal[
    "SINGLE",
    "DOUBLE",
    "TWIN",
    "DELUXE",
    "PREMIUM",
    "EXECUTIVE",
    "FAMILY",
    "SUITE",
    "PRESIDENTIAL_SUITE",
]

RoomStatusLiteral = Literal[
    "AVAILABLE",
    "RESERVED",
    "OCCUPIED",
    "DIRTY",
    "CLEANING_IN_PROGRESS",
    "INSPECTED",
    "OUT_OF_SERVICE",
    "UNDER_MAINTENANCE",
]

BookingTypeLiteral = Literal[
    "ADVANCE",
    "WALK_IN",
    "TELEPHONE",
    "ONLINE",
    "GROUP",
    "CORPORATE",
]

BookingSourceLiteral = Literal[
    "DIRECT",
    "WEBSITE",
    "WALK_IN",
    "PHONE",
    "CORPORATE",
    "OTA_BOOKING",
    "OTA_EXPEDIA",
    "OTA_MMT",
    "OTHER",
]

IdProofTypeLiteral = Literal[
    "PASSPORT",
    "AADHAAR",
    "DRIVING_LICENSE",
    "VOTER_ID",
    "PAN",
    "NATIONAL_ID",
    "OTHER",
]

ChargeTypeLiteral = Literal[
    "ROOM_TARIFF",
    "EXTRA_PERSON",
    "LAUNDRY",
    "TRANSPORT",
    "MINIBAR",
    "EARLY_CHECKIN",
    "LATE_CHECKOUT",
    "DAMAGE",
    "MISC",
]


# --- Room Types & Amenities ---
class AmenityCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    icon: Optional[str] = Field(default=None, max_length=64)
    category: Optional[str] = Field(default=None, max_length=64)


class AmenityRead(OrmSchema):
    id: int
    organization_id: int
    name: str
    icon: Optional[str]
    category: Optional[str]


class RoomTypeCreate(BaseModel):
    property_id: int
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=100)
    category: RoomCategoryLiteral
    base_occupancy_adults: int = Field(default=2, ge=1, le=20)
    max_occupancy_adults: int = Field(default=2, ge=1, le=20)
    max_occupancy_children: int = Field(default=1, ge=0, le=20)
    max_total_occupancy: int = Field(default=3, ge=1, le=25)
    bed_configuration: str = Field(min_length=2, max_length=120)
    base_price: Decimal = Field(ge=Decimal("0.00"))
    extra_adult_charge: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    extra_child_charge: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    tax_category_id: int
    description: Optional[str] = None


class RoomTypeUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    bed_configuration: Optional[str] = Field(default=None, min_length=2, max_length=120)
    base_price: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"))
    extra_adult_charge: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"))
    extra_child_charge: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"))
    tax_category_id: Optional[int] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class RoomTypeRead(OrmSchema):
    id: int
    property_id: int
    code: str
    name: str
    category: str
    base_occupancy_adults: int
    max_occupancy_adults: int
    max_occupancy_children: int
    max_total_occupancy: int
    bed_configuration: str
    base_price: Decimal
    extra_adult_charge: Decimal
    extra_child_charge: Decimal
    tax_category_id: int
    description: Optional[str]
    is_active: bool


class RoomCreate(BaseModel):
    property_id: int
    branch_id: int
    room_type_id: int
    room_number: str = Field(min_length=1, max_length=20)
    floor: str = Field(min_length=1, max_length=20)
    wing: Optional[str] = Field(default=None, max_length=50)
    bed_configuration: Optional[str] = Field(default=None, max_length=120)
    base_price_override: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"))
    description: Optional[str] = None
    amenity_ids: List[int] = Field(default_factory=list)


class RoomUpdate(BaseModel):
    room_type_id: Optional[int] = None
    floor: Optional[str] = Field(default=None, min_length=1, max_length=20)
    wing: Optional[str] = Field(default=None, max_length=50)
    bed_configuration: Optional[str] = Field(default=None, max_length=120)
    status: Optional[RoomStatusLiteral] = None
    base_price_override: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"))
    description: Optional[str] = None
    is_active: Optional[bool] = None
    amenity_ids: Optional[List[int]] = None


class RoomRead(OrmSchema):
    id: int
    property_id: int
    branch_id: int
    room_type_id: int
    room_number: str
    floor: str
    wing: Optional[str]
    bed_configuration: Optional[str]
    status: str
    housekeeping_status: str
    base_price_override: Optional[Decimal]
    effective_base_price: Optional[Decimal] = None
    room_type_name: Optional[str] = None
    category: Optional[str] = None
    amenities: List[str] = Field(default_factory=list)
    is_active: bool


# --- Rate Plans & Seasonal Rates ---
class RatePlanCreate(BaseModel):
    property_id: int
    room_type_id: int
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    meal_plan: Literal["EP", "CP", "MAP", "AP"] = "EP"
    base_nightly_rate: Decimal = Field(ge=Decimal("0.00"))
    is_tax_inclusive: bool = False
    early_checkin_hourly_fee: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    late_checkout_hourly_fee: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    is_corporate: bool = False


class RatePlanRead(OrmSchema):
    id: int
    property_id: int
    room_type_id: int
    code: str
    name: str
    meal_plan: str
    base_nightly_rate: Decimal
    is_tax_inclusive: bool
    early_checkin_hourly_fee: Decimal
    late_checkout_hourly_fee: Decimal
    is_corporate: bool
    is_active: bool


class SeasonalRateCreate(BaseModel):
    property_id: int
    room_type_id: int
    rate_plan_id: Optional[int] = None
    name: str = Field(min_length=2, max_length=120)
    start_date: date
    end_date: date
    day_of_week_mask: int = Field(default=127, ge=1, le=127)
    override_price: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"))
    adjustment_type: Literal["FIXED_PRICE", "PERCENT_MARKUP", "PERCENT_DISCOUNT"] = "FIXED_PRICE"
    adjustment_value: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    priority: int = 10

    @model_validator(mode="after")
    def check_dates(self) -> "SeasonalRateCreate":
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class SeasonalRateRead(OrmSchema):
    id: int
    property_id: int
    room_type_id: int
    rate_plan_id: Optional[int]
    name: str
    start_date: date
    end_date: date
    override_price: Optional[Decimal]
    adjustment_type: str
    adjustment_value: Decimal
    priority: int
    is_active: bool


# --- Guests & Identity Documents ---
class GuestCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    mobile_number: str = Field(min_length=6, max_length=30)
    email: Optional[EmailStr] = None
    address: Optional[str] = Field(default=None, max_length=255)
    city: Optional[str] = Field(default=None, max_length=100)
    state: Optional[str] = Field(default=None, max_length=100)
    country: Optional[str] = Field(default=None, max_length=100)
    nationality: Optional[str] = Field(default=None, max_length=100)
    gstin: Optional[str] = Field(default=None, max_length=15)
    company_name: Optional[str] = Field(default=None, max_length=150)
    emergency_contact_name: Optional[str] = Field(default=None, max_length=150)
    emergency_contact_phone: Optional[str] = Field(default=None, max_length=30)
    preferences: Optional[Dict[str, Any]] = None
    is_vip: bool = False


class GuestUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    mobile_number: Optional[str] = Field(default=None, min_length=6, max_length=30)
    email: Optional[EmailStr] = None
    address: Optional[str] = Field(default=None, max_length=255)
    city: Optional[str] = Field(default=None, max_length=100)
    state: Optional[str] = Field(default=None, max_length=100)
    country: Optional[str] = Field(default=None, max_length=100)
    nationality: Optional[str] = Field(default=None, max_length=100)
    gstin: Optional[str] = Field(default=None, max_length=15)
    company_name: Optional[str] = Field(default=None, max_length=150)
    emergency_contact_name: Optional[str] = Field(default=None, max_length=150)
    emergency_contact_phone: Optional[str] = Field(default=None, max_length=30)
    preferences: Optional[Dict[str, Any]] = None
    is_vip: Optional[bool] = None
    is_blacklisted: Optional[bool] = None


class GuestRead(OrmSchema):
    id: int
    organization_id: int
    guest_code: str
    full_name: str
    mobile_number: str
    email: Optional[str]
    city: Optional[str]
    state: Optional[str]
    country: Optional[str]
    nationality: Optional[str]
    gstin: Optional[str]
    company_name: Optional[str]
    is_vip: bool
    is_blacklisted: bool
    preferences: Optional[Dict[str, Any]]


class GuestDocumentCreate(BaseModel):
    id_proof_type: IdProofTypeLiteral
    id_proof_number: str = Field(min_length=4, max_length=64)
    issuing_country: Optional[str] = Field(default=None, max_length=100)
    expiry_date: Optional[date] = None
    mark_verified: bool = True


class GuestDocumentRead(OrmSchema):
    id: int
    guest_id: int
    id_proof_type: str
    id_proof_masked: str
    id_proof_number_plain: Optional[str] = None
    issuing_country: Optional[str]
    expiry_date: Optional[date]
    verified_at: Optional[datetime]


# --- Availability & Reservations ---
class AvailableRoomQuote(BaseModel):
    room_id: int
    room_number: str
    floor: str
    room_type_id: int
    room_type_name: str
    category: str
    max_total_occupancy: int
    nightly_breakdown: Dict[str, Decimal]
    subtotal: Decimal
    tax_amount: Decimal
    total_estimate: Decimal


class ReservationRoomInput(BaseModel):
    room_type_id: int
    room_id: int
    rate_plan_id: int
    adults: int = Field(default=1, ge=1, le=20)
    children: int = Field(default=0, ge=0, le=20)


class ReservationCreate(BaseModel):
    property_id: int
    branch_id: int
    primary_guest_id: int
    additional_guest_ids: List[int] = Field(default_factory=list)
    booking_type: BookingTypeLiteral = "ADVANCE"
    booking_source: BookingSourceLiteral = "DIRECT"
    check_in_date: date
    check_out_date: date
    rooms: List[ReservationRoomInput] = Field(min_length=1)
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    advance_paid: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    special_requests: Optional[str] = None
    idempotency_key: Optional[str] = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def check_stay_dates(self) -> "ReservationCreate":
        if self.check_out_date <= self.check_in_date:
            raise ValueError("check_out_date must be strictly after check_in_date")
        return self


class ReservationModify(BaseModel):
    check_in_date: Optional[date] = None
    check_out_date: Optional[date] = None
    rooms: Optional[List[ReservationRoomInput]] = None
    special_requests: Optional[str] = None


class ReservationCancel(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class ReservationRoomRead(OrmSchema):
    id: int
    room_type_id: int
    room_id: Optional[int]
    rate_plan_id: int
    check_in_date: date
    check_out_date: date
    adults: int
    children: int
    nightly_rate: Decimal
    extra_person_charge: Decimal
    status: str


class ReservationRead(OrmSchema):
    id: int
    property_id: int
    branch_id: int
    booking_ref: str
    primary_guest_id: int
    booking_type: str
    booking_source: str
    status: str
    check_in_date: date
    check_out_date: date
    total_adults: int
    total_children: int
    estimated_subtotal: Decimal
    discount_amount: Decimal
    estimated_tax: Decimal
    estimated_total: Decimal
    advance_paid: Decimal
    special_requests: Optional[str]
    rooms: List[ReservationRoomRead] = Field(default_factory=list)
    created_at: datetime


# --- Front Desk Check-In / Check-Out / Folios ---
class CheckInRequest(BaseModel):
    reservation_id: Optional[int] = None
    walk_in_booking: Optional[ReservationCreate] = None
    id_verified: bool = True
    security_deposit_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    early_checkin_fee: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    advance_payment_received: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    key_cards_issued: int = Field(default=1, ge=1, le=20)
    notes: Optional[str] = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_target(self) -> "CheckInRequest":
        if bool(self.reservation_id) == bool(self.walk_in_booking):
            raise ValueError("Provide exactly one of reservation_id or walk_in_booking")
        return self


class CheckInResponse(BaseModel):
    reservation_id: int
    booking_ref: str
    slip_number: str
    guest_folio_id: int
    folio_number: str
    checked_in_at: datetime
    room_ids: List[int]


class CheckOutRequest(BaseModel):
    reservation_id: int
    late_checkout_fee: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    settlement_payment_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    credit_exception_approved: bool = False
    credit_approval_reason: Optional[str] = Field(default=None, max_length=500)


class CheckOutResponse(BaseModel):
    reservation_id: int
    booking_ref: str
    guest_folio_id: int
    checked_out_at: datetime
    outstanding_balance_at_checkout: Decimal
    credit_exception_approved: bool
    housekeeping_task_ids: List[int]


class RoomChargeCreate(BaseModel):
    reservation_id: int
    reservation_room_id: Optional[int] = None
    charge_type: ChargeTypeLiteral
    charge_date: Optional[date] = None
    description: str = Field(min_length=2, max_length=255)
    quantity: Decimal = Field(default=Decimal("1.00"), gt=Decimal("0.00"))
    unit_price: Decimal = Field(ge=Decimal("0.00"))
    tax_category_id: Optional[int] = None
    idempotency_key: Optional[str] = Field(default=None, max_length=80)


class FolioPaymentCreate(BaseModel):
    amount: Decimal = Field(gt=Decimal("0.00"))
    description: str = Field(default="Folio payment received", max_length=255)
    idempotency_key: str = Field(min_length=4, max_length=64)


class FolioTransactionRead(OrmSchema):
    id: int
    transaction_type: str
    source_type: str
    source_id: int
    description: str
    base_amount: Decimal
    tax_amount: Decimal
    net_amount: Decimal
    posted_at: datetime


class GuestFolioRead(OrmSchema):
    id: int
    property_id: int
    reservation_id: int
    guest_id: int
    folio_number: str
    status: str
    total_charges: Decimal
    total_taxes: Decimal
    total_discounts: Decimal
    total_payments: Decimal
    balance_due: Decimal
    opened_at: datetime
    closed_at: Optional[datetime]
    transactions: List[FolioTransactionRead] = Field(default_factory=list)
