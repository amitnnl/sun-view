"""Domain 2 models: Hotel PMS (Rooms, Guests, Rates, Reservations, Check-in/out, Folios)."""

from datetime import date, datetime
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
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, PKType, SoftDeleteMixin, TimestampMixin, utc_now


class RoomType(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "room_types"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    base_occupancy_adults: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    max_occupancy_adults: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    max_occupancy_children: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    max_total_occupancy: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    bed_configuration: Mapped[str] = mapped_column(String(120), nullable=False)
    base_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    extra_adult_charge: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    extra_child_charge: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    tax_category_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("tax_categories.id", ondelete="RESTRICT"), nullable=False
    )
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    rooms: Mapped[List["Room"]] = relationship(back_populates="room_type")
    rate_plans: Mapped[List["RatePlan"]] = relationship(back_populates="room_type")

    __table_args__ = (
        UniqueConstraint("property_id", "code", name="uq_room_types_prop_code"),
        Index("idx_room_types_prop_cat", "property_id", "category", "is_active"),
        Base.__table_args__,
    )


class Room(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "rooms"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    branch_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("branches.id", ondelete="RESTRICT"), nullable=False
    )
    room_type_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("room_types.id", ondelete="RESTRICT"), nullable=False
    )
    room_number: Mapped[str] = mapped_column(String(20), nullable=False)
    floor: Mapped[str] = mapped_column(String(20), nullable=False)
    wing: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    bed_configuration: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="AVAILABLE")
    housekeeping_status: Mapped[str] = mapped_column(String(24), nullable=False, default="CLEAN")
    base_price_override: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    room_type: Mapped["RoomType"] = relationship(back_populates="rooms")
    room_amenities: Mapped[List["RoomAmenity"]] = relationship(
        back_populates="room", cascade="all, delete-orphan"
    )
    room_images: Mapped[List["RoomImage"]] = relationship(
        back_populates="room", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("property_id", "room_number", name="uq_rooms_prop_num"),
        Index("idx_rooms_filter", "property_id", "status", "floor", "room_type_id"),
        Index("idx_rooms_hk", "property_id", "housekeeping_status"),
        Base.__table_args__,
    )


class Amenity(Base):
    __tablename__ = "amenities"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    icon: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    __table_args__ = (
        UniqueConstraint("organization_id", "name", name="uq_amenities_org_name"),
        Index("idx_amenities_org", "organization_id"),
        Base.__table_args__,
    )


class RoomAmenity(Base):
    __tablename__ = "room_amenities"

    room_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("rooms.id", ondelete="CASCADE"), primary_key=True
    )
    amenity_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("amenities.id", ondelete="RESTRICT"), primary_key=True
    )
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    room: Mapped["Room"] = relationship(back_populates="room_amenities")
    amenity: Mapped["Amenity"] = relationship()

    __table_args__ = (
        Index("idx_ra_amenity", "amenity_id"),
        Base.__table_args__,
    )


class RoomImage(Base):
    __tablename__ = "room_images"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    room_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("rooms.id", ondelete="CASCADE"), nullable=True
    )
    room_type_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("room_types.id", ondelete="CASCADE"), nullable=True
    )
    file_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("files.id", ondelete="CASCADE"), nullable=False
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    room: Mapped[Optional["Room"]] = relationship(back_populates="room_images")

    __table_args__ = (
        Index("idx_ri_room", "room_id", "sort_order"),
        Index("idx_ri_rt", "room_type_id", "sort_order"),
        Base.__table_args__,
    )


class Guest(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "guests"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    guest_code: Mapped[str] = mapped_column(String(32), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(30), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    state: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    nationality: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    gstin: Mapped[Optional[str]] = mapped_column(String(15), nullable=True)
    company_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    emergency_contact_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    emergency_contact_phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    preferences: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    is_vip: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_blacklisted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    documents: Mapped[List["GuestDocument"]] = relationship(
        back_populates="guest", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("organization_id", "guest_code", name="uq_guests_org_code"),
        Index("idx_guests_mobile", "organization_id", "mobile_number"),
        Index("idx_guests_email", "organization_id", "email"),
        Index("idx_guests_name", "organization_id", "full_name"),
        Base.__table_args__,
    )


class GuestDocument(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "guest_documents"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    guest_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("guests.id", ondelete="CASCADE"), nullable=False
    )
    id_proof_type: Mapped[str] = mapped_column(String(32), nullable=False)
    id_proof_number_encrypted: Mapped[bytes] = mapped_column(LargeBinary(512), nullable=False)
    id_proof_last4: Mapped[str] = mapped_column(String(8), nullable=False)
    issuing_country: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    front_file_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("files.id", ondelete="SET NULL"), nullable=True
    )
    back_file_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("files.id", ondelete="SET NULL"), nullable=True
    )
    verified_by: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    guest: Mapped["Guest"] = relationship(back_populates="documents")

    __table_args__ = (
        Index("idx_gd_guest", "guest_id"),
        Base.__table_args__,
    )


