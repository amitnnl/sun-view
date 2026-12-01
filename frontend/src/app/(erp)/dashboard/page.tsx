"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { format, subDays } from "date-fns";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  BedDouble,
  IndianRupee,
  Percent,
  Sparkles,
  UtensilsCrossed,
} from "lucide-react";
import { apiRequest } from "@/lib/api-client";
import { formatCurrency, toNumeric } from "@/lib/formatters";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";
import type {
  ExecutiveKpiReport,
  HousekeepingTask,
  InventoryAlerts,
  Reservation,
  Room,
} from "@/types/erp";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { PageHeader, StatCard } from "@/components/ui/page-header";
import { TableSkeleton } from "@/components/ui/skeleton";

export default function DashboardPage() {
  const { user, activePropertyId, activeBranchId } = useAuthStore();
  const { toDate, fromDate } = React.useMemo(() => {
    const now = new Date();
    return {
      toDate: format(now, "yyyy-MM-dd"),
      fromDate: format(subDays(now, 30), "yyyy-MM-dd"),
    };
  }, []);

  const canReports = hasPermission(user, "reports:view_reports");
  const canRooms = hasPermission(user, "rooms:view");
  const canReservations = hasPermission(user, "reservations:view");
  const canHousekeeping = hasPermission(user, "housekeeping:view");
  const canInventory = hasPermission(user, "inventory:view");

  const kpiQuery = useQuery({
    queryKey: ["dashboard-kpis", activePropertyId, fromDate, toDate],
    queryFn: () =>
      apiRequest<ExecutiveKpiReport>(
        `/reports?property_id=${activePropertyId}&date_from=${fromDate}&date_to=${toDate}`,
      ),
    enabled: canReports,
  });

  const roomsQuery = useQuery({
    queryKey: ["rooms", activePropertyId],
    queryFn: () => apiRequest<Room[]>(`/rooms?property_id=${activePropertyId}`),
    enabled: canRooms,
  });

  const reservationsQuery = useQuery({
    queryKey: ["reservations", activePropertyId],
    queryFn: () => apiRequest<Reservation[]>(`/reservations?property_id=${activePropertyId}`),
    enabled: canReservations,
  });

  const hkQuery = useQuery({
    queryKey: ["housekeeping", activePropertyId],
    queryFn: () =>
      apiRequest<HousekeepingTask[]>(`/housekeeping/tasks?property_id=${activePropertyId}`),
    enabled: canHousekeeping,
  });

  const invAlertsQuery = useQuery({
    queryKey: ["inventory-alerts", activePropertyId, activeBranchId],
    queryFn: () =>
      apiRequest<InventoryAlerts>(
        `/inventory/alerts?property_id=${activePropertyId}&branch_id=${activeBranchId}&expiry_days=7`,
      ),
    enabled: canInventory,
  });

  const rooms = roomsQuery.data ?? [];
  const availableRooms = rooms.filter((r) => r.status === "AVAILABLE").length;
  const occupiedRooms = rooms.filter((r) => r.status === "OCCUPIED").length;
  const dirtyRooms = rooms.filter((r) => r.housekeeping_status === "DIRTY").length;

  const revenueChartData = kpiQuery.data
    ? [
        { name: "Room Revenue", amount: toNumeric(kpiQuery.data.financial.room_revenue) },
        { name: "Restaurant F&B", amount: toNumeric(kpiQuery.data.financial.restaurant_revenue) },
        { name: "GST Collected", amount: toNumeric(kpiQuery.data.financial.tax_collected) },
        { name: "Expenses", amount: toNumeric(kpiQuery.data.financial.total_expenses) },
        {
          name: "Net Operating",
          amount: toNumeric(kpiQuery.data.financial.net_operating_performance),
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Executive Operations Overview"
        subtitle={`Live metrics across Hotel PMS, Restaurant POS, Billing & Inventory (${fromDate} to ${toDate})`}
        actions={
          <div className="flex gap-2">
            {hasPermission(user, "reservations:create") ? (
              <Button asChild size="sm">
                <Link href="/hotel/reservations/new">New Room Booking</Link>
              </Button>
            ) : null}
            {hasPermission(user, "pos:view") ? (
              <Button asChild size="sm" variant="outline">
                <Link href="/pos">POS Terminal</Link>
              </Button>
            ) : null}
          </div>
        }
      />

      {/* Top KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Occupancy (Live)"
          value={
            kpiQuery.data
              ? `${kpiQuery.data.hotel.occupancy_percentage}%`
              : `${occupiedRooms}/${rooms.length}`
          }
          hint={
            kpiQuery.data
              ? `ADR ${formatCurrency(kpiQuery.data.hotel.average_daily_rate)} • RevPAR ${formatCurrency(kpiQuery.data.hotel.revpar)}`
              : `${availableRooms} rooms ready`
          }
          icon={<Percent className="h-4 w-4" />}
        />
        <StatCard
          label="Room Revenue"
          value={kpiQuery.data ? formatCurrency(kpiQuery.data.financial.room_revenue) : "—"}
          hint={
            kpiQuery.data
              ? `${kpiQuery.data.hotel.occupied_rooms} occupied room(s)`
              : "Requires report permission"
          }
          icon={<BedDouble className="h-4 w-4" />}
        />
        <StatCard
          label="Restaurant Revenue"
          value={kpiQuery.data ? formatCurrency(kpiQuery.data.financial.restaurant_revenue) : "—"}
          hint={
            kpiQuery.data
              ? `GST Collected ${formatCurrency(kpiQuery.data.financial.tax_collected)}`
              : "Live POS turnover"
          }
          icon={<UtensilsCrossed className="h-4 w-4" />}
        />
        <StatCard
          label="Total Revenue vs Receivables"
          value={kpiQuery.data ? formatCurrency(kpiQuery.data.financial.total_revenue) : "—"}
          hint={
            kpiQuery.data
              ? `Outstanding: ${formatCurrency(kpiQuery.data.financial.outstanding_receivables)}`
              : "Live finance ledger"
          }
          icon={<IndianRupee className="h-4 w-4" />}
        />
      </div>

      {/* Charts & Live Alerts */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Revenue, Tax & Cash Flow (30 Days)</CardTitle>
            <CardDescription>Computed directly from issued invoices, payments & expenses.</CardDescription>
          </CardHeader>
          <CardContent>
            {kpiQuery.isLoading ? (
              <TableSkeleton rows={4} />
            ) : revenueChartData.length > 0 ? (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={revenueChartData}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="name" fontSize={12} />
                    <YAxis fontSize={12} />
                    <Tooltip formatter={(val) => formatCurrency(Number(val))} />
                    <Bar dataKey="amount" fill="hsl(var(--primary))" radius={[6, 6, 0, 0]} isAnimationActive={false} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="py-10 text-center text-sm text-muted-foreground">
                No financial activity recorded in this window yet.
              </p>
            )}
          </CardContent>
        </Card>

        <div className="space-y-4">
          {/* Housekeeping Snapshot */}
          <Card>
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between">
                <CardTitle>Housekeeping Pulse</CardTitle>
                <Sparkles className="h-4 w-4 text-primary" />
              </div>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-muted-foreground">Available Rooms</span>
                <span className="font-semibold">{availableRooms}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">Dirty Rooms</span>
                <span className="font-semibold text-amber-600">{dirtyRooms}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">Open HK Tasks</span>
                <span className="font-semibold">
                  {(hkQuery.data ?? []).filter((t) => t.status !== "INSPECTED").length}
                </span>
              </div>
              {canHousekeeping ? (
                <Button asChild size="sm" variant="outline" className="mt-2 w-full">
                  <Link href="/housekeeping">Open Housekeeping Board</Link>
                </Button>
              ) : null}
            </CardContent>
          </Card>

          {/* Inventory Alerts */}
          <Card>
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between">
                <CardTitle>Stock & Expiry Alerts</CardTitle>
                <AlertTriangle className="h-4 w-4 text-amber-500" />
              </div>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-muted-foreground">Low Stock Items</span>
                <Badge status={(invAlertsQuery.data?.low_stock_items.length ?? 0) > 0 ? "HIGH" : "AVAILABLE"}>
                  {invAlertsQuery.data?.low_stock_items.length ?? 0}
                </Badge>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">Expiring Batches (7d)</span>
                <Badge status={(invAlertsQuery.data?.expiring_batches.length ?? 0) > 0 ? "DIRTY" : "AVAILABLE"}>
                  {invAlertsQuery.data?.expiring_batches.length ?? 0}
                </Badge>
              </div>
              {canInventory ? (
                <Button asChild size="sm" variant="outline" className="mt-2 w-full">
                  <Link href="/inventory">Review Inventory</Link>
                </Button>
              ) : null}
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Recent Reservations */}
      {canReservations ? (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Recent Hotel Reservations</CardTitle>
              <CardDescription>Latest bookings across direct, OTA & corporate channels.</CardDescription>
            </div>
            <Button asChild variant="outline" size="sm">
              <Link href="/hotel/reservations">View All</Link>
            </Button>
          </CardHeader>
          <CardContent>
            {reservationsQuery.isLoading ? (
              <TableSkeleton rows={3} />
            ) : (
              <div className="divide-y">
                {(reservationsQuery.data ?? []).slice(0, 6).map((res) => (
                  <div key={res.id} className="flex items-center justify-between py-2.5 text-sm">
                    <div>
                      <span className="font-medium">{res.booking_ref}</span>
                      <span className="ml-2 text-xs text-muted-foreground">
                        {res.check_in_date} → {res.check_out_date}
                      </span>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="font-medium">{formatCurrency(res.estimated_total)}</span>
                      <Badge status={res.status} />
                    </div>
                  </div>
                ))}
                {(reservationsQuery.data ?? []).length === 0 ? (
                  <p className="py-6 text-center text-sm text-muted-foreground">
                    No reservations found yet.
                  </p>
                ) : null}
              </div>
            )}
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
