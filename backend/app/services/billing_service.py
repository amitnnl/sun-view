"""Unified Billing, GST Invoice Generation, Split Billing, Payments, Refunds & Cash Registers."""

import uuid
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import HUNDRED, ZERO, round_money
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.security import utc_now
from app.models.auth import Property
from app.models.finance import (
    CashRegister,
    CashRegisterTransaction,
    Discount,
    Expense,
    Invoice,
    InvoiceItem,
    Payment,
    PaymentAllocation,
    Refund,
    TaxCategory,
    TaxRate,
)
from app.models.hotel import CheckoutRecord, FolioTransaction, Guest, RoomCharge
from app.models.pos import Order, OrderItem
from app.repositories.finance import (
    InvoiceRepository,
    PaymentRepository,
    list_cash_registers,
    list_discounts,
    list_expenses,
    list_refunds,
    list_tax_categories,
)
from app.repositories.hotel import FolioRepository
from app.repositories.restaurant import OrderRepository, TableRepository
from app.schemas.common import PaginationMeta
from app.schemas.finance import (
    CashRegisterCloseRequest,
    CashRegisterOpenRequest,
    CashRegisterRead,
    DiscountCreate,
    DiscountRead,
    ExpenseCreate,
    ExpenseRead,
    InvoiceGenerateRequest,
    InvoiceRead,
    InvoiceVoidRequest,
    PaymentCreate,
    PaymentRead,
    RefundCreate,
    RefundRead,
    TaxCategoryCreate,
    TaxCategoryRead,
    TaxRateCreate,
    TaxRateRead,
)
from app.services.audit_service import AuditService
from app.services.export_helper import generate_gst_invoice_pdf
from app.services.hotel_booking_service import FrontDeskService
from app.services.sequence_service import DocumentSequenceService
from app.services.tax_helper import calculate_gst_for_amount


def _split_amount_exactly(total: Decimal, count: int) -> List[Decimal]:
    """Split a monetary Decimal into `count` parts summing exactly to `total`."""
    if count <= 1:
        return [round_money(total)]
    share = round_money(total / Decimal(count))
    parts = [share for _ in range(count - 1)]
    last = round_money(total - sum(parts, ZERO))
    parts.append(last)
    return parts


class TaxAndDiscountService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_tax_categories(self, organization_id: int) -> List[TaxCategoryRead]:
        cats = await list_tax_categories(self.db, organization_id)
        return [TaxCategoryRead.model_validate(c) for c in cats]

    async def create_tax_category(
        self, *, organization_id: int, payload: TaxCategoryCreate
    ) -> TaxCategoryRead:
        cat = TaxCategory(
            organization_id=organization_id,
            code=payload.code.strip().upper(),
            name=payload.name.strip(),
            sac_hsn_code=payload.sac_hsn_code.strip(),
            description=payload.description,
        )
        self.db.add(cat)
        await self.db.commit()
        cats = await list_tax_categories(self.db, organization_id)
        created = next(c for c in cats if c.id == cat.id)
        return TaxCategoryRead.model_validate(created)

    async def create_tax_rate(self, payload: TaxRateCreate) -> TaxRateRead:
        rate = TaxRate(
            tax_category_id=payload.tax_category_id,
            name=payload.name.strip(),
            cgst_rate=payload.cgst_rate,
            sgst_rate=payload.sgst_rate,
            igst_rate=payload.igst_rate,
            cess_rate=payload.cess_rate,
            min_unit_price=payload.min_unit_price,
            max_unit_price=payload.max_unit_price,
            effective_from=payload.effective_from,
            effective_to=payload.effective_to,
        )
        self.db.add(rate)
        await self.db.commit()
        await self.db.refresh(rate)
        return TaxRateRead.model_validate(rate)

    async def list_discounts(self, organization_id: int) -> List[DiscountRead]:
        rows = await list_discounts(self.db, organization_id)
        return [DiscountRead.model_validate(d) for d in rows]

    async def create_discount(
        self, *, organization_id: int, payload: DiscountCreate
    ) -> DiscountRead:
        if payload.discount_type == "PERCENTAGE" and payload.value > HUNDRED:
            raise ValidationDomainError("Percentage discount cannot exceed 100%.")
        disc = Discount(
            organization_id=organization_id,
            property_id=payload.property_id,
            code=payload.code.strip().upper() if payload.code else None,
            name=payload.name.strip(),
            applies_to=payload.applies_to,
            discount_type=payload.discount_type,
            value=payload.value,
            max_discount_cap=payload.max_discount_cap,
            min_order_amount=payload.min_order_amount,
            requires_approval=payload.requires_approval,
        )
        self.db.add(disc)
        await self.db.commit()
        await self.db.refresh(disc)
        return DiscountRead.model_validate(disc)


