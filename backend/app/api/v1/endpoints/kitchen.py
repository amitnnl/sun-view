"""Kitchen Display System (KDS) endpoints — isolated from financial totals."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUserContext, require_permission
from app.schemas.common import SuccessResponse
from app.schemas.pos import KitchenTicketRead
from app.services.pos_kds_service import KdsService

router = APIRouter(prefix="/kitchen/tickets", tags=["Kitchen Display System"])


@router.get("", response_model=SuccessResponse[List[KitchenTicketRead]])
async def list_kitchen_tickets(
    outlet_id: int = Query(...),
    station_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    include_completed: bool = Query(default=False),
    _: CurrentUserContext = Depends(require_permission("kds:view")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[List[KitchenTicketRead]]:
    tickets = await KdsService(db).list_tickets(
        outlet_id=outlet_id,
        station_id=station_id,
        status=status_filter,
        include_completed=include_completed,
    )
    return SuccessResponse(data=tickets)


@router.post("/{ticket_id}/accept", response_model=SuccessResponse[KitchenTicketRead])
async def accept_ticket(
    ticket_id: int,
    ctx: CurrentUserContext = Depends(require_permission("kds:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[KitchenTicketRead]:
    return SuccessResponse(
        data=await KdsService(db).transition_ticket(
            ticket_id=ticket_id, target_status="ACCEPTED", actor_id=ctx.user.id
        )
    )


@router.post("/{ticket_id}/prepare", response_model=SuccessResponse[KitchenTicketRead])
async def prepare_ticket(
    ticket_id: int,
    ctx: CurrentUserContext = Depends(require_permission("kds:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[KitchenTicketRead]:
    return SuccessResponse(
        data=await KdsService(db).transition_ticket(
            ticket_id=ticket_id, target_status="PREPARING", actor_id=ctx.user.id
        )
    )


@router.post("/{ticket_id}/ready", response_model=SuccessResponse[KitchenTicketRead])
async def ready_ticket(
    ticket_id: int,
    ctx: CurrentUserContext = Depends(require_permission("kds:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[KitchenTicketRead]:
    return SuccessResponse(
        data=await KdsService(db).transition_ticket(
            ticket_id=ticket_id, target_status="READY", actor_id=ctx.user.id
        )
    )


@router.post("/{ticket_id}/complete", response_model=SuccessResponse[KitchenTicketRead])
async def complete_ticket(
    ticket_id: int,
    ctx: CurrentUserContext = Depends(require_permission("kds:edit")),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[KitchenTicketRead]:
    return SuccessResponse(
        data=await KdsService(db).transition_ticket(
            ticket_id=ticket_id, target_status="SERVED", actor_id=ctx.user.id
        )
    )