class RatePlan(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "rate_plans"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    room_type_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("room_types.id", ondelete="RESTRICT"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    meal_plan: Mapped[str] = mapped_column(String(10), nullable=False, default="EP")
    base_nightly_rate: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_tax_inclusive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cancellation_policy_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    early_checkin_hourly_fee: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    late_checkout_hourly_fee: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    is_corporate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    room_type: Mapped["RoomType"] = relationship(back_populates="rate_plans")
    seasonal_rates: Mapped[List["SeasonalRate"]] = relationship(
        back_populates="rate_plan", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("property_id", "code", name="uq_rate_plans_code"),
        Index("idx_rate_plans_rt", "room_type_id", "is_active"),
        Base.__table_args__,
    )


class SeasonalRate(Base, TimestampMixin):
    __tablename__ = "seasonal_rates"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    room_type_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("room_types.id", ondelete="RESTRICT"), nullable=False
    )
    rate_plan_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("rate_plans.id", ondelete="CASCADE"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    day_of_week_mask: Mapped[int] = mapped_column(Integer, nullable=False, default=127)
    override_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    adjustment_type: Mapped[str] = mapped_column(String(24), nullable=False, default="FIXED_PRICE")
    adjustment_value: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    rate_plan: Mapped[Optional["RatePlan"]] = relationship(back_populates="seasonal_rates")

    __table_args__ = (
        Index(
            "idx_sr_lookup", "property_id", "room_type_id", "start_date", "end_date", "is_active"
        ),
        Base.__table_args__,
    )


class Reservation(Base, TimestampMixin):
    __tablename__ = "reservations"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    branch_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("branches.id", ondelete="RESTRICT"), nullable=False
    )
    booking_ref: Mapped[str] = mapped_column(String(32), nullable=False)
    primary_guest_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("guests.id", ondelete="RESTRICT"), nullable=False
    )
    booking_type: Mapped[str] = mapped_column(String(24), nullable=False, default="ADVANCE")
    booking_source: Mapped[str] = mapped_column(String(32), nullable=False, default="DIRECT")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="CONFIRMED")
    check_in_date: Mapped[date] = mapped_column(Date, nullable=False)
    check_out_date: Mapped[date] = mapped_column(Date, nullable=False)
    total_adults: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    total_children: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estimated_subtotal: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    estimated_tax: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    estimated_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    advance_paid: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    discount_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("discounts.id", ondelete="SET NULL"), nullable=True
    )
    special_requests: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    primary_guest: Mapped["Guest"] = relationship()
    rooms: Mapped[List["ReservationRoom"]] = relationship(
        back_populates="reservation", cascade="all, delete-orphan"
    )
    guests: Mapped[List["ReservationGuest"]] = relationship(
        back_populates="reservation", cascade="all, delete-orphan"
    )
    folio: Mapped[Optional["GuestFolio"]] = relationship(
        back_populates="reservation", uselist=False
    )
    checkin_record: Mapped[Optional["CheckinRecord"]] = relationship(
        back_populates="reservation", uselist=False
    )
    checkout_record: Mapped[Optional["CheckoutRecord"]] = relationship(
        back_populates="reservation", uselist=False
    )

    __table_args__ = (
        UniqueConstraint("property_id", "booking_ref", name="uq_res_ref"),
        UniqueConstraint("property_id", "idempotency_key", name="uq_res_idem"),
        Index("idx_res_dates", "property_id", "status", "check_in_date", "check_out_date"),
        Index("idx_res_guest", "primary_guest_id"),
        Base.__table_args__,
    )


class ReservationRoom(Base, TimestampMixin):
    __tablename__ = "reservation_rooms"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    reservation_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("reservations.id", ondelete="CASCADE"), nullable=False
    )
    room_type_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("room_types.id", ondelete="RESTRICT"), nullable=False
    )
    room_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("rooms.id", ondelete="RESTRICT"), nullable=True
    )
    rate_plan_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("rate_plans.id", ondelete="RESTRICT"), nullable=False
    )
    check_in_date: Mapped[date] = mapped_column(Date, nullable=False)
    check_out_date: Mapped[date] = mapped_column(Date, nullable=False)
    adults: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    children: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    nightly_rate: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    extra_person_charge: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="RESERVED")

    reservation: Mapped["Reservation"] = relationship(back_populates="rooms")
    room_type: Mapped["RoomType"] = relationship()
    room: Mapped[Optional["Room"]] = relationship()
    rate_plan: Mapped["RatePlan"] = relationship()
    night_allocations: Mapped[List["RoomNightAllocation"]] = relationship(
        back_populates="reservation_room", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_rr_res", "reservation_id"),
        Index("idx_rr_room_dates", "room_id", "status", "check_in_date", "check_out_date"),
        Base.__table_args__,
    )


class RoomNightAllocation(Base):
    __tablename__ = "room_night_allocations"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    room_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("rooms.id", ondelete="RESTRICT"), nullable=False
    )
    reservation_room_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("reservation_rooms.id", ondelete="CASCADE"), nullable=False
    )
    stay_date: Mapped[date] = mapped_column(Date, nullable=False)
    nightly_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    reservation_room: Mapped["ReservationRoom"] = relationship(back_populates="night_allocations")

    __table_args__ = (
        UniqueConstraint("room_id", "stay_date", name="uq_rna_room_date"),
        Index("idx_rna_prop_date", "property_id", "stay_date"),
        Index("idx_rna_rr", "reservation_room_id"),
        Base.__table_args__,
    )


