"use client";

import * as React from "react";
import { format } from "date-fns";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, PackageCheck, Plus, Truck } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { formatCurrency } from "@/lib/formatters";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";
import type { InventoryItem, PurchaseOrder, Supplier } from "@/types/erp";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input, NativeSelect } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PageHeader } from "@/components/ui/page-header";
import {
  DataTableContainer,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
} from "@/components/ui/table";

export default function PurchaseManagementPage() {
  const queryClient = useQueryClient();
  const { user, activePropertyId, activeBranchId } = useAuthStore();

  const [supOpen, setSupOpen] = React.useState(false);
  const [poOpen, setPoOpen] = React.useState(false);
  const [grnTarget, setGrnTarget] = React.useState<PurchaseOrder | null>(null);

  const [supCode, setSupCode] = React.useState("");
  const [supName, setSupName] = React.useState("");
  const [supPhone, setSupPhone] = React.useState("");

  const [poSupId, setPoSupId] = React.useState("");
  const [poItemId, setPoItemId] = React.useState("");
  const [poQty, setPoQty] = React.useState("20.000");
  const [poPrice, setPoPrice] = React.useState("50.0000");

  const [grnQty, setGrnQty] = React.useState("");
  const [grnBatch, setGrnBatch] = React.useState("");
  const [grnExpiry, setGrnExpiry] = React.useState("");

  const suppliersQuery = useQuery({
    queryKey: ["suppliers"],
    queryFn: () => apiRequest<Supplier[]>("/suppliers"),
  });

  const posQuery = useQuery({
    queryKey: ["purchase-orders", activePropertyId],
    queryFn: () => apiRequest<PurchaseOrder[]>(`/purchase-orders?property_id=${activePropertyId}`),
  });

  const itemsQuery = useQuery({
    queryKey: ["inv-items"],
    queryFn: () => apiRequest<InventoryItem[]>("/inventory/items"),
  });

  React.useEffect(() => {
    if (!poSupId && suppliersQuery.data?.length) setPoSupId(String(suppliersQuery.data[0].id));
  }, [poSupId, suppliersQuery.data]);

  React.useEffect(() => {
    if (!poItemId && itemsQuery.data?.length) setPoItemId(String(itemsQuery.data[0].id));
  }, [itemsQuery.data, poItemId]);

  const handleCreateSupplier = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/suppliers", {
        method: "POST",
        body: {
          code: supCode.trim().toUpperCase(),
          name: supName.trim(),
          phone: supPhone.trim(),
        },
      });
      toast.success("Supplier added.");
      setSupOpen(false);
      setSupCode("");
      setSupName("");
      setSupPhone("");
      await queryClient.invalidateQueries({ queryKey: ["suppliers"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create supplier");
    }
  };

  const handleCreatePo = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/purchase-orders", {
        method: "POST",
        body: {
          property_id: activePropertyId,
          branch_id: activeBranchId,
          supplier_id: Number(poSupId),
          order_date: format(new Date(), "yyyy-MM-dd"),
          items: [
            {
              inventory_item_id: Number(poItemId),
              ordered_quantity: poQty,
              unit_price: poPrice,
              tax_rate: "5.0000",
            },
          ],
        },
      });
      toast.success("Purchase Order drafted.");
      setPoOpen(false);
      await queryClient.invalidateQueries({ queryKey: ["purchase-orders"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create PO");
    }
  };

  const handleApprovePo = async (poId: number) => {
    try {
      await apiRequest(`/purchase-orders/${poId}/approve`, { method: "POST" });
      toast.success("Purchase Order approved.");
      await queryClient.invalidateQueries({ queryKey: ["purchase-orders"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to approve PO");
    }
  };

  const handleReceiveGrn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!grnTarget || grnTarget.items.length === 0) return;
    const line = grnTarget.items[0];
    try {
      await apiRequest("/goods-received-notes", {
        method: "POST",
        body: {
          property_id: activePropertyId,
          branch_id: activeBranchId,
          purchase_order_id: grnTarget.id,
          supplier_id: grnTarget.supplier_id,
          received_date: format(new Date(), "yyyy-MM-dd"),
          items: [
            {
              purchase_order_item_id: line.id,
              inventory_item_id: line.inventory_item_id,
              received_quantity: grnQty,
              unit_cost: line.unit_price,
              batch_number: grnBatch.trim() || null,
              expiry_date: grnExpiry || null,
            },
          ],
        },
      });
      toast.success("GRN received & stock balance updated.");
      setGrnTarget(null);
      await queryClient.invalidateQueries({ queryKey: ["purchase-orders"] });
      await queryClient.invalidateQueries({ queryKey: ["inv-stock"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "GRN receipt failed");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Procurement, Suppliers & Goods Receiving"
        subtitle="Manage vendors, issue & approve Purchase Orders, and receive stock batches via GRN."
        actions={
          <div className="flex gap-2">
            {hasPermission(user, "suppliers:create") ? (
              <Button size="sm" variant="outline" onClick={() => setSupOpen(true)}>
                <Truck className="h-4 w-4" />
                Add Supplier
              </Button>
            ) : null}
            {hasPermission(user, "purchases:create") &&
            (suppliersQuery.data?.length ?? 0) > 0 &&
            (itemsQuery.data?.length ?? 0) > 0 ? (
              <Button size="sm" onClick={() => setPoOpen(true)}>
                <Plus className="h-4 w-4" />
                New Purchase Order
              </Button>
            ) : null}
          </div>
        }
      />

      {/* Suppliers Grid */}
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">Approved Vendors ({suppliersQuery.data?.length ?? 0})</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-3">
          {(suppliersQuery.data ?? []).map((s) => (
            <div key={s.id} className="rounded-lg border px-3 py-2 text-xs">
              <div className="font-semibold">
                {s.name} ({s.code})
              </div>
              <div className="text-muted-foreground">
                {s.phone} • Terms {s.payment_terms_days}d
              </div>
            </div>
          ))}
        </CardContent>
      </Card>

      {/* Purchase Orders Table */}
      <DataTableContainer>
        <TableHead>
          <TableRow>
            <TableHeaderCell>PO Number</TableHeaderCell>
            <TableHeaderCell>Order Date</TableHeaderCell>
            <TableHeaderCell>Grand Total</TableHeaderCell>
            <TableHeaderCell>Status</TableHeaderCell>
            <TableHeaderCell>Actions</TableHeaderCell>
          </TableRow>
        </TableHead>
        <tbody>
          {(posQuery.data ?? []).map((po) => (
            <TableRow key={po.id}>
              <TableCell className="font-mono text-xs font-semibold">{po.po_number}</TableCell>
              <TableCell>{po.order_date}</TableCell>
              <TableCell className="font-semibold">{formatCurrency(po.grand_total)}</TableCell>
              <TableCell>
                <Badge status={po.status} />
              </TableCell>
              <TableCell className="space-x-2">
                {hasPermission(user, "purchases:approve") && po.status === "DRAFT" ? (
                  <Button size="sm" variant="outline" onClick={() => handleApprovePo(po.id)}>
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Approve
                  </Button>
                ) : null}
                {hasPermission(user, "purchases:create") &&
                ["APPROVED", "PARTIALLY_RECEIVED"].includes(po.status) ? (
                  <Button
                    size="sm"
                    onClick={() => {
                      setGrnTarget(po);
                      const line = po.items[0];
                      const rem = line
                        ? Number(line.ordered_quantity) - Number(line.received_quantity)
                        : 0;
                      setGrnQty(rem > 0 ? rem.toFixed(3) : "1.000");
                    }}
                  >
                    <PackageCheck className="h-3.5 w-3.5" />
                    Receive GRN
                  </Button>
                ) : null}
              </TableCell>
            </TableRow>
          ))}
        </tbody>
      </DataTableContainer>

      {/* Add Supplier Dialog */}
      <Dialog open={supOpen} onOpenChange={setSupOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Register Vendor / Supplier</DialogTitle>
            <DialogDescription>Add a vendor to issue Purchase Orders and GRNs.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCreateSupplier} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Code</Label>
                <Input value={supCode} onChange={(e) => setSupCode(e.target.value)} required />
              </div>
              <div className="space-y-1">
                <Label>Phone</Label>
                <Input value={supPhone} onChange={(e) => setSupPhone(e.target.value)} required />
              </div>
            </div>
            <div className="space-y-1">
              <Label>Supplier Name</Label>
              <Input value={supName} onChange={(e) => setSupName(e.target.value)} required />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setSupOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Save Supplier</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* New PO Dialog */}
      <Dialog open={poOpen} onOpenChange={setPoOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Draft Purchase Order</DialogTitle>
            <DialogDescription>Creates a PO awaiting approval before goods receiving.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCreatePo} className="space-y-3">
            <div className="space-y-1">
              <Label>Supplier</Label>
              <NativeSelect value={poSupId} onChange={(e) => setPoSupId(e.target.value)}>
                {(suppliersQuery.data ?? []).map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="space-y-1">
              <Label>Item</Label>
              <NativeSelect value={poItemId} onChange={(e) => setPoItemId(e.target.value)}>
                {(itemsQuery.data ?? []).map((it) => (
                  <option key={it.id} value={it.id}>
                    {it.name} ({it.unit_of_measure})
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Order Quantity</Label>
                <Input
                  type="number"
                  step="0.001"
                  value={poQty}
                  onChange={(e) => setPoQty(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-1">
                <Label>Unit Price (₹)</Label>
                <Input
                  type="number"
                  step="0.0001"
                  value={poPrice}
                  onChange={(e) => setPoPrice(e.target.value)}
                  required
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setPoOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Create PO</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Receive GRN Dialog */}
      <Dialog open={Boolean(grnTarget)} onOpenChange={(o) => !o && setGrnTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Receive Goods ({grnTarget?.po_number})</DialogTitle>
            <DialogDescription>Creates GRN, StockBatch & increments StockBalance.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleReceiveGrn} className="space-y-3">
            <div className="space-y-1">
              <Label>Received Quantity</Label>
              <Input
                type="number"
                step="0.001"
                value={grnQty}
                onChange={(e) => setGrnQty(e.target.value)}
                required
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Batch No</Label>
                <Input
                  value={grnBatch}
                  onChange={(e) => setGrnBatch(e.target.value)}
                  placeholder="BATCH-01"
                />
              </div>
              <div className="space-y-1">
                <Label>Expiry Date</Label>
                <Input
                  type="date"
                  value={grnExpiry}
                  onChange={(e) => setGrnExpiry(e.target.value)}
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setGrnTarget(null)}>
                Cancel
              </Button>
              <Button type="submit">Confirm GRN Receipt</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
