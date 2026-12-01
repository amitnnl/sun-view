"""Configurable Decimal GST calculation helper (CGST/SGST/IGST/Cess)."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO, calculate_percentage, round_money
from app.models.finance import TaxRate


@dataclass
class TaxBreakdown:
    taxable_amount: Decimal
    cgst_rate: Decimal
    sgst_rate: Decimal
    igst_rate: Decimal
    cess_rate: Decimal
    cgst_amount: Decimal
    sgst_amount: Decimal
    igst_amount: Decimal
    cess_amount: Decimal
    total_tax: Decimal


async def calculate_gst_for_amount(
    db: AsyncSession,
    *,
    tax_category_id: int,
    unit_price: Decimal,
    taxable_amount: Decimal,
    as_of_date: date,
    is_interstate: bool = False,
) -> TaxBreakdown:
    """Resolve active slab/date tax rate and compute Decimal GST split."""
    if taxable_amount <= ZERO:
        return TaxBreakdown(
            taxable_amount=ZERO,
            cgst_rate=ZERO,
            sgst_rate=ZERO,
            igst_rate=ZERO,
            cess_rate=ZERO,
            cgst_amount=ZERO,
            sgst_amount=ZERO,
            igst_amount=ZERO,
            cess_amount=ZERO,
            total_tax=ZERO,
        )

    stmt = (
        select(TaxRate)
        .where(
            TaxRate.tax_category_id == tax_category_id,
            TaxRate.is_active.is_(True),
            TaxRate.effective_from <= as_of_date,
            or_(TaxRate.effective_to.is_(None), TaxRate.effective_to >= as_of_date),
            TaxRate.min_unit_price <= unit_price,
            or_(TaxRate.max_unit_price.is_(None), TaxRate.max_unit_price >= unit_price),
        )
        .order_by(TaxRate.effective_from.desc(), TaxRate.min_unit_price.desc())
        .limit(1)
    )
    rate = (await db.execute(stmt)).scalar_one_or_none()
    if rate is None:
        return TaxBreakdown(
            taxable_amount=round_money(taxable_amount),
            cgst_rate=ZERO,
            sgst_rate=ZERO,
            igst_rate=ZERO,
            cess_rate=ZERO,
            cgst_amount=ZERO,
            sgst_amount=ZERO,
            igst_amount=ZERO,
            cess_amount=ZERO,
            total_tax=ZERO,
        )

    cess = calculate_percentage(taxable_amount, rate.cess_rate)
    if is_interstate:
        igst = calculate_percentage(taxable_amount, rate.igst_rate)
        return TaxBreakdown(
            taxable_amount=round_money(taxable_amount),
            cgst_rate=ZERO,
            sgst_rate=ZERO,
            igst_rate=rate.igst_rate,
            cess_rate=rate.cess_rate,
            cgst_amount=ZERO,
            sgst_amount=ZERO,
            igst_amount=igst,
            cess_amount=cess,
            total_tax=round_money(igst + cess),
        )

    cgst = calculate_percentage(taxable_amount, rate.cgst_rate)
    sgst = calculate_percentage(taxable_amount, rate.sgst_rate)
    return TaxBreakdown(
        taxable_amount=round_money(taxable_amount),
        cgst_rate=rate.cgst_rate,
        sgst_rate=rate.sgst_rate,
        igst_rate=ZERO,
        cess_rate=rate.cess_rate,
        cgst_amount=cgst,
        sgst_amount=sgst,
        igst_amount=ZERO,
        cess_amount=cess,
        total_tax=round_money(cgst + sgst + cess),
    )
