"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRightLeft,
  ChefHat,
  CreditCard,
  Download,
  PauseCircle,
  PlayCircle,
  Plus,
  Printer,
  Receipt,
  Scissors,
  XCircle,
} from "lucide-react";
import { toast } from "sonner";
import { apiDownloadBlob, apiRequest } from "@/lib/api-client";
import { downloadBlob, formatCurrency } from "@/lib/formatters";
import { hasPermission } from "@/lib/permissions";
import { printGstInvoiceDocument, printThermalOrderReceipt } from "@/lib/print-templates";
import { useErpWebSocket } from "@/lib/ws-client";
import { useAuthStore } from "@/stores/auth-store";
import type {
  DiningTable,
  Invoice,
  MenuItem,
  Order,
  Outlet,
  Property,
  Reservation,
} from "@/types/erp";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input, NativeSelect } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";

export default function RestaurantPosPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { user, activePropertyId, activeBranchId } = useAuthStore();

  const [outletId, setOutletId] = React.useState<number | null>(null);
  const [selectedOrderId, setSelectedOrderId] = React.useState<number | null>(null);
  const [issuedInvoice, setIssuedInvoice] = React.useState<Invoice | null>(null);

  // New Order controls
  const [orderType, setOrderType] = React.useState<"DINE_IN" | "TAKEAWAY" | "ROOM_SERVICE">("DINE_IN");
  const [tableId, setTableId] = React.useState("");
  const [roomResId, setRoomResId] = React.useState("");
  const [customerName, setCustomerName] = React.useState("");
  const [transferTableId, setTransferTableId] = React.useState("");
  const [discountAmt, setDiscountAmt] = React.useState("");

  const outletsQuery = useQuery({
    queryKey: ["outlets", activePropertyId],
    queryFn: () => apiRequest<Outlet[]>(`/outlets?property_id=${activePropertyId}`),
  });

  React.useEffect(() => {
    if (!outletId && outletsQuery.data?.length) setOutletId(outletsQuery.data[0].id);
  }, [outletId, outletsQuery.data]);

  const { connected: wsConnected } = useErpWebSocket("pos", outletId, () => {
    void queryClient.invalidateQueries({ queryKey: ["pos-orders", outletId] });
    void queryClient.invalidateQueries({ queryKey: ["tables", outletId] });
  });

  const tablesQuery = useQuery({
    queryKey: ["tables", outletId],
    queryFn: () => apiRequest<DiningTable[]>(`/tables?outlet_id=${outletId}`),
    enabled: Boolean(outletId),
  });

  const menuQuery = useQuery({
    queryKey: ["menu-items", outletId],
    queryFn: () => apiRequest<MenuItem[]>(`/menu/items?outlet_id=${outletId}`),
    enabled: Boolean(outletId),
  });

  const ordersQuery = useQuery({
    queryKey: ["pos-orders", outletId],
    queryFn: () => apiRequest<Order[]>(`/orders?outlet_id=${outletId}`),
    enabled: Boolean(outletId),
  });

  const inHouseResQuery = useQuery({
    queryKey: ["reservations", activePropertyId],
    queryFn: () => apiRequest<Reservation[]>(`/reservations?property_id=${activePropertyId}`),
    enabled: hasPermission(user, "reservations:view"),
  });

  const activeOrders = (ordersQuery.data ?? []).filter(
    (o) => !["CANCELLED", "BILLED"].includes(o.status),
  );
  const selectedOrder =
    (ordersQuery.data ?? []).find((o) => o.id === selectedOrderId) ?? activeOrders[0] ?? null;

  React.useEffect(() => {
    if (!selectedOrderId && activeOrders.length > 0) {
      setSelectedOrderId(activeOrders[0].id);
    }
  }, [activeOrders, selectedOrderId]);

  const handleCreateOrder = async () => {
    if (!outletId) return;
    if (orderType === "DINE_IN" && !tableId) {
      toast.error("Select a table for Dine-In order.");
      return;
    }
    if (orderType === "ROOM_SERVICE" && !roomResId) {
      toast.error("Select a checked-in guest reservation for Room Service.");
      return;
    }
    const chosenRes = (inHouseResQuery.data ?? []).find((r) => String(r.id) === roomResId);
    try {
      const created = await apiRequest<Order>("/orders", {
        method: "POST",
        body: {
          property_id: activePropertyId,
          outlet_id: outletId,
          order_type: orderType,
          table_id: orderType === "DINE_IN" ? Number(tableId) : null,
          reservation_id: orderType === "ROOM_SERVICE" ? Number(roomResId) : null,
          room_id: orderType === "ROOM_SERVICE" ? chosenRes?.rooms[0]?.room_id ?? null : null,
          customer_name: customerName.trim() || null,
          idempotency_key: `pos-${Date.now()}`,
        },
      });
      toast.success(`Order ${created.order_number} opened.`);
      setSelectedOrderId(created.id);
      await queryClient.invalidateQueries({ queryKey: ["pos-orders", outletId] });
      await queryClient.invalidateQueries({ queryKey: ["tables", outletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to open order");
    }
  };

  const handleAddItem = async (menuItem: MenuItem) => {
    if (!selectedOrder) {
      toast.error("Open or select an order first.");
      return;
    }
    try {
      await apiRequest(`/orders/${selectedOrder.id}/items`, {
        method: "POST",
        body: {
          items: [
            {
              menu_item_id: menuItem.id,
              menu_variant_id: menuItem.variants[0]?.id ?? null,
              quantity: "1.00",
            },
          ],
        },
      });
      await queryClient.invalidateQueries({ queryKey: ["pos-orders", outletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to add item");
    }
  };

  const handleSendKot = async () => {
    if (!selectedOrder) return;
    try {
      const tickets = await apiRequest<unknown[]>(`/orders/${selectedOrder.id}/kot`, {
        method: "POST",
        body: { priority: "NORMAL", idempotency_key: `kot-${selectedOrder.id}-${selectedOrder.items.length}` },
      });
      toast.success(`KOT sent to kitchen (${tickets.length} station ticket(s)).`);
      await queryClient.invalidateQueries({ queryKey: ["pos-orders", outletId] });
      await queryClient.invalidateQueries({ queryKey: ["kds-tickets"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to fire KOT");
    }
  };

  const handleApplyDiscount = async () => {
    if (!selectedOrder || !discountAmt) return;
    try {
      await apiRequest(`/orders/${selectedOrder.id}/discount`, {
        method: "POST",
        body: { discount_amount: discountAmt, reason: "POS manager discount" },
      });
      toast.success("Order discount updated.");
      setDiscountAmt("");
      await queryClient.invalidateQueries({ queryKey: ["pos-orders", outletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to apply discount");
    }
  };

  const handleHoldToggle = async () => {
    if (!selectedOrder) return;
    const action = selectedOrder.status === "HOLD" ? "resume" : "hold";
    try {
      await apiRequest(`/orders/${selectedOrder.id}/${action}`, { method: "POST" });
      toast.success(`Order ${action}d.`);
      await queryClient.invalidateQueries({ queryKey: ["pos-orders", outletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update hold state");
    }
  };

  const handleTransferTable = async () => {
    if (!selectedOrder || !transferTableId) return;
    try {
      await apiRequest(`/orders/${selectedOrder.id}/transfer`, {
        method: "POST",
        body: { target_table_id: Number(transferTableId) },
      });
      toast.success("Order transferred to new table.");
      await queryClient.invalidateQueries({ queryKey: ["pos-orders", outletId] });
      await queryClient.invalidateQueries({ queryKey: ["tables", outletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Table transfer failed");
    }
  };

  const handleSplitFirstItem = async () => {
    if (!selectedOrder || selectedOrder.items.length < 2) {
      toast.error("Need at least 2 items on order to split.");
      return;
    }
    try {
      await apiRequest(`/orders/${selectedOrder.id}/split`, {
        method: "POST",
        body: { item_ids: [selectedOrder.items[0].id] },
      });
      toast.success("Order split cleanly into child check.");
      await queryClient.invalidateQueries({ queryKey: ["pos-orders", outletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Split failed");
    }
  };

  const handleCancelOrder = async () => {
    if (!selectedOrder) return;
    try {
      await apiRequest(`/orders/${selectedOrder.id}/cancel`, {
        method: "POST",
        body: { reason: "Cancelled from POS terminal" },
      });
      toast.success("Order cancelled & inventory reversed if deducted.");
      setSelectedOrderId(null);
      await queryClient.invalidateQueries({ queryKey: ["pos-orders", outletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to cancel order");
    }
  };

  const handleFinalizeAndInvoice = async () => {
    if (!selectedOrder) return;
    try {
      const billed = await apiRequest<Order>(`/orders/${selectedOrder.id}/bill`, {
        method: "POST",
      });
      if (billed.order_type === "ROOM_SERVICE") {
        toast.success(`Room Service billed & posted to Guest Folio #${billed.guest_folio_id}.`);
      } else {
        const invoices = await apiRequest<Invoice[]>("/invoices", {
          method: "POST",
          body: {
            property_id: activePropertyId,
            branch_id: activeBranchId,
            order_id: billed.id,
            split_mode: "SINGLE",
          },
        });
        toast.success(`Billed & issued GST Invoice ${invoices[0]?.invoice_number ?? ""}.`);
        if (invoices[0]) {
          setIssuedInvoice(invoices[0]);
        }
      }
      await queryClient.invalidateQueries({ queryKey: ["pos-orders", outletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to finalize bill");
    }
  };

  const checkedInRes = (inHouseResQuery.data ?? []).filter((r) => r.status === "CHECKED_IN");

  return (
    <div className="space-y-6">
      <PageHeader
        title="Restaurant POS Terminal"
        subtitle="Real-time order capture, station-routed KOTs, table transfer, split checks & folio/GST billing."
        actions={
          <Badge status={wsConnected ? "AVAILABLE" : "DIRTY"}>
            {wsConnected ? "POS Live Sync Connected" : "WS Offline"}
          </Badge>
        }
      />

      {/* Outlet Picker + Quick New Order Bar */}
      <Card>
        <CardContent className="flex flex-wrap items-center gap-3 pt-5">
          <NativeSelect
            value={outletId ? String(outletId) : ""}
            onChange={(e) => {
              setOutletId(Number(e.target.value));
              setSelectedOrderId(null);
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
            value={orderType}
            onChange={(e) =>
              setOrderType(e.target.value as "DINE_IN" | "TAKEAWAY" | "ROOM_SERVICE")
            }
            className="w-40"
          >
            <option value="DINE_IN">DINE_IN</option>
            <option value="TAKEAWAY">TAKEAWAY</option>
            <option value="ROOM_SERVICE">ROOM_SERVICE</option>
          </NativeSelect>

          {orderType === "DINE_IN" ? (
            <NativeSelect
              value={tableId}
              onChange={(e) => setTableId(e.target.value)}
              className="w-44"
            >
              <option value="">Select Table...</option>
              {(tablesQuery.data ?? []).map((t) => (
                <option key={t.id} value={t.id}>
                  Table {t.table_number} ({t.status})
                </option>
              ))}
            </NativeSelect>
          ) : orderType === "ROOM_SERVICE" ? (
            <NativeSelect
              value={roomResId}
              onChange={(e) => setRoomResId(e.target.value)}
              className="w-56"
            >
              <option value="">Checked-in Booking...</option>
              {checkedInRes.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.booking_ref} (Room #{r.rooms[0]?.room_id ?? "?"})
                </option>
              ))}
            </NativeSelect>
          ) : (
            <Input
              value={customerName}
              onChange={(e) => setCustomerName(e.target.value)}
              placeholder="Takeaway guest name"
              className="w-44"
            />
          )}

          {hasPermission(user, "pos:create") ? (
            <Button size="sm" onClick={handleCreateOrder}>
              <Plus className="h-4 w-4" />
              New Order
            </Button>
          ) : null}
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Open Orders + Menu Catalog */}
        <div className="space-y-4 lg:col-span-7">
          <div className="flex flex-wrap gap-2">
            {activeOrders.map((ord) => (
              <Button
                key={ord.id}
                size="sm"
                variant={selectedOrder?.id === ord.id ? "default" : "outline"}
                onClick={() => setSelectedOrderId(ord.id)}
              >
                {ord.order_number} ({ord.order_type})
              </Button>
            ))}
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Menu Items Catalog</CardTitle>
              <CardDescription>Click any available dish to add 1 unit to the active check.</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-3 sm:grid-cols-2 md:grid-cols-3">
              {(menuQuery.data ?? [])
                .filter((m) => m.is_available && m.is_active)
                .map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => handleAddItem(m)}
                    className="flex flex-col justify-between rounded-xl border p-3 text-left transition-colors hover:border-primary hover:bg-primary/5"
                  >
                    <div>
                      <div className="flex items-start justify-between gap-1 text-sm font-semibold">
                        <span>{m.name}</span>
                        <Badge className="text-[10px]">{m.dietary_type}</Badge>
                      </div>
                      <p className="mt-1 text-xs text-muted-foreground">{m.sku}</p>
                    </div>
                    <div className="mt-3 text-sm font-bold text-primary">
                      {formatCurrency(m.selling_price)}
                    </div>
                  </button>
                ))}
              {(menuQuery.data ?? []).length === 0 ? (
                <p className="col-span-3 py-8 text-center text-xs text-muted-foreground">
                  No menu items configured for this outlet yet.
                </p>
              ) : null}
            </CardContent>
          </Card>
        </div>

        {/* Right: Active Check / Cart & POS Actions */}
        <div className="lg:col-span-5">
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>
                  {selectedOrder ? `Check ${selectedOrder.order_number}` : "No Active Order"}
                </CardTitle>
                {selectedOrder ? <Badge status={selectedOrder.status} /> : null}
              </div>
              {selectedOrder ? (
                <CardDescription>
                  {selectedOrder.order_type} • {selectedOrder.items.length} line item(s)
                </CardDescription>
              ) : null}
            </CardHeader>
            <CardContent className="space-y-4">
              {!selectedOrder ? (
                <p className="py-10 text-center text-xs text-muted-foreground">
                  Open a new Dine-In, Takeaway, or Room Service order above.
                </p>
              ) : (
                <>
                  <div className="max-h-60 divide-y overflow-y-auto text-xs">
                    {selectedOrder.items.map((item) => (
                      <div key={item.id} className="flex items-center justify-between py-2">
                        <div>
                          <div className="font-medium">
                            {item.item_name_snapshot} × {item.quantity}
                          </div>
                          <Badge status={item.kot_status} className="mt-0.5 text-[10px]" />
                        </div>
                        <span className="font-semibold">{formatCurrency(item.line_total)}</span>
                      </div>
                    ))}
                  </div>

                  {/* Totals Breakdown */}
                  <div className="space-y-1 rounded-lg bg-muted/40 p-3 text-xs">
                    <div className="flex justify-between">
                      <span>Subtotal</span>
                      <span>{formatCurrency(selectedOrder.subtotal)}</span>
                    </div>
                    <div className="flex justify-between">
                      <span>Discount</span>
                      <span>-{formatCurrency(selectedOrder.discount_amount)}</span>
                    </div>
                    <div className="flex justify-between">
                      <span>Service Charge</span>
                      <span>{formatCurrency(selectedOrder.service_charge_amount)}</span>
                    </div>
                    <div className="flex justify-between">
                      <span>GST Tax</span>
                      <span>{formatCurrency(selectedOrder.tax_amount)}</span>
                    </div>
                    <div className="flex justify-between border-t pt-1.5 text-sm font-bold">
                      <span>Grand Total</span>
                      <span>{formatCurrency(selectedOrder.grand_total)}</span>
                    </div>
                  </div>

                  {/* Primary KOT & Bill Buttons */}
                  <div className="grid grid-cols-2 gap-2">
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={handleSendKot}
                      disabled={selectedOrder.items.length === 0}
                    >
                      <ChefHat className="h-4 w-4" />
                      Fire KOT
                    </Button>
                    <Button
                      size="sm"
                      onClick={handleFinalizeAndInvoice}
                      disabled={selectedOrder.items.length === 0}
                    >
                      {selectedOrder.order_type === "ROOM_SERVICE" ? (
                        <Receipt className="h-4 w-4" />
                      ) : (
                        <CreditCard className="h-4 w-4" />
                      )}
                      {selectedOrder.order_type === "ROOM_SERVICE"
                        ? "Post to Room Folio"
                        : "Bill & GST Invoice"}
                    </Button>
                  </div>

                  {/* Order Utilities: Discount, Transfer, Hold, Split, Cancel */}
                  <div className="space-y-2 border-t pt-3">
                    {hasPermission(user, "pos:approve") ? (
                      <div className="flex gap-2">
                        <Input
                          type="number"
                          step="0.01"
                          value={discountAmt}
                          onChange={(e) => setDiscountAmt(e.target.value)}
                          placeholder="Discount ₹"
                          className="h-8 text-xs"
                        />
                        <Button size="sm" variant="outline" onClick={handleApplyDiscount}>
                          Discount
                        </Button>
                      </div>
                    ) : null}

                    {selectedOrder.order_type === "DINE_IN" &&
                    hasPermission(user, "pos:edit") ? (
                      <div className="flex gap-2">
                        <NativeSelect
                          value={transferTableId}
                          onChange={(e) => setTransferTableId(e.target.value)}
                          className="h-8 text-xs"
                        >
                          <option value="">Transfer Table...</option>
                          {(tablesQuery.data ?? []).map((t) => (
                            <option key={t.id} value={t.id}>
                              Table {t.table_number}
                            </option>
                          ))}
                        </NativeSelect>
                        <Button size="sm" variant="outline" onClick={handleTransferTable}>
                          <ArrowRightLeft className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    ) : null}

                    <div className="flex flex-wrap gap-1.5">
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={selectedOrder.items.length === 0}
                        onClick={() =>
                          printThermalOrderReceipt(
                            selectedOrder,
                            queryClient
                              .getQueryData<Property[]>(["properties"])
                              ?.find((p) => p.id === activePropertyId),
                          )
                        }
                      >
                        <Printer className="h-3.5 w-3.5" />
                        Print 80mm Bill
                      </Button>
                      {hasPermission(user, "pos:edit") ? (
                        <>
                          <Button size="sm" variant="outline" onClick={handleHoldToggle}>
                            {selectedOrder.status === "HOLD" ? (
                              <PlayCircle className="h-3.5 w-3.5" />
                            ) : (
                              <PauseCircle className="h-3.5 w-3.5" />
                            )}
                            {selectedOrder.status === "HOLD" ? "Resume" : "Hold"}
                          </Button>
                          <Button size="sm" variant="outline" onClick={handleSplitFirstItem}>
                            <Scissors className="h-3.5 w-3.5" />
                            Split
                          </Button>
                        </>
                      ) : null}
                      {hasPermission(user, "pos:cancel") ? (
                        <Button size="sm" variant="destructive" onClick={handleCancelOrder}>
                          <XCircle className="h-3.5 w-3.5" />
                          Cancel
                        </Button>
                      ) : null}
                    </div>
                  </div>
                </>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Quick Print Dialog after GST Invoice Generation */}
      <Dialog open={Boolean(issuedInvoice)} onOpenChange={(o) => !o && setIssuedInvoice(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>GST Invoice Ready — {issuedInvoice?.invoice_number}</DialogTitle>
            <DialogDescription>
              Grand Total: {issuedInvoice ? formatCurrency(issuedInvoice.grand_total) : ""}. Choose a print format or open Invoices.
            </DialogDescription>
          </DialogHeader>
          {issuedInvoice ? (
            <div className="grid gap-2 sm:grid-cols-2">
              <Button
                onClick={() =>
                  printGstInvoiceDocument(
                    issuedInvoice,
                    "thermal",
                    queryClient
                      .getQueryData<Property[]>(["properties"])
                      ?.find((p) => p.id === activePropertyId),
                  )
                }
              >
                <Printer className="h-4 w-4" />
                Print 80mm Thermal Bill
              </Button>
              <Button
                variant="outline"
                onClick={() =>
                  printGstInvoiceDocument(
                    issuedInvoice,
                    "a4",
                    queryClient
                      .getQueryData<Property[]>(["properties"])
                      ?.find((p) => p.id === activePropertyId),
                  )
                }
              >
                <Printer className="h-4 w-4" />
                Print A4 GST Invoice
              </Button>
              <Button
                variant="outline"
                onClick={async () => {
                  try {
                    const blob = await apiDownloadBlob(`/invoices/${issuedInvoice.id}/pdf`);
                    downloadBlob(blob, `${issuedInvoice.invoice_number}.pdf`);
                  } catch (err) {
                    toast.error(err instanceof Error ? err.message : "PDF download failed");
                  }
                }}
              >
                <Download className="h-4 w-4" />
                Download PDF
              </Button>
              <Button
                variant="secondary"
                onClick={() => {
                  setIssuedInvoice(null);
                  router.push("/finance/invoices");
                }}
              >
                Open Invoices
              </Button>
            </div>
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}