class ReservationGuest(Base):
    __tablename__ = "reservation_guests"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    reservation_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("reservations.id", ondelete="CASCADE"), nullable=False
    )
    reservation_room_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("reservation_rooms.id", ondelete="SET NULL"), nullable=True
    )
    guest_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("guests.id", ondelete="RESTRICT"), nullable=False
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    reservation: Mapped["Reservation"] = relationship(back_populates="guests")
    guest: Mapped["Guest"] = relationship()

    __table_args__ = (
        UniqueConstraint("reservation_id", "guest_id", name="uq_rg_res_guest"),
        Index("idx_rg_guest", "guest_id"),
        Base.__table_args__,
    )


class CheckinRecord(Base):
    __tablename__ = "checkin_records"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    reservation_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("reservations.id", ondelete="RESTRICT"), nullable=False
    )
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    checked_in_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    checked_in_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    id_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    security_deposit_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    early_checkin_fee: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    key_cards_issued: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    slip_number: Mapped[str] = mapped_column(String(32), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    reservation: Mapped["Reservation"] = relationship(back_populates="checkin_record")

    __table_args__ = (
        UniqueConstraint("reservation_id", name="uq_ci_res"),
        UniqueConstraint("property_id", "slip_number", name="uq_ci_slip"),
        Index("idx_ci_prop_time", "property_id", "checked_in_at"),
        Base.__table_args__,
    )


class GuestFolio(Base):
    __tablename__ = "guest_folios"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    reservation_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("reservations.id", ondelete="RESTRICT"), nullable=False
    )
    guest_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("guests.id", ondelete="RESTRICT"), nullable=False
    )
    folio_number: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="OPEN")
    total_charges: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    total_taxes: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    total_discounts: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    total_payments: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    balance_due: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    reservation: Mapped["Reservation"] = relationship(back_populates="folio")
    guest: Mapped["Guest"] = relationship()
    transactions: Mapped[List["FolioTransaction"]] = relationship(
        back_populates="folio", order_by="FolioTransaction.posted_at"
    )

    __table_args__ = (
        UniqueConstraint("reservation_id", name="uq_gf_res"),
        UniqueConstraint("property_id", "folio_number", name="uq_gf_number"),
        Index("idx_gf_prop_status", "property_id", "status"),
        Index("idx_gf_guest", "guest_id"),
        Base.__table_args__,
    )


class CheckoutRecord(Base):
    __tablename__ = "checkout_records"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    reservation_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("reservations.id", ondelete="RESTRICT"), nullable=False
    )
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    guest_folio_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("guest_folios.id", ondelete="RESTRICT"), nullable=False
    )
    checked_out_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    checked_out_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    late_checkout_fee: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    outstanding_balance_at_checkout: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    credit_exception_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    credit_approved_by: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    credit_approval_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    final_invoice_id: Mapped[Optional[int]] = mapped_column(PKType, nullable=True)

    reservation: Mapped["Reservation"] = relationship(back_populates="checkout_record")

    __table_args__ = (
        UniqueConstraint("reservation_id", name="uq_co_res"),
        Index("idx_co_prop_time", "property_id", "checked_out_at"),
        Base.__table_args__,
    )


class RoomCharge(Base):
    __tablename__ = "room_charges"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    reservation_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("reservations.id", ondelete="RESTRICT"), nullable=False
    )
    reservation_room_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("reservation_rooms.id", ondelete="SET NULL"), nullable=True
    )
    charge_type: Mapped[str] = mapped_column(String(32), nullable=False)
    charge_date: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("1.00")
    )
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    tax_category_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("tax_categories.id", ondelete="RESTRICT"), nullable=False
    )
    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    posted_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    __table_args__ = (
        UniqueConstraint("property_id", "idempotency_key", name="uq_rc_idem"),
        Index("idx_rc_res_date", "reservation_id", "charge_date"),
        Base.__table_args__,
    )


class FolioTransaction(Base):
    __tablename__ = "folio_transactions"

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    guest_folio_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("guest_folios.id", ondelete="RESTRICT"), nullable=False
    )
    property_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    transaction_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_id: Mapped[int] = mapped_column(PKType, nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    base_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    net_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    posted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    posted_by: Mapped[int] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    reversal_of_id: Mapped[Optional[int]] = mapped_column(
        PKType, ForeignKey("folio_transactions.id", ondelete="RESTRICT"), nullable=True
    )

    folio: Mapped["GuestFolio"] = relationship(back_populates="transactions")

    __table_args__ = (
        UniqueConstraint(
            "guest_folio_id",
            "source_type",
            "source_id",
            "transaction_type",
            name="uq_ft_source",
        ),
        Index("idx_ft_folio_time", "guest_folio_id", "posted_at"),
        Base.__table_args__,
    )
