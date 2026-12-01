"""Phase 5 Finance, Unified GST Billing, Payments, Refunds, Expenses, Cash Registers.

Revision ID: 0004_phase5_finance_billing
Revises: 0003_phase4_restaurant_pos_kds
Create Date: 2026-11-30
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0004_phase5_finance_billing"
down_revision: Union[str, None] = "0003_phase4_restaurant_pos_kds"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PK = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "invoices",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("branch_id", PK, nullable=False),
        sa.Column("outlet_id", PK, nullable=True),
        sa.Column("invoice_number", sa.String(length=40), nullable=False),
        sa.Column("invoice_type", sa.String(length=24), nullable=False),
        sa.Column("guest_folio_id", PK, nullable=True),
        sa.Column("order_id", PK, nullable=True),
        sa.Column("guest_id", PK, nullable=True),
        sa.Column("split_group_id", sa.CHAR(length=36), nullable=True),
        sa.Column("customer_name", sa.String(length=150), nullable=False),
        sa.Column("customer_phone", sa.String(length=30), nullable=True),
        sa.Column("customer_email", sa.String(length=150), nullable=True),
        sa.Column("customer_address", sa.String(length=300), nullable=True),
        sa.Column("customer_gstin", sa.String(length=15), nullable=True),
        sa.Column("place_of_supply_state_code", sa.String(length=5), nullable=False),
        sa.Column("is_interstate", sa.Boolean(), nullable=False),
        sa.Column("taxable_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("discount_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("service_charge_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("cgst_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("sgst_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("igst_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("cess_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("round_off", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("grand_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("paid_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("balance_due", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("payment_status", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("void_reason", sa.String(length=500), nullable=True),
        sa.Column("voided_by", PK, nullable=True),
        sa.Column("pdf_file_id", PK, nullable=True),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("issued_by", PK, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["branch_id"], ["branches.id"], name="fk_inv_branch", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["guest_folio_id"], ["guest_folios.id"], name="fk_inv_folio", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["guest_id"], ["guests.id"], name="fk_inv_guest", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["issued_by"], ["users.id"], name="fk_inv_issued_by", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["order_id"], ["orders.id"], name="fk_inv_order", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["outlet_id"], ["restaurant_outlets.id"], name="fk_inv_outlet", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["pdf_file_id"], ["files.id"], name="fk_inv_pdf", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_inv_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["voided_by"], ["users.id"], name="fk_inv_void_user", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_invoices"),
        sa.UniqueConstraint("property_id", "invoice_number", name="uq_inv_prop_num"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_inv_folio", "invoices", ["guest_folio_id"])
    op.create_index("idx_inv_order", "invoices", ["order_id"])
    op.create_index("idx_inv_prop_date", "invoices", ["property_id", "issued_at", "payment_status"])

    if op.get_bind().dialect.name != "sqlite":
        op.create_foreign_key(
            "fk_co_invoice",
            "checkout_records",
            "invoices",
            ["final_invoice_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.create_table(
        "invoice_items",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("invoice_id", PK, nullable=False),
        sa.Column("source_type", sa.String(length=24), nullable=False),
        sa.Column("source_id", PK, nullable=True),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("sac_hsn_code", sa.String(length=16), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("discount_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("taxable_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("cgst_rate", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("cgst_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("sgst_rate", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("sgst_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("igst_rate", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("igst_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("cess_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("line_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.ForeignKeyConstraint(
            ["invoice_id"], ["invoices.id"], name="fk_ii_inv", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_invoice_items"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_ii_inv", "invoice_items", ["invoice_id"])

    op.create_table(
        "payments",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("branch_id", PK, nullable=False),
        sa.Column("payment_number", sa.String(length=40), nullable=False),
        sa.Column("guest_id", PK, nullable=True),
        sa.Column("reservation_id", PK, nullable=True),
        sa.Column("guest_folio_id", PK, nullable=True),
        sa.Column("payment_method", sa.String(length=24), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("refunded_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("currency", sa.CHAR(length=3), nullable=False),
        sa.Column("gateway_name", sa.String(length=64), nullable=True),
        sa.Column("external_reference", sa.String(length=120), nullable=True),
        sa.Column("card_last4", sa.CHAR(length=4), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("idempotency_key", sa.String(length=64), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("received_by", PK, nullable=False),
        sa.Column("notes", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["branch_id"], ["branches.id"], name="fk_pay_branch", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["guest_folio_id"], ["guest_folios.id"], name="fk_pay_folio", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["guest_id"], ["guests.id"], name="fk_pay_guest", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_pay_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["received_by"], ["users.id"], name="fk_pay_user", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["reservation_id"], ["reservations.id"], name="fk_pay_res", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_payments"),
        sa.UniqueConstraint("property_id", "idempotency_key", name="uq_pay_idem"),
        sa.UniqueConstraint("property_id", "payment_number", name="uq_pay_num"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_pay_folio", "payments", ["guest_folio_id"])
    op.create_index(
        "idx_pay_prop_date", "payments", ["property_id", "received_at", "payment_method"]
    )

    op.create_table(
        "payment_allocations",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("payment_id", PK, nullable=False),
        sa.Column("invoice_id", PK, nullable=False),
        sa.Column("allocated_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("allocated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("allocated_by", PK, nullable=False),
        sa.ForeignKeyConstraint(
            ["allocated_by"], ["users.id"], name="fk_pa_user", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["invoice_id"], ["invoices.id"], name="fk_pa_inv", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["payment_id"], ["payments.id"], name="fk_pa_pay", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_payment_allocations"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_pa_inv", "payment_allocations", ["invoice_id"])
    op.create_index("idx_pa_pay", "payment_allocations", ["payment_id"])

    op.create_table(
        "refunds",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("payment_id", PK, nullable=False),
        sa.Column("invoice_id", PK, nullable=True),
        sa.Column("refund_number", sa.String(length=40), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("refund_method", sa.String(length=24), nullable=False),
        sa.Column("external_reference", sa.String(length=120), nullable=True),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("idempotency_key", sa.String(length=64), nullable=False),
        sa.Column("approved_by", PK, nullable=False),
        sa.Column("processed_by", PK, nullable=False),
        sa.Column("refunded_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["approved_by"], ["users.id"], name="fk_ref_app", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["invoice_id"], ["invoices.id"], name="fk_ref_inv", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["payment_id"], ["payments.id"], name="fk_ref_pay", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["processed_by"], ["users.id"], name="fk_ref_proc", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_ref_prop", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_refunds"),
        sa.UniqueConstraint("property_id", "idempotency_key", name="uq_ref_idem"),
        sa.UniqueConstraint("property_id", "refund_number", name="uq_ref_num"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_ref_pay", "refunds", ["payment_id"])
    op.create_index("idx_ref_prop_date", "refunds", ["property_id", "refunded_at"])

    op.create_table(
        "expenses",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("branch_id", PK, nullable=False),
        sa.Column("outlet_id", PK, nullable=True),
        sa.Column("expense_number", sa.String(length=40), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=False),
        sa.Column("vendor_name", sa.String(length=150), nullable=True),
        sa.Column("expense_date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("tax_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("payment_method", sa.String(length=24), nullable=False),
        sa.Column("reference_no", sa.String(length=100), nullable=True),
        sa.Column("receipt_file_id", PK, nullable=True),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("approved_by", PK, nullable=True),
        sa.Column("created_by", PK, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["approved_by"], ["users.id"], name="fk_exp_app", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["branch_id"], ["branches.id"], name="fk_exp_branch", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_exp_user", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["outlet_id"], ["restaurant_outlets.id"], name="fk_exp_outlet", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_exp_prop", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["receipt_file_id"], ["files.id"], name="fk_exp_file", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_expenses"),
        sa.UniqueConstraint("property_id", "expense_number", name="uq_exp_num"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_exp_prop_date", "expenses", ["property_id", "expense_date", "category"])

    op.create_table(
        "cash_registers",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("property_id", PK, nullable=False),
        sa.Column("branch_id", PK, nullable=False),
        sa.Column("outlet_id", PK, nullable=True),
        sa.Column("register_name", sa.String(length=100), nullable=False),
        sa.Column("opened_by", PK, nullable=False),
        sa.Column("closed_by", PK, nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("opening_balance", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("expected_closing_balance", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("actual_closing_balance", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("variance_amount", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.String(length=500), nullable=True),
        sa.ForeignKeyConstraint(
            ["branch_id"], ["branches.id"], name="fk_cr_branch", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["closed_by"], ["users.id"], name="fk_cr_close", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["opened_by"], ["users.id"], name="fk_cr_open", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["outlet_id"], ["restaurant_outlets.id"], name="fk_cr_outlet", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], name="fk_cr_prop", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_cash_registers"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index("idx_cr_status", "cash_registers", ["property_id", "branch_id", "status"])

    op.create_table(
        "cash_register_transactions",
        sa.Column("id", PK, autoincrement=True, nullable=False),
        sa.Column("cash_register_id", PK, nullable=False),
        sa.Column("transaction_type", sa.String(length=24), nullable=False),
        sa.Column("payment_id", PK, nullable=True),
        sa.Column("refund_id", PK, nullable=True),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("created_by", PK, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["cash_register_id"], ["cash_registers.id"], name="fk_crt_reg", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_crt_user", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["payment_id"], ["payments.id"], name="fk_crt_pay", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["refund_id"], ["refunds.id"], name="fk_crt_ref", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_cash_register_transactions"),
        mysql_charset="utf8mb4",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_crt_reg_time", "cash_register_transactions", ["cash_register_id", "created_at"]
    )


def downgrade() -> None:
    op.drop_table("cash_register_transactions")
    op.drop_table("cash_registers")
    op.drop_table("expenses")
    op.drop_table("refunds")
    op.drop_table("payment_allocations")
    op.drop_table("payments")
    op.drop_table("invoice_items")
    if op.get_bind().dialect.name != "sqlite":
        op.drop_constraint("fk_co_invoice", "checkout_records", type_="foreignkey")
    op.drop_table("invoices")
