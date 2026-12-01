"use client";

import * as React from "react";
import Link from "next/link";
import { addDays, format } from "date-fns";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { LogIn, LogOut, ReceiptText, UserCheck } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { formatCurrency } from "@/lib/formatters";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";
import type {
  AvailableRoomQuote,
  Guest,
  GuestFolio,
  RatePlan,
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
import { Label } from "@/components/ui/label";
import { PageHeader } from "@/components/ui/page-header";
import { TableSkeleton } from "@/components/ui/skeleton";

export default function FrontDeskPage() {
  const queryClient = useQueryClient();
  const { user, activePropertyId, activeBranchId } = useAuthStore();
  const [tab, setTab] = React.useState<"arrivals" | "inhouse" | "walkin">("arrivals");

  // Check-in dialog
  const [ciTarget, setCiTarget] = React.useState<Reservation | null>(null);
  const [securityDeposit, setSecurityDeposit] = React.useState("0.00");
  const [advancePayment, setAdvancePayment] = React.useState("0.00");
  const [keyCards, setKeyCards] = React.useState(2);

  // Check-out dialog
  const [coTarget, setCoTarget] = React.useState<Reservation | null>(null);
  const [lateFee, setLateFee] = React.useState("0.00");
  const [settlementAmount, setSettlementAmount] = React.useState("0.00");
  const [overrideBalance, setOverrideBalance] = React.useState(false);
  const [overrideReason, setOverrideReason] = React.useState("");

  // Walk-in Check-in form
  const todayStr = format(new Date(), "yyyy-MM-dd");
  const tomorrowStr = format(addDays(new Date(), 1), "yyyy-MM-dd");
  const [walkInOutDate, setWalkInOutDate] = React.useState(tomorrowStr);
  const [walkInRoomId, setWalkInRoomId] = React.useState("");
  const [walkInGuestId, setWalkInGuestId] = React.useState("");
  const [walkInRatePlanId, setWalkInRatePlanId] = React.useState("");
  const [walkInDeposit, setWalkInDeposit] = React.useState("1000.00");

  const reservationsQuery = useQuery({
    queryKey: ["reservations", activePropertyId],
    queryFn: () => apiRequest<Reservation[]>(`/reservations?property_id=${activePropertyId}`),
  });

  const foliosQuery = useQuery({
    queryKey: ["guest-folios", activePropertyId],
    queryFn: () => apiRequest<GuestFolio[]>(`/guest-folios?property_id=${activePropertyId}`),
    enabled: hasPermission(user, "folios:view"),
  });

  const availQuery = useQuery({
    queryKey: ["walkin-avail", activePropertyId, todayStr, walkInOutDate],
    queryFn: () =>
      apiRequest<AvailableRoomQuote[]>(
        `/availability?property_id=${activePropertyId}&check_in_date=${todayStr}&check_out_date=${walkInOutDate}`,
      ),
    enabled: tab === "walkin" && walkInOutDate > todayStr,
  });

  const guestsQuery = useQuery({
    queryKey: ["guests"],
    queryFn: () => apiRequest<Guest[]>("/guests"),
    enabled: tab === "walkin",
  });

  const ratePlansQuery = useQuery({
    queryKey: ["rate-plans", activePropertyId],
    queryFn: () => apiRequest<RatePlan[]>(`/rate-plans?property_id=${activePropertyId}`),
    enabled: tab === "walkin",
  });

  const folioByResId = React.useMemo(() => {
    const map = new Map<number, GuestFolio>();
    for (const f of foliosQuery.data ?? []) {
      map.set(f.reservation_id, f);
    }
    return map;
  }, [foliosQuery.data]);

  const handleConfirmCheckIn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ciTarget) return;
    try {
      const resp = await apiRequest<{ slip_number: string; folio_number: string }>("/check-in", {
        method: "POST",
        body: {
          reservation_id: ciTarget.id,
          id_verified: true,
          security_deposit_amount: securityDeposit || "0.00",
          advance_payment_received: advancePayment || "0.00",
          key_cards_issued: keyCards,
        },
      });
      toast.success(`Checked in! Slip ${resp.slip_number} • Folio ${resp.folio_number}`);
      setCiTarget(null);
      await queryClient.invalidateQueries({ queryKey: ["reservations"] });
      await queryClient.invalidateQueries({ queryKey: ["guest-folios"] });
      await queryClient.invalidateQueries({ queryKey: ["rooms"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Check-in failed");
    }
  };

  const handleConfirmCheckOut = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!coTarget) return;
    try {
      const resp = await apiRequest<{ booking_ref: string; housekeeping_task_ids: number[] }>(
        "/check-out",
        {
          method: "POST",
          body: {
            reservation_id: coTarget.id,
            late_checkout_fee: lateFee || "0.00",
            settlement_payment_amount: settlementAmount || "0.00",
            credit_exception_approved: overrideBalance,
            credit_approval_reason: overrideReason.trim() || null,
          },
        },
      );
      toast.success(
        `Checked out ${resp.booking_ref}. ${resp.housekeeping_task_ids.length} cleaning task(s) created.`,
      );
      setCoTarget(null);
      setOverrideBalance(false);
      setOverrideReason("");
      await queryClient.invalidateQueries({ queryKey: ["reservations"] });
      await queryClient.invalidateQueries({ queryKey: ["guest-folios"] });
      await queryClient.invalidateQueries({ queryKey: ["rooms"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Check-out failed");
    }
  };

  const handleWalkInCheckIn = async (e: React.FormEvent) => {
    e.preventDefault();
    const quote = (availQuery.data ?? []).find((q) => String(q.room_id) === walkInRoomId);
    if (!quote || !walkInGuestId || !walkInRatePlanId) {
      toast.error("Select room, guest, and rate plan.");
      return;
    }
    try {
      const resp = await apiRequest<{ booking_ref: string; folio_number: string }>("/check-in", {
        method: "POST",
        body: {
          walk_in_booking: {
            property_id: activePropertyId,
            branch_id: activeBranchId,
            primary_guest_id: Number(walkInGuestId),
            booking_type: "WALK_IN",
            booking_source: "WALK_IN",
            check_in_date: todayStr,
            check_out_date: walkInOutDate,
            rooms: [
              {
                room_type_id: quote.room_type_id,
                room_id: quote.room_id,
                rate_plan_id: Number(walkInRatePlanId),
                adults: 1,
                children: 0,
              },
            ],
          },
          id_verified: true,
          security_deposit_amount: walkInDeposit || "0.00",
          key_cards_issued: 2,
        },
      });
      toast.success(`Walk-in checked in (${resp.booking_ref} / ${resp.folio_number})`);
      setTab("inhouse");
      await queryClient.invalidateQueries({ queryKey: ["reservations"] });
      await queryClient.invalidateQueries({ queryKey: ["guest-folios"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Walk-in check-in failed");
    }
  };

  const arrivals = (reservationsQuery.data ?? []).filter((r) =>
    ["CONFIRMED", "PENDING"].includes(r.status),
  );
  const inHouse = (reservationsQuery.data ?? []).filter((r) => r.status === "CHECKED_IN");

  return (
    <div className="space-y-6">
      <PageHeader
        title="Front Desk Desk & Check-In / Check-Out"
        subtitle="Manage arrivals, instant walk-in check-ins, live guest folios & balance-guarded check-outs."
      />

      <div className="flex flex-wrap gap-2">
        <Button
          size="sm"
          variant={tab === "arrivals" ? "default" : "outline"}
          onClick={() => setTab("arrivals")}
        >
          <LogIn className="h-4 w-4" />
          Arrivals ({arrivals.length})
        </Button>
        <Button
          size="sm"
          variant={tab === "inhouse" ? "default" : "outline"}
          onClick={() => setTab("inhouse")}
        >
          <UserCheck className="h-4 w-4" />
          In-House / Check-Out ({inHouse.length})
        </Button>
        {hasPermission(user, "front_desk:create") ? (
          <Button
            size="sm"
            variant={tab === "walkin" ? "default" : "outline"}
            onClick={() => setTab("walkin")}
          >
            Walk-In Instant Check-In
          </Button>
        ) : null}
      </div>

      {reservationsQuery.isLoading ? (
        <TableSkeleton rows={5} />
      ) : tab === "arrivals" ? (
        <div className="grid gap-4 md:grid-cols-2">
          {arrivals.map((res) => (
            <Card key={res.id}>
              <CardHeader className="pb-2">
                <div className="flex items-center justify-between">
                  <CardTitle>{res.booking_ref}</CardTitle>
                  <Badge status={res.status} />
                </div>
                <CardDescription>
                  {res.check_in_date} → {res.check_out_date} • {res.rooms.length} room(s)
                </CardDescription>
              </CardHeader>
              <CardContent className="flex items-center justify-between text-sm">
                <span>Est. Total: {formatCurrency(res.estimated_total)}</span>
                {hasPermission(user, "front_desk:create") ? (
                  <Button size="sm" onClick={() => setCiTarget(res)}>
                    <LogIn className="h-4 w-4" />
                    Check In
                  </Button>
                ) : null}
              </CardContent>
            </Card>
          ))}
          {arrivals.length === 0 ? (
            <p className="col-span-2 py-8 text-center text-sm text-muted-foreground">
              No pending arrivals ready for check-in.
            </p>
          ) : null}
        </div>
      ) : tab === "inhouse" ? (
        <div className="grid gap-4 md:grid-cols-2">
          {inHouse.map((res) => {
            const folio = folioByResId.get(res.id);
            return (
              <Card key={res.id}>
                <CardHeader className="pb-2">
                  <div className="flex items-center justify-between">
                    <CardTitle>{res.booking_ref}</CardTitle>
                    <Badge status="OCCUPIED">IN-HOUSE</Badge>
                  </div>
                  <CardDescription>
                    {res.check_in_date} → {res.check_out_date}
                    {folio ? ` • Folio ${folio.folio_number}` : ""}
                  </CardDescription>
                </CardHeader>
                <CardContent className="flex flex-wrap items-center justify-between gap-2 text-sm">
                  <div>
                    <span className="text-muted-foreground">Folio Balance: </span>
                    <strong className="text-primary">
                      {folio ? formatCurrency(folio.balance_due) : "Loading..."}
                    </strong>
                  </div>
                  <div className="flex gap-2">
                    {folio ? (
                      <Button asChild size="sm" variant="outline">
                        <Link href={`/hotel/folios/${folio.id}`}>
                          <ReceiptText className="h-4 w-4" />
                          Folio
                        </Link>
                      </Button>
                    ) : null}
                    {hasPermission(user, "front_desk:create") ? (
                      <Button
                        size="sm"
                        variant="destructive"
                        onClick={() => {
                          setCoTarget(res);
                          setSettlementAmount(folio?.balance_due ?? "0.00");
                        }}
                      >
                        <LogOut className="h-4 w-4" />
                        Check Out
                      </Button>
                    ) : null}
                  </div>
                </CardContent>
              </Card>
            );
          })}
          {inHouse.length === 0 ? (
            <p className="col-span-2 py-8 text-center text-sm text-muted-foreground">
              No checked-in guests currently in-house.
            </p>
          ) : null}
        </div>
      ) : (
        <Card className="max-w-xl">
          <CardHeader>
            <CardTitle>Walk-In Instant Check-In</CardTitle>
            <CardDescription>
              Atomically books room nights, opens Guest Folio & marks room OCCUPIED.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleWalkInCheckIn} className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1">
                  <Label>Check-In (Today)</Label>
                  <Input value={todayStr} disabled />
                </div>
                <div className="space-y-1">
                  <Label>Check-Out Date</Label>
                  <Input
                    type="date"
                    value={walkInOutDate}
                    onChange={(e) => setWalkInOutDate(e.target.value)}
                    required
                  />
                </div>
              </div>
              <div className="space-y-1">
                <Label>Available Room</Label>
                <NativeSelect
                  value={walkInRoomId}
                  onChange={(e) => setWalkInRoomId(e.target.value)}
                  required
                >
                  <option value="">Select available room...</option>
                  {(availQuery.data ?? []).map((q) => (
                    <option key={q.room_id} value={q.room_id}>
                      Room {q.room_number} ({q.room_type_name}) — {formatCurrency(q.total_estimate)}
                    </option>
                  ))}
                </NativeSelect>
              </div>
              <div className="space-y-1">
                <Label>Guest</Label>
                <NativeSelect
                  value={walkInGuestId}
                  onChange={(e) => setWalkInGuestId(e.target.value)}
                  required
                >
                  <option value="">Select guest...</option>
                  {(guestsQuery.data ?? []).map((g) => (
                    <option key={g.id} value={g.id}>
                      {g.full_name} ({g.mobile_number})
                    </option>
                  ))}
                </NativeSelect>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1">
                  <Label>Rate Plan</Label>
                  <NativeSelect
                    value={walkInRatePlanId}
                    onChange={(e) => setWalkInRatePlanId(e.target.value)}
                    required
                  >
                    <option value="">Select plan...</option>
                    {(ratePlansQuery.data ?? []).map((rp) => (
                      <option key={rp.id} value={rp.id}>
                        {rp.name} ({rp.meal_plan})
                      </option>
                    ))}
                  </NativeSelect>
                </div>
                <div className="space-y-1">
                  <Label>Security Deposit (₹)</Label>
                  <Input
                    type="number"
                    step="0.01"
                    value={walkInDeposit}
                    onChange={(e) => setWalkInDeposit(e.target.value)}
                  />
                </div>
              </div>
              <Button type="submit">Complete Walk-In Check-In</Button>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Check-In Modal */}
      <Dialog open={Boolean(ciTarget)} onOpenChange={(o) => !o && setCiTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Check In {ciTarget?.booking_ref}</DialogTitle>
            <DialogDescription>Issue key cards and open guest folio.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleConfirmCheckIn} className="space-y-3">
            <div className="grid grid-cols-3 gap-3">
              <div className="space-y-1">
                <Label>Security Deposit</Label>
                <Input
                  type="number"
                  step="0.01"
                  value={securityDeposit}
                  onChange={(e) => setSecurityDeposit(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label>Advance Payment</Label>
                <Input
                  type="number"
                  step="0.01"
                  value={advancePayment}
                  onChange={(e) => setAdvancePayment(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label>Key Cards</Label>
                <Input
                  type="number"
                  min={1}
                  max={10}
                  value={keyCards}
                  onChange={(e) => setKeyCards(Number(e.target.value))}
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setCiTarget(null)}>
                Cancel
              </Button>
              <Button type="submit">Confirm Check-In</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Check-Out Modal */}
      <Dialog open={Boolean(coTarget)} onOpenChange={(o) => !o && setCoTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Check Out {coTarget?.booking_ref}</DialogTitle>
            <DialogDescription>
              Settles open folio balance and triggers DIRTY room + Housekeeping task creation.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleConfirmCheckOut} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Late Checkout Fee (₹)</Label>
                <Input
                  type="number"
                  step="0.01"
                  value={lateFee}
                  onChange={(e) => setLateFee(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label>Settlement Payment (₹)</Label>
                <Input
                  type="number"
                  step="0.01"
                  value={settlementAmount}
                  onChange={(e) => setSettlementAmount(e.target.value)}
                />
              </div>
            </div>

            {hasPermission(user, "checkout:override_balance") ? (
              <div className="space-y-2 rounded-md border p-3 text-xs">
                <label className="flex items-center gap-2 font-medium">
                  <input
                    type="checkbox"
                    checked={overrideBalance}
                    onChange={(e) => setOverrideBalance(e.target.checked)}
                  />
                  Approve Credit Exception (Allow Checkout with Balance)
                </label>
                {overrideBalance ? (
                  <Input
                    value={overrideReason}
                    onChange={(e) => setOverrideReason(e.target.value)}
                    placeholder="Corporate BTC / approval reason"
                    required
                  />
                ) : null}
              </div>
            ) : null}

            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setCoTarget(null)}>
                Cancel
              </Button>
              <Button type="submit" variant="destructive">
                Execute Check-Out
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
