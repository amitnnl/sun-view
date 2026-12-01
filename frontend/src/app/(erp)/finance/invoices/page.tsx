"use client";

import * as React from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Ban, Download, FilePlus2, Printer } from "lucide-react";
import { toast } from "sonner";
import { apiDownloadBlob, apiRequest } from "@/lib/api-client";
import { downloadBlob, formatCurrency, formatDateTime } from "@/lib/formatters";
import { hasPermission } from "@/lib/permissions";
import { printGstInvoiceDocument } from "@/lib/print-templates";
import { useAuthStore } from "@/stores/auth-store";
import type { GuestFolio, Invoice, Order, Property } from "@/types/erp";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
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
import { TableSkeleton } from "@/components/ui/skeleton";
import {
  DataTableContainer,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
} from "@/components/ui/table";

export default function InvoicesPage() {
  const queryClient = useQueryClient();
  const { user, activePropertyId, activeBranchId } = useAuthStore();

  const [genOpen, setGenOpen] = React.useState(false);
  const [sourceKind, setSourceKind] = React.useState<"FOLIO" | "ORDER">("FOLIO");
  const [folioId, setFolioId] = React.useState("");
  const [orderId, setOrderId] = React.useState("");
  const [splitMode, setSplitMode] = React.useState<"SINGLE" | "EQUAL">("SINGLE");
  const [splitCount, setSplitCount] = React.useState(2);
  const [stateCode, setStateCode] = React.useState("");
  const [customerName, setCustomerName] = React.useState("");
  const [customerGstin, setCustomerGstin] = React.useState("");
  const [voidTarget, setVoidTarget] = React.useState<Invoice | null>(null);

  const invoicesQuery = useQuery({
    queryKey: ["invoices", activePropertyId],
    queryFn: () => apiRequest<Invoice[]>(`/invoices?property_id=${activePropertyId}`),
  });

  const foliosQuery = useQuery({
    queryKey: ["guest-folios", activePropertyId],
    queryFn: () => apiRequest<GuestFolio[]>(`/guest-folios?property_id=${activePropertyId}`),
    enabled: genOpen && hasPermission(user, "folios:view"),
  });

  const ordersQuery = useQuery({
    queryKey: ["pos-orders-all"],
    queryFn: () => apiRequest<Order[]>("/orders"),
    enabled: genOpen && hasPermission(user, "pos:view"),
  });

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const body: Record<string, unknown> = {
        property_id: activePropertyId,
        branch_id: activeBranchId,
        split_mode: sourceKind === "FOLIO" ? "SINGLE" : splitMode,
        place_of_supply_state_code: stateCode.trim() || null,
        customer_name: customerName.trim() || null,
        customer_gstin: customerGstin.trim() || null,
      };
      if (sourceKind === "FOLIO") {
        body.guest_folio_id = Number(folioId);
      } else {
        body.order_id = Number(orderId);
        if (splitMode === "EQUAL") body.split_count = splitCount;
      }

      const issued = await apiRequest<Invoice[]>("/invoices", { method: "POST", body });
      toast.success(`Issued ${issued.length} GST invoice(s).`);
      setGenOpen(false);
      await queryClient.invalidateQueries({ queryKey: ["invoices"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to generate invoice");
    }
  };

  const handleDownloadPdf = async (inv: Invoice) => {
    try {
      const blob = await apiDownloadBlob(`/invoices/${inv.id}/pdf`);
      downloadBlob(blob, `${inv.invoice_number}.pdf`);
      toast.success(`Downloaded ${inv.invoice_number}.pdf`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "PDF export failed");
    }
  };

  const handleVoid = async () => {
    if (!voidTarget) return;
    try {
      await apiRequest(`/invoices/${voidTarget.id}/void`, {
        method: "POST",
        body: { reason: "Voided by authorized accounting/manager" },
      });
      toast.success(`Invoice ${voidTarget.invoice_number} voided.`);
      setVoidTarget(null);
      await queryClient.invalidateQueries({ queryKey: ["invoices"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to void invoice");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="GST Invoices & Split Billing"
        subtitle="Unified Hotel Folio & POS GST invoicing (CGST+SGST intra-state / IGST interstate) with ReportLab PDF."
        actions={
          hasPermission(user, "invoices:create") ? (
            <Button size="sm" onClick={() => setGenOpen(true)}>
              <FilePlus2 className="h-4 w-4" />
              Generate GST Invoice
            </Button>
          ) : null
        }
      />

      {invoicesQuery.isLoading ? (
        <TableSkeleton rows={5} />
      ) : (
        <DataTableContainer>
          <TableHead>
            <TableRow>
              <TableHeaderCell>Invoice No</TableHeaderCell>
              <TableHeaderCell>Customer</TableHeaderCell>
              <TableHeaderCell>GST Type</TableHeaderCell>
              <TableHeaderCell>Grand Total</TableHeaderCell>
              <TableHeaderCell>Balance Due</TableHeaderCell>
              <TableHeaderCell>Status</TableHeaderCell>
              <TableHeaderCell>Actions</TableHeaderCell>
            </TableRow>
          </TableHead>
          <tbody>
            {(invoicesQuery.data ?? []).map((inv) => (
              <TableRow key={inv.id}>
                <TableCell className="font-mono text-xs font-semibold">
                  {inv.invoice_number}
                  <div className="text-[11px] font-normal text-muted-foreground">
                    {formatDateTime(inv.issued_at)}
                  </div>
                </TableCell>
                <TableCell>
                  <div className="font-medium">{inv.customer_name}</div>
                  {inv.customer_gstin ? (
                    <div className="text-[11px] text-muted-foreground">GSTIN: {inv.customer_gstin}</div>
                  ) : null}
                </TableCell>
                <TableCell className="text-xs">
                  {inv.is_interstate ? (
                    <span>IGST {formatCurrency(inv.igst_total)}</span>
                  ) : (
                    <span>
                      CGST {formatCurrency(inv.cgst_total)} + SGST {formatCurrency(inv.sgst_total)}
                    </span>
                  )}
                </TableCell>
                <TableCell className="font-semibold">{formatCurrency(inv.grand_total)}</TableCell>
                <TableCell>{formatCurrency(inv.balance_due)}</TableCell>
                <TableCell>
                  <div className="flex gap-1">
                    <Badge status={inv.payment_status} />
                    {inv.status === "VOID" ? <Badge status="VOID" /> : null}
                  </div>
                </TableCell>
                <TableCell className="space-x-1.5">
                  {hasPermission(user, "invoices:print") ? (
                    <>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          printGstInvoiceDocument(
                            inv,
                            "thermal",
                            queryClient
                              .getQueryData<Property[]>(["properties"])
                              ?.find((p) => p.id === activePropertyId),
                          )
                        }
                        title="Print 80mm thermal bill"
                      >
                        <Printer className="h-3.5 w-3.5" />
                        80mm
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          printGstInvoiceDocument(
                            inv,
                            "a4",
                            queryClient
                              .getQueryData<Property[]>(["properties"])
                              ?.find((p) => p.id === activePropertyId),
                          )
                        }
                        title="Print A4 GST Tax Invoice"
                      >
                        <Printer className="h-3.5 w-3.5" />
                        A4
                      </Button>
                      <Button size="sm" variant="outline" onClick={() => handleDownloadPdf(inv)}>
                        <Download className="h-3.5 w-3.5" />
                        PDF
                      </Button>
                    </>
                  ) : null}
                  {hasPermission(user, "invoices:cancel") && inv.status !== "VOID" ? (
                    <Button size="sm" variant="destructive" onClick={() => setVoidTarget(inv)}>
                      <Ban className="h-3.5 w-3.5" />
                    </Button>
                  ) : null}
                </TableCell>
              </TableRow>
            ))}
          </tbody>
        </DataTableContainer>
      )}

      {/* Generate Invoice Dialog */}
      <Dialog open={genOpen} onOpenChange={setGenOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Issue GST Tax Invoice</DialogTitle>
            <DialogDescription>
              Reconciles penny-exact splits and determines CGST+SGST vs IGST from Place of Supply.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleGenerate} className="space-y-3">
            <div className="space-y-1">
              <Label>Source Type</Label>
              <NativeSelect
                value={sourceKind}
                onChange={(e) => setSourceKind(e.target.value as "FOLIO" | "ORDER")}
              >
                <option value="FOLIO">Hotel Guest Folio</option>
                <option value="ORDER">Restaurant POS Order</option>
              </NativeSelect>
            </div>

            {sourceKind === "FOLIO" ? (
              <div className="space-y-1">
                <Label>Guest Folio</Label>
                <NativeSelect value={folioId} onChange={(e) => setFolioId(e.target.value)} required>
                  <option value="">Select guest folio...</option>
                  {(foliosQuery.data ?? []).map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.folio_number} — Charges {formatCurrency(f.total_charges)}
                    </option>
                  ))}
                </NativeSelect>
              </div>
            ) : (
              <>
                <div className="space-y-1">
                  <Label>POS Order</Label>
                  <NativeSelect
                    value={orderId}
                    onChange={(e) => setOrderId(e.target.value)}
                    required
                  >
                    <option value="">Select POS order...</option>
                    {(ordersQuery.data ?? []).map((o) => (
                      <option key={o.id} value={o.id}>
                        {o.order_number} ({o.order_type}) — {formatCurrency(o.grand_total)}
                      </option>
                    ))}
                  </NativeSelect>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-1">
                    <Label>Split Mode</Label>
                    <NativeSelect
                      value={splitMode}
                      onChange={(e) => setSplitMode(e.target.value as "SINGLE" | "EQUAL")}
                    >
                      <option value="SINGLE">SINGLE BILL</option>
                      <option value="EQUAL">EQUAL SPLIT</option>
                    </NativeSelect>
                  </div>
                  {splitMode === "EQUAL" ? (
                    <div className="space-y-1">
                      <Label>Split Count</Label>
                      <Input
                        type="number"
                        min={2}
                        max={20}
                        value={splitCount}
                        onChange={(e) => setSplitCount(Number(e.target.value))}
                      />
                    </div>
                  ) : null}
                </div>
              </>
            )}

            <div className="grid grid-cols-3 gap-2">
              <div className="space-y-1">
                <Label>Place of Supply State</Label>
                <Input
                  value={stateCode}
                  onChange={(e) => setStateCode(e.target.value)}
                  placeholder="27 or 29"
                  maxLength={5}
                />
              </div>
              <div className="space-y-1">
                <Label>Buyer Name</Label>
                <Input
                  value={customerName}
                  onChange={(e) => setCustomerName(e.target.value)}
                  placeholder="Optional"
                />
              </div>
              <div className="space-y-1">
                <Label>Buyer GSTIN</Label>
                <Input
                  value={customerGstin}
                  onChange={(e) => setCustomerGstin(e.target.value)}
                  placeholder="Optional"
                  maxLength={15}
                />
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setGenOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Issue GST Invoice</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={Boolean(voidTarget)}
        onOpenChange={(o) => !o && setVoidTarget(null)}
        title={`Void Invoice ${voidTarget?.invoice_number ?? ""}?`}
        description="Voiding marks the GST invoice non-collectible while preserving immutable fiscal audit history."
        confirmLabel="Void Invoice"
        destructive
        onConfirm={handleVoid}
      />
    </div>
  );
}
