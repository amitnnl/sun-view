"""Phase 6 Inventory, Recipes, Stock Movements, Procurement, Transfers & Wastage.

Revision ID: 0005_phase6_inventory_procurement
Revises: 0004_phase5_finance_billing
Create Date: 2026-11-30
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0005_phase6_inventory_procurement"
down_revision: Union[str, None] = "0004_phase5_finance_billing"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PK = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "inventory_categories",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("organization_id", PK, nullable=False),
        sa.Column("parent_id", PK, nullable=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("category_type", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], name="fk_ic_org", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["parent_id"], ["inventory_categories.id"], name="fk_ic_parent", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_inventory_categories"),
        sa.UniqueConstraint("organization_id", "name", name="uq_ic_org_name"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_ic_org", "inventory_categories", ["organization_id", "category_type"])

    op.create_table(
        "inventory_items",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("organization_id", PK, nullable=False),
        sa.Column("category_id", PK, nullable=False),
        sa.Column("sku", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("unit_of_measure", sa.String(length=16), nullable=False),
        sa.Column("reorder_level", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("reorder_quantity", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("standard_cost", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("track_expiry", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["category_id"], ["inventory_categories.id"], name="fk_ii_cat", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], name="fk_ii_org", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_inventory_items"),
        sa.UniqueConstraint("organization_id", "sku", name="uq_ii_org_sku"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_ii_cat", "inventory_items", ["category_id", "is_active"])

    op.create_table(
        "stock_balances",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("branch_id", PK, nullable=False),
        sa.Column("inventory_item_id", PK, nullable=False),
        sa.Column("quantity_on_hand", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("reserved_quantity", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("average_unit_cost", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["branch_id"], ["branches.id"], name="fk_sb_branch", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["inventory_item_id"], ["inventory_items.id"], name="fk_sb_item", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_sb_prop", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_stock_balances"),
        sa.UniqueConstraint("branch_id", "inventory_item_id", name="uq_sb_branch_item"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_sb_prop", "stock_balances", ["property_id", "quantity_on_hand"])

    op.create_table(
        "inventory_batches",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("branch_id", PK, nullable=False),
        sa.Column("inventory_item_id", PK, nullable=False),
        sa.Column("batch_number", sa.String(length=64), nullable=False),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("received_quantity", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("remaining_quantity", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("unit_cost", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("grn_id", PK, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["branch_id"], ["branches.id"], name="fk_ib_branch", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["inventory_item_id"], ["inventory_items.id"], name="fk_ib_item", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_inventory_batches"),
        sa.UniqueConstraint(
            "branch_id", "inventory_item_id", "batch_number", name="uq_ib_branch_item_batch"
        ),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_ib_expiry", "inventory_batches", ["branch_id", "expiry_date", "remaining_quantity"]
    )

    op.create_table(
        "suppliers",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("organization_id", PK, nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("contact_person", sa.String(length=120), nullable=True),
        sa.Column("phone", sa.String(length=30), nullable=False),
        sa.Column("email", sa.String(length=150), nullable=True),
        sa.Column("gstin", sa.String(length=15), nullable=True),
        sa.Column("address", sa.String(length=255), nullable=True),
        sa.Column("payment_terms_days", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], name="fk_sup_org", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_suppliers"),
        sa.UniqueConstraint("organization_id", "code", name="uq_sup_org_code"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_sup_org_name", "suppliers", ["organization_id", "name", "is_active"])

    op.create_table(
        "purchase_orders",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("branch_id", PK, nullable=False),
        sa.Column("supplier_id", PK, nullable=False),
        sa.Column("po_number", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("order_date", sa.Date(), nullable=False),
        sa.Column("expected_delivery_date", sa.Date(), nullable=True),
        sa.Column("subtotal", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("tax_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("grand_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("notes", sa.String(length=500), nullable=True),
        sa.Column("approved_by", PK, nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", PK, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["approved_by"], ["users.id"], name="fk_po_app", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["branch_id"], ["branches.id"], name="fk_po_branch", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_po_user", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_po_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"], ["suppliers.id"], name="fk_po_sup", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_purchase_orders"),
        sa.UniqueConstraint("property_id", "po_number", name="uq_po_num"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_po_sup_status", "purchase_orders", ["supplier_id", "status", "order_date"])

    op.create_table(
        "purchase_order_items",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("purchase_order_id", PK, nullable=False),
        sa.Column("inventory_item_id", PK, nullable=False),
        sa.Column("ordered_quantity", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("received_quantity", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("tax_rate", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("line_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.ForeignKeyConstraint(
            ["inventory_item_id"], ["inventory_items.id"], name="fk_poi_item", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"], ["purchase_orders.id"], name="fk_poi_po", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_purchase_order_items"),
        sa.UniqueConstraint("purchase_order_id", "inventory_item_id", name="uq_poi_po_item"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_poi_item", "purchase_order_items", ["inventory_item_id"])

    op.create_table(
        "goods_received_notes",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("branch_id", PK, nullable=False),
        sa.Column("purchase_order_id", PK, nullable=True),
        sa.Column("supplier_id", PK, nullable=False),
        sa.Column("grn_number", sa.String(length=40), nullable=False),
        sa.Column("supplier_invoice_no", sa.String(length=64), nullable=True),
        sa.Column("received_date", sa.Date(), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("notes", sa.String(length=500), nullable=True),
        sa.Column("received_by", PK, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["branch_id"], ["branches.id"], name="fk_grn_branch", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_grn_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"], ["purchase_orders.id"], name="fk_grn_po", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["received_by"], ["users.id"], name="fk_grn_user", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"], ["suppliers.id"], name="fk_grn_sup", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_goods_received_notes"),
        sa.UniqueConstraint("property_id", "grn_number", name="uq_grn_num"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_grn_po", "goods_received_notes", ["purchase_order_id"])
    op.create_index("idx_grn_sup_date", "goods_received_notes", ["supplier_id", "received_date"])

    op.create_table(
        "goods_received_note_items",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("grn_id", PK, nullable=False),
        sa.Column("purchase_order_item_id", PK, nullable=True),
        sa.Column("inventory_item_id", PK, nullable=False),
        sa.Column("received_quantity", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("unit_cost", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("batch_number", sa.String(length=64), nullable=True),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("line_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.ForeignKeyConstraint(
            ["grn_id"], ["goods_received_notes.id"], name="fk_grni_grn", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["inventory_item_id"], ["inventory_items.id"], name="fk_grni_item", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_item_id"],
            ["purchase_order_items.id"],
            name="fk_grni_poi",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_goods_received_note_items"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_grni_grn", "goods_received_note_items", ["grn_id"])

    op.create_table(
        "vendor_payments",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("supplier_id", PK, nullable=False),
        sa.Column("purchase_order_id", PK, nullable=True),
        sa.Column("grn_id", PK, nullable=True),
        sa.Column("payment_number", sa.String(length=40), nullable=False),
        sa.Column("payment_date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("payment_method", sa.String(length=24), nullable=False),
        sa.Column("reference_no", sa.String(length=100), nullable=True),
        sa.Column("notes", sa.String(length=500), nullable=True),
        sa.Column("paid_by", PK, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["grn_id"], ["goods_received_notes.id"], name="fk_vp_grn", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["paid_by"], ["users.id"], name="fk_vp_user", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_vp_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"], ["purchase_orders.id"], name="fk_vp_po", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"], ["suppliers.id"], name="fk_vp_sup", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_vendor_payments"),
        sa.UniqueConstraint("property_id", "payment_number", name="uq_vp_num"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_vp_sup_date", "vendor_payments", ["supplier_id", "payment_date"])

    op.create_table(
        "recipes",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("outlet_id", PK, nullable=False),
        sa.Column("menu_item_id", PK, nullable=False),
        sa.Column("menu_variant_id", PK, nullable=True),
        sa.Column("yield_quantity", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["menu_item_id"], ["menu_items.id"], name="fk_rec_mi", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["menu_variant_id"], ["menu_variants.id"], name="fk_rec_mv", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["outlet_id"], ["restaurant_outlets.id"], name="fk_rec_outlet", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_recipes"),
        sa.UniqueConstraint("menu_item_id", "menu_variant_id", name="uq_rec_item_variant"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_rec_outlet", "recipes", ["outlet_id", "is_active"])

    op.create_table(
        "recipe_items",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("recipe_id", PK, nullable=False),
        sa.Column("inventory_item_id", PK, nullable=False),
        sa.Column("quantity", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("wastage_factor_percent", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.ForeignKeyConstraint(
            ["inventory_item_id"], ["inventory_items.id"], name="fk_reci_item", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["recipe_id"], ["recipes.id"], name="fk_reci_rec", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_recipe_items"),
        sa.UniqueConstraint("recipe_id", "inventory_item_id", name="uq_reci_rec_item"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_reci_item", "recipe_items", ["inventory_item_id"])

    op.create_table(
        "stock_movements",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("branch_id", PK, nullable=False),
        sa.Column("inventory_item_id", PK, nullable=False),
        sa.Column("batch_id", PK, nullable=True),
        sa.Column("movement_type", sa.String(length=28), nullable=False),
        sa.Column("reference_type", sa.String(length=50), nullable=False),
        sa.Column("reference_id", PK, nullable=False),
        sa.Column("quantity_change", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("balance_after", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("unit_cost", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("notes", sa.String(length=255), nullable=True),
        sa.Column("created_by", PK, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["batch_id"], ["inventory_batches.id"], name="fk_sm_batch", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["branch_id"], ["branches.id"], name="fk_sm_branch", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_sm_user", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["inventory_item_id"], ["inventory_items.id"], name="fk_sm_item", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_sm_prop", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_stock_movements"),
        sa.UniqueConstraint(
            "branch_id",
            "movement_type",
            "reference_type",
            "reference_id",
            "inventory_item_id",
            name="uq_sm_idempotent",
        ),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_sm_item_time", "stock_movements", ["branch_id", "inventory_item_id", "created_at"]
    )
    op.create_index("idx_sm_ref", "stock_movements", ["reference_type", "reference_id"])

    op.create_table(
        "inventory_adjustments",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("branch_id", PK, nullable=False),
        sa.Column("inventory_item_id", PK, nullable=False),
        sa.Column("batch_id", PK, nullable=True),
        sa.Column("adjustment_type", sa.String(length=24), nullable=False),
        sa.Column("quantity_delta", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("approved_by", PK, nullable=True),
        sa.Column("created_by", PK, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["approved_by"], ["users.id"], name="fk_ia_app", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"], ["inventory_batches.id"], name="fk_ia_batch", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["branch_id"], ["branches.id"], name="fk_ia_branch", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_ia_user", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["inventory_item_id"], ["inventory_items.id"], name="fk_ia_item", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_ia_prop", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_inventory_adjustments"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_ia_branch_time",
        "inventory_adjustments",
        ["branch_id", "adjustment_type", "created_at"],
    )

    op.create_table(
        "stock_transfers",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("organization_id", PK, nullable=False),
        sa.Column("from_branch_id", PK, nullable=False),
        sa.Column("to_branch_id", PK, nullable=False),
        sa.Column("transfer_number", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", PK, nullable=False),
        sa.Column("received_by", PK, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_st_user", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["from_branch_id"], ["branches.id"], name="fk_st_from", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], name="fk_st_org", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["received_by"], ["users.id"], name="fk_st_rec", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["to_branch_id"], ["branches.id"], name="fk_st_to", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_stock_transfers"),
        sa.UniqueConstraint("organization_id", "transfer_number", name="uq_st_num"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_st_branches", "stock_transfers", ["from_branch_id", "to_branch_id", "status"]
    )

    op.create_table(
        "stock_transfer_items",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("stock_transfer_id", PK, nullable=False),
        sa.Column("inventory_item_id", PK, nullable=False),
        sa.Column("quantity", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.ForeignKeyConstraint(
            ["inventory_item_id"], ["inventory_items.id"], name="fk_sti_item", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["stock_transfer_id"], ["stock_transfers.id"], name="fk_sti_st", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_stock_transfer_items"),
        sa.UniqueConstraint("stock_transfer_id", "inventory_item_id", name="uq_sti_st_item"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )


def downgrade() -> None:
    op.drop_table("stock_transfer_items")
    op.drop_table("stock_transfers")
    op.drop_table("inventory_adjustments")
    op.drop_table("stock_movements")
    op.drop_table("recipe_items")
    op.drop_table("recipes")
    op.drop_table("vendor_payments")
    op.drop_table("goods_received_note_items")
    op.drop_table("goods_received_notes")
    op.drop_table("purchase_order_items")
    op.drop_table("purchase_orders")
    op.drop_table("suppliers")
    op.drop_table("inventory_batches")
    op.drop_table("stock_balances")
    op.drop_table("inventory_items")
    op.drop_table("inventory_categories")
