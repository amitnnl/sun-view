"""Finance, GST Invoices, Payments, Refunds, Expenses, Cash Registers, and BI Reports."""

from datetime import date
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUserContext, require_permission
from app.schemas.common import SuccessResponse
from app.schemas.finance import (
    CashRegisterCloseRequest,
    CashRegisterOpenRequest,
    CashRegisterRead,
    DiscountCreate,
    DiscountRead,
    ExecutiveKpiReport,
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
from app.services.billing_service import (
    ExpenseAndRegisterService,
    InvoiceService,
    PaymentService,
    TaxAndDiscountService,
)
from app.services.export_helper import export_kpi_csv, export_kpi_excel, export_kpi_pdf
from app.services.reports_service import ReportsService

router = APIRouter(tags=["Billing, Finance & BI"])


def _default_prop(ctx: CurrentUserContext, property_id: Optional[int]) -> int:
    return property_id if property_id is not None else (ctx.user.default_property_id or 1)


# --- Taxes & Discounts ---
@router.get("/taxes", response_model=SuccessResponse[List[TaxCategoryRead]])
async def list_taxes(
    ctx: CurrentUserContext = Depends(require_permission("taxes:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[TaxCategoryRead]]:
    return SuccessResponse(
        data=await TaxAndDiscountService(db).list_tax_categories(ctx.user.organization_id)
    )


@router.post(
    "/taxes",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[TaxCategoryRead],
)
async def create_tax_category(
    payload: TaxCategoryCreate,
    ctx: CurrentUserContext = Depends(require_permission("taxes:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[TaxCategoryRead]:
    return SuccessResponse(
        data=await TaxAndDiscountService(db).create_tax_category(
            organization_id=ctx.user.organization_id, payload=payload
        )
    )


@router.post(
    "/taxes/rates",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[TaxRateRead],
)
async def create_tax_rate(
    payload: TaxRateCreate,
    _: CurrentUserContext = Depends(require_permission("taxes:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[TaxRateRead]:
    return SuccessResponse(data=await TaxAndDiscountService(db).create_tax_rate(payload))


@router.get("/discounts", response_model=SuccessResponse[List[DiscountRead]])
async def list_discounts(
    ctx: CurrentUserContext = Depends(require_permission("taxes:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[DiscountRead]]:
    return SuccessResponse(
        data=await TaxAndDiscountService(db).list_discounts(ctx.user.organization_id)
    )


@router.post(
    "/discounts",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[DiscountRead],
)
async def create_discount(
    payload: DiscountCreate,
    ctx: CurrentUserContext = Depends(require_permission("taxes:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[DiscountRead]:
    return SuccessResponse(
        data=await TaxAndDiscountService(db).create_discount(
            organization_id=ctx.user.organization_id, payload=payload
        )
    )


# --- Invoices & PDF ---
@router.get("/invoices", response_model=SuccessResponse[List[InvoiceRead]])
async def list_invoices(
    property_id: Optional[int] = Query(default=None),
    payment_status: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: CurrentUserContext = Depends(require_permission("invoices:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[InvoiceRead]]:
    items, meta = await InvoiceService(db).list_invoices(
        property_id=_default_prop(ctx, property_id),
        payment_status=payment_status,
        page=page,
        page_size=page_size,
    )
    return SuccessResponse(data=items, meta=meta)


@router.post(
    "/invoices",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[List[InvoiceRead]],
)
async def generate_invoices(
    payload: InvoiceGenerateRequest,
    ctx: CurrentUserContext = Depends(require_permission("invoices:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[InvoiceRead]]:
    invs = await InvoiceService(db).generate_invoices(
        payload=payload,
        actor_id=ctx.user.id,
        organization_id=ctx.user.organization_id,
    )
    return SuccessResponse(data=invs)


@router.get("/invoices/{invoice_id}", response_model=SuccessResponse[InvoiceRead])
async def get_invoice(
    invoice_id: int,
    _: CurrentUserContext = Depends(require_permission("invoices:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[InvoiceRead]:
    return SuccessResponse(data=await InvoiceService(db).get_invoice(invoice_id))


@router.get("/invoices/{invoice_id}/pdf")
async def download_invoice_pdf(
    invoice_id: int,
    _: CurrentUserContext = Depends(require_permission("invoices:print")),
    db: AsyncSession = Depends(get_db),
) -> Response:
    inv_num, pdf_bytes = await InvoiceService(db).get_invoice_pdf(invoice_id)
    safe_name = inv_num.replace("/", "-")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.pdf"'},
    )


@router.post("/invoices/{invoice_id}/void", response_model=SuccessResponse[InvoiceRead])
async def void_invoice(
    invoice_id: int,
    payload: InvoiceVoidRequest,
    ctx: CurrentUserContext = Depends(require_permission("invoices:cancel")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[InvoiceRead]:
    inv = await InvoiceService(db).void_invoice(
        invoice_id=invoice_id,
        payload=payload,
        actor_id=ctx.user.id,
        organization_id=ctx.user.organization_id,
    )
    return SuccessResponse(data=inv)


# --- Payments & Refunds ---
@router.get("/payments", response_model=SuccessResponse[List[PaymentRead]])
async def list_payments(
    property_id: Optional[int] = Query(default=None),
    payment_method: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: CurrentUserContext = Depends(require_permission("payments:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[PaymentRead]]:
    items, meta = await PaymentService(db).list_payments(
        property_id=_default_prop(ctx, property_id),
        payment_method=payment_method,
        page=page,
        page_size=page_size,
    )
    return SuccessResponse(data=items, meta=meta)


@router.post(
    "/payments",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[PaymentRead],
)
async def collect_payment(
    payload: PaymentCreate,
    ctx: CurrentUserContext = Depends(require_permission("payments:manage_payments")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[PaymentRead]:
    pay = await PaymentService(db).collect_payment(
        payload=payload,
        actor_id=ctx.user.id,
        organization_id=ctx.user.organization_id,
    )
    return SuccessResponse(data=pay)


@router.get("/refunds", response_model=SuccessResponse[List[RefundRead]])
async def list_refunds(
    property_id: Optional[int] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permission("payments:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[RefundRead]]:
    return SuccessResponse(
        data=await PaymentService(db).list_refunds(_default_prop(ctx, property_id))
    )


@router.post(
    "/refunds",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[RefundRead],
)
async def process_refund(
    payload: RefundCreate,
    ctx: CurrentUserContext = Depends(require_permission("payments:approve")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[RefundRead]:
    refund = await PaymentService(db).process_refund(
        payload=payload,
        actor_id=ctx.user.id,
        organization_id=ctx.user.organization_id,
    )
    return SuccessResponse(data=refund)


# --- Expenses & Cash Registers ---
@router.get("/expenses", response_model=SuccessResponse[List[ExpenseRead]])
async def list_expenses(
    property_id: Optional[int] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permission("expenses:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[ExpenseRead]]:
    return SuccessResponse(
        data=await ExpenseAndRegisterService(db).list_expenses(_default_prop(ctx, property_id))
    )


@router.post(
    "/expenses",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[ExpenseRead],
)
async def create_expense(
    payload: ExpenseCreate,
    ctx: CurrentUserContext = Depends(require_permission("expenses:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[ExpenseRead]:
    return SuccessResponse(
        data=await ExpenseAndRegisterService(db).create_expense(
            payload=payload, actor_id=ctx.user.id
        )
    )


@router.get("/cash-registers", response_model=SuccessResponse[List[CashRegisterRead]])
async def list_cash_registers(
    property_id: Optional[int] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permission("payments:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[CashRegisterRead]]:
    return SuccessResponse(
        data=await ExpenseAndRegisterService(db).list_cash_registers(
            _default_prop(ctx, property_id)
        )
    )


@router.post(
    "/cash-registers/open",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[CashRegisterRead],
)
async def open_cash_register(
    payload: CashRegisterOpenRequest,
    ctx: CurrentUserContext = Depends(require_permission("payments:manage_payments")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[CashRegisterRead]:
    return SuccessResponse(
        data=await ExpenseAndRegisterService(db).open_register(
            payload=payload, actor_id=ctx.user.id
        )
    )


@router.post(
    "/cash-registers/{register_id}/close", response_model=SuccessResponse[CashRegisterRead]
)
async def close_cash_register(
    register_id: int,
    payload: CashRegisterCloseRequest,
    ctx: CurrentUserContext = Depends(require_permission("payments:manage_payments")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[CashRegisterRead]:
    return SuccessResponse(
        data=await ExpenseAndRegisterService(db).close_register(
            register_id=register_id, payload=payload, actor_id=ctx.user.id
        )
    )


# --- BI Reports & Exports ---
@router.get("/reports", response_model=SuccessResponse[ExecutiveKpiReport])
async def get_reports(
    property_id: Optional[int] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    outlet_id: Optional[int] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permission("reports:view_reports")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[ExecutiveKpiReport]:
    report = await ReportsService(db).get_executive_kpis(
        property_id=_default_prop(ctx, property_id),
        date_from=date_from,
        date_to=date_to,
        outlet_id=outlet_id,
    )
    return SuccessResponse(data=report)


@router.get("/reports/export")
async def export_reports(
    export_format: Literal["csv", "xlsx", "pdf"] = Query(default="csv", alias="format"),
    property_id: Optional[int] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    outlet_id: Optional[int] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permission("reports:export")),
    db: AsyncSession = Depends(get_db),
) -> Response:
    report = await ReportsService(db).get_executive_kpis(
        property_id=_default_prop(ctx, property_id),
        date_from=date_from,
        date_to=date_to,
        outlet_id=outlet_id,
    )
    if export_format == "csv":
        return Response(
            content=export_kpi_csv(report),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="erp-kpis.csv"'},
        )
    if export_format == "xlsx":
        return Response(
            content=export_kpi_excel(report),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="erp-kpis.xlsx"'},
        )
    return Response(
        content=export_kpi_pdf(report),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="erp-kpis.pdf"'},
    )
