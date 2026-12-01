"""Inventory, Recipes, Stock Movements, Wastage, Transfers & Procurement endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUserContext, require_permission
from app.schemas.common import SuccessResponse
from app.schemas.inventory import (
    GrnCreate,
    GrnRead,
    InventoryAdjustmentCreate,
    InventoryAdjustmentRead,
    InventoryAlertsResponse,
    InventoryCategoryCreate,
    InventoryCategoryRead,
    InventoryItemCreate,
    InventoryItemRead,
    PurchaseOrderCreate,
    PurchaseOrderRead,
    RecipeCreate,
    RecipeRead,
    StockBalanceRead,
    StockMovementRead,
    StockTransferCreate,
    StockTransferRead,
    SupplierCreate,
    SupplierRead,
    VendorPaymentCreate,
    VendorPaymentRead,
)
from app.services.inventory_service import InventoryService, ProcurementService

router = APIRouter(tags=["Inventory & Procurement"])


def _default_prop(ctx: CurrentUserContext, property_id: Optional[int]) -> int:
    return property_id if property_id is not None else (ctx.user.default_property_id or 1)


# --- Categories & Items ---
@router.get("/inventory/categories", response_model=SuccessResponse[List[InventoryCategoryRead]])
async def list_categories(
    ctx: CurrentUserContext = Depends(require_permission("inventory:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[InventoryCategoryRead]]:
    return SuccessResponse(
        data=await InventoryService(db).list_categories(ctx.user.organization_id)
    )


@router.post(
    "/inventory/categories",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[InventoryCategoryRead],
)
async def create_category(
    payload: InventoryCategoryCreate,
    ctx: CurrentUserContext = Depends(require_permission("inventory:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[InventoryCategoryRead]:
    return SuccessResponse(
        data=await InventoryService(db).create_category(
            organization_id=ctx.user.organization_id, payload=payload
        )
    )


@router.get("/inventory/items", response_model=SuccessResponse[List[InventoryItemRead]])
async def list_items(
    category_id: Optional[int] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permission("inventory:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[InventoryItemRead]]:
    return SuccessResponse(
        data=await InventoryService(db).list_items(
            organization_id=ctx.user.organization_id, category_id=category_id
        )
    )


@router.post(
    "/inventory/items",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[InventoryItemRead],
)
async def create_item(
    payload: InventoryItemCreate,
    ctx: CurrentUserContext = Depends(require_permission("inventory:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[InventoryItemRead]:
    return SuccessResponse(
        data=await InventoryService(db).create_item(
            organization_id=ctx.user.organization_id, payload=payload
        )
    )


# --- Stock, Movements, Adjustments, Transfers & Alerts ---
@router.get("/inventory/stock", response_model=SuccessResponse[List[StockBalanceRead]])
async def list_stock(
    property_id: Optional[int] = Query(default=None),
    branch_id: Optional[int] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permission("inventory:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[StockBalanceRead]]:
    return SuccessResponse(
        data=await InventoryService(db).list_stock(
            property_id=_default_prop(ctx, property_id), branch_id=branch_id
        )
    )


@router.get("/inventory/alerts", response_model=SuccessResponse[InventoryAlertsResponse])
async def get_inventory_alerts(
    property_id: Optional[int] = Query(default=None),
    branch_id: Optional[int] = Query(default=None),
    expiry_days: int = Query(default=7, ge=1, le=90),
    ctx: CurrentUserContext = Depends(require_permission("inventory:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[InventoryAlertsResponse]:
    return SuccessResponse(
        data=await InventoryService(db).get_alerts(
            property_id=_default_prop(ctx, property_id),
            branch_id=branch_id,
            expiry_days=expiry_days,
        )
    )


@router.get("/inventory/movements", response_model=SuccessResponse[List[StockMovementRead]])
async def list_movements(
    property_id: Optional[int] = Query(default=None),
    branch_id: Optional[int] = Query(default=None),
    inventory_item_id: Optional[int] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: CurrentUserContext = Depends(require_permission("inventory:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[StockMovementRead]]:
    items, meta = await InventoryService(db).list_movements(
        property_id=_default_prop(ctx, property_id),
        branch_id=branch_id,
        inventory_item_id=inventory_item_id,
        page=page,
        page_size=page_size,
    )
    return SuccessResponse(data=items, meta=meta)


@router.post(
    "/inventory/adjustments",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[InventoryAdjustmentRead],
)
async def create_adjustment(
    payload: InventoryAdjustmentCreate,
    ctx: CurrentUserContext = Depends(require_permission("inventory:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[InventoryAdjustmentRead]:
    return SuccessResponse(
        data=await InventoryService(db).create_adjustment(
            payload=payload,
            actor_id=ctx.user.id,
            organization_id=ctx.user.organization_id,
        )
    )


@router.post(
    "/inventory/transfers",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[StockTransferRead],
)
async def create_transfer(
    payload: StockTransferCreate,
    ctx: CurrentUserContext = Depends(require_permission("inventory:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[StockTransferRead]:
    return SuccessResponse(
        data=await InventoryService(db).create_and_dispatch_transfer(
            organization_id=ctx.user.organization_id,
            payload=payload,
            actor_id=ctx.user.id,
        )
    )


@router.post(
    "/inventory/transfers/{transfer_id}/receive",
    response_model=SuccessResponse[StockTransferRead],
)
async def receive_transfer(
    transfer_id: int,
    ctx: CurrentUserContext = Depends(require_permission("inventory:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[StockTransferRead]:
    return SuccessResponse(
        data=await InventoryService(db).receive_transfer(
            transfer_id=transfer_id, actor_id=ctx.user.id
        )
    )


# --- Recipes ---
@router.get("/inventory/recipes", response_model=SuccessResponse[List[RecipeRead]])
async def list_recipes(
    outlet_id: int = Query(...),
    _: CurrentUserContext = Depends(require_permission("inventory:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[RecipeRead]]:
    return SuccessResponse(data=await InventoryService(db).list_recipes(outlet_id))


@router.post(
    "/inventory/recipes",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[RecipeRead],
)
async def create_recipe(
    payload: RecipeCreate,
    _: CurrentUserContext = Depends(require_permission("inventory:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[RecipeRead]:
    return SuccessResponse(data=await InventoryService(db).create_recipe(payload))


# --- Suppliers, POs, GRNs & Vendor Payments ---
@router.get("/suppliers", response_model=SuccessResponse[List[SupplierRead]])
async def list_suppliers(
    ctx: CurrentUserContext = Depends(require_permission("suppliers:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[SupplierRead]]:
    return SuccessResponse(
        data=await ProcurementService(db).list_suppliers(ctx.user.organization_id)
    )


@router.post(
    "/suppliers",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[SupplierRead],
)
async def create_supplier(
    payload: SupplierCreate,
    ctx: CurrentUserContext = Depends(require_permission("suppliers:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[SupplierRead]:
    return SuccessResponse(
        data=await ProcurementService(db).create_supplier(
            organization_id=ctx.user.organization_id, payload=payload
        )
    )


@router.get("/purchase-orders", response_model=SuccessResponse[List[PurchaseOrderRead]])
async def list_purchase_orders(
    property_id: Optional[int] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permission("purchases:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[PurchaseOrderRead]]:
    return SuccessResponse(
        data=await ProcurementService(db).list_purchase_orders(_default_prop(ctx, property_id))
    )


@router.post(
    "/purchase-orders",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[PurchaseOrderRead],
)
async def create_purchase_order(
    payload: PurchaseOrderCreate,
    ctx: CurrentUserContext = Depends(require_permission("purchases:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[PurchaseOrderRead]:
    return SuccessResponse(
        data=await ProcurementService(db).create_purchase_order(
            payload=payload, actor_id=ctx.user.id
        )
    )


@router.post("/purchase-orders/{po_id}/approve", response_model=SuccessResponse[PurchaseOrderRead])
async def approve_purchase_order(
    po_id: int,
    ctx: CurrentUserContext = Depends(require_permission("purchases:approve")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[PurchaseOrderRead]:
    return SuccessResponse(
        data=await ProcurementService(db).approve_purchase_order(
            po_id=po_id,
            actor_id=ctx.user.id,
            organization_id=ctx.user.organization_id,
        )
    )


@router.post(
    "/goods-received-notes",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[GrnRead],
)
async def receive_grn(
    payload: GrnCreate,
    ctx: CurrentUserContext = Depends(require_permission("purchases:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[GrnRead]:
    return SuccessResponse(
        data=await ProcurementService(db).receive_grn(payload=payload, actor_id=ctx.user.id)
    )


@router.post(
    "/vendor-payments",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[VendorPaymentRead],
)
async def create_vendor_payment(
    payload: VendorPaymentCreate,
    ctx: CurrentUserContext = Depends(require_permission("suppliers:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[VendorPaymentRead]:
    return SuccessResponse(
        data=await ProcurementService(db).create_vendor_payment(
            payload=payload, actor_id=ctx.user.id
        )
    )
