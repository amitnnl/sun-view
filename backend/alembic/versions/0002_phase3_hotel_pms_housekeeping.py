"""Phase 3 Hotel PMS, Housekeeping, and Tax/Discount reference tables.

Revision ID: 0002_phase3_hotel_pms
Revises: 0001_phase2_foundation
Create Date: 2026-11-30
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0002_phase3_hotel_pms"
down_revision: Union[str, None] = "0001_phase2_foundation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PK = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "tax_categories",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("organization_id", PK, nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("sac_hsn_code", sa.String(length=16), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], name="fk_tc_org", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_tax_categories"),
        sa.UniqueConstraint("organization_id", "code", name="uq_tc_org_code"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_tc_org", "tax_categories", ["organization_id", "is_active"])

    op.create_table(
        "tax_rates",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("tax_category_id", PK, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("cgst_rate", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("sgst_rate", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("igst_rate", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("cess_rate", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("min_unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("max_unit_price", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["tax_category_id"], ["tax_categories.id"], name="fk_tr_cat", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_tax_rates"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_tr_lookup",
        "tax_rates",
        ["tax_category_id", "is_active", "effective_from", "effective_to"],
    )

    op.create_table(
        "discounts",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("organization_id", PK, nullable=False),
        sa.Column("property_id", PK, nullable=True),
        sa.Column("code", sa.String(length=40), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("applies_to", sa.String(length=20), nullable=False),
        sa.Column("discount_type", sa.String(length=20), nullable=False),
        sa.Column("value", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("max_discount_cap", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("min_order_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("requires_approval", sa.Boolean(), nullable=False),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("valid_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], name="fk_disc_org", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_disc_prop", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_discounts"),
        sa.UniqueConstraint("organization_id", "code", name="uq_disc_org_code"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_disc_active", "discounts", ["organization_id", "applies_to", "is_active"])

    op.create_table(
        "amenities",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("organization_id", PK, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("icon", sa.String(length=64), nullable=True),
        sa.Column("category", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], name="fk_amen_org", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_amenities"),
        sa.UniqueConstraint("organization_id", "name", name="uq_amenities_org_name"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_amenities_org", "amenities", ["organization_id"])

    op.create_table(
        "room_types",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("base_occupancy_adults", sa.Integer(), nullable=False),
        sa.Column("max_occupancy_adults", sa.Integer(), nullable=False),
        sa.Column("max_occupancy_children", sa.Integer(), nullable=False),
        sa.Column("max_total_occupancy", sa.Integer(), nullable=False),
        sa.Column("bed_configuration", sa.String(length=120), nullable=False),
        sa.Column("base_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("extra_adult_charge", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("extra_child_charge", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("tax_category_id", PK, nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_rt_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["tax_category_id"], ["tax_categories.id"], name="fk_rt_taxcat", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_room_types"),
        sa.UniqueConstraint("property_id", "code", name="uq_room_types_prop_code"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_room_types_prop_cat", "room_types", ["property_id", "category", "is_active"]
    )

    op.create_table(
        "rooms",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("branch_id", PK, nullable=False),
        sa.Column("room_type_id", PK, nullable=False),
        sa.Column("room_number", sa.String(length=20), nullable=False),
        sa.Column("floor", sa.String(length=20), nullable=False),
        sa.Column("wing", sa.String(length=50), nullable=True),
        sa.Column("bed_configuration", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("housekeeping_status", sa.String(length=24), nullable=False),
        sa.Column("base_price_override", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["branch_id"], ["branches.id"], name="fk_rooms_branch", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_rooms_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["room_type_id"], ["room_types.id"], name="fk_rooms_type", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_rooms"),
        sa.UniqueConstraint("property_id", "room_number", name="uq_rooms_prop_num"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_rooms_filter", "rooms", ["property_id", "status", "floor", "room_type_id"])
    op.create_index("idx_rooms_hk", "rooms", ["property_id", "housekeeping_status"])

    op.create_table(
        "room_amenities",
        sa.Column("room_id", PK, nullable=False),
        sa.Column("amenity_id", PK, nullable=False),
        sa.Column("notes", sa.String(length=255), nullable=True),
        sa.ForeignKeyConstraint(
            ["amenity_id"], ["amenities.id"], name="fk_ra_amenity", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], name="fk_ra_room", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("room_id", "amenity_id", name="pk_room_amenities"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_ra_amenity", "room_amenities", ["amenity_id"])

    op.create_table(
        "room_images",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("room_id", PK, nullable=True),
        sa.Column("room_type_id", PK, nullable=True),
        sa.Column("file_id", PK, nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("is_primary", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["file_id"], ["files.id"], name="fk_ri_file", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], name="fk_ri_room", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["room_type_id"], ["room_types.id"], name="fk_ri_rt", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_room_images"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_ri_room", "room_images", ["room_id", "sort_order"])
    op.create_index("idx_ri_rt", "room_images", ["room_type_id", "sort_order"])

    op.create_table(
        "guests",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("organization_id", PK, nullable=False),
        sa.Column("guest_code", sa.String(length=32), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("mobile_number", sa.String(length=30), nullable=False),
        sa.Column("email", sa.String(length=150), nullable=True),
        sa.Column("address", sa.String(length=255), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("state", sa.String(length=100), nullable=True),
        sa.Column("country", sa.String(length=100), nullable=True),
        sa.Column("nationality", sa.String(length=100), nullable=True),
        sa.Column("gstin", sa.String(length=15), nullable=True),
        sa.Column("company_name", sa.String(length=150), nullable=True),
        sa.Column("emergency_contact_name", sa.String(length=150), nullable=True),
        sa.Column("emergency_contact_phone", sa.String(length=30), nullable=True),
        sa.Column("preferences", sa.JSON(), nullable=True),
        sa.Column("is_vip", sa.Boolean(), nullable=False),
        sa.Column("is_blacklisted", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], name="fk_guests_org", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_guests"),
        sa.UniqueConstraint("organization_id", "guest_code", name="uq_guests_org_code"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_guests_email", "guests", ["organization_id", "email"])
    op.create_index("idx_guests_mobile", "guests", ["organization_id", "mobile_number"])
    op.create_index("idx_guests_name", "guests", ["organization_id", "full_name"])

    op.create_table(
        "guest_documents",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("guest_id", PK, nullable=False),
        sa.Column("id_proof_type", sa.String(length=32), nullable=False),
        sa.Column("id_proof_number_encrypted", sa.LargeBinary(length=512), nullable=False),
        sa.Column("id_proof_last4", sa.String(length=8), nullable=False),
        sa.Column("issuing_country", sa.String(length=100), nullable=True),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("front_file_id", PK, nullable=True),
        sa.Column("back_file_id", PK, nullable=True),
        sa.Column("verified_by", PK, nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["back_file_id"], ["files.id"], name="fk_gd_back", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["front_file_id"], ["files.id"], name="fk_gd_front", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["guest_id"], ["guests.id"], name="fk_gd_guest", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["verified_by"], ["users.id"], name="fk_gd_ver", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_guest_documents"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_gd_guest", "guest_documents", ["guest_id"])

    op.create_table(
        "rate_plans",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("room_type_id", PK, nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("meal_plan", sa.String(length=10), nullable=False),
        sa.Column("base_nightly_rate", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("is_tax_inclusive", sa.Boolean(), nullable=False),
        sa.Column("cancellation_policy_json", sa.JSON(), nullable=True),
        sa.Column("early_checkin_hourly_fee", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("late_checkout_hourly_fee", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("is_corporate", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_rp_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["room_type_id"], ["room_types.id"], name="fk_rp_rt", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_rate_plans"),
        sa.UniqueConstraint("property_id", "code", name="uq_rate_plans_code"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_rate_plans_rt", "rate_plans", ["room_type_id", "is_active"])

    op.create_table(
        "seasonal_rates",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("room_type_id", PK, nullable=False),
        sa.Column("rate_plan_id", PK, nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("day_of_week_mask", sa.Integer(), nullable=False),
        sa.Column("override_price", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("adjustment_type", sa.String(length=24), nullable=False),
        sa.Column("adjustment_value", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_sr_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["rate_plan_id"], ["rate_plans.id"], name="fk_sr_rp", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["room_type_id"], ["room_types.id"], name="fk_sr_rt", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_seasonal_rates"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_sr_lookup",
        "seasonal_rates",
        ["property_id", "room_type_id", "start_date", "end_date", "is_active"],
    )

    op.create_table(
        "reservations",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("branch_id", PK, nullable=False),
        sa.Column("booking_ref", sa.String(length=32), nullable=False),
        sa.Column("primary_guest_id", PK, nullable=False),
        sa.Column("booking_type", sa.String(length=24), nullable=False),
        sa.Column("booking_source", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("check_in_date", sa.Date(), nullable=False),
        sa.Column("check_out_date", sa.Date(), nullable=False),
        sa.Column("total_adults", sa.Integer(), nullable=False),
        sa.Column("total_children", sa.Integer(), nullable=False),
        sa.Column("estimated_subtotal", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("discount_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("estimated_tax", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("estimated_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("advance_paid", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("discount_id", PK, nullable=True),
        sa.Column("special_requests", sa.Text(), nullable=True),
        sa.Column("cancellation_reason", sa.String(length=500), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_by", PK, nullable=True),
        sa.Column("idempotency_key", sa.String(length=64), nullable=True),
        sa.Column("created_by", PK, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["branch_id"], ["branches.id"], name="fk_res_branch", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["cancelled_by"], ["users.id"], name="fk_res_cancel", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_res_creator", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["discount_id"], ["discounts.id"], name="fk_res_disc", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["primary_guest_id"], ["guests.id"], name="fk_res_guest", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_res_prop", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_reservations"),
        sa.UniqueConstraint("property_id", "booking_ref", name="uq_res_ref"),
        sa.UniqueConstraint("property_id", "idempotency_key", name="uq_res_idem"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_res_dates",
        "reservations",
        ["property_id", "status", "check_in_date", "check_out_date"],
    )
    op.create_index("idx_res_guest", "reservations", ["primary_guest_id"])

    op.create_table(
        "reservation_rooms",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("reservation_id", PK, nullable=False),
        sa.Column("room_type_id", PK, nullable=False),
        sa.Column("room_id", PK, nullable=True),
        sa.Column("rate_plan_id", PK, nullable=False),
        sa.Column("check_in_date", sa.Date(), nullable=False),
        sa.Column("check_out_date", sa.Date(), nullable=False),
        sa.Column("adults", sa.Integer(), nullable=False),
        sa.Column("children", sa.Integer(), nullable=False),
        sa.Column("nightly_rate", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("extra_person_charge", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("discount_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["rate_plan_id"], ["rate_plans.id"], name="fk_rr_rp", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["reservation_id"], ["reservations.id"], name="fk_rr_res", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], name="fk_rr_room", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["room_type_id"], ["room_types.id"], name="fk_rr_rt", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_reservation_rooms"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_rr_res", "reservation_rooms", ["reservation_id"])
    op.create_index(
        "idx_rr_room_dates",
        "reservation_rooms",
        ["room_id", "status", "check_in_date", "check_out_date"],
    )

    op.create_table(
        "room_night_allocations",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("room_id", PK, nullable=False),
        sa.Column("reservation_room_id", PK, nullable=False),
        sa.Column("stay_date", sa.Date(), nullable=False),
        sa.Column("nightly_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_rna_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["reservation_room_id"], ["reservation_rooms.id"], name="fk_rna_rr", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], name="fk_rna_room", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name="pk_room_night_allocations"),
        sa.UniqueConstraint("room_id", "stay_date", name="uq_rna_room_date"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_rna_prop_date", "room_night_allocations", ["property_id", "stay_date"])
    op.create_index("idx_rna_rr", "room_night_allocations", ["reservation_room_id"])

    op.create_table(
        "reservation_guests",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("reservation_id", PK, nullable=False),
        sa.Column("reservation_room_id", PK, nullable=True),
        sa.Column("guest_id", PK, nullable=False),
        sa.Column("is_primary", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["guest_id"], ["guests.id"], name="fk_rg_guest", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["reservation_id"], ["reservations.id"], name="fk_rg_res", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["reservation_room_id"], ["reservation_rooms.id"], name="fk_rg_rr", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_reservation_guests"),
        sa.UniqueConstraint("reservation_id", "guest_id", name="uq_rg_res_guest"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_rg_guest", "reservation_guests", ["guest_id"])

    op.create_table(
        "checkin_records",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("reservation_id", PK, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("checked_in_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("checked_in_by", PK, nullable=False),
        sa.Column("id_verified", sa.Boolean(), nullable=False),
        sa.Column("security_deposit_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("early_checkin_fee", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("key_cards_issued", sa.Integer(), nullable=False),
        sa.Column("slip_number", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.String(length=500), nullable=True),
        sa.ForeignKeyConstraint(
            ["checked_in_by"], ["users.id"], name="fk_ci_user", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_ci_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["reservation_id"], ["reservations.id"], name="fk_ci_res", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_checkin_records"),
        sa.UniqueConstraint("property_id", "slip_number", name="uq_ci_slip"),
        sa.UniqueConstraint("reservation_id", name="uq_ci_res"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_ci_prop_time", "checkin_records", ["property_id", "checked_in_at"])

    op.create_table(
        "guest_folios",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("reservation_id", PK, nullable=False),
        sa.Column("guest_id", PK, nullable=False),
        sa.Column("folio_number", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("total_charges", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("total_taxes", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("total_discounts", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("total_payments", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("balance_due", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["guest_id"], ["guests.id"], name="fk_gf_guest", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_gf_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["reservation_id"], ["reservations.id"], name="fk_gf_res", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_guest_folios"),
        sa.UniqueConstraint("property_id", "folio_number", name="uq_gf_number"),
        sa.UniqueConstraint("reservation_id", name="uq_gf_res"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_gf_guest", "guest_folios", ["guest_id"])
    op.create_index("idx_gf_prop_status", "guest_folios", ["property_id", "status"])

    op.create_table(
        "checkout_records",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("reservation_id", PK, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("guest_folio_id", PK, nullable=False),
        sa.Column("checked_out_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("checked_out_by", PK, nullable=False),
        sa.Column("late_checkout_fee", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "outstanding_balance_at_checkout", sa.Numeric(precision=12, scale=2), nullable=False
        ),
        sa.Column("credit_exception_approved", sa.Boolean(), nullable=False),
        sa.Column("credit_approved_by", PK, nullable=True),
        sa.Column("credit_approval_reason", sa.String(length=500), nullable=True),
        sa.Column("final_invoice_id", PK, nullable=True),
        sa.ForeignKeyConstraint(
            ["checked_out_by"], ["users.id"], name="fk_co_user", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["credit_approved_by"], ["users.id"], name="fk_co_approver", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["guest_folio_id"], ["guest_folios.id"], name="fk_co_folio", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_co_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["reservation_id"], ["reservations.id"], name="fk_co_res", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_checkout_records"),
        sa.UniqueConstraint("reservation_id", name="uq_co_res"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_co_prop_time", "checkout_records", ["property_id", "checked_out_at"])

    op.create_table(
        "room_charges",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("reservation_id", PK, nullable=False),
        sa.Column("reservation_room_id", PK, nullable=True),
        sa.Column("charge_type", sa.String(length=32), nullable=False),
        sa.Column("charge_date", sa.Date(), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("tax_category_id", PK, nullable=False),
        sa.Column("tax_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("posted_by", PK, nullable=False),
        sa.Column("idempotency_key", sa.String(length=80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["posted_by"], ["users.id"], name="fk_rc_user", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_rc_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["reservation_id"], ["reservations.id"], name="fk_rc_res", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["reservation_room_id"], ["reservation_rooms.id"], name="fk_rc_rr", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["tax_category_id"], ["tax_categories.id"], name="fk_rc_taxcat", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_room_charges"),
        sa.UniqueConstraint("property_id", "idempotency_key", name="uq_rc_idem"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_rc_res_date", "room_charges", ["reservation_id", "charge_date"])

    op.create_table(
        "folio_transactions",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("guest_folio_id", PK, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("transaction_type", sa.String(length=32), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("source_id", PK, nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("base_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("tax_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("net_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("posted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("posted_by", PK, nullable=False),
        sa.Column("reversal_of_id", PK, nullable=True),
        sa.ForeignKeyConstraint(
            ["guest_folio_id"], ["guest_folios.id"], name="fk_ft_folio", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["posted_by"], ["users.id"], name="fk_ft_user", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_ft_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["reversal_of_id"], ["folio_transactions.id"], name="fk_ft_rev", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_folio_transactions"),
        sa.UniqueConstraint(
            "guest_folio_id", "source_type", "source_id", "transaction_type", name="uq_ft_source"
        ),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_ft_folio_time", "folio_transactions", ["guest_folio_id", "posted_at"])

    op.create_table(
        "housekeeping_tasks",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("room_id", PK, nullable=False),
        sa.Column("task_type", sa.String(length=24), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("assigned_to", PK, nullable=True),
        sa.Column("assigned_by", PK, nullable=True),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["assigned_by"], ["users.id"], name="fk_hk_assigner", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["assigned_to"], ["users.id"], name="fk_hk_assignee", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_hk_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], name="fk_hk_room", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name="pk_housekeeping_tasks"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_hk_prop_status", "housekeeping_tasks", ["property_id", "status", "priority"]
    )
    op.create_index("idx_hk_room", "housekeeping_tasks", ["room_id", "created_at"])
    op.create_index("idx_hk_staff", "housekeeping_tasks", ["assigned_to", "status"])

    op.create_table(
        "room_inspections",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("room_id", PK, nullable=False),
        sa.Column("housekeeping_task_id", PK, nullable=True),
        sa.Column("inspector_id", PK, nullable=False),
        sa.Column("result", sa.String(length=20), nullable=False),
        sa.Column("checklist_json", sa.JSON(), nullable=True),
        sa.Column("remarks", sa.String(length=500), nullable=True),
        sa.Column("inspected_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["housekeeping_task_id"],
            ["housekeeping_tasks.id"],
            name="fk_insp_task",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["inspector_id"], ["users.id"], name="fk_insp_user", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_insp_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["room_id"], ["rooms.id"], name="fk_insp_room", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_room_inspections"),
        sa.UniqueConstraint("housekeeping_task_id", name="uq_insp_task"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_insp_room_time", "room_inspections", ["room_id", "inspected_at"])

    op.create_table(
        "maintenance_requests",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("room_id", PK, nullable=True),
        sa.Column("location_label", sa.String(length=120), nullable=True),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("blocks_room_sale", sa.Boolean(), nullable=False),
        sa.Column("reported_by", PK, nullable=False),
        sa.Column("assigned_to", PK, nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["assigned_to"], ["users.id"], name="fk_mr_assignee", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_mr_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["reported_by"], ["users.id"], name="fk_mr_reporter", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], name="fk_mr_room", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_maintenance_requests"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_mr_prop_status", "maintenance_requests", ["property_id", "status", "priority"]
    )
    op.create_index("idx_mr_room", "maintenance_requests", ["room_id", "status"])


def downgrade() -> None:
    op.drop_table("maintenance_requests")
    op.drop_table("room_inspections")
    op.drop_table("housekeeping_tasks")
    op.drop_table("folio_transactions")
    op.drop_table("room_charges")
    op.drop_table("checkout_records")
    op.drop_table("guest_folios")
    op.drop_table("checkin_records")
    op.drop_table("reservation_guests")
    op.drop_table("room_night_allocations")
    op.drop_table("reservation_rooms")
    op.drop_table("reservations")
    op.drop_table("seasonal_rates")
    op.drop_table("rate_plans")
    op.drop_table("guest_documents")
    op.drop_table("guests")
    op.drop_table("room_images")
    op.drop_table("room_amenities")
    op.drop_table("rooms")
    op.drop_table("room_types")
    op.drop_table("amenities")
    op.drop_table("discounts")
    op.drop_table("tax_rates")
    op.drop_table("tax_categories")
