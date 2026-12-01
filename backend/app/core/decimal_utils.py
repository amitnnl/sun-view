"""Decimal arithmetic and GST rounding helpers — never use floats for money."""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Union

MONEY_QUANT = Decimal("0.01")
RATE_QUANT = Decimal("0.0001")
QTY_QUANT = Decimal("0.001")
ZERO = Decimal("0.00")
HUNDRED = Decimal("100")


def to_decimal(value: Union[Decimal, int, str]) -> Decimal:
    """Convert int/str/Decimal strictly without binary float conversion."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, str):
        try:
            return Decimal(value.strip())
        except InvalidOperation as exc:
            raise ValueError(f"Invalid decimal string: {value!r}") from exc
    raise TypeError(f"Unsupported type for financial Decimal conversion: {type(value).__name__}")


def round_money(amount: Decimal) -> Decimal:
    """Round monetary values to 2 decimal places using standard commercial HALF_UP."""
    return amount.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def round_qty(quantity: Decimal) -> Decimal:
    """Round inventory quantities to 3 decimal places."""
    return quantity.quantize(QTY_QUANT, rounding=ROUND_HALF_UP)


def calculate_percentage(base: Decimal, percent: Decimal) -> Decimal:
    """Compute (base * percent / 100) rounded to 2 decimal places."""
    if percent < ZERO:
        raise ValueError("Percentage cannot be negative")
    return round_money((base * percent) / HUNDRED)
