"""POS Order Management, KOT Generation, Room-Service Folio Integration, and KDS Services."""

from collections import defaultdict
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import HUNDRED, ZERO, round_money
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.security import utc_now
from app.models.hotel import FolioTransaction, Reservation, Room
from app.models.pos import (
    KitchenTicket,
    KitchenTicketItem,
    KotPrintLog,
    Order,
    OrderItem,
    OrderItemModifier,
    OrderStatusHistory,
)
from app.models.restaurant import (
    MenuAddon,
    MenuItem,
    MenuVariant,
    RestaurantOutlet,
)
from app.repositories.hotel import FolioRepository
from app.repositories.restaurant import (
    KitchenTicketRepository,
    OrderRepository,
    TableRepository,
)
from app.schemas.common import PaginationMeta
from app.schemas.pos import (
    KitchenTicketItemRead,
    KitchenTicketRead,
    KotGenerateRequest,
    OrderCancelRequest,
    OrderCreate,
    OrderDiscountRequest,
    OrderItemInput,
    OrderItemQtyUpdate,
    OrderMergeRequest,
    OrderRead,
    OrderSplitRequest,
    OrderTransferRequest,
)
from app.services.audit_service import AuditService
from app.services.hotel_booking_service import FrontDeskService
from app.services.inventory_service import InventoryService
from app.services.sequence_service import DocumentSequenceService
from app.services.tax_helper import calculate_gst_for_amount
from app.ws.manager import ws_manager


def serialize_kds_ticket(ticket: KitchenTicket) -> KitchenTicketRead:
    """Build financially isolated KDS DTO (zero prices, taxes, or totals)."""
    items: List[KitchenTicketItemRead] = []
    for kti in ticket.items:
        oi = kti.order_item
        mods = [m.name_snapshot for m in oi.modifiers] if oi else []
        items.append(
            KitchenTicketItemRead(
                id=kti.id,
                order_item_id=kti.order_item_id,
                item_name=oi.item_name_snapshot if oi else "",
                variant_name=oi.variant_name_snapshot if oi else None,
                modifiers=mods,
                quantity=kti.quantity,
                status=kti.status,
                prep_notes=kti.prep_notes,
                ready_at=kti.ready_at,
            )
        )
    return KitchenTicketRead(
        id=ticket.id,
        outlet_id=ticket.outlet_id,
        order_id=ticket.order_id,
        kitchen_station_id=ticket.kitchen_station_id,
        ticket_number=ticket.ticket_number,
        status=ticket.status,
        priority=ticket.priority,
        table_label=ticket.table_label,
        accepted_at=ticket.accepted_at,
        preparing_at=ticket.preparing_at,
        ready_at=ticket.ready_at,
        served_at=ticket.served_at,
        created_at=ticket.created_at,
        items=items,
    )


