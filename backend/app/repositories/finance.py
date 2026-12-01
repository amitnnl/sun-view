"""Repositories for Invoices, Payments, Refunds, Expenses, Cash Registers, and Taxes."""

from typing import Optional, Sequence, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.finance import (
    CashRegister,
    Discount,
    Expense,
    Invoice,
    Payment,
    Refund,
    TaxCategory,
)
from app.repositories.base import BaseRepository
from app.schemas.common import PaginationMeta


class InvoiceRepository(BaseRepository[Invoice]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, Invoice)

    async def get_detail(self, invoice_id: int, *, lock: bool = False) -> Optional[Invoice]:
        stmt = (
            select(Invoice)
            .options(selectinload(Invoice.items), selectinload(Invoice.allocations))
            .where(Invoice.id == invoice_id)
        )
        if lock:
            stmt = stmt.with_for_update()
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def list_invoices(
        self,
        *,
        property_id: int,
        payment_status: Optional[str] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[Sequence[Invoice], PaginationMeta]:
        stmt = (
            select(Invoice)
            .options(selectinload(Invoice.items))
            .where(Invoice.property_id == property_id)
            .order_by(Invoice.issued_at.desc(), Invoice.id.desc())
        )
        if payment_status:
            stmt = stmt.where(Invoice.payment_status == payment_status)
        return await self.paginate(stmt, page=page, page_size=page_size)


class PaymentRepository(BaseRepository[Payment]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, Payment)

    async def get_detail(self, payment_id: int, *, lock: bool = False) -> Optional[Payment]:
        stmt = (
            select(Payment)
            .options(selectinload(Payment.allocations))
            .where(Payment.id == payment_id)
        )
        if lock:
            stmt = stmt.with_for_update()
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def list_payments(
        self,
        *,
        property_id: int,
        payment_method: Optional[str] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[Sequence[Payment], PaginationMeta]:
        stmt = (
            select(Payment)
            .options(selectinload(Payment.allocations))
            .where(Payment.property_id == property_id)
            .order_by(Payment.received_at.desc(), Payment.id.desc())
        )
        if payment_method:
            stmt = stmt.where(Payment.payment_method == payment_method)
        return await self.paginate(stmt, page=page, page_size=page_size)


async def list_tax_categories(db: AsyncSession, organization_id: int) -> Sequence[TaxCategory]:
    stmt = (
        select(TaxCategory)
        .options(selectinload(TaxCategory.tax_rates))
        .where(TaxCategory.organization_id == organization_id)
        .order_by(TaxCategory.id.asc())
    )
    return (await db.execute(stmt)).scalars().unique().all()


async def list_discounts(db: AsyncSession, organization_id: int) -> Sequence[Discount]:
    stmt = (
        select(Discount)
        .where(Discount.organization_id == organization_id)
        .order_by(Discount.id.desc())
    )
    return (await db.execute(stmt)).scalars().all()


async def list_refunds(db: AsyncSession, property_id: int) -> Sequence[Refund]:
    stmt = (
        select(Refund)
        .where(Refund.property_id == property_id)
        .order_by(Refund.refunded_at.desc(), Refund.id.desc())
    )
    return (await db.execute(stmt)).scalars().all()


async def list_expenses(db: AsyncSession, property_id: int) -> Sequence[Expense]:
    stmt = (
        select(Expense)
        .where(Expense.property_id == property_id)
        .order_by(Expense.expense_date.desc(), Expense.id.desc())
    )
    return (await db.execute(stmt)).scalars().all()


async def list_cash_registers(db: AsyncSession, property_id: int) -> Sequence[CashRegister]:
    stmt = (
        select(CashRegister)
        .where(CashRegister.property_id == property_id)
        .order_by(CashRegister.opened_at.desc())
    )
    return (await db.execute(stmt)).scalars().all()
