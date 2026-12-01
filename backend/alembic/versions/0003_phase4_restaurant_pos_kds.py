"""Phase 4 Restaurant, POS, and Kitchen Display System tables.

Revision ID: 0003_phase4_restaurant_pos_kds
Revises: 0002_phase3_hotel_pms
Create Date: 2026-11-30
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0003_phase4_restaurant_pos_kds"
down_revision: Union[str, None] = "0002_phase3_hotel_pms"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PK = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "restaurant_outlets",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("branch_id", PK, nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("outlet_type", sa.String(length=24), nullable=False),
        sa.Column("operating_hours_json", sa.JSON(), nullable=False),
        sa.Column("service_charge_percent", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("default_tax_category_id", PK, nullable=False),
        sa.Column("inventory_deduction_mode", sa.String(length=24), nullable=False),
        sa.Column("allow_negative_stock", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["branch_id"], ["branches.id"], name="fk_ro_branch", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["default_tax_category_id"],
            ["tax_categories.id"],
            name="fk_ro_taxcat",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_ro_prop", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_restaurant_outlets"),
        sa.UniqueConstraint("property_id", "code", name="uq_ro_prop_code"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_ro_branch", "restaurant_outlets", ["branch_id", "is_active"])

    op.create_table(
        "restaurant_areas",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("outlet_id", PK, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("floor_layout_json", sa.JSON(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["outlet_id"], ["restaurant_outlets.id"], name="fk_ra_outlet", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_restaurant_areas"),
        sa.UniqueConstraint("outlet_id", "name", name="uq_ra_outlet_name"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_ra_outlet", "restaurant_areas", ["outlet_id", "is_active"])

    op.create_table(
        "restaurant_tables",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("outlet_id", PK, nullable=False),
        sa.Column("area_id", PK, nullable=False),
        sa.Column("table_number", sa.String(length=20), nullable=False),
        sa.Column("seating_capacity", sa.Integer(), nullable=False),
        sa.Column("shape", sa.String(length=16), nullable=False),
        sa.Column("pos_x", sa.Integer(), nullable=False),
        sa.Column("pos_y", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("current_order_id", PK, nullable=True),
        sa.Column("assigned_waiter_id", PK, nullable=True),
        sa.Column("occupied_since", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["area_id"], ["restaurant_areas.id"], name="fk_rtbl_area", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["assigned_waiter_id"], ["users.id"], name="fk_rtbl_waiter", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["outlet_id"], ["restaurant_outlets.id"], name="fk_rtbl_outlet", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_restaurant_tables"),
        sa.UniqueConstraint("outlet_id", "table_number", name="uq_rtbl_outlet_num"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_rtbl_area_status", "restaurant_tables", ["area_id", "status"])

    op.create_table(
        "table_reservations",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("outlet_id", PK, nullable=False),
        sa.Column("table_id", PK, nullable=True),
        sa.Column("reservation_code", sa.String(length=32), nullable=False),
        sa.Column("customer_name", sa.String(length=150), nullable=False),
        sa.Column("customer_phone", sa.String(length=30), nullable=False),
        sa.Column("customer_email", sa.String(length=150), nullable=True),
        sa.Column("guest_id", PK, nullable=True),
        sa.Column("party_size", sa.Integer(), nullable=False),
        sa.Column("reservation_date", sa.Date(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("special_requests", sa.String(length=500), nullable=True),
        sa.Column("created_by", PK, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_tres_user", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["guest_id"], ["guests.id"], name="fk_tres_guest", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["outlet_id"], ["restaurant_outlets.id"], name="fk_tres_outlet", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["table_id"], ["restaurant_tables.id"], name="fk_tres_table", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_table_reservations"),
        sa.UniqueConstraint("outlet_id", "reservation_code", name="uq_tres_code"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_tres_overlap",
        "table_reservations",
        ["table_id", "reservation_date", "status", "start_time", "end_time"],
    )

    op.create_table(
        "table_waitlists",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("outlet_id", PK, nullable=False),
        sa.Column("customer_name", sa.String(length=150), nullable=False),
        sa.Column("customer_phone", sa.String(length=30), nullable=False),
        sa.Column("party_size", sa.Integer(), nullable=False),
        sa.Column("estimated_wait_minutes", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("table_id", PK, nullable=True),
        sa.Column("notes", sa.String(length=255), nullable=True),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("seated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["outlet_id"], ["restaurant_outlets.id"], name="fk_tw_outlet", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["table_id"], ["restaurant_tables.id"], name="fk_tw_table", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_table_waitlists"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_tw_outlet_status", "table_waitlists", ["outlet_id", "status", "joined_at"])

    op.create_table(
        "kitchen_stations",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("outlet_id", PK, nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("printer_identifier", sa.String(length=120), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["outlet_id"], ["restaurant_outlets.id"], name="fk_ks_outlet", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_kitchen_stations"),
        sa.UniqueConstraint("outlet_id", "code", name="uq_ks_outlet_code"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_ks_outlet", "kitchen_stations", ["outlet_id", "is_active"])

    op.create_table(
        "menu_categories",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("outlet_id", PK, nullable=False),
        sa.Column("parent_id", PK, nullable=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["outlet_id"], ["restaurant_outlets.id"], name="fk_mc_outlet", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["parent_id"], ["menu_categories.id"], name="fk_mc_parent", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_menu_categories"),
        sa.UniqueConstraint("outlet_id", "name", name="uq_mc_outlet_name"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_mc_outlet_sort", "menu_categories", ["outlet_id", "is_active", "sort_order"]
    )

    op.create_table(
        "menu_items",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("outlet_id", PK, nullable=False),
        sa.Column("category_id", PK, nullable=False),
        sa.Column("kitchen_station_id", PK, nullable=False),
        sa.Column("sku", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("image_file_id", PK, nullable=True),
        sa.Column("selling_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("cost_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("tax_category_id", PK, nullable=False),
        sa.Column("is_tax_inclusive", sa.Boolean(), nullable=False),
        sa.Column("dietary_type", sa.String(length=16), nullable=False),
        sa.Column("prep_time_minutes", sa.Integer(), nullable=False),
        sa.Column("is_available", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["category_id"], ["menu_categories.id"], name="fk_mi_cat", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["image_file_id"], ["files.id"], name="fk_mi_img", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["kitchen_station_id"],
            ["kitchen_stations.id"],
            name="fk_mi_station",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["outlet_id"], ["restaurant_outlets.id"], name="fk_mi_outlet", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["tax_category_id"], ["tax_categories.id"], name="fk_mi_taxcat", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_menu_items"),
        sa.UniqueConstraint("outlet_id", "sku", name="uq_mi_outlet_sku"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_mi_outlet_cat", "menu_items", ["outlet_id", "category_id", "is_available", "is_active"]
    )

    op.create_table(
        "menu_variants",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("menu_item_id", PK, nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("sku_suffix", sa.String(length=32), nullable=True),
        sa.Column("selling_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("cost_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        sa.Column("is_available", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["menu_item_id"], ["menu_items.id"], name="fk_mv_item", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_menu_variants"),
        sa.UniqueConstraint("menu_item_id", "name", name="uq_mv_item_name"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_mv_item", "menu_variants", ["menu_item_id"])

    op.create_table(
        "menu_addons",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("outlet_id", PK, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("addon_type", sa.String(length=20), nullable=False),
        sa.Column("price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("tax_category_id", PK, nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["outlet_id"], ["restaurant_outlets.id"], name="fk_ma_outlet", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["tax_category_id"], ["tax_categories.id"], name="fk_ma_taxcat", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_menu_addons"),
        sa.UniqueConstraint("outlet_id", "name", name="uq_ma_outlet_name"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_ma_outlet", "menu_addons", ["outlet_id", "is_active"])

    op.create_table(
        "menu_item_addons",
        sa.Column("menu_item_id", PK, nullable=False),
        sa.Column("menu_addon_id", PK, nullable=False),
        sa.Column("max_quantity", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["menu_addon_id"], ["menu_addons.id"], name="fk_mia_addon", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["menu_item_id"], ["menu_items.id"], name="fk_mia_item", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("menu_item_id", "menu_addon_id", name="pk_menu_item_addons"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_mia_addon", "menu_item_addons", ["menu_addon_id"])

    op.create_table(
        "orders",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("outlet_id", PK, nullable=False),
        sa.Column("order_number", sa.String(length=32), nullable=False),
        sa.Column("order_type", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("table_id", PK, nullable=True),
        sa.Column("reservation_id", PK, nullable=True),
        sa.Column("room_id", PK, nullable=True),
        sa.Column("guest_folio_id", PK, nullable=True),
        sa.Column("posted_to_folio_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("guest_id", PK, nullable=True),
        sa.Column("customer_name", sa.String(length=150), nullable=True),
        sa.Column("customer_phone", sa.String(length=30), nullable=True),
        sa.Column("pickup_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("guest_count", sa.Integer(), nullable=False),
        sa.Column("waiter_id", PK, nullable=True),
        sa.Column("subtotal", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("discount_id", PK, nullable=True),
        sa.Column("discount_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("service_charge_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("tax_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("round_off", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("grand_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("special_instructions", sa.String(length=500), nullable=True),
        sa.Column("cancellation_reason", sa.String(length=500), nullable=True),
        sa.Column("cancelled_by", PK, nullable=True),
        sa.Column("idempotency_key", sa.String(length=64), nullable=True),
        sa.Column("created_by", PK, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["cancelled_by"], ["users.id"], name="fk_ord_cancel", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_ord_user", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["discount_id"], ["discounts.id"], name="fk_ord_disc", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["guest_folio_id"], ["guest_folios.id"], name="fk_ord_folio", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["guest_id"], ["guests.id"], name="fk_ord_guest", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["outlet_id"], ["restaurant_outlets.id"], name="fk_ord_outlet", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_ord_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["reservation_id"], ["reservations.id"], name="fk_ord_res", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], name="fk_ord_room", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["table_id"], ["restaurant_tables.id"], name="fk_ord_table", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["waiter_id"], ["users.id"], name="fk_ord_waiter", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_orders"),
        sa.UniqueConstraint("outlet_id", "idempotency_key", name="uq_ord_idem"),
        sa.UniqueConstraint("outlet_id", "order_number", name="uq_ord_num"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_ord_folio", "orders", ["guest_folio_id"])
    op.create_index("idx_ord_outlet_status", "orders", ["outlet_id", "status", "created_at"])
    op.create_index("idx_ord_table", "orders", ["table_id", "status"])

    if op.get_bind().dialect.name != "sqlite":
        op.create_foreign_key(
            "fk_rtbl_current_order",
            "restaurant_tables",
            "orders",
            ["current_order_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.create_table(
        "order_items",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("order_id", PK, nullable=False),
        sa.Column("menu_item_id", PK, nullable=False),
        sa.Column("menu_variant_id", PK, nullable=True),
        sa.Column("kitchen_station_id", PK, nullable=False),
        sa.Column("item_name_snapshot", sa.String(length=150), nullable=False),
        sa.Column("variant_name_snapshot", sa.String(length=80), nullable=True),
        sa.Column("quantity", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("modifiers_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("discount_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("tax_category_id", PK, nullable=False),
        sa.Column("taxable_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("cgst_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("sgst_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("igst_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("cess_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("line_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("special_instructions", sa.String(length=255), nullable=True),
        sa.Column("kot_status", sa.String(length=24), nullable=False),
        sa.Column("inventory_deducted", sa.Boolean(), nullable=False),
        sa.Column("cancellation_reason", sa.String(length=255), nullable=True),
        sa.Column("cancelled_by", PK, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["cancelled_by"], ["users.id"], name="fk_oi_cancel", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["kitchen_station_id"],
            ["kitchen_stations.id"],
            name="fk_oi_station",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["menu_item_id"], ["menu_items.id"], name="fk_oi_mi", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["menu_variant_id"], ["menu_variants.id"], name="fk_oi_mv", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["order_id"], ["orders.id"], name="fk_oi_order", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["tax_category_id"], ["tax_categories.id"], name="fk_oi_taxcat", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_order_items"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_oi_order", "order_items", ["order_id", "kot_status"])

    op.create_table(
        "order_item_modifiers",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("order_item_id", PK, nullable=False),
        sa.Column("menu_addon_id", PK, nullable=False),
        sa.Column("name_snapshot", sa.String(length=100), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("total_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.ForeignKeyConstraint(
            ["menu_addon_id"], ["menu_addons.id"], name="fk_oim_addon", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["order_item_id"], ["order_items.id"], name="fk_oim_oi", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_order_item_modifiers"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_oim_oi", "order_item_modifiers", ["order_item_id"])

    op.create_table(
        "kitchen_tickets",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("outlet_id", PK, nullable=False),
        sa.Column("order_id", PK, nullable=False),
        sa.Column("kitchen_station_id", PK, nullable=False),
        sa.Column("ticket_number", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("table_label", sa.String(length=50), nullable=True),
        sa.Column("idempotency_key", sa.String(length=64), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("accepted_by", PK, nullable=True),
        sa.Column("preparing_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ready_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("served_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["accepted_by"], ["users.id"], name="fk_kt_acc", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["kitchen_station_id"],
            ["kitchen_stations.id"],
            name="fk_kt_station",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["order_id"], ["orders.id"], name="fk_kt_order", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["outlet_id"], ["restaurant_outlets.id"], name="fk_kt_outlet", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_kitchen_tickets"),
        sa.UniqueConstraint("outlet_id", "idempotency_key", name="uq_kt_idem"),
        sa.UniqueConstraint("outlet_id", "ticket_number", name="uq_kt_num"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_kt_kds_board",
        "kitchen_tickets",
        ["outlet_id", "kitchen_station_id", "status", "created_at"],
    )

    op.create_table(
        "kitchen_ticket_items",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("kitchen_ticket_id", PK, nullable=False),
        sa.Column("order_item_id", PK, nullable=False),
        sa.Column("quantity", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("prep_notes", sa.String(length=255), nullable=True),
        sa.Column("ready_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["kitchen_ticket_id"], ["kitchen_tickets.id"], name="fk_kti_kt", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["order_item_id"], ["order_items.id"], name="fk_kti_oi", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_kitchen_ticket_items"),
        sa.UniqueConstraint("kitchen_ticket_id", "order_item_id", name="uq_kti_ticket_item"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_kti_ticket", "kitchen_ticket_items", ["kitchen_ticket_id"])

    op.create_table(
        "order_status_history",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("order_id", PK, nullable=False),
        sa.Column("from_status", sa.String(length=32), nullable=True),
        sa.Column("to_status", sa.String(length=32), nullable=False),
        sa.Column("event_action", sa.String(length=64), nullable=False),
        sa.Column("notes", sa.String(length=500), nullable=True),
        sa.Column("changed_by", PK, nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["changed_by"], ["users.id"], name="fk_osh_user", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["order_id"], ["orders.id"], name="fk_osh_order", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_order_status_history"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_osh_order_time", "order_status_history", ["order_id", "changed_at"])

    op.create_table(
        "kot_print_logs",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("kitchen_ticket_id", PK, nullable=False),
        sa.Column("print_type", sa.String(length=20), nullable=False),
        sa.Column("printer_identifier", sa.String(length=120), nullable=True),
        sa.Column("printed_by", PK, nullable=False),
        sa.Column("printed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["kitchen_ticket_id"], ["kitchen_tickets.id"], name="fk_kpl_kt", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["printed_by"], ["users.id"], name="fk_kpl_user", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_kot_print_logs"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_kpl_kt", "kot_print_logs", ["kitchen_ticket_id", "printed_at"])


def downgrade() -> None:
    op.drop_table("kot_print_logs")
    op.drop_table("order_status_history")
    op.drop_table("kitchen_ticket_items")
    op.drop_table("kitchen_tickets")
    op.drop_table("order_item_modifiers")
    op.drop_table("order_items")
    if op.get_bind().dialect.name != "sqlite":
        op.drop_constraint("fk_rtbl_current_order", "restaurant_tables", type_="foreignkey")
    op.drop_table("orders")
    op.drop_table("menu_item_addons")
    op.drop_table("menu_addons")
    op.drop_table("menu_variants")
    op.drop_table("menu_items")
    op.drop_table("menu_categories")
    op.drop_table("kitchen_stations")
    op.drop_table("table_waitlists")
    op.drop_table("table_reservations")
    op.drop_table("restaurant_tables")
    op.drop_table("restaurant_areas")
    op.drop_table("restaurant_outlets")