class InvoiceService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.invoices = InvoiceRepository(db)
        self.folios = FolioRepository(db)
        self.orders = OrderRepository(db)

    async def list_invoices(
        self,
        *,
        property_id: int,
        payment_status: Optional[str] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[List[InvoiceRead], PaginationMeta]:
        items, meta = await self.invoices.list_invoices(
            property_id=property_id,
            payment_status=payment_status,
            page=page,
            page_size=page_size,
        )
        return [InvoiceRead.model_validate(i) for i in items], meta

    async def get_invoice(self, invoice_id: int) -> InvoiceRead:
        inv = await self.invoices.get_detail(invoice_id)
        if inv is None:
            raise NotFoundError("Invoice not found.", code="INVOICE_NOT_FOUND")
        return InvoiceRead.model_validate(inv)

    async def get_invoice_pdf(self, invoice_id: int) -> Tuple[str, bytes]:
        inv = await self.invoices.get_detail(invoice_id)
        if inv is None:
            raise NotFoundError("Invoice not found.", code="INVOICE_NOT_FOUND")
        prop = (
            await self.db.execute(select(Property).where(Property.id == inv.property_id))
        ).scalar_one()
        pdf_bytes = generate_gst_invoice_pdf(inv, prop)
        return inv.invoice_number, pdf_bytes

    async def _tax_cat_sac(self, tax_category_id: int) -> str:
        cat = (
            await self.db.execute(select(TaxCategory).where(TaxCategory.id == tax_category_id))
        ).scalar_one_or_none()
        return cat.sac_hsn_code if cat else "9963"

    async def generate_invoices(
        self, *, payload: InvoiceGenerateRequest, actor_id: int, organization_id: int
    ) -> List[InvoiceRead]:
        prop = (
            await self.db.execute(select(Property).where(Property.id == payload.property_id))
        ).scalar_one_or_none()
        if prop is None:
            raise NotFoundError("Property not found.")

        place_code = payload.place_of_supply_state_code or prop.state_code
        is_interstate = place_code != prop.state_code

        if payload.guest_folio_id is not None:
            inv = await self._generate_from_folio(
                payload=payload,
                prop=prop,
                place_code=place_code,
                is_interstate=is_interstate,
                actor_id=actor_id,
            )
            await self.db.commit()
            return [await self.get_invoice(inv.id)]

        assert payload.order_id is not None
        invs = await self._generate_from_order(
            payload=payload,
            prop=prop,
            place_code=place_code,
            is_interstate=is_interstate,
            actor_id=actor_id,
        )
        await AuditService.record(
            self.db,
            organization_id=organization_id,
            property_id=payload.property_id,
            user_id=actor_id,
            action="INVOICES_ISSUED",
            entity_type="order",
            entity_id=str(payload.order_id),
            after_state={"invoice_numbers": [i.invoice_number for i in invs]},
        )
        await self.db.commit()
        return [await self.get_invoice(i.id) for i in invs]

    async def _generate_from_folio(
        self,
        *,
        payload: InvoiceGenerateRequest,
        prop: Property,
        place_code: str,
        is_interstate: bool,
        actor_id: int,
    ) -> Invoice:
        folio = await self.folios.get_detail(payload.guest_folio_id or 0, lock=True)
        if folio is None:
            raise NotFoundError("Guest folio not found.", code="FOLIO_NOT_FOUND")

        guest = (
            await self.db.execute(select(Guest).where(Guest.id == folio.guest_id))
        ).scalar_one()

        existing_inv = (
            await self.db.execute(
                select(Invoice).where(
                    Invoice.guest_folio_id == folio.id, Invoice.status == "ISSUED"
                )
            )
        ).scalar_one_or_none()
        if existing_inv is not None:
            return existing_inv

        charges = (
            (
                await self.db.execute(
                    select(RoomCharge).where(RoomCharge.reservation_id == folio.reservation_id)
                )
            )
            .scalars()
            .all()
        )
        rs_orders = (
            (
                await self.db.execute(
                    select(Order).where(
                        Order.guest_folio_id == folio.id,
                        Order.status.in_(["BILLED", "SETTLED"]),
                    )
                )
            )
            .scalars()
            .all()
        )

        inv_num = await DocumentSequenceService.next_number(
            self.db,
            property_id=prop.id,
            doc_type="INVOICE",
            fiscal_year="2026-27",
            default_prefix="INV/26-27/",
            padding=5,
        )
        inv = Invoice(
            property_id=prop.id,
            branch_id=payload.branch_id,
            invoice_number=inv_num,
            invoice_type="HOTEL_FOLIO",
            guest_folio_id=folio.id,
            guest_id=guest.id,
            customer_name=payload.customer_name or guest.full_name,
            customer_phone=payload.customer_phone or guest.mobile_number,
            customer_email=payload.customer_email or guest.email,
            customer_address=payload.customer_address or guest.address,
            customer_gstin=payload.customer_gstin or guest.gstin,
            place_of_supply_state_code=place_code,
            is_interstate=is_interstate,
            taxable_amount=ZERO,
            grand_total=ZERO,
            paid_amount=folio.total_payments,
            balance_due=ZERO,
            issued_by=actor_id,
        )
        self.db.add(inv)
        await self.db.flush()

        taxable_sum = ZERO
        cgst_sum = ZERO
        sgst_sum = ZERO
        igst_sum = ZERO
        cess_sum = ZERO

        for rc in charges:
            base = round_money(rc.quantity * rc.unit_price)
            gst = await calculate_gst_for_amount(
                self.db,
                tax_category_id=rc.tax_category_id,
                unit_price=rc.unit_price,
                taxable_amount=base,
                as_of_date=rc.charge_date,
                is_interstate=is_interstate,
            )
            sac = await self._tax_cat_sac(rc.tax_category_id)
            line_total = round_money(base + gst.total_tax)
            self.db.add(
                InvoiceItem(
                    invoice_id=inv.id,
                    source_type="ROOM_CHARGE",
                    source_id=rc.id,
                    description=rc.description,
                    sac_hsn_code=sac,
                    quantity=rc.quantity,
                    unit_price=rc.unit_price,
                    taxable_amount=base,
                    cgst_rate=gst.cgst_rate,
                    cgst_amount=gst.cgst_amount,
                    sgst_rate=gst.sgst_rate,
                    sgst_amount=gst.sgst_amount,
                    igst_rate=gst.igst_rate,
                    igst_amount=gst.igst_amount,
                    cess_amount=gst.cess_amount,
                    line_total=line_total,
                )
            )
            taxable_sum = round_money(taxable_sum + base)
            cgst_sum = round_money(cgst_sum + gst.cgst_amount)
            sgst_sum = round_money(sgst_sum + gst.sgst_amount)
            igst_sum = round_money(igst_sum + gst.igst_amount)
            cess_sum = round_money(cess_sum + gst.cess_amount)

        for rso in rs_orders:
            rs_items = (
                (await self.db.execute(select(OrderItem).where(OrderItem.order_id == rso.id)))
                .scalars()
                .all()
            )
            for oi in rs_items:
                if oi.kot_status == "CANCELLED":
                    continue
                gst = await calculate_gst_for_amount(
                    self.db,
                    tax_category_id=oi.tax_category_id,
                    unit_price=oi.unit_price,
                    taxable_amount=oi.taxable_amount,
                    as_of_date=rso.created_at.date(),
                    is_interstate=is_interstate,
                )
                sac = await self._tax_cat_sac(oi.tax_category_id)
                self.db.add(
                    InvoiceItem(
                        invoice_id=inv.id,
                        source_type="POS_ORDER_ITEM",
                        source_id=oi.id,
                        description=f"{oi.item_name_snapshot} ({rso.order_number})",
                        sac_hsn_code=sac,
                        quantity=oi.quantity,
                        unit_price=round_money(oi.unit_price + oi.modifiers_total),
                        taxable_amount=oi.taxable_amount,
                        cgst_rate=gst.cgst_rate,
                        cgst_amount=gst.cgst_amount,
                        sgst_rate=gst.sgst_rate,
                        sgst_amount=gst.sgst_amount,
                        igst_rate=gst.igst_rate,
                        igst_amount=gst.igst_amount,
                        cess_amount=gst.cess_amount,
                        line_total=round_money(oi.taxable_amount + gst.total_tax),
                    )
                )
                taxable_sum = round_money(taxable_sum + oi.taxable_amount)
                cgst_sum = round_money(cgst_sum + gst.cgst_amount)
                sgst_sum = round_money(sgst_sum + gst.sgst_amount)
                igst_sum = round_money(igst_sum + gst.igst_amount)
                cess_sum = round_money(cess_sum + gst.cess_amount)

        inv.taxable_amount = taxable_sum
        inv.discount_amount = folio.total_discounts
        inv.cgst_total = cgst_sum
        inv.sgst_total = sgst_sum
        inv.igst_total = igst_sum
        inv.cess_total = cess_sum
        inv.grand_total = round_money(
            max(ZERO, taxable_sum - folio.total_discounts)
            + cgst_sum
            + sgst_sum
            + igst_sum
            + cess_sum
        )
        inv.balance_due = round_money(max(ZERO, inv.grand_total - inv.paid_amount))
        inv.payment_status = (
            "PAID"
            if inv.balance_due == ZERO
            else ("PARTIALLY_PAID" if inv.paid_amount > ZERO else "UNPAID")
        )

        co = (
            await self.db.execute(
                select(CheckoutRecord).where(CheckoutRecord.guest_folio_id == folio.id)
            )
        ).scalar_one_or_none()
        if co is not None:
            co.final_invoice_id = inv.id

        await self.db.flush()
        return inv

    async def _generate_from_order(
        self,
        *,
        payload: InvoiceGenerateRequest,
        prop: Property,
        place_code: str,
        is_interstate: bool,
        actor_id: int,
    ) -> List[Invoice]:
        order = await self.orders.get_detail(payload.order_id or 0, lock=True)
        if order is None:
            raise NotFoundError("Order not found.", code="ORDER_NOT_FOUND")
        if order.status == "CANCELLED":
            raise ValidationDomainError("Cannot generate invoice for cancelled order.")

        active_items = [oi for oi in order.items if oi.kot_status != "CANCELLED"]
        if not active_items:
            raise ValidationDomainError("Order has no billable items.")

        if payload.split_mode == "SINGLE":
            inv = await self._create_order_invoice_slice(
                order=order,
                items=active_items,
                invoice_type="POS_ORDER",
                split_group_id=None,
                customer_name=payload.customer_name or order.customer_name or "Walk-in Guest",
                customer_gstin=payload.customer_gstin,
                place_code=place_code,
                is_interstate=is_interstate,
                branch_id=payload.branch_id,
                actor_id=actor_id,
            )
            order.status = "BILLED"
            return [inv]

        split_group_id = str(uuid.uuid4())
        if payload.split_mode == "EQUAL":
            count = payload.split_count
            taxable_parts = _split_amount_exactly(order.subtotal, count)
            disc_parts = _split_amount_exactly(order.discount_amount, count)
            sc_parts = _split_amount_exactly(order.service_charge_amount, count)
            tax_parts = _split_amount_exactly(order.tax_amount, count)
            total_parts = _split_amount_exactly(order.grand_total, count)

            invoices: List[Invoice] = []
            for idx in range(count):
                inv_num = await DocumentSequenceService.next_number(
                    self.db,
                    property_id=prop.id,
                    doc_type="INVOICE",
                    fiscal_year="2026-27",
                    default_prefix="INV/26-27/",
                    padding=5,
                )
                cgst = ZERO if is_interstate else round_money(tax_parts[idx] / Decimal("2"))
                sgst = ZERO if is_interstate else round_money(tax_parts[idx] - cgst)
                igst = tax_parts[idx] if is_interstate else ZERO
                inv = Invoice(
                    property_id=prop.id,
                    branch_id=payload.branch_id,
                    outlet_id=order.outlet_id,
                    invoice_number=inv_num,
                    invoice_type="SPLIT_BILL",
                    order_id=order.id,
                    split_group_id=split_group_id,
                    customer_name=f"{payload.customer_name or 'Guest'} (Split {idx + 1}/{count})",
                    customer_gstin=payload.customer_gstin,
                    place_of_supply_state_code=place_code,
                    is_interstate=is_interstate,
                    taxable_amount=taxable_parts[idx],
                    discount_amount=disc_parts[idx],
                    service_charge_amount=sc_parts[idx],
                    cgst_total=cgst,
                    sgst_total=sgst,
                    igst_total=igst,
                    cess_total=ZERO,
                    grand_total=total_parts[idx],
                    paid_amount=ZERO,
                    balance_due=total_parts[idx],
                    payment_status="UNPAID",
                    issued_by=actor_id,
                )
                self.db.add(inv)
                await self.db.flush()
                self.db.add(
                    InvoiceItem(
                        invoice_id=inv.id,
                        source_type="POS_ORDER_ITEM",
                        source_id=order.id,
                        description=f"Equal Split Share {idx + 1}/{count} ({order.order_number})",
                        sac_hsn_code="996331",
                        quantity=Decimal("1.00"),
                        unit_price=taxable_parts[idx],
                        discount_amount=disc_parts[idx],
                        taxable_amount=taxable_parts[idx],
                        cgst_amount=cgst,
                        sgst_amount=sgst,
                        igst_amount=igst,
                        line_total=total_parts[idx],
                    )
                )
                invoices.append(inv)
            order.status = "BILLED"
            return invoices

        # BY_ITEMS or BY_GUEST
        item_map: Dict[int, OrderItem] = {oi.id: oi for oi in active_items}
        seen_ids: set[int] = set()
        groups: List[Tuple[str, Optional[str], List[OrderItem]]] = []

        if payload.split_mode == "BY_ITEMS":
            for idx, id_list in enumerate(payload.item_groups):
                slice_items = []
                for iid in id_list:
                    if iid not in item_map or iid in seen_ids:
                        raise ValidationDomainError("Invalid or duplicate order item in split.")
                    seen_ids.add(iid)
                    slice_items.append(item_map[iid])
                groups.append(
                    (
                        f"{payload.customer_name or 'Guest'} (Bill {idx + 1})",
                        payload.customer_gstin,
                        slice_items,
                    )
                )
        else:
            for grp in payload.guest_groups:
                slice_items = []
                for iid in grp.order_item_ids:
                    if iid not in item_map or iid in seen_ids:
                        raise ValidationDomainError(
                            "Invalid or duplicate order item in guest split."
                        )
                    seen_ids.add(iid)
                    slice_items.append(item_map[iid])
                groups.append((grp.customer_name, grp.customer_gstin, slice_items))

        if seen_ids != set(item_map.keys()):
            raise ValidationDomainError("Split item groups must cover all active order items.")

        created: List[Invoice] = []
        for cname, cgstin, slice_items in groups:
            inv = await self._create_order_invoice_slice(
                order=order,
                items=slice_items,
                invoice_type="SPLIT_BILL",
                split_group_id=split_group_id,
                customer_name=cname,
                customer_gstin=cgstin,
                place_code=place_code,
                is_interstate=is_interstate,
                branch_id=payload.branch_id,
                actor_id=actor_id,
            )
            created.append(inv)
        order.status = "BILLED"
        return created

    async def _create_order_invoice_slice(
        self,
        *,
        order: Order,
        items: List[OrderItem],
        invoice_type: str,
        split_group_id: Optional[str],
        customer_name: str,
        customer_gstin: Optional[str],
        place_code: str,
        is_interstate: bool,
        branch_id: int,
        actor_id: int,
    ) -> Invoice:
        inv_num = await DocumentSequenceService.next_number(
            self.db,
            property_id=order.property_id,
            doc_type="INVOICE",
            fiscal_year="2026-27",
            default_prefix="INV/26-27/",
            padding=5,
        )
        inv = Invoice(
            property_id=order.property_id,
            branch_id=branch_id,
            outlet_id=order.outlet_id,
            invoice_number=inv_num,
            invoice_type=invoice_type,
            order_id=order.id,
            split_group_id=split_group_id,
            customer_name=customer_name,
            customer_gstin=customer_gstin,
            place_of_supply_state_code=place_code,
            is_interstate=is_interstate,
            taxable_amount=ZERO,
            grand_total=ZERO,
            paid_amount=ZERO,
            balance_due=ZERO,
            issued_by=actor_id,
        )
        self.db.add(inv)
        await self.db.flush()

        taxable_sum = ZERO
        cgst_sum = ZERO
        sgst_sum = ZERO
        igst_sum = ZERO
        cess_sum = ZERO

        for oi in items:
            gst = await calculate_gst_for_amount(
                self.db,
                tax_category_id=oi.tax_category_id,
                unit_price=oi.unit_price,
                taxable_amount=oi.taxable_amount,
                as_of_date=order.created_at.date(),
                is_interstate=is_interstate,
            )
            sac = await self._tax_cat_sac(oi.tax_category_id)
            self.db.add(
                InvoiceItem(
                    invoice_id=inv.id,
                    source_type="POS_ORDER_ITEM",
                    source_id=oi.id,
                    description=oi.item_name_snapshot,
                    sac_hsn_code=sac,
                    quantity=oi.quantity,
                    unit_price=round_money(oi.unit_price + oi.modifiers_total),
                    discount_amount=oi.discount_amount,
                    taxable_amount=oi.taxable_amount,
                    cgst_rate=gst.cgst_rate,
                    cgst_amount=gst.cgst_amount,
                    sgst_rate=gst.sgst_rate,
                    sgst_amount=gst.sgst_amount,
                    igst_rate=gst.igst_rate,
                    igst_amount=gst.igst_amount,
                    cess_amount=gst.cess_amount,
                    line_total=round_money(oi.taxable_amount + gst.total_tax),
                )
            )
            taxable_sum = round_money(taxable_sum + oi.taxable_amount)
            cgst_sum = round_money(cgst_sum + gst.cgst_amount)
            sgst_sum = round_money(sgst_sum + gst.sgst_amount)
            igst_sum = round_money(igst_sum + gst.igst_amount)
            cess_sum = round_money(cess_sum + gst.cess_amount)

        # Proportional service charge & discount when splitting by item
        ratio = (taxable_sum / order.subtotal) if order.subtotal > ZERO else Decimal("1")
        sc_share = round_money(order.service_charge_amount * ratio)
        disc_share = round_money(order.discount_amount * ratio)
        grand = round_money(
            max(ZERO, taxable_sum - disc_share)
            + sc_share
            + cgst_sum
            + sgst_sum
            + igst_sum
            + cess_sum
        )

        inv.taxable_amount = taxable_sum
        inv.discount_amount = disc_share
        inv.service_charge_amount = sc_share
        inv.cgst_total = cgst_sum
        inv.sgst_total = sgst_sum
        inv.igst_total = igst_sum
        inv.cess_total = cess_sum
        inv.grand_total = grand
        inv.balance_due = grand
        await self.db.flush()
        return inv

    async def void_invoice(
        self, *, invoice_id: int, payload: InvoiceVoidRequest, actor_id: int, organization_id: int
    ) -> InvoiceRead:
        inv = await self.invoices.get_detail(invoice_id, lock=True)
        if inv is None:
            raise NotFoundError("Invoice not found.")
        if inv.status == "VOIDED":
            return InvoiceRead.model_validate(inv)
        if inv.paid_amount > ZERO:
            raise ValidationDomainError(
                "Cannot void a paid invoice; process a refund first.",
                code="CANNOT_VOID_PAID_INVOICE",
            )
        inv.status = "VOIDED"
        inv.void_reason = payload.reason
        inv.voided_by = actor_id
        await AuditService.record(
            self.db,
            organization_id=organization_id,
            property_id=inv.property_id,
            user_id=actor_id,
            action="INVOICE_VOIDED",
            entity_type="invoice",
            entity_id=str(inv.id),
            reason=payload.reason,
        )
        await self.db.commit()
        return await self.get_invoice(inv.id)


class PaymentService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.payments = PaymentRepository(db)
        self.invoices = InvoiceRepository(db)
        self.folios = FolioRepository(db)
        self.tables = TableRepository(db)

    async def list_payments(
        self,
        *,
        property_id: int,
        payment_method: Optional[str] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[List[PaymentRead], PaginationMeta]:
        items, meta = await self.payments.list_payments(
            property_id=property_id, payment_method=payment_method, page=page, page_size=page_size
        )
        return [PaymentRead.model_validate(p) for p in items], meta

    async def collect_payment(
        self, *, payload: PaymentCreate, actor_id: int, organization_id: int
    ) -> PaymentRead:
        existing = (
            await self.db.execute(
                select(Payment).where(
                    Payment.property_id == payload.property_id,
                    Payment.idempotency_key == payload.idempotency_key,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            loaded = await self.payments.get_detail(existing.id)
            assert loaded is not None
            return PaymentRead.model_validate(loaded)

        total_allocated = round_money(sum((a.amount for a in payload.allocations), ZERO))
        if total_allocated > round_money(payload.amount):
            raise ValidationDomainError("Total invoice allocations cannot exceed payment amount.")

        pay_num = await DocumentSequenceService.next_number(
            self.db,
            property_id=payload.property_id,
            doc_type="PAYMENT",
            default_prefix="PAY-",
            padding=6,
        )
        pay = Payment(
            property_id=payload.property_id,
            branch_id=payload.branch_id,
            payment_number=pay_num,
            guest_id=payload.guest_id,
            reservation_id=payload.reservation_id,
            guest_folio_id=payload.guest_folio_id,
            payment_method=payload.payment_method,
            amount=round_money(payload.amount),
            gateway_name=payload.gateway_name,
            external_reference=payload.external_reference,
            card_last4=payload.card_last4,
            idempotency_key=payload.idempotency_key,
            received_by=actor_id,
            notes=payload.notes,
        )
        self.db.add(pay)
        try:
            await self.db.flush()
        except IntegrityError:
            await self.db.rollback()
            winner = (
                await self.db.execute(
                    select(Payment).where(
                        Payment.property_id == payload.property_id,
                        Payment.idempotency_key == payload.idempotency_key,
                    )
                )
            ).scalar_one_or_none()
            if winner is not None:
                loaded_w = await self.payments.get_detail(winner.id)
                assert loaded_w is not None
                return PaymentRead.model_validate(loaded_w)
            raise

        for alloc in payload.allocations:
            inv = await self.invoices.get_detail(alloc.invoice_id, lock=True)
            if inv is None or inv.status == "VOIDED":
                raise NotFoundError(f"Issued invoice {alloc.invoice_id} not found.")
            alloc_amt = round_money(alloc.amount)
            if alloc_amt > inv.balance_due:
                raise ValidationDomainError(
                    f"Allocation ({alloc_amt}) exceeds invoice {inv.invoice_number} "
                    f"balance ({inv.balance_due})."
                )
            self.db.add(
                PaymentAllocation(
                    payment_id=pay.id,
                    invoice_id=inv.id,
                    allocated_amount=alloc_amt,
                    allocated_by=actor_id,
                )
            )
            inv.paid_amount = round_money(inv.paid_amount + alloc_amt)
            inv.balance_due = round_money(inv.grand_total - inv.paid_amount)
            inv.payment_status = "PAID" if inv.balance_due == ZERO else "PARTIALLY_PAID"

            # If POS order invoice is fully paid, mark order settled & free dine-in table
            if inv.order_id is not None and inv.payment_status == "PAID":
                order = (
                    await self.db.execute(select(Order).where(Order.id == inv.order_id))
                ).scalar_one_or_none()
                if order and order.status == "BILLED":
                    # Only settle order if all non-voided invoices for this order are PAID
                    order_invs = (
                        (
                            await self.db.execute(
                                select(Invoice).where(
                                    Invoice.order_id == order.id, Invoice.status == "ISSUED"
                                )
                            )
                        )
                        .scalars()
                        .all()
                    )
                    if all(oi.payment_status == "PAID" for oi in order_invs):
                        order.status = "SETTLED"
                        if order.table_id is not None:
                            tbl = await self.tables.lock_table(order.table_id)
                            if tbl and tbl.current_order_id == order.id:
                                tbl.current_order_id = None
                                tbl.status = "CLEANING"
                                tbl.occupied_since = None

        if payload.guest_folio_id is not None:
            folio = await self.folios.get_detail(payload.guest_folio_id, lock=True)
            if folio is None:
                raise NotFoundError("Guest folio not found.")
            self.db.add(
                FolioTransaction(
                    guest_folio_id=folio.id,
                    property_id=payload.property_id,
                    transaction_type="PAYMENT",
                    source_type="PAYMENT",
                    source_id=pay.id,
                    description=f"Payment {pay_num} ({payload.payment_method})",
                    base_amount=pay.amount,
                    tax_amount=ZERO,
                    net_amount=-pay.amount,
                    posted_by=actor_id,
                )
            )
            await FrontDeskService.recalculate_folio(self.db, folio)

        if payload.payment_method == "CASH" and payload.cash_register_id is not None:
            reg = (
                await self.db.execute(
                    select(CashRegister)
                    .where(
                        CashRegister.id == payload.cash_register_id, CashRegister.status == "OPEN"
                    )
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if reg is None:
                raise ValidationDomainError("Specified cash register is not OPEN.")
            self.db.add(
                CashRegisterTransaction(
                    cash_register_id=reg.id,
                    transaction_type="CASH_SALE",
                    payment_id=pay.id,
                    amount=pay.amount,
                    description=f"Cash payment {pay_num}",
                    created_by=actor_id,
                )
            )

        await AuditService.record(
            self.db,
            organization_id=organization_id,
            property_id=payload.property_id,
            user_id=actor_id,
            action="PAYMENT_CAPTURED",
            entity_type="payment",
            entity_id=str(pay.id),
            after_state={
                "payment_number": pay_num,
                "amount": str(pay.amount),
                "method": pay.payment_method,
            },
        )
        await self.db.commit()
        loaded = await self.payments.get_detail(pay.id)
        assert loaded is not None
        return PaymentRead.model_validate(loaded)

    async def process_refund(
        self, *, payload: RefundCreate, actor_id: int, organization_id: int
    ) -> RefundRead:
        existing = (
            await self.db.execute(
                select(Refund).where(
                    Refund.property_id == payload.property_id,
                    Refund.idempotency_key == payload.idempotency_key,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return RefundRead.model_validate(existing)

        pay = await self.payments.get_detail(payload.payment_id, lock=True)
        if pay is None:
            raise NotFoundError("Original payment not found.", code="PAYMENT_NOT_FOUND")

        ref_amt = round_money(payload.amount)
        available_for_refund = round_money(pay.amount - pay.refunded_amount)
        if ref_amt > available_for_refund:
            raise ValidationDomainError(
                f"Refund amount ({ref_amt}) exceeds remaining refundable balance "
                f"({available_for_refund}).",
                code="REFUND_EXCEEDS_PAYMENT",
            )

        ref_num = await DocumentSequenceService.next_number(
            self.db,
            property_id=payload.property_id,
            doc_type="REFUND",
            default_prefix="REF-",
            padding=6,
        )
        refund = Refund(
            property_id=payload.property_id,
            payment_id=pay.id,
            invoice_id=payload.invoice_id,
            refund_number=ref_num,
            amount=ref_amt,
            refund_method=payload.refund_method,
            external_reference=payload.external_reference,
            reason=payload.reason,
            idempotency_key=payload.idempotency_key,
            approved_by=actor_id,
            processed_by=actor_id,
        )
        self.db.add(refund)
        await self.db.flush()

        pay.refunded_amount = round_money(pay.refunded_amount + ref_amt)
        pay.status = "REFUNDED" if pay.refunded_amount == pay.amount else "PARTIALLY_REFUNDED"

        if payload.invoice_id is not None:
            inv = await self.invoices.get_detail(payload.invoice_id, lock=True)
            if inv is not None:
                inv.paid_amount = round_money(max(ZERO, inv.paid_amount - ref_amt))
                inv.balance_due = round_money(inv.grand_total - inv.paid_amount)
                inv.payment_status = "REFUNDED" if inv.paid_amount == ZERO else "PARTIALLY_REFUNDED"

        if pay.guest_folio_id is not None:
            folio = await self.folios.get_detail(pay.guest_folio_id, lock=True)
            if folio is not None:
                self.db.add(
                    FolioTransaction(
                        guest_folio_id=folio.id,
                        property_id=payload.property_id,
                        transaction_type="REFUND",
                        source_type="REFUND",
                        source_id=refund.id,
                        description=f"Refund {ref_num}: {payload.reason}",
                        base_amount=ref_amt,
                        tax_amount=ZERO,
                        net_amount=ref_amt,
                        posted_by=actor_id,
                    )
                )
                await FrontDeskService.recalculate_folio(self.db, folio)

        await AuditService.record(
            self.db,
            organization_id=organization_id,
            property_id=payload.property_id,
            user_id=actor_id,
            action="REFUND_PROCESSED",
            entity_type="refund",
            entity_id=str(refund.id),
            after_state={"refund_number": ref_num, "amount": str(ref_amt), "payment_id": pay.id},
            reason=payload.reason,
        )
        await self.db.commit()
        await self.db.refresh(refund)
        return RefundRead.model_validate(refund)

    async def list_refunds(self, property_id: int) -> List[RefundRead]:
        rows = await list_refunds(self.db, property_id)
        return [RefundRead.model_validate(r) for r in rows]


class ExpenseAndRegisterService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_expenses(self, property_id: int) -> List[ExpenseRead]:
        rows = await list_expenses(self.db, property_id)
        return [ExpenseRead.model_validate(e) for e in rows]

    async def create_expense(self, *, payload: ExpenseCreate, actor_id: int) -> ExpenseRead:
        exp_num = await DocumentSequenceService.next_number(
            self.db,
            property_id=payload.property_id,
            doc_type="EXPENSE",
            default_prefix="EXP-",
            padding=6,
        )
        total = round_money(payload.amount + payload.tax_amount)
        exp = Expense(
            property_id=payload.property_id,
            branch_id=payload.branch_id,
            outlet_id=payload.outlet_id,
            expense_number=exp_num,
            category=payload.category.strip(),
            vendor_name=payload.vendor_name,
            expense_date=payload.expense_date,
            amount=round_money(payload.amount),
            tax_amount=round_money(payload.tax_amount),
            total_amount=total,
            payment_method=payload.payment_method,
            reference_no=payload.reference_no,
            description=payload.description,
            created_by=actor_id,
        )
        self.db.add(exp)
        await self.db.commit()
        await self.db.refresh(exp)
        return ExpenseRead.model_validate(exp)

    async def list_cash_registers(self, property_id: int) -> List[CashRegisterRead]:
        rows = await list_cash_registers(self.db, property_id)
        return [CashRegisterRead.model_validate(r) for r in rows]

    async def open_register(
        self, *, payload: CashRegisterOpenRequest, actor_id: int
    ) -> CashRegisterRead:
        existing_open = (
            await self.db.execute(
                select(CashRegister).where(
                    CashRegister.property_id == payload.property_id,
                    CashRegister.register_name == payload.register_name.strip(),
                    CashRegister.status == "OPEN",
                )
            )
        ).scalar_one_or_none()
        if existing_open is not None:
            raise ConflictError("This cash register already has an OPEN shift.")

        reg = CashRegister(
            property_id=payload.property_id,
            branch_id=payload.branch_id,
            outlet_id=payload.outlet_id,
            register_name=payload.register_name.strip(),
            opened_by=actor_id,
            status="OPEN",
            opening_balance=round_money(payload.opening_balance),
        )
        self.db.add(reg)
        await self.db.flush()
        self.db.add(
            CashRegisterTransaction(
                cash_register_id=reg.id,
                transaction_type="OPENING_FLOAT",
                amount=reg.opening_balance,
                description="Opening float balance",
                created_by=actor_id,
            )
        )
        await self.db.commit()
        await self.db.refresh(reg)
        return CashRegisterRead.model_validate(reg)

    async def close_register(
        self, *, register_id: int, payload: CashRegisterCloseRequest, actor_id: int
    ) -> CashRegisterRead:
        reg = (
            await self.db.execute(
                select(CashRegister).where(CashRegister.id == register_id).with_for_update()
            )
        ).scalar_one_or_none()
        if reg is None:
            raise NotFoundError("Cash register not found.")
        if reg.status != "OPEN":
            raise ValidationDomainError("Cash register is already closed.")

        txns = (
            (
                await self.db.execute(
                    select(CashRegisterTransaction).where(
                        CashRegisterTransaction.cash_register_id == reg.id
                    )
                )
            )
            .scalars()
            .all()
        )
        expected = round_money(sum((t.amount for t in txns), ZERO))
        actual = round_money(payload.actual_closing_balance)
        variance = round_money(actual - expected)

        reg.status = "CLOSED"
        reg.closed_by = actor_id
        reg.closed_at = utc_now()
        reg.expected_closing_balance = expected
        reg.actual_closing_balance = actual
        reg.variance_amount = variance
        reg.notes = payload.notes

        await self.db.commit()
        await self.db.refresh(reg)
        return CashRegisterRead.model_validate(reg)
