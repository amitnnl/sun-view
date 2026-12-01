"""Real-time Business Intelligence KPI service calculated strictly from live DB data."""

from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import HUNDRED, ZERO, round_money
from app.models.finance import Expense, Invoice, Payment, Refund
from app.models.hotel import CheckinRecord, CheckoutRecord, Reservation, Room, RoomCharge
from app.models.pos import KitchenTicket, Order, OrderItem
from app.models.restaurant import RestaurantTable
from app.schemas.finance import (
    BestSellingItem,
    ExecutiveKpiReport,
    FinancialKpiReport,
    HotelKpiReport,
    RestaurantKpiReport,
)


class ReportsService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_executive_kpis(
        self,
        *,
        property_id: int,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        outlet_id: Optional[int] = None,
    ) -> ExecutiveKpiReport:
        today = datetime.now(timezone.utc).date()
        d_from = date_from or today
        d_to = date_to or today
        dt_start = datetime.combine(d_from, time.min, tzinfo=timezone.utc)
        dt_end = datetime.combine(d_to, time.max, tzinfo=timezone.utc)

        # --- Hotel KPIs ---
        rooms = (
            (
                await self.db.execute(
                    select(Room).where(
                        Room.property_id == property_id,
                        Room.deleted_at.is_(None),
                        Room.is_active.is_(True),
                    )
                )
            )
            .scalars()
            .all()
        )
        total_rooms = len(rooms)
        available_rooms = sum(1 for r in rooms if r.status in {"AVAILABLE", "INSPECTED"})
        occupied_rooms = sum(1 for r in rooms if r.status == "OCCUPIED")
        reserved_rooms = sum(1 for r in rooms if r.status == "RESERVED")
        oos_rooms = sum(1 for r in rooms if r.status in {"OUT_OF_SERVICE", "UNDER_MAINTENANCE"})
        occupancy_pct = (
            round_money(Decimal(occupied_rooms) * HUNDRED / Decimal(total_rooms))
            if total_rooms > 0
            else ZERO
        )

        room_charges = (
            (
                await self.db.execute(
                    select(RoomCharge).where(
                        RoomCharge.property_id == property_id,
                        RoomCharge.charge_date >= d_from,
                        RoomCharge.charge_date <= d_to,
                    )
                )
            )
            .scalars()
            .all()
        )
        room_tariff_rev = round_money(
            sum(
                (
                    rc.quantity * rc.unit_price
                    for rc in room_charges
                    if rc.charge_type == "ROOM_TARIFF"
                ),
                ZERO,
            )
        )
        other_room_rev = round_money(
            sum(
                (
                    rc.quantity * rc.unit_price
                    for rc in room_charges
                    if rc.charge_type != "ROOM_TARIFF"
                ),
                ZERO,
            )
        )
        room_nights_sold = sum(1 for rc in room_charges if rc.charge_type == "ROOM_TARIFF")
        adr = (
            round_money(room_tariff_rev / Decimal(room_nights_sold))
            if room_nights_sold > 0
            else ZERO
        )
        days_count = max(1, (d_to - d_from).days + 1)
        revpar = (
            round_money(room_tariff_rev / Decimal(total_rooms * days_count))
            if total_rooms > 0
            else ZERO
        )

        todays_checkins = int(
            (
                await self.db.execute(
                    select(func.count(CheckinRecord.id)).where(
                        CheckinRecord.property_id == property_id,
                        CheckinRecord.checked_in_at >= dt_start,
                        CheckinRecord.checked_in_at <= dt_end,
                    )
                )
            ).scalar_one()
        )
        todays_checkouts = int(
            (
                await self.db.execute(
                    select(func.count(CheckoutRecord.id)).where(
                        CheckoutRecord.property_id == property_id,
                        CheckoutRecord.checked_out_at >= dt_start,
                        CheckoutRecord.checked_out_at <= dt_end,
                    )
                )
            ).scalar_one()
        )
        upcoming_res = int(
            (
                await self.db.execute(
                    select(func.count(Reservation.id)).where(
                        Reservation.property_id == property_id,
                        Reservation.status == "CONFIRMED",
                        Reservation.check_in_date >= today,
                    )
                )
            ).scalar_one()
        )

        hotel_kpi = HotelKpiReport(
            total_rooms=total_rooms,
            available_rooms=available_rooms,
            occupied_rooms=occupied_rooms,
            reserved_rooms=reserved_rooms,
            out_of_service_rooms=oos_rooms,
            occupancy_percentage=occupancy_pct,
            average_daily_rate=adr,
            revpar=revpar,
            todays_checkins=todays_checkins,
            todays_checkouts=todays_checkouts,
            upcoming_reservations=upcoming_res,
        )

        # --- Restaurant KPIs ---
        ord_stmt = select(Order).where(
            Order.property_id == property_id,
            Order.status != "CANCELLED",
            Order.created_at >= dt_start,
            Order.created_at <= dt_end,
        )
        if outlet_id is not None:
            ord_stmt = ord_stmt.where(Order.outlet_id == outlet_id)
        orders = (await self.db.execute(ord_stmt)).scalars().all()

        total_orders = len(orders)
        todays_sales = round_money(sum((o.grand_total for o in orders), ZERO))
        dine_in_sales = round_money(
            sum((o.grand_total for o in orders if o.order_type == "DINE_IN"), ZERO)
        )
        takeaway_sales = round_money(
            sum((o.grand_total for o in orders if o.order_type == "TAKEAWAY"), ZERO)
        )
        room_service_sales = round_money(
            sum((o.grand_total for o in orders if o.order_type == "ROOM_SERVICE"), ZERO)
        )
        aov = round_money(todays_sales / Decimal(total_orders)) if total_orders > 0 else ZERO

        tbl_stmt = select(func.count(RestaurantTable.id)).where(
            RestaurantTable.status.in_(
                ["OCCUPIED", "ORDER_PLACED", "WAITING_FOR_FOOD", "BILL_REQUESTED"]
            )
        )
        if outlet_id is not None:
            tbl_stmt = tbl_stmt.where(RestaurantTable.outlet_id == outlet_id)
        active_tables = int((await self.db.execute(tbl_stmt)).scalar_one())

        kt_stmt = select(func.count(KitchenTicket.id)).where(
            KitchenTicket.status.in_(["PENDING", "ACCEPTED", "PREPARING"])
        )
        if outlet_id is not None:
            kt_stmt = kt_stmt.where(KitchenTicket.outlet_id == outlet_id)
        pending_kitchen = int((await self.db.execute(kt_stmt)).scalar_one())

        order_ids = [o.id for o in orders]
        best_selling: List[BestSellingItem] = []
        if order_ids:
            bsi_rows = (
                await self.db.execute(
                    select(
                        OrderItem.menu_item_id,
                        OrderItem.item_name_snapshot,
                        func.sum(OrderItem.quantity).label("qty"),
                        func.sum(OrderItem.line_total).label("rev"),
                    )
                    .where(
                        OrderItem.order_id.in_(order_ids),
                        OrderItem.kot_status != "CANCELLED",
                    )
                    .group_by(OrderItem.menu_item_id, OrderItem.item_name_snapshot)
                    .order_by(func.sum(OrderItem.quantity).desc())
                    .limit(10)
                )
            ).all()
            for row in bsi_rows:
                best_selling.append(
                    BestSellingItem(
                        menu_item_id=row.menu_item_id,
                        item_name=row.item_name_snapshot,
                        quantity_sold=round_money(Decimal(str(row.qty or 0))),
                        revenue=round_money(Decimal(str(row.rev or 0))),
                    )
                )

        restaurant_kpi = RestaurantKpiReport(
            todays_sales=todays_sales,
            total_orders=total_orders,
            dine_in_sales=dine_in_sales,
            takeaway_sales=takeaway_sales,
            room_service_sales=room_service_sales,
            average_order_value=aov,
            active_tables=active_tables,
            pending_kitchen_orders=pending_kitchen,
            best_selling_items=best_selling,
        )

        # --- Financial KPIs ---
        invs = (
            (
                await self.db.execute(
                    select(Invoice).where(
                        Invoice.property_id == property_id,
                        Invoice.status == "ISSUED",
                        Invoice.issued_at >= dt_start,
                        Invoice.issued_at <= dt_end,
                    )
                )
            )
            .scalars()
            .all()
        )
        tax_collected = round_money(
            sum(
                (i.cgst_total + i.sgst_total + i.igst_total + i.cess_total for i in invs),
                ZERO,
            )
        )
        outstanding_receivables = round_money(
            sum((i.balance_due for i in invs if i.balance_due > ZERO), ZERO)
        )

        pays = (
            (
                await self.db.execute(
                    select(Payment).where(
                        Payment.property_id == property_id,
                        Payment.received_at >= dt_start,
                        Payment.received_at <= dt_end,
                    )
                )
            )
            .scalars()
            .all()
        )
        mode_breakdown: Dict[str, Decimal] = {}
        for p in pays:
            mode_breakdown[p.payment_method] = round_money(
                mode_breakdown.get(p.payment_method, ZERO) + p.amount
            )

        refunds = (
            (
                await self.db.execute(
                    select(Refund).where(
                        Refund.property_id == property_id,
                        Refund.refunded_at >= dt_start,
                        Refund.refunded_at <= dt_end,
                    )
                )
            )
            .scalars()
            .all()
        )
        total_refunds = round_money(sum((r.amount for r in refunds), ZERO))

        exps = (
            (
                await self.db.execute(
                    select(Expense).where(
                        Expense.property_id == property_id,
                        Expense.expense_date >= d_from,
                        Expense.expense_date <= d_to,
                    )
                )
            )
            .scalars()
            .all()
        )
        total_expenses = round_money(sum((e.total_amount for e in exps), ZERO))

        restaurant_net_rev = round_money(
            sum((o.subtotal - o.discount_amount + o.service_charge_amount for o in orders), ZERO)
        )
        total_revenue = round_money(room_tariff_rev + other_room_rev + restaurant_net_rev)
        net_perf = round_money(total_revenue - total_expenses - total_refunds)

        financial_kpi = FinancialKpiReport(
            total_revenue=total_revenue,
            room_revenue=room_tariff_rev,
            restaurant_revenue=restaurant_net_rev,
            other_revenue=other_room_rev,
            tax_collected=tax_collected,
            total_expenses=total_expenses,
            outstanding_receivables=outstanding_receivables,
            total_refunds=total_refunds,
            net_operating_performance=net_perf,
            payment_mode_breakdown=mode_breakdown,
        )

        return ExecutiveKpiReport(
            date_from=d_from,
            date_to=d_to,
            hotel=hotel_kpi,
            restaurant=restaurant_kpi,
            financial=financial_kpi,
        )
