"use client";

import * as React from "react";
import { format } from "date-fns";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { formatCurrency } from "@/lib/formatters";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";
import type { ExpenseRecord } from "@/types/erp";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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

export default function ExpensesPage() {
  const queryClient = useQueryClient();
  const { user, activePropertyId, activeBranchId } = useAuthStore();
  const [open, setOpen] = React.useState(false);

  const [category, setCategory] = React.useState("UTILITIES");
  const [vendorName, setVendorName] = React.useState("");
  const [expenseDate, setExpenseDate] = React.useState(format(new Date(), "yyyy-MM-dd"));
  const [amount, setAmount] = React.useState("");
  const [taxAmount, setTaxAmount] = React.useState("0.00");
  const [paymentMethod, setPaymentMethod] = React.useState("BANK_TRANSFER");
  const [description, setDescription] = React.useState("");

  const expensesQuery = useQuery({
    queryKey: ["expenses", activePropertyId],
    queryFn: () => apiRequest<ExpenseRecord[]>(`/expenses?property_id=${activePropertyId}`),
  });

  const handleAddExpense = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/expenses", {
        method: "POST",
        body: {
          property_id: activePropertyId,
          branch_id: activeBranchId,
          category: category.trim(),
          vendor_name: vendorName.trim() || null,
          expense_date: expenseDate,
          amount,
          tax_amount: taxAmount || "0.00",
          payment_method: paymentMethod,
          description: description.trim() || null,
        },
      });
      toast.success("Operational expense recorded.");
      setOpen(false);
      setVendorName("");
      setAmount("");
      setDescription("");
      await queryClient.invalidateQueries({ queryKey: ["expenses"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to record expense");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Operational Expenses"
        subtitle="Track utility bills, vendor disbursements, maintenance spend & net cash impact."
        actions={
          hasPermission(user, "expenses:create") ? (
            <Button size="sm" onClick={() => setOpen(true)}>
              <Plus className="h-4 w-4" />
              Record Expense
            </Button>
          ) : null
        }
      />

      {expensesQuery.isLoading ? (
        <TableSkeleton rows={5} />
      ) : (
        <DataTableContainer>
          <TableHead>
            <TableRow>
              <TableHeaderCell>Expense No</TableHeaderCell>
              <TableHeaderCell>Date</TableHeaderCell>
              <TableHeaderCell>Category</TableHeaderCell>
              <TableHeaderCell>Vendor</TableHeaderCell>
              <TableHeaderCell>Method</TableHeaderCell>
              <TableHeaderCell>Total</TableHeaderCell>
            </TableRow>
          </TableHead>
          <tbody>
            {(expensesQuery.data ?? []).map((ex) => (
              <TableRow key={ex.id}>
                <TableCell className="font-mono text-xs font-semibold">{ex.expense_number}</TableCell>
                <TableCell>{ex.expense_date}</TableCell>
                <TableCell>
                  <Badge>{ex.category}</Badge>
                </TableCell>
                <TableCell>{ex.vendor_name ?? "—"}</TableCell>
                <TableCell>{ex.payment_method}</TableCell>
                <TableCell className="font-semibold">{formatCurrency(ex.total_amount)}</TableCell>
              </TableRow>
            ))}
          </tbody>
        </DataTableContainer>
      )}

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Record Operational Expense</DialogTitle>
            <DialogDescription>Feeds live net operating performance and P&L exports.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleAddExpense} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Category</Label>
                <Input value={category} onChange={(e) => setCategory(e.target.value)} required />
              </div>
              <div className="space-y-1">
                <Label>Date</Label>
                <Input
                  type="date"
                  value={expenseDate}
                  onChange={(e) => setExpenseDate(e.target.value)}
                  required
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Vendor Name</Label>
                <Input value={vendorName} onChange={(e) => setVendorName(e.target.value)} />
              </div>
              <div className="space-y-1">
                <Label>Method</Label>
                <NativeSelect
                  value={paymentMethod}
                  onChange={(e) => setPaymentMethod(e.target.value)}
                >
                  <option value="BANK_TRANSFER">BANK_TRANSFER</option>
                  <option value="CASH">CASH</option>
                  <option value="UPI">UPI</option>
                  <option value="CARD">CARD</option>
                  <option value="CHEQUE">CHEQUE</option>
                </NativeSelect>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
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
              <div className="space-y-1">
                <Label>GST / Tax (₹)</Label>
                <Input
                  type="number"
                  step="0.01"
                  value={taxAmount}
                  onChange={(e) => setTaxAmount(e.target.value)}
                />
              </div>
            </div>
            <div className="space-y-1">
              <Label>Notes</Label>
              <Input value={description} onChange={(e) => setDescription(e.target.value)} />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Save Expense</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
