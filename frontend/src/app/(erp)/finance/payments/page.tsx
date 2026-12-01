"use client";

import * as React from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CreditCard, Lock, Plus, RotateCcw, Unlock } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { formatCurrency, formatDateTime } from "@/lib/formatters";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";
import type { CashRegister, Invoice, PaymentRecord, RefundRecord } from "@/types/erp";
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
import { Label } from "@/components/ui/label";
import { PageHeader } from "@/components/ui/page-header";
import {
  DataTableContainer,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
} from "@/components/ui/table";

export default function PaymentsAndRegistersPage() {
  const queryClient = useQueryClient();
  const { user, activePropertyId, activeBranchId } = useAuthStore();

  const [payOpen, setPayOpen] = React.useState(false);
  const [refundTarget, setRefundTarget] = React.useState<PaymentRecord | null>(null);
  const [regOpen, setRegOpen] = React.useState(false);
  const [closeTarget, setCloseTarget] = React.useState<CashRegister | null>(null);

  const [invoiceId, setInvoiceId] = React.useState("");
  const [method, setMethod] = React.useState("UPI");
  const [amount, setAmount] = React.useState("");
  const [extRef, setExtRef] = React.useState("");
  const [cardLast4, setCardLast4] = React.useState("");

  const [refAmount, setRefAmount] = React.useState("");
  const [refReason, setRefReason] = React.useState("");

  const [regName, setRegName] = React.useState("Front Desk Shift 1");
  const [regOpening, setRegOpening] = React.useState("5000.00");
  const [actualClosing, setActualClosing] = React.useState("");

  const paymentsQuery = useQuery({
    queryKey: ["payments", activePropertyId],
    queryFn: () => apiRequest<PaymentRecord[]>(`/payments?property_id=${activePropertyId}`),
  });

  const refundsQuery = useQuery({
    queryKey: ["refunds", activePropertyId],
    queryFn: () => apiRequest<RefundRecord[]>(`/refunds?property_id=${activePropertyId}`),
  });

  const registersQuery = useQuery({
    queryKey: ["cash-registers", activePropertyId],
    queryFn: () => apiRequest<CashRegister[]>(`/cash-registers?property_id=${activePropertyId}`),
  });

  const invoicesQuery = useQuery({
    queryKey: ["invoices", activePropertyId],
    queryFn: () => apiRequest<Invoice[]>(`/invoices?property_id=${activePropertyId}`),
    enabled: payOpen && hasPermission(user, "invoices:view"),
  });

  const openReg = (registersQuery.data ?? []).find((r) => r.status === "OPEN");

  const handleCollectPayment = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/payments", {
        method: "POST",
        body: {
          property_id: activePropertyId,
          branch_id: activeBranchId,
          payment_method: method,
          amount,
          external_reference: extRef.trim() || null,
          card_last4: cardLast4.trim() || null,
          cash_register_id: method === "CASH" && openReg ? openReg.id : null,
          allocations: invoiceId ? [{ invoice_id: Number(invoiceId), amount }] : [],
          idempotency_key: `pay-${Date.now()}`,
        },
      });
      toast.success("Payment collected & allocated.");
      setPayOpen(false);
      setExtRef("");
      setCardLast4("");
      await queryClient.invalidateQueries({ queryKey: ["payments"] });
      await queryClient.invalidateQueries({ queryKey: ["invoices"] });
      await queryClient.invalidateQueries({ queryKey: ["cash-registers"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Payment failed");
    }
  };

  const handleIssueRefund = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!refundTarget) return;
    try {
      await apiRequest("/refunds", {
        method: "POST",
        body: {
          property_id: activePropertyId,
          payment_id: refundTarget.id,
          amount: refAmount,
          refund_method: "ORIGINAL_SOURCE",
          reason: refReason.trim(),
          idempotency_key: `ref-${Date.now()}`,
        },
      });
      toast.success("Refund processed cleanly.");
      setRefundTarget(null);
      setRefReason("");
      await queryClient.invalidateQueries({ queryKey: ["payments"] });
      await queryClient.invalidateQueries({ queryKey: ["refunds"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Refund failed");
    }
  };

  const handleOpenRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/cash-registers/open", {
        method: "POST",
        body: {
          property_id: activePropertyId,
          branch_id: activeBranchId,
          register_name: regName.trim(),
          opening_balance: regOpening,
        },
      });
      toast.success("Cash register opened.");
      setRegOpen(false);
      await queryClient.invalidateQueries({ queryKey: ["cash-registers"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to open register");
    }
  };

  const handleCloseRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!closeTarget) return;
    try {
      await apiRequest(`/cash-registers/${closeTarget.id}/close`, {
        method: "POST",
        body: { actual_closing_balance: actualClosing },
      });
      toast.success("Cash register shift closed & variance computed.");
      setCloseTarget(null);
      await queryClient.invalidateQueries({ queryKey: ["cash-registers"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to close register");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Payments, Refunds & Cash Registers"
        subtitle="Multi-mode invoice settlements, PAN-blocked references, traceable refunds & cashier drawer reconciliation."
        actions={
          hasPermission(user, "payments:manage_payments") ? (
            <div className="flex gap-2">
              {!openReg ? (
                <Button size="sm" variant="outline" onClick={() => setRegOpen(true)}>
                  <Unlock className="h-4 w-4" />
                  Open Cash Drawer
                </Button>
              ) : null}
              <Button size="sm" onClick={() => setPayOpen(true)}>
                <Plus className="h-4 w-4" />
                Collect Payment
              </Button>
            </div>
          ) : null
        }
      />

      {/* Cash Registers */}
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">Cash Register Shifts ({registersQuery.data?.length ?? 0})</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 text-xs">
          {(registersQuery.data ?? []).map((reg) => (
            <div key={reg.id} className="rounded-lg border p-3 space-y-1.5">
              <div className="flex items-center justify-between font-semibold">
                <span>{reg.register_name}</span>
                <Badge status={reg.status} />
              </div>
              <div>Opening: {formatCurrency(reg.opening_balance)}</div>
              <div>Expected: {formatCurrency(reg.expected_closing_balance ?? reg.opening_balance)}</div>
              {reg.variance_amount !== null ? (
                <div className="font-semibold">
                  Variance: {formatCurrency(reg.variance_amount)}
                </div>
              ) : null}
              {reg.status === "OPEN" && hasPermission(user, "payments:manage_payments") ? (
                <Button
                  size="sm"
                  variant="outline"
                  className="mt-1 w-full"
                  onClick={() => {
                    setCloseTarget(reg);
                    setActualClosing(reg.expected_closing_balance ?? reg.opening_balance);
                  }}
                >
                  <Lock className="h-3.5 w-3.5" />
                  Close Shift
                </Button>
              ) : null}
            </div>
          ))}
        </CardContent>
      </Card>

      {/* Payments Table */}
      <DataTableContainer>
        <TableHead>
          <TableRow>
            <TableHeaderCell>Receipt No</TableHeaderCell>
            <TableHeaderCell>Method</TableHeaderCell>
            <TableHeaderCell>Amount</TableHeaderCell>
            <TableHeaderCell>Refunded</TableHeaderCell>
            <TableHeaderCell>Reference</TableHeaderCell>
            <TableHeaderCell>Action</TableHeaderCell>
          </TableRow>
        </TableHead>
        <tbody>
          {(paymentsQuery.data ?? []).map((p) => (
            <TableRow key={p.id}>
              <TableCell className="font-mono text-xs font-semibold">
                {p.payment_number}
                <div className="font-normal text-muted-foreground">
                  {formatDateTime(p.received_at)}
                </div>
              </TableCell>
              <TableCell>
                <Badge>{p.payment_method}</Badge>
              </TableCell>
              <TableCell className="font-semibold">{formatCurrency(p.amount)}</TableCell>
              <TableCell>{formatCurrency(p.refunded_amount)}</TableCell>
              <TableCell className="text-xs text-muted-foreground">
                {p.external_reference ?? (p.card_last4 ? `Card •••• ${p.card_last4}` : "—")}
              </TableCell>
              <TableCell>
                {hasPermission(user, "payments:approve") &&
                Number(p.refunded_amount) < Number(p.amount) ? (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      setRefundTarget(p);
                      setRefAmount(
                        (Number(p.amount) - Number(p.refunded_amount)).toFixed(2),
                      );
                    }}
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Refund
                  </Button>
                ) : null}
              </TableCell>
            </TableRow>
          ))}
        </tbody>
      </DataTableContainer>

      {/* Refunds History */}
      {(refundsQuery.data?.length ?? 0) > 0 ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Processed Refunds ({refundsQuery.data?.length})</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {(refundsQuery.data ?? []).map((rf) => (
              <div key={rf.id} className="flex items-center justify-between rounded border p-2.5">
                <span>
                  <strong>{rf.refund_number}</strong> • {rf.refund_method} • {rf.reason}
                </span>
                <span className="font-semibold text-rose-600">{formatCurrency(rf.amount)}</span>
              </div>
            ))}
          </CardContent>
        </Card>
      ) : null}

      {/* Collect Payment Dialog */}
      <Dialog open={payOpen} onOpenChange={setPayOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <CreditCard className="h-4 w-4 text-primary" />
              Collect Payment
            </DialogTitle>
            <DialogDescription>Raw card PAN digits (13–19 digits) are rejected automatically.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCollectPayment} className="space-y-3">
            <div className="space-y-1">
              <Label>Allocate to Invoice (Optional)</Label>
              <NativeSelect
                value={invoiceId}
                onChange={(e) => {
                  setInvoiceId(e.target.value);
                  const found = (invoicesQuery.data ?? []).find(
                    (i) => String(i.id) === e.target.value,
                  );
                  if (found) setAmount(found.balance_due);
                }}
              >
                <option value="">Unallocated / Advance Receipt</option>
                {(invoicesQuery.data ?? [])
                  .filter((i) => i.status !== "VOID" && Number(i.balance_due) > 0)
                  .map((i) => (
                    <option key={i.id} value={i.id}>
                      {i.invoice_number} — Balance {formatCurrency(i.balance_due)}
                    </option>
                  ))}
              </NativeSelect>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Method</Label>
                <NativeSelect value={method} onChange={(e) => setMethod(e.target.value)}>
                  <option value="CASH">CASH</option>
                  <option value="CARD">CARD</option>
                  <option value="UPI">UPI</option>
                  <option value="BANK_TRANSFER">BANK_TRANSFER</option>
                  <option value="WALLET">WALLET</option>
                </NativeSelect>
              </div>
              <div className="space-y-1">
                <Label>Amount (₹)</Label>
                <Input
                  type="number"
                  step="0.01"
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  required
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Reference / UTR</Label>
                <Input value={extRef} onChange={(e) => setExtRef(e.target.value)} />
              </div>
              <div className="space-y-1">
                <Label>Card Last 4 (Optional)</Label>
                <Input
                  value={cardLast4}
                  onChange={(e) => setCardLast4(e.target.value)}
                  maxLength={4}
                  placeholder="4242"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setPayOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Record Payment</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Refund Dialog */}
      <Dialog open={Boolean(refundTarget)} onOpenChange={(o) => !o && setRefundTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Issue Refund ({refundTarget?.payment_number})</DialogTitle>
            <DialogDescription>Validates remaining refundable payment amount safely.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleIssueRefund} className="space-y-3">
            <div className="space-y-1">
              <Label>Refund Amount (₹)</Label>
              <Input
                type="number"
                step="0.01"
                value={refAmount}
                onChange={(e) => setRefAmount(e.target.value)}
                required
              />
            </div>
            <div className="space-y-1">
              <Label>Reason</Label>
              <Input
                value={refReason}
                onChange={(e) => setRefReason(e.target.value)}
                minLength={3}
                required
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setRefundTarget(null)}>
                Cancel
              </Button>
              <Button type="submit" variant="destructive">
                Process Refund
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Open Register Dialog */}
      <Dialog open={regOpen} onOpenChange={setRegOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Open Cash Register</DialogTitle>
            <DialogDescription>Start a cashier drawer shift with opening float.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleOpenRegister} className="space-y-3">
            <div className="space-y-1">
              <Label>Register Name</Label>
              <Input value={regName} onChange={(e) => setRegName(e.target.value)} required />
            </div>
            <div className="space-y-1">
              <Label>Opening Float (₹)</Label>
              <Input
                type="number"
                step="0.01"
                value={regOpening}
                onChange={(e) => setRegOpening(e.target.value)}
                required
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setRegOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Open Register</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Close Register Dialog */}
      <Dialog open={Boolean(closeTarget)} onOpenChange={(o) => !o && setCloseTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Close Cash Shift ({closeTarget?.register_name})</DialogTitle>
            <DialogDescription>
              Expected cash: {formatCurrency(closeTarget?.expected_closing_balance ?? 0)}
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCloseRegister} className="space-y-3">
            <div className="space-y-1">
              <Label>Actual Counted Cash (₹)</Label>
              <Input
                type="number"
                step="0.01"
                value={actualClosing}
                onChange={(e) => setActualClosing(e.target.value)}
                required
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setCloseTarget(null)}>
                Cancel
              </Button>
              <Button type="submit">Close & Calculate Variance</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
