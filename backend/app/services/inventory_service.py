"""Inventory, Recipe Deduction, Stock Movements, Wastage, Transfers & Procurement Services."""

from datetime import timedelta
from decimal import Decimal
from typing import List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.decimal_utils import HUNDRED, ZERO, round_money, round_qty
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.security import utc_now
from app.models.auth import Branch
from app.models.inventory import (
    GoodsReceivedNote,
    GoodsReceivedNoteItem,
    InventoryAdjustment,
    InventoryBatch,
    InventoryCategory,
    InventoryItem,
    PurchaseOrder,
    PurchaseOrderItem,
    Recipe,
    RecipeItem,
    StockBalance,
    StockMovement,
    StockTransfer,
    StockTransferItem,
    Supplier,
    VendorPayment,
)
from app.models.pos import OrderItem
from app.repositories.inventory import (
    InventoryItemRepository,
    PurchaseOrderRepository,
    StockMovementRepository,
    get_or_lock_stock_balance,
    list_inventory_categories,
    list_recipes_for_outlet,
    list_suppliers,
)
from app.schemas.common import PaginationMeta
from app.schemas.inventory import (
    GrnCreate,
    GrnRead,
    InventoryAdjustmentCreate,
    InventoryAdjustmentRead,
    InventoryAlertsResponse,
    InventoryBatchAlert,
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
from app.services.audit_service import AuditService
from app.services.sequence_service import DocumentSequenceService


class InventoryService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.items = InventoryItemRepository(db)
        self.movements = StockMovementRepository(db)

    # --- Categories & Items ---
    async def list_categories(self, organization_id: int) -> List[InventoryCategoryRead]:
        return [
            InventoryCategoryRead.model_validate(c)
            for c in await list_inventory_categories(self.db, organization_id)
        ]

    async def create_category(
        self, *, organization_id: int, payload: InventoryCategoryCreate
    ) -> InventoryCategoryRead:
        cat = InventoryCategory(
            organization_id=organization_id,
            parent_id=payload.parent_id,
            name=payload.name.strip(),
            category_type=payload.category_type,
        )
        self.db.add(cat)
        await self.db.commit()
        await self.db.refresh(cat)
        return InventoryCategoryRead.model_validate(cat)

    async def list_items(
        self, *, organization_id: int, category_id: Optional[int] = None
    ) -> List[InventoryItemRead]:
        rows = await self.items.list_items(organization_id=organization_id, category_id=category_id)
        return [InventoryItemRead.model_validate(i) for i in rows]

    async def create_item(
        self, *, organization_id: int, payload: InventoryItemCreate
    ) -> InventoryItemRead:
        existing = (
            await self.db.execute(
                select(InventoryItem).where(
                    InventoryItem.organization_id == organization_id,
                    InventoryItem.sku == payload.sku.strip().upper(),
                    InventoryItem.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError("Inventory SKU already exists.", code="INVENTORY_SKU_EXISTS")

        item = InventoryItem(
            organization_id=organization_id,
            category_id=payload.category_id,
            sku=payload.sku.strip().upper(),
            name=payload.name.strip(),
            unit_of_measure=payload.unit_of_measure,
            reorder_level=payload.reorder_level,
            reorder_quantity=payload.reorder_quantity,
            standard_cost=payload.standard_cost,
            track_expiry=payload.track_expiry,
        )
        self.db.add(item)
        await self.db.commit()
        await self.db.refresh(item)
        return InventoryItemRead.model_validate(item)

    # --- Stock Balances, Alerts & Movements ---
    async def list_stock(
        self, *, property_id: int, branch_id: Optional[int] = None
    ) -> List[StockBalanceRead]:
        stmt = (
            select(StockBalance, InventoryItem)
            .join(InventoryItem, StockBalance.inventory_item_id == InventoryItem.id)
            .where(StockBalance.property_id == property_id)
            .order_by(InventoryItem.name.asc())
        )
        if branch_id is not None:
            stmt = stmt.where(StockBalance.branch_id == branch_id)
        rows = (await self.db.execute(stmt)).all()
        result: List[StockBalanceRead] = []
        for sb, ii in rows:
            dto = StockBalanceRead.model_validate(sb)
            dto.item_name = ii.name
            dto.sku = ii.sku
            dto.unit_of_measure = ii.unit_of_measure
            dto.reorder_level = ii.reorder_level
            result.append(dto)
        return result

    async def list_movements(
        self,
        *,
        property_id: int,
        branch_id: Optional[int] = None,
        inventory_item_id: Optional[int] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[List[StockMovementRead], PaginationMeta]:
        items, meta = await self.movements.list_movements(
            property_id=property_id,
            branch_id=branch_id,
            inventory_item_id=inventory_item_id,
            page=page,
            page_size=page_size,
        )
        return [StockMovementRead.model_validate(m) for m in items], meta

    async def get_alerts(
        self, *, property_id: int, branch_id: Optional[int] = None, expiry_days: int = 7
    ) -> InventoryAlertsResponse:
        balances = await self.list_stock(property_id=property_id, branch_id=branch_id)
        low_stock = [
            b
            for b in balances
            if b.reorder_level is not None and b.quantity_on_hand <= b.reorder_level
        ]

        cutoff = utc_now().date() + timedelta(days=expiry_days)
        batch_stmt = select(InventoryBatch).where(
            InventoryBatch.expiry_date.is_not(None),
            InventoryBatch.expiry_date <= cutoff,
            InventoryBatch.remaining_quantity > Decimal("0.000"),
        )
        if branch_id is not None:
            batch_stmt = batch_stmt.where(InventoryBatch.branch_id == branch_id)
        batches = (await self.db.execute(batch_stmt)).scalars().all()
        return InventoryAlertsResponse(
            low_stock_items=low_stock,
            expiring_batches=[InventoryBatchAlert.model_validate(b) for b in batches],
        )

    # --- Core Atomic Stock Mutation Engine ---
    async def apply_stock_change(
        self,
        *,
        property_id: int,
        branch_id: int,
        inventory_item_id: int,
        quantity_delta: Decimal,
        movement_type: str,
        reference_type: str,
        reference_id: int,
        unit_cost: Optional[Decimal] = None,
        batch_id: Optional[int] = None,
        allow_negative_stock: bool = False,
        notes: Optional[str] = None,
        actor_id: int,
    ) -> Optional[StockMovement]:
        # Idempotency check on (branch_id, movement_type, reference_type, reference_id, item)
        existing = (
            await self.db.execute(
                select(StockMovement).where(
                    StockMovement.branch_id == branch_id,
                    StockMovement.movement_type == movement_type,
                    StockMovement.reference_type == reference_type,
                    StockMovement.reference_id == reference_id,
                    StockMovement.inventory_item_id == inventory_item_id,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

        item = await self.items.get_by_id(inventory_item_id)
        if item is None:
            raise NotFoundError(f"Inventory item {inventory_item_id} not found.")

        bal = await get_or_lock_stock_balance(
            self.db,
            property_id=property_id,
            branch_id=branch_id,
            inventory_item_id=inventory_item_id,
        )
        delta = round_qty(quantity_delta)
        new_qty = round_qty(bal.quantity_on_hand + delta)
        if new_qty < Decimal("0.000") and not allow_negative_stock:
            raise ValidationDomainError(
                f"Insufficient stock for {item.name}: available {bal.quantity_on_hand}, "
                f"requested {abs(delta)}.",
                code="INSUFFICIENT_STOCK",
            )

        effective_cost = (
            unit_cost
            if unit_cost is not None
            else (
                bal.average_unit_cost
                if bal.average_unit_cost > Decimal("0.0000")
                else item.standard_cost
            )
        )

        # Update weighted average unit cost on stock additions
        if delta > Decimal("0.000") and unit_cost is not None and new_qty > Decimal("0.000"):
            prev_val = bal.quantity_on_hand * bal.average_unit_cost
            add_val = delta * unit_cost
            bal.average_unit_cost = (prev_val + add_val) / new_qty

        # FEFO batch deduction if tracking expiry on outward movement
        used_batch_id = batch_id
        if delta < Decimal("0.000") and batch_id is None and item.track_expiry:
            rem_to_deduct = abs(delta)
            batches = (
                (
                    await self.db.execute(
                        select(InventoryBatch)
                        .where(
                            InventoryBatch.branch_id == branch_id,
                            InventoryBatch.inventory_item_id == inventory_item_id,
                            InventoryBatch.remaining_quantity > Decimal("0.000"),
                        )
                        .order_by(InventoryBatch.expiry_date.asc(), InventoryBatch.id.asc())
                        .with_for_update()
                    )
                )
                .scalars()
                .all()
            )
            for b in batches:
                if rem_to_deduct <= Decimal("0.000"):
                    break
                take = min(b.remaining_quantity, rem_to_deduct)
                b.remaining_quantity = round_qty(b.remaining_quantity - take)
                rem_to_deduct = round_qty(rem_to_deduct - take)
                if used_batch_id is None:
                    used_batch_id = b.id
        elif batch_id is not None and delta < Decimal("0.000"):
            batch = (
                await self.db.execute(
                    select(InventoryBatch).where(InventoryBatch.id == batch_id).with_for_update()
                )
            ).scalar_one_or_none()
            if batch is not None:
                batch.remaining_quantity = round_qty(
                    max(Decimal("0.000"), batch.remaining_quantity + delta)
                )

        bal.quantity_on_hand = new_qty
        movement = StockMovement(
            property_id=property_id,
            branch_id=branch_id,
            inventory_item_id=inventory_item_id,
            batch_id=used_batch_id,
            movement_type=movement_type,
            reference_type=reference_type,
            reference_id=reference_id,
            quantity_change=delta,
            balance_after=new_qty,
            unit_cost=effective_cost,
            notes=notes,
            created_by=actor_id,
        )
        self.db.add(movement)
        await self.db.flush()
        return movement

    # --- Adjustments & Wastage ---
    async def create_adjustment(
        self, *, payload: InventoryAdjustmentCreate, actor_id: int, organization_id: int
    ) -> InventoryAdjustmentRead:
        adj = InventoryAdjustment(
            property_id=payload.property_id,
            branch_id=payload.branch_id,
            inventory_item_id=payload.inventory_item_id,
            batch_id=payload.batch_id,
            adjustment_type=payload.adjustment_type,
            quantity_delta=round_qty(payload.quantity_delta),
            reason=payload.reason,
            approved_by=actor_id,
            created_by=actor_id,
        )
        self.db.add(adj)
        await self.db.flush()

        mtype = (
            "WASTAGE"
            if payload.adjustment_type in {"WASTAGE", "EXPIRY", "DAMAGE"}
            else ("ADJUSTMENT_ADD" if payload.quantity_delta >= 0 else "ADJUSTMENT_SUB")
        )
        await self.apply_stock_change(
            property_id=payload.property_id,
            branch_id=payload.branch_id,
            inventory_item_id=payload.inventory_item_id,
            quantity_delta=payload.quantity_delta,
            movement_type=mtype,
            reference_type="ADJUSTMENT",
            reference_id=adj.id,
            batch_id=payload.batch_id,
            notes=payload.reason,
            actor_id=actor_id,
        )
        await AuditService.record(
            self.db,
            organization_id=organization_id,
            property_id=payload.property_id,
            user_id=actor_id,
            action=f"INVENTORY_{payload.adjustment_type}",
            entity_type="inventory_adjustment",
            entity_id=str(adj.id),
            after_state={"delta": str(adj.quantity_delta)},
            reason=payload.reason,
        )
        await self.db.commit()
        await self.db.refresh(adj)
        return InventoryAdjustmentRead.model_validate(adj)

    # --- Inter-Branch Stock Transfers ---
    async def create_and_dispatch_transfer(
        self, *, organization_id: int, payload: StockTransferCreate, actor_id: int
    ) -> StockTransferRead:
        from_branch = (
            await self.db.execute(select(Branch).where(Branch.id == payload.from_branch_id))
        ).scalar_one_or_none()
        to_branch = (
            await self.db.execute(select(Branch).where(Branch.id == payload.to_branch_id))
        ).scalar_one_or_none()
        if from_branch is None or to_branch is None:
            raise NotFoundError("Source or destination branch not found.")

        tr_num = await DocumentSequenceService.next_number(
            self.db,
            property_id=from_branch.property_id,
            doc_type="TRANSFER",
            default_prefix="TRF-",
            padding=6,
        )
        tr = StockTransfer(
            organization_id=organization_id,
            from_branch_id=payload.from_branch_id,
            to_branch_id=payload.to_branch_id,
            transfer_number=tr_num,
            status="DISPATCHED",
            dispatched_at=utc_now(),
            created_by=actor_id,
        )
        self.db.add(tr)
        await self.db.flush()

        for item_in in payload.items:
            self.db.add(
                StockTransferItem(
                    stock_transfer_id=tr.id,
                    inventory_item_id=item_in.inventory_item_id,
                    quantity=round_qty(item_in.quantity),
                )
            )
            await self.apply_stock_change(
                property_id=from_branch.property_id,
                branch_id=from_branch.id,
                inventory_item_id=item_in.inventory_item_id,
                quantity_delta=-round_qty(item_in.quantity),
                movement_type="TRANSFER_OUT",
                reference_type="TRANSFER",
                reference_id=tr.id,
                notes=f"Transfer {tr_num} to branch {to_branch.code}",
                actor_id=actor_id,
            )

        await self.db.commit()
        await self.db.refresh(tr)
        return StockTransferRead.model_validate(tr)

    async def receive_transfer(self, *, transfer_id: int, actor_id: int) -> StockTransferRead:
        tr = (
            await self.db.execute(
                select(StockTransfer)
                .options(selectinload(StockTransfer.items))
                .where(StockTransfer.id == transfer_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if tr is None:
            raise NotFoundError("Stock transfer not found.")
        if tr.status != "DISPATCHED":
            raise ValidationDomainError("Only DISPATCHED transfers can be received.")

        to_branch = (
            await self.db.execute(select(Branch).where(Branch.id == tr.to_branch_id))
        ).scalar_one()

        for item in tr.items:
            await self.apply_stock_change(
                property_id=to_branch.property_id,
                branch_id=to_branch.id,
                inventory_item_id=item.inventory_item_id,
                quantity_delta=item.quantity,
                movement_type="TRANSFER_IN",
                reference_type="TRANSFER",
                reference_id=tr.id,
                notes=f"Received transfer {tr.transfer_number}",
                actor_id=actor_id,
            )

        tr.status = "RECEIVED"
        tr.received_at = utc_now()
        tr.received_by = actor_id
        await self.db.commit()
        await self.db.refresh(tr)
        return StockTransferRead.model_validate(tr)

    # --- Recipes & POS Order Deduction / Reversal ---
    async def list_recipes(self, outlet_id: int) -> List[RecipeRead]:
        rows = await list_recipes_for_outlet(self.db, outlet_id)
        return [RecipeRead.model_validate(r) for r in rows]

    async def create_recipe(self, payload: RecipeCreate) -> RecipeRead:
        existing = (
            await self.db.execute(
                select(Recipe).where(
                    Recipe.menu_item_id == payload.menu_item_id,
                    Recipe.menu_variant_id == payload.menu_variant_id,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError("Recipe already exists for this menu item/variant.")

        rec = Recipe(
            outlet_id=payload.outlet_id,
            menu_item_id=payload.menu_item_id,
            menu_variant_id=payload.menu_variant_id,
            yield_quantity=payload.yield_quantity,
            instructions=payload.instructions,
        )
        self.db.add(rec)
        await self.db.flush()
        for ri in payload.items:
            self.db.add(
                RecipeItem(
                    recipe_id=rec.id,
                    inventory_item_id=ri.inventory_item_id,
                    quantity=ri.quantity,
                    wastage_factor_percent=ri.wastage_factor_percent,
                )
            )
        await self.db.commit()
        rows = await list_recipes_for_outlet(self.db, payload.outlet_id)
        created = next(r for r in rows if r.id == rec.id)
        return RecipeRead.model_validate(created)

    async def _find_recipe_for_order_item(self, oi: OrderItem) -> Optional[Recipe]:
        if oi.menu_variant_id is not None:
            rec = (
                await self.db.execute(
                    select(Recipe)
                    .options(selectinload(Recipe.items))
                    .where(
                        Recipe.menu_item_id == oi.menu_item_id,
                        Recipe.menu_variant_id == oi.menu_variant_id,
                        Recipe.is_active.is_(True),
                    )
                )
            ).scalar_one_or_none()
            if rec is not None:
                return rec
        return (
            await self.db.execute(
                select(Recipe)
                .options(selectinload(Recipe.items))
                .where(
                    Recipe.menu_item_id == oi.menu_item_id,
                    Recipe.menu_variant_id.is_(None),
                    Recipe.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()

    async def deduct_for_order_items(
        self,
        *,
        property_id: int,
        branch_id: int,
        order_items: List[OrderItem],
        allow_negative_stock: bool,
        actor_id: int,
    ) -> None:
        """Deduct recipe ingredients atomically and idempotently for finalized/KOT order items."""
        for oi in order_items:
            if oi.kot_status == "CANCELLED" or oi.inventory_deducted:
                continue
            recipe = await self._find_recipe_for_order_item(oi)
            if recipe is None:
                continue
            multiplier = oi.quantity / recipe.yield_quantity
            for ri in recipe.items:
                wastage_mult = Decimal("1") + (ri.wastage_factor_percent / HUNDRED)
                qty_to_deduct = round_qty(ri.quantity * multiplier * wastage_mult)
                await self.apply_stock_change(
                    property_id=property_id,
                    branch_id=branch_id,
                    inventory_item_id=ri.inventory_item_id,
                    quantity_delta=-qty_to_deduct,
                    movement_type="SALE_DEDUCTION",
                    reference_type="ORDER_ITEM",
                    reference_id=oi.id,
                    allow_negative_stock=allow_negative_stock,
                    notes=f"Recipe deduction for {oi.item_name_snapshot}",
                    actor_id=actor_id,
                )
            oi.inventory_deducted = True
        await self.db.flush()

    async def reverse_for_order_items(
        self,
        *,
        property_id: int,
        branch_id: int,
        order_items: List[OrderItem],
        actor_id: int,
        reason: str,
    ) -> None:
        """Reverse previously deducted recipe stock when an order/item is cancelled."""
        for oi in order_items:
            if not oi.inventory_deducted:
                continue
            deductions = (
                (
                    await self.db.execute(
                        select(StockMovement).where(
                            StockMovement.branch_id == branch_id,
                            StockMovement.movement_type == "SALE_DEDUCTION",
                            StockMovement.reference_type == "ORDER_ITEM",
                            StockMovement.reference_id == oi.id,
                        )
                    )
                )
                .scalars()
                .all()
            )
            for mov in deductions:
                await self.apply_stock_change(
                    property_id=property_id,
                    branch_id=branch_id,
                    inventory_item_id=mov.inventory_item_id,
                    quantity_delta=abs(mov.quantity_change),
                    movement_type="ORDER_CANCEL_REVERSAL",
                    reference_type="ORDER_ITEM",
                    reference_id=oi.id,
                    allow_negative_stock=True,
                    notes=f"Cancelled order reversal: {reason}",
                    actor_id=actor_id,
                )
            oi.inventory_deducted = False
        await self.db.flush()


class ProcurementService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.pos = PurchaseOrderRepository(db)
        self.inv_service = InventoryService(db)

    async def list_suppliers(self, organization_id: int) -> List[SupplierRead]:
        return [
            SupplierRead.model_validate(s) for s in await list_suppliers(self.db, organization_id)
        ]

    async def create_supplier(
        self, *, organization_id: int, payload: SupplierCreate
    ) -> SupplierRead:
        sup = Supplier(
            organization_id=organization_id,
            code=payload.code.strip().upper(),
            name=payload.name.strip(),
            contact_person=payload.contact_person,
            phone=payload.phone.strip(),
            email=payload.email,
            gstin=payload.gstin,
            address=payload.address,
            payment_terms_days=payload.payment_terms_days,
        )
        self.db.add(sup)
        await self.db.commit()
        await self.db.refresh(sup)
        return SupplierRead.model_validate(sup)

    async def list_purchase_orders(self, property_id: int) -> List[PurchaseOrderRead]:
        rows = await self.pos.list_pos(property_id=property_id)
        return [PurchaseOrderRead.model_validate(p) for p in rows]

    async def create_purchase_order(
        self, *, payload: PurchaseOrderCreate, actor_id: int
    ) -> PurchaseOrderRead:
        po_num = await DocumentSequenceService.next_number(
            self.db,
            property_id=payload.property_id,
            doc_type="PO",
            default_prefix="PO-",
            padding=6,
        )
        po = PurchaseOrder(
            property_id=payload.property_id,
            branch_id=payload.branch_id,
            supplier_id=payload.supplier_id,
            po_number=po_num,
            status="DRAFT",
            order_date=payload.order_date,
            expected_delivery_date=payload.expected_delivery_date,
            notes=payload.notes,
            created_by=actor_id,
        )
        self.db.add(po)
        await self.db.flush()

        sub = ZERO
        tax_sum = ZERO
        for item_in in payload.items:
            base = round_money(item_in.ordered_quantity * item_in.unit_price)
            tax = round_money(base * item_in.tax_rate / HUNDRED)
            line_tot = round_money(base + tax)
            self.db.add(
                PurchaseOrderItem(
                    purchase_order_id=po.id,
                    inventory_item_id=item_in.inventory_item_id,
                    ordered_quantity=round_qty(item_in.ordered_quantity),
                    unit_price=item_in.unit_price,
                    tax_rate=item_in.tax_rate,
                    line_total=line_tot,
                )
            )
            sub = round_money(sub + base)
            tax_sum = round_money(tax_sum + tax)

        po.subtotal = sub
        po.tax_amount = tax_sum
        po.grand_total = round_money(sub + tax_sum)
        await self.db.commit()
        loaded = await self.pos.get_detail(po.id)
        assert loaded is not None
        return PurchaseOrderRead.model_validate(loaded)

    async def approve_purchase_order(
        self, *, po_id: int, actor_id: int, organization_id: int
    ) -> PurchaseOrderRead:
        po = await self.pos.get_detail(po_id, lock=True)
        if po is None:
            raise NotFoundError("Purchase order not found.")
        if po.status not in {"DRAFT", "PENDING_APPROVAL"}:
            raise ValidationDomainError(f"PO in status {po.status} cannot be approved.")
        po.status = "APPROVED"
        po.approved_by = actor_id
        po.approved_at = utc_now()
        await AuditService.record(
            self.db,
            organization_id=organization_id,
            property_id=po.property_id,
            user_id=actor_id,
            action="PURCHASE_ORDER_APPROVED",
            entity_type="purchase_order",
            entity_id=str(po.id),
        )
        await self.db.commit()
        loaded = await self.pos.get_detail(po.id)
        assert loaded is not None
        return PurchaseOrderRead.model_validate(loaded)

    async def receive_grn(self, *, payload: GrnCreate, actor_id: int) -> GrnRead:
        po = None
        if payload.purchase_order_id is not None:
            po = await self.pos.get_detail(payload.purchase_order_id, lock=True)
            if po is None:
                raise NotFoundError("Purchase order not found.")
            if po.status not in {"APPROVED", "PARTIALLY_RECEIVED"}:
                raise ValidationDomainError("GRN requires an APPROVED or PARTIALLY_RECEIVED PO.")

        grn_num = await DocumentSequenceService.next_number(
            self.db,
            property_id=payload.property_id,
            doc_type="GRN",
            default_prefix="GRN-",
            padding=6,
        )
        grn = GoodsReceivedNote(
            property_id=payload.property_id,
            branch_id=payload.branch_id,
            purchase_order_id=payload.purchase_order_id,
            supplier_id=payload.supplier_id,
            grn_number=grn_num,
            supplier_invoice_no=payload.supplier_invoice_no,
            received_date=payload.received_date,
            total_amount=ZERO,
            notes=payload.notes,
            received_by=actor_id,
        )
        self.db.add(grn)
        await self.db.flush()

        total_amt = ZERO
        for gi in payload.items:
            line_tot = round_money(gi.received_quantity * gi.unit_cost)
            total_amt = round_money(total_amt + line_tot)
            self.db.add(
                GoodsReceivedNoteItem(
                    grn_id=grn.id,
                    purchase_order_item_id=gi.purchase_order_item_id,
                    inventory_item_id=gi.inventory_item_id,
                    received_quantity=round_qty(gi.received_quantity),
                    unit_cost=gi.unit_cost,
                    batch_number=gi.batch_number,
                    expiry_date=gi.expiry_date,
                    line_total=line_tot,
                )
            )
            batch_id: Optional[int] = None
            if gi.batch_number:
                batch = InventoryBatch(
                    branch_id=payload.branch_id,
                    inventory_item_id=gi.inventory_item_id,
                    batch_number=gi.batch_number,
                    expiry_date=gi.expiry_date,
                    received_quantity=round_qty(gi.received_quantity),
                    remaining_quantity=round_qty(gi.received_quantity),
                    unit_cost=gi.unit_cost,
                    grn_id=grn.id,
                )
                self.db.add(batch)
                await self.db.flush()
                batch_id = batch.id

            await self.inv_service.apply_stock_change(
                property_id=payload.property_id,
                branch_id=payload.branch_id,
                inventory_item_id=gi.inventory_item_id,
                quantity_delta=round_qty(gi.received_quantity),
                movement_type="PURCHASE_GRN",
                reference_type="GRN",
                reference_id=grn.id,
                unit_cost=gi.unit_cost,
                batch_id=batch_id,
                notes=f"GRN {grn_num}",
                actor_id=actor_id,
            )

            if po is not None and gi.purchase_order_item_id is not None:
                poi = next((i for i in po.items if i.id == gi.purchase_order_item_id), None)
                if poi is not None:
                    poi.received_quantity = round_qty(poi.received_quantity + gi.received_quantity)

        grn.total_amount = total_amt
        if po is not None:
            all_received = all(i.received_quantity >= i.ordered_quantity for i in po.items)
            po.status = "RECEIVED" if all_received else "PARTIALLY_RECEIVED"

        await self.db.commit()
        await self.db.refresh(grn)
        return GrnRead.model_validate(grn)

    async def create_vendor_payment(
        self, *, payload: VendorPaymentCreate, actor_id: int
    ) -> VendorPaymentRead:
        vp_num = await DocumentSequenceService.next_number(
            self.db,
            property_id=payload.property_id,
            doc_type="VENDOR_PAYMENT",
            default_prefix="VP-",
            padding=6,
        )
        vp = VendorPayment(
            property_id=payload.property_id,
            supplier_id=payload.supplier_id,
            purchase_order_id=payload.purchase_order_id,
            grn_id=payload.grn_id,
            payment_number=vp_num,
            payment_date=payload.payment_date,
            amount=round_money(payload.amount),
            payment_method=payload.payment_method,
            reference_no=payload.reference_no,
            notes=payload.notes,
            paid_by=actor_id,
        )
        self.db.add(vp)
        await self.db.commit()
        await self.db.refresh(vp)
        return VendorPaymentRead.model_validate(vp)
