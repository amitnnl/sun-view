"use client";

import * as React from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ChefHat, Clock, Flame, Printer } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { formatDateTime } from "@/lib/formatters";
import { hasPermission } from "@/lib/permissions";
import { printThermalKotSlip } from "@/lib/print-templates";
import { useErpWebSocket } from "@/lib/ws-client";
import { useAuthStore } from "@/stores/auth-store";
import type { KitchenStation, KitchenTicket, Outlet, Property } from "@/types/erp";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { NativeSelect } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { TableSkeleton } from "@/components/ui/skeleton";

export default function KitchenDisplayPage() {
  const queryClient = useQueryClient();
  const { user, activePropertyId } = useAuthStore();
  const [outletId, setOutletId] = React.useState<number | null>(null);
  const [stationId, setStationId] = React.useState("");

  const outletsQuery = useQuery({
    queryKey: ["outlets", activePropertyId],
    queryFn: () => apiRequest<Outlet[]>(`/outlets?property_id=${activePropertyId}`),
  });

  React.useEffect(() => {
    if (!outletId && outletsQuery.data?.length) setOutletId(outletsQuery.data[0].id);
  }, [outletId, outletsQuery.data]);

  const stationsQuery = useQuery({
    queryKey: ["stations", outletId],
    queryFn: () => apiRequest<KitchenStation[]>(`/outlets/${outletId}/stations`),
    enabled: Boolean(outletId),
  });

  const { connected: wsConnected } = useErpWebSocket("kds", outletId, (evt) => {
    toast.info(`Kitchen event: ${evt.event_type}`);
    void queryClient.invalidateQueries({ queryKey: ["kds-tickets", outletId] });
  });

  const ticketsQuery = useQuery({
    queryKey: ["kds-tickets", outletId, stationId],
    queryFn: () =>
      apiRequest<KitchenTicket[]>(
        `/kitchen/tickets?outlet_id=${outletId}${stationId ? `&station_id=${stationId}` : ""}`,
      ),
    enabled: Boolean(outletId),
    refetchInterval: 20_000,
  });

  const handleTransition = async (
    ticketId: number,
    action: "accept" | "prepare" | "ready" | "complete",
  ) => {
    try {
      await apiRequest(`/kitchen/tickets/${ticketId}/${action}`, { method: "POST" });
      toast.success(`Ticket updated (${action}).`);
      await queryClient.invalidateQueries({ queryKey: ["kds-tickets", outletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update ticket");
    }
  };

  const tickets = (ticketsQuery.data ?? []).filter((t) => t.status !== "COMPLETED");

  return (
    <div className="space-y-6">
      <PageHeader
        title="Kitchen Display System (KDS)"
        subtitle="Financially isolated live prep board (zero prices) with station routing & WebSocket sync."
        actions={
          <div className="flex items-center gap-2">
            <Badge status={wsConnected ? "AVAILABLE" : "DIRTY"}>
              {wsConnected ? "KDS Live WS Connected" : "Reconnecting..."}
            </Badge>
            <Button size="sm" variant="outline" onClick={() => ticketsQuery.refetch()}>
              Sync State
            </Button>
          </div>
        }
      />

      <div className="flex flex-wrap gap-3">
        <NativeSelect
          value={outletId ? String(outletId) : ""}
          onChange={(e) => {
            setOutletId(Number(e.target.value));
            setStationId("");
          }}
          className="w-48"
        >
          {(outletsQuery.data ?? []).map((o) => (
            <option key={o.id} value={o.id}>
              {o.name}
            </option>
          ))}
        </NativeSelect>

        <NativeSelect
          value={stationId}
          onChange={(e) => setStationId(e.target.value)}
          className="w-48"
        >
          <option value="">All Kitchen Stations</option>
          {(stationsQuery.data ?? []).map((s) => (
            <option key={s.id} value={s.id}>
              {s.name} ({s.code})
            </option>
          ))}
        </NativeSelect>
      </div>

      {ticketsQuery.isLoading ? (
        <TableSkeleton rows={4} />
      ) : tickets.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-14 text-center">
            <ChefHat className="mb-2 h-8 w-8 text-muted-foreground" />
            <p className="text-sm font-medium">Kitchen Queue Clear</p>
            <p className="text-xs text-muted-foreground">
              New KOTs fired from POS will appear here in real time.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {tickets.map((t) => (
            <Card key={t.id} className="flex flex-col justify-between border-2">
              <CardHeader className="pb-2">
                <div className="flex items-start justify-between">
                  <div>
                    <CardTitle className="text-base">{t.ticket_number}</CardTitle>
                    <CardDescription>
                      {t.table_label ?? `Order #${t.order_id}`}
                    </CardDescription>
                  </div>
                  <div className="flex flex-col items-end gap-1">
                    <Badge status={t.priority}>{t.priority}</Badge>
                    <Badge status={t.status}>{t.status}</Badge>
                  </div>
                </div>
                <div className="flex items-center gap-1 text-[11px] text-muted-foreground">
                  <Clock className="h-3 w-3" />
                  <span>{formatDateTime(t.created_at, "hh:mm:ss a")}</span>
                </div>
              </CardHeader>

              <CardContent className="space-y-3">
                <div className="divide-y rounded-md border bg-muted/30 p-2.5 text-xs">
                  {t.items.map((item) => (
                    <div key={item.id} className="py-1.5">
                      <div className="flex items-center justify-between font-semibold">
                        <span>
                          {item.quantity} × {item.item_name}
                        </span>
                      </div>
                      {item.variant_name ? (
                        <div className="text-muted-foreground">{item.variant_name}</div>
                      ) : null}
                      {item.modifiers.length > 0 ? (
                        <div className="text-amber-600 dark:text-amber-400">
                          + {item.modifiers.join(", ")}
                        </div>
                      ) : null}
                      {item.prep_notes ? (
                        <div className="italic text-rose-600 dark:text-rose-400">
                          Note: {item.prep_notes}
                        </div>
                      ) : null}
                    </div>
                  ))}
                </div>

                <div className="space-y-2">
                  <Button
                    size="sm"
                    variant="outline"
                    className="w-full"
                    onClick={() =>
                      printThermalKotSlip(
                        t,
                        queryClient
                          .getQueryData<Property[]>(["properties"])
                          ?.find((p) => p.id === activePropertyId),
                      )
                    }
                  >
                    <Printer className="h-3.5 w-3.5" />
                    Print KOT (80mm)
                  </Button>

                  {hasPermission(user, "kds:edit") ? (
                    <div className="grid grid-cols-2 gap-1.5">
                      {t.status === "NEW" || t.status === "PENDING" ? (
                        <Button
                          size="sm"
                          variant="outline"
                          className="col-span-2"
                          onClick={() => handleTransition(t.id, "accept")}
                        >
                          Accept Ticket
                        </Button>
                      ) : null}
                      {t.status === "ACCEPTED" ? (
                        <Button
                          size="sm"
                          className="col-span-2"
                          onClick={() => handleTransition(t.id, "prepare")}
                        >
                          <Flame className="h-3.5 w-3.5" />
                          Start Cooking
                        </Button>
                      ) : null}
                      {t.status === "PREPARING" ? (
                        <Button
                          size="sm"
                          variant="secondary"
                          className="col-span-2"
                          onClick={() => handleTransition(t.id, "ready")}
                        >
                          Mark Ready for Pickup
                        </Button>
                      ) : null}
                      {t.status === "READY" ? (
                        <Button
                          size="sm"
                          className="col-span-2"
                          onClick={() => handleTransition(t.id, "complete")}
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Bump / Served
                        </Button>
                      ) : null}
                    </div>
                  ) : null}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