class PosService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.orders = OrderRepository(db)
        self.tables = TableRepository(db)
        self.tickets = KitchenTicketRepository(db)
        self.folios = FolioRepository(db)

    async def _add_item_to_order(
        self,
        *,
        order: Order,
        item_input: OrderItemInput,
    ) -> OrderItem:
        mi = (
            await self.db.execute(
                select(MenuItem).where(
                    MenuItem.id == item_input.menu_item_id,
                    MenuItem.outlet_id == order.outlet_id,
                    MenuItem.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if mi is None or not mi.is_active or not mi.is_available:
            raise ValidationDomainError(
                f"Menu item {item_input.menu_item_id} is unavailable.",
                code="MENU_ITEM_UNAVAILABLE",
            )

        unit_price = mi.selling_price
        variant_name: Optional[str] = None
        if item_input.menu_variant_id is not None:
            mv = (
                await self.db.execute(
                    select(MenuVariant).where(
                        MenuVariant.id == item_input.menu_variant_id,
                        MenuVariant.menu_item_id == mi.id,
                    )
                )
            ).scalar_one_or_none()
            if mv is None or not mv.is_available:
                raise ValidationDomainError("Selected menu variant is unavailable.")
            unit_price = mv.selling_price
            variant_name = mv.name

        oi = OrderItem(
            order_id=order.id,
            menu_item_id=mi.id,
            menu_variant_id=item_input.menu_variant_id,
            kitchen_station_id=mi.kitchen_station_id,
            item_name_snapshot=mi.name,
            variant_name_snapshot=variant_name,
            quantity=round_money(item_input.quantity),
            unit_price=round_money(unit_price),
            modifiers_total=ZERO,
            discount_amount=ZERO,
            tax_category_id=mi.tax_category_id,
            taxable_amount=ZERO,
            line_total=ZERO,
            special_instructions=item_input.special_instructions,
            kot_status="NEW",
        )
        self.db.add(oi)
        await self.db.flush()

        mod_sum = ZERO
        for mod_in in item_input.modifiers:
            addon = (
                await self.db.execute(
                    select(MenuAddon).where(
                        MenuAddon.id == mod_in.menu_addon_id,
                        MenuAddon.outlet_id == order.outlet_id,
                        MenuAddon.is_active.is_(True),
                    )
                )
            ).scalar_one_or_none()
            if addon is None:
                raise NotFoundError(f"Menu addon {mod_in.menu_addon_id} not found.")
            total_mod_price = round_money(addon.price * Decimal(mod_in.quantity))
            mod_sum = round_money(mod_sum + total_mod_price)
            self.db.add(
                OrderItemModifier(
                    order_item_id=oi.id,
                    menu_addon_id=addon.id,
                    name_snapshot=addon.name,
                    quantity=mod_in.quantity,
                    unit_price=round_money(addon.price),
                    total_price=total_mod_price,
                )
            )

        oi.modifiers_total = mod_sum
        await self.db.flush()
        return oi

    async def _recalculate_order(self, order: Order) -> None:
        await self.db.flush()
        outlet = (
            await self.db.execute(
                select(RestaurantOutlet).where(RestaurantOutlet.id == order.outlet_id)
            )
        ).scalar_one()
        items = (
            (await self.db.execute(select(OrderItem).where(OrderItem.order_id == order.id)))
            .scalars()
            .all()
        )

        subtotal = ZERO
        tax_total = ZERO
        today = utc_now().date()

        for oi in items:
            if oi.kot_status == "CANCELLED":
                continue
            line_base = round_money((oi.unit_price + oi.modifiers_total) * oi.quantity)
            taxable = round_money(max(ZERO, line_base - oi.discount_amount))
            gst = await calculate_gst_for_amount(
                self.db,
                tax_category_id=oi.tax_category_id,
                unit_price=oi.unit_price,
                taxable_amount=taxable,
                as_of_date=today,
            )
            oi.taxable_amount = taxable
            oi.cgst_amount = gst.cgst_amount
            oi.sgst_amount = gst.sgst_amount
            oi.igst_amount = gst.igst_amount
            oi.cess_amount = gst.cess_amount
            oi.line_total = round_money(taxable + gst.total_tax)

            subtotal = round_money(subtotal + line_base)
            tax_total = round_money(tax_total + gst.total_tax)

        net_after_discount = round_money(max(ZERO, subtotal - order.discount_amount))
        service_charge = round_money(net_after_discount * outlet.service_charge_percent / HUNDRED)

        order.subtotal = subtotal
        order.service_charge_amount = service_charge
        order.tax_amount = tax_total
        order.grand_total = round_money(net_after_discount + service_charge + tax_total)
        await self.db.flush()

    async def list_orders(
        self,
        *,
        outlet_id: int,
        status: Optional[str] = None,
        order_type: Optional[str] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[List[OrderRead], PaginationMeta]:
        items, meta = await self.orders.list_orders(
            outlet_id=outlet_id,
            status=status,
            order_type=order_type,
            page=page,
            page_size=page_size,
        )
        return [OrderRead.model_validate(o) for o in items], meta

    async def get_order(self, order_id: int) -> OrderRead:
        order = await self.orders.get_detail(order_id)
        if order is None:
            raise NotFoundError("Order not found.", code="ORDER_NOT_FOUND")
        return OrderRead.model_validate(order)

    async def create_order(self, *, payload: OrderCreate, actor_id: int) -> OrderRead:
        if payload.idempotency_key:
            existing = (
                await self.db.execute(
                    select(Order).where(
                        Order.outlet_id == payload.outlet_id,
                        Order.idempotency_key == payload.idempotency_key,
                    )
                )
            ).scalar_one_or_none()
            if existing is not None:
                return await self.get_order(existing.id)

        outlet = (
            await self.db.execute(
                select(RestaurantOutlet).where(RestaurantOutlet.id == payload.outlet_id)
            )
        ).scalar_one_or_none()
        if outlet is None or not outlet.is_active:
            raise NotFoundError("Restaurant outlet not found.", code="OUTLET_NOT_FOUND")

        guest_folio_id: Optional[int] = None
        guest_id: Optional[int] = None
        room_id = payload.room_id

        if payload.order_type == "DINE_IN":
            assert payload.table_id is not None
            tbl = await self.tables.lock_table(payload.table_id)
            if tbl is None or tbl.outlet_id != payload.outlet_id:
                raise NotFoundError("Table not found.", code="TABLE_NOT_FOUND")
            if tbl.status == "OUT_OF_SERVICE":
                raise ConflictError("Table is OUT_OF_SERVICE.")
            if tbl.current_order_id is not None:
                raise ConflictError(
                    "Table already has an active order.",
                    code="TABLE_ALREADY_OCCUPIED",
                )

        if payload.order_type == "ROOM_SERVICE":
            assert payload.reservation_id is not None
            res = (
                await self.db.execute(
                    select(Reservation).where(Reservation.id == payload.reservation_id)
                )
            ).scalar_one_or_none()
            if res is None or res.status != "CHECKED_IN":
                raise ValidationDomainError(
                    "Room service orders are only allowed against active CHECKED_IN stays.",
                    code="INVALID_ROOM_SERVICE_STAY",
                )
            folio = await self.folios.get_by_reservation(res.id)
            if folio is None or folio.status != "OPEN":
                raise ValidationDomainError(
                    "No OPEN guest folio found for this stay.",
                    code="NO_OPEN_FOLIO",
                )
            guest_folio_id = folio.id
            guest_id = res.primary_guest_id
            if room_id is not None:
                room = (
                    await self.db.execute(select(Room).where(Room.id == room_id))
                ).scalar_one_or_none()
                if room is None:
                    raise NotFoundError("Room not found.")

        order_num = await DocumentSequenceService.next_number(
            self.db,
            property_id=payload.property_id,
            doc_type="ORDER",
            default_prefix="ORD-",
            padding=6,
        )
        order = Order(
            property_id=payload.property_id,
            outlet_id=payload.outlet_id,
            order_number=order_num,
            order_type=payload.order_type,
            status="OPEN",
            table_id=payload.table_id,
            reservation_id=payload.reservation_id,
            room_id=room_id,
            guest_folio_id=guest_folio_id,
            guest_id=guest_id,
            customer_name=payload.customer_name,
            customer_phone=payload.customer_phone,
            pickup_time=payload.pickup_time,
            guest_count=payload.guest_count,
            waiter_id=payload.waiter_id or actor_id,
            special_instructions=payload.special_instructions,
            idempotency_key=payload.idempotency_key,
            created_by=actor_id,
        )
        self.db.add(order)
        await self.db.flush()

        for item_in in payload.items:
            await self._add_item_to_order(order=order, item_input=item_in)

        await self._recalculate_order(order)

        if payload.order_type == "DINE_IN" and payload.table_id is not None:
            tbl = await self.tables.lock_table(payload.table_id)
            assert tbl is not None
            tbl.current_order_id = order.id
            tbl.status = "ORDER_PLACED" if payload.items else "OCCUPIED"
            tbl.assigned_waiter_id = order.waiter_id
            tbl.occupied_since = utc_now()

        self.db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=None,
                to_status="OPEN",
                event_action="ORDER_CREATED",
                changed_by=actor_id,
            )
        )
        await self.db.commit()
        return await self.get_order(order.id)

    async def add_items(
        self, *, order_id: int, items: List[OrderItemInput], actor_id: int
    ) -> OrderRead:
        order = await self.orders.get_detail(order_id, lock=True)
        if order is None:
            raise NotFoundError("Order not found.", code="ORDER_NOT_FOUND")
        if order.status in {"BILLED", "SETTLED", "CANCELLED"}:
            raise ValidationDomainError(f"Cannot add items to {order.status} order.")

        for item_in in items:
            await self._add_item_to_order(order=order, item_input=item_in)

        await self._recalculate_order(order)
        if order.table_id is not None:
            tbl = await self.tables.lock_table(order.table_id)
            if tbl and tbl.status == "OCCUPIED":
                tbl.status = "ORDER_PLACED"

        self.db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=order.status,
                to_status=order.status,
                event_action="ITEMS_ADDED",
                notes=f"Added {len(items)} item(s)",
                changed_by=actor_id,
            )
        )
        await self.db.commit()
        return await self.get_order(order.id)

    async def update_item_quantity(
        self, *, order_id: int, item_id: int, payload: OrderItemQtyUpdate, actor_id: int
    ) -> OrderRead:
        order = await self.orders.get_detail(order_id, lock=True)
        if order is None:
            raise NotFoundError("Order not found.")
        if order.status in {"BILLED", "SETTLED", "CANCELLED"}:
            raise ValidationDomainError("Order is finalized and cannot be modified.")
        oi = next((i for i in order.items if i.id == item_id), None)
        if oi is None or oi.kot_status == "CANCELLED":
            raise NotFoundError("Order item not found.")

        oi.quantity = round_money(payload.quantity)
        if payload.special_instructions is not None:
            oi.special_instructions = payload.special_instructions
        await self._recalculate_order(order)
        self.db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=order.status,
                to_status=order.status,
                event_action="ITEM_QUANTITY_UPDATED",
                notes=f"Item {item_id} qty -> {oi.quantity}",
                changed_by=actor_id,
            )
        )
        await self.db.commit()
        return await self.get_order(order.id)

    async def apply_discount(
        self, *, order_id: int, payload: OrderDiscountRequest, actor_id: int, organization_id: int
    ) -> OrderRead:
        order = await self.orders.get_detail(order_id, lock=True)
        if order is None:
            raise NotFoundError("Order not found.")
        if payload.discount_amount > order.subtotal:
            raise ValidationDomainError("Discount cannot exceed order subtotal.")
        order.discount_amount = round_money(payload.discount_amount)
        await self._recalculate_order(order)
        await AuditService.record(
            self.db,
            organization_id=organization_id,
            property_id=order.property_id,
            user_id=actor_id,
            action="POS_DISCOUNT_APPLIED",
            entity_type="order",
            entity_id=str(order.id),
            after_state={"discount_amount": str(order.discount_amount)},
            reason=payload.reason,
        )
        await self.db.commit()
        return await self.get_order(order.id)

    async def hold_or_resume(self, *, order_id: int, hold: bool, actor_id: int) -> OrderRead:
        order = await self.orders.get_detail(order_id, lock=True)
        if order is None:
            raise NotFoundError("Order not found.")
        prev = order.status
        if hold:
            if order.status not in {"OPEN", "IN_KITCHEN"}:
                raise ValidationDomainError("Only OPEN/IN_KITCHEN orders can be held.")
            order.status = "HELD"
        else:
            if order.status != "HELD":
                raise ValidationDomainError("Order is not HELD.")
            order.status = "OPEN"

        self.db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=prev,
                to_status=order.status,
                event_action="ORDER_HELD" if hold else "ORDER_RESUMED",
                changed_by=actor_id,
            )
        )
        await self.db.commit()
        return await self.get_order(order.id)

    async def transfer_table(
        self, *, order_id: int, payload: OrderTransferRequest, actor_id: int
    ) -> OrderRead:
        order = await self.orders.get_detail(order_id, lock=True)
        if order is None or order.order_type != "DINE_IN":
            raise ValidationDomainError("Only DINE_IN orders can be transferred between tables.")
        target = await self.tables.lock_table(payload.target_table_id)
        if target is None or target.outlet_id != order.outlet_id:
            raise NotFoundError("Target table not found.")
        if target.current_order_id is not None:
            raise ConflictError("Target table already has an active order.")

        old_table_id = order.table_id
        if old_table_id is not None:
            old_tbl = await self.tables.lock_table(old_table_id)
            if old_tbl is not None:
                old_tbl.current_order_id = None
                old_tbl.status = "AVAILABLE"
                old_tbl.occupied_since = None

        target.current_order_id = order.id
        target.status = "ORDER_PLACED"
        target.assigned_waiter_id = order.waiter_id
        target.occupied_since = utc_now()
        order.table_id = target.id

        self.db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=order.status,
                to_status=order.status,
                event_action="TABLE_TRANSFERRED",
                notes=f"Table {old_table_id} -> {target.id}",
                changed_by=actor_id,
            )
        )
        await self.db.commit()
        return await self.get_order(order.id)

    async def merge_orders(
        self, *, target_order_id: int, payload: OrderMergeRequest, actor_id: int
    ) -> OrderRead:
        if target_order_id == payload.source_order_id:
            raise ValidationDomainError("Cannot merge an order into itself.")
        target = await self.orders.get_detail(target_order_id, lock=True)
        source = await self.orders.get_detail(payload.source_order_id, lock=True)
        if target is None or source is None:
            raise NotFoundError("Source or target order not found.")
        if target.outlet_id != source.outlet_id:
            raise ValidationDomainError("Orders must belong to the same outlet.")

        for oi in list(source.items):
            if oi.kot_status != "CANCELLED":
                oi.order_id = target.id
        if source.table_id is not None:
            src_tbl = await self.tables.lock_table(source.table_id)
            if src_tbl is not None:
                src_tbl.current_order_id = None
                src_tbl.status = "AVAILABLE"
                src_tbl.occupied_since = None

        source.status = "CANCELLED"
        source.cancellation_reason = f"Merged into order {target.order_number}"
        source.cancelled_by = actor_id
        target.guest_count += source.guest_count

        await self._recalculate_order(target)
        self.db.add(
            OrderStatusHistory(
                order_id=target.id,
                from_status=target.status,
                to_status=target.status,
                event_action="ORDERS_MERGED",
                notes=f"Merged {source.order_number}",
                changed_by=actor_id,
            )
        )
        await self.db.commit()
        return await self.get_order(target.id)

    async def split_order(
        self, *, order_id: int, payload: OrderSplitRequest, actor_id: int
    ) -> Tuple[OrderRead, OrderRead]:
        source = await self.orders.get_detail(order_id, lock=True)
        if source is None:
            raise NotFoundError("Order not found.")
        move_ids = set(payload.item_ids)
        active_items = [oi for oi in source.items if oi.kot_status != "CANCELLED"]
        moving = [oi for oi in active_items if oi.id in move_ids]
        if not moving or len(moving) == len(active_items):
            raise ValidationDomainError("Split must move a non-empty subset of active order items.")

        new_order_num = await DocumentSequenceService.next_number(
            self.db,
            property_id=source.property_id,
            doc_type="ORDER",
            default_prefix="ORD-",
            padding=6,
        )
        child = Order(
            property_id=source.property_id,
            outlet_id=source.outlet_id,
            order_number=new_order_num,
            order_type=source.order_type,
            status=source.status,
            table_id=payload.target_table_id,
            reservation_id=source.reservation_id,
            room_id=source.room_id,
            guest_folio_id=source.guest_folio_id,
            guest_id=source.guest_id,
            guest_count=1,
            waiter_id=source.waiter_id,
            created_by=actor_id,
        )
        self.db.add(child)
        await self.db.flush()

        for oi in moving:
            oi.order_id = child.id

        await self._recalculate_order(source)
        await self._recalculate_order(child)
        self.db.add(
            OrderStatusHistory(
                order_id=source.id,
                from_status=source.status,
                to_status=source.status,
                event_action="ORDER_SPLIT",
                notes=f"Split {len(moving)} item(s) to {new_order_num}",
                changed_by=actor_id,
            )
        )
        await self.db.commit()
        return await self.get_order(source.id), await self.get_order(child.id)

    async def cancel_order_or_item(
        self,
        *,
        order_id: int,
        payload: OrderCancelRequest,
        actor_id: int,
        organization_id: int,
    ) -> OrderRead:
        order = await self.orders.get_detail(order_id, lock=True)
        if order is None:
            raise NotFoundError("Order not found.")
        if order.status in {"BILLED", "SETTLED", "CANCELLED"}:
            raise ValidationDomainError(f"Order in status {order.status} cannot be cancelled.")

        outlet = (
            await self.db.execute(
                select(RestaurantOutlet).where(RestaurantOutlet.id == order.outlet_id)
            )
        ).scalar_one()

        cancelled_items: List[OrderItem] = []
        if payload.item_id is not None:
            oi = next((i for i in order.items if i.id == payload.item_id), None)
            if oi is None:
                raise NotFoundError("Order item not found.")
            oi.kot_status = "CANCELLED"
            oi.cancellation_reason = payload.reason
            oi.cancelled_by = actor_id
            cancelled_items.append(oi)
            action = "ORDER_ITEM_CANCELLED"
        else:
            prev = order.status
            order.status = "CANCELLED"
            order.cancellation_reason = payload.reason
            order.cancelled_by = actor_id
            for oi in order.items:
                if oi.kot_status != "CANCELLED":
                    oi.kot_status = "CANCELLED"
                    oi.cancellation_reason = payload.reason
                    oi.cancelled_by = actor_id
                    cancelled_items.append(oi)
            if order.table_id is not None:
                tbl = await self.tables.lock_table(order.table_id)
                if tbl and tbl.current_order_id == order.id:
                    tbl.current_order_id = None
                    tbl.status = "AVAILABLE"
                    tbl.occupied_since = None
            action = "ORDER_CANCELLED"
            self.db.add(
                OrderStatusHistory(
                    order_id=order.id,
                    from_status=prev,
                    to_status="CANCELLED",
                    event_action=action,
                    notes=payload.reason,
                    changed_by=actor_id,
                )
            )

        await InventoryService(self.db).reverse_for_order_items(
            property_id=order.property_id,
            branch_id=outlet.branch_id,
            order_items=cancelled_items,
            actor_id=actor_id,
            reason=payload.reason,
        )
        await self._recalculate_order(order)
        await AuditService.record(
            self.db,
            organization_id=organization_id,
            property_id=order.property_id,
            user_id=actor_id,
            action=action,
            entity_type="order",
            entity_id=str(order.id),
            reason=payload.reason,
        )
        await self.db.commit()
        return await self.get_order(order.id)

    async def generate_kot(
        self, *, order_id: int, payload: KotGenerateRequest, actor_id: int
    ) -> List[KitchenTicketRead]:
        order = await self.orders.get_detail(order_id, lock=True)
        if order is None:
            raise NotFoundError("Order not found.")

        # Idempotent return if same KOT idempotency key already generated tickets
        existing_for_key = (
            (
                await self.db.execute(
                    select(KitchenTicket).where(
                        KitchenTicket.outlet_id == order.outlet_id,
                        KitchenTicket.idempotency_key.like(f"{payload.idempotency_key}%"),
                    )
                )
            )
            .scalars()
            .all()
        )
        if existing_for_key:
            loaded = [await self.tickets.get_detail(t.id) for t in existing_for_key]
            return [serialize_kds_ticket(t) for t in loaded if t is not None]

        new_items = [oi for oi in order.items if oi.kot_status == "NEW"]
        if not new_items:
            raise ValidationDomainError("No unsent items available to generate KOT.")

        table_label = order.order_number
        if order.order_type == "DINE_IN" and order.table_id is not None:
            tbl = await self.tables.lock_table(order.table_id)
            if tbl is not None:
                table_label = f"T-{tbl.table_number}"
                tbl.status = "WAITING_FOR_FOOD"
        elif order.order_type == "ROOM_SERVICE":
            table_label = f"Room {order.room_id or order.reservation_id}"
        else:
            table_label = f"Takeaway {order.order_number}"

        by_station: Dict[int, List[OrderItem]] = defaultdict(list)
        for oi in new_items:
            by_station[oi.kitchen_station_id].append(oi)

        outlet_id_val = order.outlet_id
        created_tickets: List[KitchenTicket] = []
        for station_id, station_items in by_station.items():
            ticket_num = await DocumentSequenceService.next_number(
                self.db,
                property_id=order.property_id,
                doc_type="KOT",
                default_prefix="KOT-",
                padding=6,
            )
            ticket = KitchenTicket(
                outlet_id=outlet_id_val,
                order_id=order.id,
                kitchen_station_id=station_id,
                ticket_number=ticket_num,
                status="PENDING",
                priority=payload.priority,
                table_label=table_label,
                idempotency_key=f"{payload.idempotency_key}:{station_id}",
            )
            self.db.add(ticket)
            try:
                await self.db.flush()
            except IntegrityError:
                await self.db.rollback()
                winner = (
                    (
                        await self.db.execute(
                            select(KitchenTicket).where(
                                KitchenTicket.outlet_id == outlet_id_val,
                                KitchenTicket.idempotency_key.like(f"{payload.idempotency_key}%"),
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                if winner:
                    loaded_w = [await self.tickets.get_detail(t.id) for t in winner]
                    return [serialize_kds_ticket(t) for t in loaded_w if t is not None]
                raise

            for oi in station_items:
                oi.kot_status = "SENT_TO_KITCHEN"
                self.db.add(
                    KitchenTicketItem(
                        kitchen_ticket_id=ticket.id,
                        order_item_id=oi.id,
                        quantity=oi.quantity,
                        status="PENDING",
                        prep_notes=oi.special_instructions,
                    )
                )

            self.db.add(
                KotPrintLog(
                    kitchen_ticket_id=ticket.id,
                    print_type="INITIAL",
                    printed_by=actor_id,
                )
            )
            created_tickets.append(ticket)

        order.status = "IN_KITCHEN"
        outlet = (
            await self.db.execute(
                select(RestaurantOutlet).where(RestaurantOutlet.id == order.outlet_id)
            )
        ).scalar_one()
        if outlet.inventory_deduction_mode == "ON_KOT_CONFIRM":
            await InventoryService(self.db).deduct_for_order_items(
                property_id=order.property_id,
                branch_id=outlet.branch_id,
                order_items=new_items,
                allow_negative_stock=outlet.allow_negative_stock,
                actor_id=actor_id,
            )

        self.db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status="OPEN",
                to_status="IN_KITCHEN",
                event_action="KOT_GENERATED",
                notes=f"Generated {len(created_tickets)} ticket(s)",
                changed_by=actor_id,
            )
        )
        await self.db.commit()

        dtos: List[KitchenTicketRead] = []
        for t in created_tickets:
            loaded = await self.tickets.get_detail(t.id)
            if loaded is not None:
                dto = serialize_kds_ticket(loaded)
                dtos.append(dto)
                await ws_manager.broadcast_event(
                    [
                        ws_manager.kds_channel(order.outlet_id, None),
                        ws_manager.kds_channel(order.outlet_id, loaded.kitchen_station_id),
                        ws_manager.pos_channel(order.outlet_id),
                    ],
                    event_type="kds.ticket.created",
                    payload=dto.model_dump(mode="json"),
                )
        return dtos

    async def bill_order(self, *, order_id: int, actor_id: int) -> OrderRead:
        order = await self.orders.get_detail(order_id, lock=True)
        if order is None:
            raise NotFoundError("Order not found.")
        if order.status == "CANCELLED":
            raise ValidationDomainError("Cannot bill a cancelled order.")

        await self._recalculate_order(order)
        outlet = (
            await self.db.execute(
                select(RestaurantOutlet).where(RestaurantOutlet.id == order.outlet_id)
            )
        ).scalar_one()
        if outlet.inventory_deduction_mode == "ON_BILL_FINALIZE":
            active = [oi for oi in order.items if oi.kot_status != "CANCELLED"]
            await InventoryService(self.db).deduct_for_order_items(
                property_id=order.property_id,
                branch_id=outlet.branch_id,
                order_items=active,
                allow_negative_stock=outlet.allow_negative_stock,
                actor_id=actor_id,
            )

        prev = order.status
        order.status = "BILLED"

        if order.order_type == "DINE_IN" and order.table_id is not None:
            tbl = await self.tables.lock_table(order.table_id)
            if tbl is not None and tbl.current_order_id == order.id:
                tbl.status = "BILL_REQUESTED"

        # Room Service: automatically and idempotently transfer charges to Guest Folio
        if order.order_type == "ROOM_SERVICE" and order.guest_folio_id is not None:
            folio = await self.folios.get_detail(order.guest_folio_id, lock=True)
            if folio is None or folio.status != "OPEN":
                raise ValidationDomainError("Guest folio is not OPEN for room-service transfer.")
            existing_ft = (
                await self.db.execute(
                    select(FolioTransaction).where(
                        FolioTransaction.guest_folio_id == folio.id,
                        FolioTransaction.source_type == "POS_ORDER",
                        FolioTransaction.source_id == order.id,
                        FolioTransaction.transaction_type == "CHARGE",
                    )
                )
            ).scalar_one_or_none()
            if existing_ft is None:
                base_with_sc = round_money(
                    max(ZERO, order.subtotal - order.discount_amount) + order.service_charge_amount
                )
                self.db.add(
                    FolioTransaction(
                        guest_folio_id=folio.id,
                        property_id=order.property_id,
                        transaction_type="CHARGE",
                        source_type="POS_ORDER",
                        source_id=order.id,
                        description=f"Room Service ({order.order_number})",
                        base_amount=base_with_sc,
                        tax_amount=order.tax_amount,
                        net_amount=order.grand_total,
                        posted_by=actor_id,
                    )
                )
                order.posted_to_folio_at = utc_now()
                await FrontDeskService.recalculate_folio(self.db, folio)

        if prev != "BILLED":
            self.db.add(
                OrderStatusHistory(
                    order_id=order.id,
                    from_status=prev,
                    to_status="BILLED",
                    event_action="ORDER_BILLED",
                    changed_by=actor_id,
                )
            )
        await self.db.commit()
        return await self.get_order(order.id)


class KdsService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.tickets = KitchenTicketRepository(db)

    async def list_tickets(
        self,
        *,
        outlet_id: int,
        station_id: Optional[int] = None,
        status: Optional[str] = None,
        include_completed: bool = False,
    ) -> List[KitchenTicketRead]:
        rows = await self.tickets.list_tickets(
            outlet_id=outlet_id,
            station_id=station_id,
            status=status,
            include_completed=include_completed,
        )
        return [serialize_kds_ticket(t) for t in rows]

    async def transition_ticket(
        self, *, ticket_id: int, target_status: str, actor_id: int
    ) -> KitchenTicketRead:
        ticket = await self.tickets.get_detail(ticket_id, lock=True)
        if ticket is None:
            raise NotFoundError("Kitchen ticket not found.", code="KITCHEN_TICKET_NOT_FOUND")
        if ticket.status == "CANCELLED":
            raise ValidationDomainError("Cancelled kitchen tickets cannot transition.")

        # Idempotent no-op if already at target status
        if ticket.status == target_status:
            return serialize_kds_ticket(ticket)

        allowed_prev = {
            "ACCEPTED": {"PENDING"},
            "PREPARING": {"PENDING", "ACCEPTED"},
            "READY": {"ACCEPTED", "PREPARING"},
            "SERVED": {"READY"},
        }
        if ticket.status not in allowed_prev.get(target_status, set()):
            raise ValidationDomainError(
                f"Cannot transition ticket from {ticket.status} to {target_status}.",
                code="INVALID_KDS_TRANSITION",
            )

        now = utc_now()
        ticket.status = target_status
        if target_status == "ACCEPTED":
            ticket.accepted_at = now
            ticket.accepted_by = actor_id
        elif target_status == "PREPARING":
            if ticket.accepted_at is None:
                ticket.accepted_at = now
                ticket.accepted_by = actor_id
            ticket.preparing_at = now
        elif target_status == "READY":
            ticket.ready_at = now
        elif target_status == "SERVED":
            ticket.served_at = now

        for kti in ticket.items:
            if kti.status != "CANCELLED":
                kti.status = target_status
                if target_status == "READY":
                    kti.ready_at = now
                if kti.order_item:
                    oi_map = {
                        "ACCEPTED": "SENT_TO_KITCHEN",
                        "PREPARING": "PREPARING",
                        "READY": "READY",
                        "SERVED": "SERVED",
                    }
                    kti.order_item.kot_status = oi_map[target_status]

        if target_status in {"READY", "SERVED"}:
            order = (
                await self.db.execute(select(Order).where(Order.id == ticket.order_id))
            ).scalar_one()
            if order.status not in {"BILLED", "SETTLED", "CANCELLED"}:
                order.status = target_status

        await self.db.commit()
        loaded = await self.tickets.get_detail(ticket.id)
        assert loaded is not None
        dto = serialize_kds_ticket(loaded)

        await ws_manager.broadcast_event(
            [
                ws_manager.kds_channel(loaded.outlet_id, None),
                ws_manager.kds_channel(loaded.outlet_id, loaded.kitchen_station_id),
                ws_manager.pos_channel(loaded.outlet_id),
            ],
            event_type="kds.ticket.updated",
            payload=dto.model_dump(mode="json"),
        )
        return dto
