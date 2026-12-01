"""POS Order endpoints: Dine-In, Takeaway, Room Service, Split/Merge/Transfer, KOT, Billing."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUserContext, require_permission
from app.schemas.common import SuccessResponse
from app.schemas.pos import (
    KitchenTicketRead,
    KotGenerateRequest,
    OrderCancelRequest,
    OrderCreate,
    OrderDiscountRequest,
    OrderItemQtyUpdate,
    OrderItemsAddRequest,
    OrderMergeRequest,
    OrderRead,
    OrderSplitRequest,
    OrderTransferRequest,
)
from app.services.pos_kds_service import PosService

router = APIRouter(prefix="/orders", tags=["POS"])


@router.get("", response_model=SuccessResponse[List[OrderRead]])
async def list_orders(
    outlet_id: int = Query(...),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    order_type: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _: CurrentUserContext = Depends(require_permission("pos:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[OrderRead]]:
    items, meta = await PosService(db).list_orders(
        outlet_id=outlet_id,
        status=status_filter,
        order_type=order_type,
        page=page,
        page_size=page_size,
    )
    return SuccessResponse(data=items, meta=meta)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=SuccessResponse[OrderRead])
async def create_order(
    payload: OrderCreate,
    ctx: CurrentUserContext = Depends(require_permission("pos:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[OrderRead]:
    return SuccessResponse(
        data=await PosService(db).create_order(payload=payload, actor_id=ctx.user.id)
    )


@router.get("/{order_id}", response_model=SuccessResponse[OrderRead])
async def get_order(
    order_id: int,
    _: CurrentUserContext = Depends(require_permission("pos:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[OrderRead]:
    return SuccessResponse(data=await PosService(db).get_order(order_id))


@router.post("/{order_id}/items", response_model=SuccessResponse[OrderRead])
async def add_order_items(
    order_id: int,
    payload: OrderItemsAddRequest,
    ctx: CurrentUserContext = Depends(require_permission("pos:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[OrderRead]:
    return SuccessResponse(
        data=await PosService(db).add_items(
            order_id=order_id, items=payload.items, actor_id=ctx.user.id
        )
    )


@router.patch("/{order_id}/items/{item_id}", response_model=SuccessResponse[OrderRead])
async def update_order_item(
    order_id: int,
    item_id: int,
    payload: OrderItemQtyUpdate,
    ctx: CurrentUserContext = Depends(require_permission("pos:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[OrderRead]:
    return SuccessResponse(
        data=await PosService(db).update_item_quantity(
            order_id=order_id, item_id=item_id, payload=payload, actor_id=ctx.user.id
        )
    )


@router.post("/{order_id}/discount", response_model=SuccessResponse[OrderRead])
async def apply_order_discount(
    order_id: int,
    payload: OrderDiscountRequest,
    ctx: CurrentUserContext = Depends(require_permission("pos:approve")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[OrderRead]:
    return SuccessResponse(
        data=await PosService(db).apply_discount(
            order_id=order_id,
            payload=payload,
            actor_id=ctx.user.id,
            organization_id=ctx.user.organization_id,
        )
    )


@router.post("/{order_id}/hold", response_model=SuccessResponse[OrderRead])
async def hold_order(
    order_id: int,
    ctx: CurrentUserContext = Depends(require_permission("pos:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[OrderRead]:
    return SuccessResponse(
        data=await PosService(db).hold_or_resume(order_id=order_id, hold=True, actor_id=ctx.user.id)
    )


@router.post("/{order_id}/resume", response_model=SuccessResponse[OrderRead])
async def resume_order(
    order_id: int,
    ctx: CurrentUserContext = Depends(require_permission("pos:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[OrderRead]:
    return SuccessResponse(
        data=await PosService(db).hold_or_resume(
            order_id=order_id, hold=False, actor_id=ctx.user.id
        )
    )


@router.post("/{order_id}/split", response_model=SuccessResponse[List[OrderRead]])
async def split_order(
    order_id: int,
    payload: OrderSplitRequest,
    ctx: CurrentUserContext = Depends(require_permission("pos:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[OrderRead]]:
    parent, child = await PosService(db).split_order(
        order_id=order_id, payload=payload, actor_id=ctx.user.id
    )
    return SuccessResponse(data=[parent, child])


@router.post("/{order_id}/transfer", response_model=SuccessResponse[OrderRead])
async def transfer_order(
    order_id: int,
    payload: OrderTransferRequest,
    ctx: CurrentUserContext = Depends(require_permission("pos:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[OrderRead]:
    return SuccessResponse(
        data=await PosService(db).transfer_table(
            order_id=order_id, payload=payload, actor_id=ctx.user.id
        )
    )


@router.post("/{order_id}/merge", response_model=SuccessResponse[OrderRead])
async def merge_order(
    order_id: int,
    payload: OrderMergeRequest,
    ctx: CurrentUserContext = Depends(require_permission("pos:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[OrderRead]:
    return SuccessResponse(
        data=await PosService(db).merge_orders(
            target_order_id=order_id, payload=payload, actor_id=ctx.user.id
        )
    )


@router.post("/{order_id}/cancel", response_model=SuccessResponse[OrderRead])
async def cancel_order(
    order_id: int,
    payload: OrderCancelRequest,
    ctx: CurrentUserContext = Depends(require_permission("pos:cancel")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[OrderRead]:
    return SuccessResponse(
        data=await PosService(db).cancel_order_or_item(
            order_id=order_id,
            payload=payload,
            actor_id=ctx.user.id,
            organization_id=ctx.user.organization_id,
        )
    )


@router.post("/{order_id}/kot", response_model=SuccessResponse[List[KitchenTicketRead]])
async def generate_kot(
    order_id: int,
    payload: KotGenerateRequest,
    ctx: CurrentUserContext = Depends(require_permission("pos:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[KitchenTicketRead]]:
    return SuccessResponse(
        data=await PosService(db).generate_kot(
            order_id=order_id, payload=payload, actor_id=ctx.user.id
        )
    )


@router.post("/{order_id}/bill", response_model=SuccessResponse[OrderRead])
async def bill_order(
    order_id: int,
    ctx: CurrentUserContext = Depends(require_permission("billing:create")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[OrderRead]:
    return SuccessResponse(
        data=await PosService(db).bill_order(order_id=order_id, actor_id=ctx.user.id)
    )
