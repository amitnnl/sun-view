"""Idempotent seed helpers for configurable GST Tax Categories & Rates."""

from datetime import date
from decimal import Decimal
from typing import Dict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.finance import TaxCategory, TaxRate


async def seed_default_taxes(db: AsyncSession, *, organization_id: int) -> Dict[str, TaxCategory]:
    """Seed India-focused configurable GST categories & tariff-slab rates."""
    defs = [
        (
            "HOTEL_ROOM",
            "Hotel Accommodation",
            "996311",
            [
                (
                    "GST 12% (Tariff <= 7500)",
                    Decimal("6.0000"),
                    Decimal("6.0000"),
                    Decimal("12.0000"),
                    Decimal("0.00"),
                    Decimal("7500.00"),
                ),
                (
                    "GST 18% (Tariff > 7500)",
                    Decimal("9.0000"),
                    Decimal("9.0000"),
                    Decimal("18.0000"),
                    Decimal("7500.01"),
                    None,
                ),
            ],
        ),
        (
            "RESTAURANT_FB",
            "Restaurant Food & Beverage",
            "996331",
            [
                (
                    "GST 5% (Non-AC/Standard)",
                    Decimal("2.5000"),
                    Decimal("2.5000"),
                    Decimal("5.0000"),
                    Decimal("0.00"),
                    None,
                ),
            ],
        ),
        (
            "HOTEL_SERVICES",
            "Laundry, Transport & Ancillary Services",
            "999712",
            [
                (
                    "GST 18% Services",
                    Decimal("9.0000"),
                    Decimal("9.0000"),
                    Decimal("18.0000"),
                    Decimal("0.00"),
                    None,
                ),
            ],
        ),
    ]

    result: Dict[str, TaxCategory] = {}
    for code, name, sac, slabs in defs:
        cat = (
            await db.execute(
                select(TaxCategory).where(
                    TaxCategory.organization_id == organization_id,
                    TaxCategory.code == code,
                )
            )
        ).scalar_one_or_none()
        if cat is None:
            cat = TaxCategory(
                organization_id=organization_id,
                code=code,
                name=name,
                sac_hsn_code=sac,
                is_active=True,
            )
            db.add(cat)
            await db.flush()

            for rate_name, cgst, sgst, igst, min_p, max_p in slabs:
                db.add(
                    TaxRate(
                        tax_category_id=cat.id,
                        name=rate_name,
                        cgst_rate=cgst,
                        sgst_rate=sgst,
                        igst_rate=igst,
                        cess_rate=Decimal("0.0000"),
                        min_unit_price=min_p,
                        max_unit_price=max_p,
                        effective_from=date(2024, 1, 1),
                        is_active=True,
                    )
                )
        result[code] = cat

    await db.flush()
    return result
