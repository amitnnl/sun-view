"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CreditCard, FileText, PlusCircle, Printer } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { formatCurrency, formatDateTime } from "@/lib/formatters";
import { hasPermission } from "@/lib/permissions";
import { printGuestFolioStatement } from "@/lib/print-templates";
import { useAuthStore } from "@/stores/auth-store";
import type { GuestFolio, Invoice, Property } from "@/types/erp";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PageHeader, StatCard } from "@/components/ui/page-header";
import { TableSkeleton } from "@/components/ui/skeleton";
import {
  DataTableContainer,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
} from "@/components/ui/table";

export default function GuestFolioPage() {
  const params = useParams<{ id: string }>();
  const folioId = Number(params.id);
  const router = useRouter();
  const queryClient = useQueryClient();
  const { user, activePropertyId, activeBranchId } = useAuthStore();

  // Extra Charge Form
  const [chargeType, setChargeType] = React.useState("LAUNDRY");
  const [chargeDesc, setChargeDesc] = React.useState("");
  const [chargeQty, setChargeQty] = React.useState("1.00");
  const [chargePrice, setChargePrice] = React.useState("250.00");

  // Payment Form
  const [payAmount, setPayAmount] = React.useState("");
  const [payDesc, setPayDesc] = React.useState("Front desk folio settlement");

  const folioQuery = useQuery({
    queryKey: ["folio", folioId],
    queryFn: () => apiRequest<GuestFolio>(`/guest-folios/${folioId}`),
    enabled: Number.isFinite(folioId),
  });

  const handleAddCharge = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!folioQuery.data) return;
    try {
      await apiRequest("/room-charges", {
        method: "POST",
        body: {
          reservation_id: folioQuery.data.reservation_id,
          charge_type: chargeType,
          description: chargeDesc.trim(),
          quantity: chargeQty,
          unit_price: chargePrice,
          idempotency_key: `chg-${Date.now()}`,
        },
      });
      toast.success("Service charge posted to folio.");
      setChargeDesc("");
      await queryClient.invalidateQueries({ queryKey: ["folio", folioId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to post charge");
    }
  };

  const handlePostPayment = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest(`/guest-folios/${folioId}/payments`, {
        method: "POST",
        body: {
          amount: payAmount,
          description: payDesc.trim(),
          idempotency_key: `fpay-${Date.now()}`,
        },
      });
      toast.success("Payment posted to guest folio.");
      setPayAmount("");
      await queryClient.invalidateQueries({ queryKey: ["folio", folioId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to post payment");
    }
  };

  const handleGenerateGstInvoice = async () => {
    if (!folioQuery.data) return;
    try {
      const invoices = await apiRequest<Invoice[]>("/invoices", {
        method: "POST",
        body: {
          property_id: activePropertyId,
          branch_id: activeBranchId,
          guest_folio_id: folioQuery.data.id,
          split_mode: "SINGLE",
        },
      });
      toast.success(`Issued GST Invoice ${invoices[0]?.invoice_number ?? ""}`);
      router.push("/finance/invoices");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to generate GST invoice");
    }
  };

  if (folioQuery.isLoading) return <TableSkeleton rows={5} />;
  const folio = folioQuery.data;
  if (!folio) return <p className="text-sm text-destructive">Folio not found.</p>;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Guest Folio ${folio.folio_number}`}
        subtitle={`Status: ${folio.status} • Opened ${formatDateTime(folio.opened_at)}`}
        actions={
          <div className="flex gap-2">
            <Button asChild variant="outline" size="sm">
              <Link href="/hotel/front-desk">
                <ArrowLeft className="h-4 w-4" />
                Front Desk
              </Link>
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() =>
                printGuestFolioStatement(
                  folio,
                  queryClient
                    .getQueryData<Property[]>(["properties"])
                    ?.find((p) => p.id === activePropertyId),
                )
              }
            >
              <Printer className="h-4 w-4" />
              Print Folio
            </Button>
            {hasPermission(user, "invoices:create") ? (
              <Button size="sm" onClick={handleGenerateGstInvoice}>
                <FileText className="h-4 w-4" />
                Issue GST Invoice
              </Button>
            ) : null}
          </div>
        }
      />

      <div className="grid gap-4 sm:grid-cols-4">
        <StatCard label="Total Charges" value={formatCurrency(folio.total_charges)} />
        <StatCard label="Total Taxes" value={formatCurrency(folio.total_taxes)} />
        <StatCard label="Total Payments" value={formatCurrency(folio.total_payments)} />
        <StatCard label="Balance Due" value={formatCurrency(folio.balance_due)} />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Folio Ledger Transactions ({folio.transactions.length})</CardTitle>
          </CardHeader>
          <CardContent>
            <DataTableContainer>
              <TableHead>
                <TableRow>
                  <TableHeaderCell>Posted At</TableHeaderCell>
                  <TableHeaderCell>Type</TableHeaderCell>
                  <TableHeaderCell>Description</TableHeaderCell>
                  <TableHeaderCell>Base</TableHeaderCell>
                  <TableHeaderCell>Tax</TableHeaderCell>
                  <TableHeaderCell>Net</TableHeaderCell>
                </TableRow>
              </TableHead>
              <tbody>
                {folio.transactions.map((tx) => (
                  <TableRow key={tx.id}>
                    <TableCell className="text-xs">{formatDateTime(tx.posted_at)}</TableCell>
                    <TableCell>
                      <Badge>{tx.transaction_type}</Badge>
                    </TableCell>
                    <TableCell>{tx.description}</TableCell>
                    <TableCell>{formatCurrency(tx.base_amount)}</TableCell>
                    <TableCell>{formatCurrency(tx.tax_amount)}</TableCell>
                    <TableCell className="font-semibold">{formatCurrency(tx.net_amount)}</TableCell>
                  </TableRow>
                ))}
              </tbody>
            </DataTableContainer>
          </CardContent>
        </Card>

        <div className="space-y-4">
          {hasPermission(user, "folios:create") ? (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-sm">
                  <PlusCircle className="h-4 w-4 text-primary" />
                  Post Room / Service Charge
                </CardTitle>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleAddCharge} className="space-y-2.5">
                  <div className="space-y-1">
                    <Label>Category</Label>
                    <NativeSelect
                      value={chargeType}
                      onChange={(e) => setChargeType(e.target.value)}
                    >
                      <option value="LAUNDRY">LAUNDRY</option>
                      <option value="MINIBAR">MINIBAR</option>
                      <option value="TRANSPORT">TRANSPORT</option>
                      <option value="EXTRA_PERSON">EXTRA_PERSON</option>
                      <option value="LATE_CHECKOUT">LATE_CHECKOUT</option>
                      <option value="MISC">MISC</option>
                    </NativeSelect>
                  </div>
                  <div className="space-y-1">
                    <Label>Description</Label>
                    <Input
                      value={chargeDesc}
                      onChange={(e) => setChargeDesc(e.target.value)}
                      placeholder="Express laundry / airport cab"
                      required
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <div className="space-y-1">
                      <Label>Qty</Label>
                      <Input
                        type="number"
                        step="0.01"
                        value={chargeQty}
                        onChange={(e) => setChargeQty(e.target.value)}
                        required
                      />
                    </div>
                    <div className="space-y-1">
                      <Label>Unit Price (₹)</Label>
                      <Input
                        type="number"
                        step="0.01"
                        value={chargePrice}
                        onChange={(e) => setChargePrice(e.target.value)}
                        required
                      />
                    </div>
                  </div>
                  <Button type="submit" size="sm" className="w-full">
                    Post Charge
                  </Button>
                </form>
              </CardContent>
            </Card>
          ) : null}

          {hasPermission(user, "payments:manage_payments") ? (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-sm">
                  <CreditCard className="h-4 w-4 text-primary" />
                  Record Folio Payment
                </CardTitle>
              </CardHeader>
              <CardContent>
                <form onSubmit={handlePostPayment} className="space-y-2.5">
                  <div className="space-y-1">
                    <Label>Amount (₹)</Label>
                    <Input
                      type="number"
                      step="0.01"
                      value={payAmount}
                      onChange={(e) => setPayAmount(e.target.value)}
                      placeholder={folio.balance_due}
                      required
                    />
                  </div>
                  <div className="space-y-1">
                    <Label>Notes</Label>
                    <Input
                      value={payDesc}
                      onChange={(e) => setPayDesc(e.target.value)}
                      required
                    />
                  </div>
                  <Button type="submit" size="sm" variant="secondary" className="w-full">
                    Record Payment
                  </Button>
                </form>
              </CardContent>
            </Card>
          ) : null}
        </div>
      </div>
    </div>
  );
}
