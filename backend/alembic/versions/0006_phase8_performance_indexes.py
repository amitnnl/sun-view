"""Phase 8 Composite Performance Indexes for BI, Front Desk & POS queries.

Revision ID: 0006_phase8_performance_indexes
Revises: 0005_phase6_inventory_procurement
Create Date: 2026-11-30
"""

from typing import Sequence, Union

from alembic import op

revision: str = "0006_phase8_performance_indexes"
down_revision: Union[str, None] = "0005_phase6_inventory_procurement"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "idx_res_prop_dates_status",
        "reservations",
        ["property_id", "check_in_date", "check_out_date", "status"],
    )
    op.create_index(
        "idx_gf_prop_status_res",
        "guest_folios",
        ["property_id", "status", "reservation_id"],
    )
    op.create_index(
        "idx_ord_prop_status_created",
        "orders",
        ["property_id", "status", "created_at"],
    )
    op.create_index(
        "idx_inv_prop_status_issued",
        "invoices",
        ["property_id", "status", "issued_at"],
    )


def downgrade() -> None:
    op.drop_index("idx_inv_prop_status_issued", table_name="invoices")
    op.drop_index("idx_ord_prop_status_created", table_name="orders")
    op.drop_index("idx_gf_prop_status_res", table_name="guest_folios")
    op.drop_index("idx_res_prop_dates_status", table_name="reservations")
