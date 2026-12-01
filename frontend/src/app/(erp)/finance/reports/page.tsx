"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { format, subDays } from "date-fns";
import { Download } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { toast } from "sonner";
import { apiDownloadBlob, apiRequest } from "@/lib/api-client";
import { downloadBlob, formatCurrency, toNumeric } from "@/lib/formatters";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";
import type { ExecutiveKpiReport } from "@/types/erp";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PageHeader, StatCard } from "@/components/ui/page-header";
import { TableSkeleton } from "@/components/ui/skeleton";

const PIE_COLORS = ["#2563eb", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6"];

export default function FinancialReportsPage() {
  const { user, activePropertyId } = useAuthStore();
  const [dateFrom, setDateFrom] = React.useState(format(subDays(new Date(), 30), "yyyy-MM-dd"));
  const [dateTo, setDateTo] = React.useState(format(new Date(), "yyyy-MM-dd"));

  const reportsQuery = useQuery({
    queryKey: ["bi-reports", activePropertyId, dateFrom, dateTo],
    queryFn: () =>
      apiRequest<ExecutiveKpiReport>(
        `/reports?property_id=${activePropertyId}&date_from=${dateFrom}&date_to=${dateTo}`,
      ),
  });

  const handleExport = async (fmt: "csv" | "xlsx" | "pdf") => {
    try {
      const blob = await apiDownloadBlob(
        `/reports/export?format=${fmt}&property_id=${activePropertyId}&date_from=${dateFrom}&date_to=${dateTo}`,
      );
      downloadBlob(blob, `erp-kpis-${dateFrom}-to-${dateTo}.${fmt}`);
      toast.success(`Exported ${fmt.toUpperCase()} report.`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Export failed");
    }
  };

  const data = reportsQuery.data;
  const paymentPie = data
    ? Object.entries(data.financial.payment_mode_breakdown).map(([name, val]) => ({
        name,
        value: toNumeric(val),
      }))
    : [];

  const topItemsChart = (data?.restaurant.best_selling_items ?? []).map((item) => ({
    name: item.item_name,
    revenue: toNumeric(item.revenue),
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Financial Reports & Executive BI"
        subtitle="Live SQL-computed hospitality KPIs (ADR, RevPAR, GST, P&L) with CSV, Excel & PDF exports."
        actions={
          hasPermission(user, "reports:export") ? (
            <div className="flex gap-2">
              <Button size="sm" variant="outline" onClick={() => handleExport("csv")}>
                <Download className="h-4 w-4" />
                CSV
              </Button>
              <Button size="sm" variant="outline" onClick={() => handleExport("xlsx")}>
                <Download className="h-4 w-4" />
                Excel
              </Button>
              <Button size="sm" onClick={() => handleExport("pdf")}>
                <Download className="h-4 w-4" />
                PDF
              </Button>
            </div>
          ) : null
        }
      />

      <Card>
        <CardContent className="flex flex-wrap items-end gap-4 pt-5">
          <div className="space-y-1">
            <Label>From Date</Label>
            <Input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          </div>
          <div className="space-y-1">
            <Label>To Date</Label>
            <Input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
          </div>
        </CardContent>
      </Card>

      {reportsQuery.isLoading || !data ? (
        <TableSkeleton rows={6} />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              label="Total Revenue"
              value={formatCurrency(data.financial.total_revenue)}
              hint={`Net Perf: ${formatCurrency(data.financial.net_operating_performance)}`}
            />
            <StatCard
              label="Hotel Occupancy / ADR"
              value={`${data.hotel.occupancy_percentage}%`}
              hint={`ADR ${formatCurrency(data.hotel.average_daily_rate)} • RevPAR ${formatCurrency(data.hotel.revpar)}`}
            />
            <StatCard
              label="POS Sales & AOV"
              value={formatCurrency(data.restaurant.todays_sales)}
              hint={`Avg Order ${formatCurrency(data.restaurant.average_order_value)} (${data.restaurant.total_orders} orders)`}
            />
            <StatCard
              label="GST & Expenses"
              value={formatCurrency(data.financial.tax_collected)}
              hint={`Expenses: ${formatCurrency(data.financial.total_expenses)}`}
            />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Payment Method Mix</CardTitle>
              </CardHeader>
              <CardContent className="h-72">
                {paymentPie.length === 0 ? (
                  <p className="py-12 text-center text-xs text-muted-foreground">
                    No collections in selected period.
                  </p>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={paymentPie}
                        dataKey="value"
                        nameKey="name"
                        outerRadius={95}
                        label
                      >
                        {paymentPie.map((_, i) => (
                          <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip formatter={(val) => formatCurrency(Number(val))} />
                    </PieChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Top Selling Restaurant Dishes</CardTitle>
              </CardHeader>
              <CardContent className="h-72">
                {topItemsChart.length === 0 ? (
                  <p className="py-12 text-center text-xs text-muted-foreground">
                    No billed POS dishes in selected period.
                  </p>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={topItemsChart}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                      <XAxis dataKey="name" fontSize={12} />
                      <YAxis fontSize={12} />
                      <Tooltip formatter={(val) => formatCurrency(Number(val))} />
                      <Bar dataKey="revenue" fill="#10b981" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
