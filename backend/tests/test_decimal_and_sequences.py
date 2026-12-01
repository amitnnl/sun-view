"""Unit tests for Decimal financial helpers and atomic document sequences."""

from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import calculate_percentage, round_money, round_qty, to_decimal
from app.seeds.seed_rbac import SeedResult
from app.services.sequence_service import DocumentSequenceService


def test_decimal_conversions_reject_float() -> None:
    assert to_decimal("1250.555") == Decimal("1250.555")
    assert round_money(to_decimal("100.005")) == Decimal("100.01")
    assert round_qty(to_decimal("2.3456")) == Decimal("2.346")
    assert calculate_percentage(Decimal("1000.00"), Decimal("9.0000")) == Decimal("90.00")

    with pytest.raises(TypeError):
        to_decimal(12.34)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_document_sequence_increments_sequentially(
    seeded_db: tuple[AsyncSession, SeedResult],
) -> None:
    db, seed = seeded_db
    n1 = await DocumentSequenceService.next_number(
        db,
        property_id=seed.property_id,
        doc_type="INVOICE",
        fiscal_year="2026-27",
        default_prefix="INV/26-27/",
    )
    n2 = await DocumentSequenceService.next_number(
        db,
        property_id=seed.property_id,
        doc_type="INVOICE",
        fiscal_year="2026-27",
        default_prefix="INV/26-27/",
    )
    await db.commit()

    assert n1 == "INV/26-27/00001"
    assert n2 == "INV/26-27/00002"
