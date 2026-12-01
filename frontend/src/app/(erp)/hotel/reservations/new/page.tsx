"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { addDays, format } from "date-fns";
import { CheckCircle2, UserPlus } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { formatCurrency } from "@/lib/formatters";
import { useAuthStore } from "@/stores/auth-store";
import type { AvailableRoomQuote, Guest, RatePlan, Reservation } from "@/types/erp";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PageHeader } from "@/components/ui/page-header";

export default function NewBookingWizardPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { activePropertyId, activeBranchId } = useAuthStore();

  const [checkIn, setCheckIn] = React.useState(format(new Date(), "yyyy-MM-dd"));
  const [checkOut, setCheckOut] = React.useState(format(addDays(new Date(), 2), "yyyy-MM-dd"));
  const [selectedQuote, setSelectedQuote] = React.useState<AvailableRoomQuote | null>(null);
  const [ratePlanId, setRatePlanId] = React.useState("");
  const [guestId, setGuestId] = React.useState("");
  const [adults, setAdults] = React.useState(2);
  const [children, setChildren] = React.useState(0);
  const [advancePaid, setAdvancePaid] = React.useState("0.00");
  const [bookingSource, setBookingSource] = React.useState("DIRECT");
  const [specialRequests, setSpecialRequests] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);

  // Quick Guest creation
  const [quickGuestName, setQuickGuestName] = React.useState("");
  const [quickGuestPhone, setQuickGuestPhone] = React.useState("");

  const availabilityQuery = useQuery({
    queryKey: ["availability-wizard", activePropertyId, checkIn, checkOut],
    queryFn: () =>
      apiRequest<AvailableRoomQuote[]>(
        `/availability?property_id=${activePropertyId}&check_in_date=${checkIn}&check_out_date=${checkOut}`,
      ),
    enabled: Boolean(checkIn && checkOut && checkOut > checkIn),
  });

  const ratePlansQuery = useQuery({
    queryKey: ["rate-plans", activePropertyId],
    queryFn: () => apiRequest<RatePlan[]>(`/rate-plans?property_id=${activePropertyId}`),
  });

  const guestsQuery = useQuery({
    queryKey: ["guests-picker"],
    queryFn: () => apiRequest<Guest[]>("/guests"),
  });

  const matchingPlans = (ratePlansQuery.data ?? []).filter(
    (rp) => !selectedQuote || rp.room_type_id === selectedQuote.room_type_id,
  );

  React.useEffect(() => {
    if (matchingPlans.length > 0 && !matchingPlans.some((p) => String(p.id) === ratePlanId)) {
      setRatePlanId(String(matchingPlans[0].id));
    }
  }, [matchingPlans, ratePlanId]);

  React.useEffect(() => {
    if (!guestId && guestsQuery.data?.length) {
      setGuestId(String(guestsQuery.data[0].id));
    }
  }, [guestId, guestsQuery.data]);

  const handleQuickCreateGuest = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const created = await apiRequest<Guest>("/guests", {
        method: "POST",
        body: { full_name: quickGuestName.trim(), mobile_number: quickGuestPhone.trim() },
      });
      toast.success(`Guest ${created.full_name} created.`);
      setQuickGuestName("");
      setQuickGuestPhone("");
      await guestsQuery.refetch();
      setGuestId(String(created.id));
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to add guest");
    }
  };

  const handleCreateReservation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedQuote || !guestId || !ratePlanId) {
      toast.error("Select an available room, rate plan, and guest.");
      return;
    }
    setSubmitting(true);
    try {
      const res = await apiRequest<Reservation>("/reservations", {
        method: "POST",
        body: {
          property_id: activePropertyId,
          branch_id: activeBranchId,
          primary_guest_id: Number(guestId),
          booking_type: "ADVANCE",
          booking_source: bookingSource,
          check_in_date: checkIn,
          check_out_date: checkOut,
          rooms: [
            {
              room_type_id: selectedQuote.room_type_id,
              room_id: selectedQuote.room_id,
              rate_plan_id: Number(ratePlanId),
              adults,
              children,
            },
          ],
          advance_paid: advancePaid || "0.00",
          special_requests: specialRequests.trim() || null,
          idempotency_key: `res-${Date.now()}`,
        },
      });
      toast.success(`Reservation ${res.booking_ref} confirmed.`);
      await queryClient.invalidateQueries({ queryKey: ["reservations"] });
      router.push("/hotel/reservations");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to confirm booking");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="New Booking Wizard"
        subtitle="Real-time quote calculation with GST slab computation & overlap-safe allocation."
      />

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Step 1 & 2: Stay Dates + Live Available Quotes */}
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>1. Select Stay Dates & Available Room</CardTitle>
            <CardDescription>Live quotes include seasonal rate overrides and India GST.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-1">
                <Label>Check-In</Label>
                <Input type="date" value={checkIn} onChange={(e) => setCheckIn(e.target.value)} />
              </div>
              <div className="space-y-1">
                <Label>Check-Out</Label>
                <Input type="date" value={checkOut} onChange={(e) => setCheckOut(e.target.value)} />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              {(availabilityQuery.data ?? []).map((q) => {
                const isSelected = selectedQuote?.room_id === q.room_id;
                return (
                  <button
                    key={q.room_id}
                    type="button"
                    onClick={() => setSelectedQuote(q)}
                    className={`rounded-xl border p-3 text-left transition-all ${
                      isSelected ? "border-primary bg-primary/5 ring-2 ring-primary/30" : "hover:bg-muted/40"
                    }`}
                  >
                    <div className="flex items-center justify-between font-semibold">
                      <span>Room {q.room_number}</span>
                      <Badge>{q.category}</Badge>
                    </div>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {q.room_type_name} • Floor {q.floor} • Max {q.max_total_occupancy}
                    </p>
                    <div className="mt-2 flex items-baseline justify-between text-xs">
                      <span>Est. Total (incl. GST)</span>
                      <span className="text-sm font-bold text-primary">
                        {formatCurrency(q.total_estimate)}
                      </span>
                    </div>
                  </button>
                );
              })}
              {(availabilityQuery.data ?? []).length === 0 ? (
                <p className="col-span-2 py-6 text-center text-xs text-muted-foreground">
                  No available rooms found for these dates.
                </p>
              ) : null}
            </div>
          </CardContent>
        </Card>

        {/* Step 3: Guest & Confirm */}
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>2. Guest & Booking Confirmation</CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleCreateReservation} className="space-y-3">
                <div className="space-y-1">
                  <Label>Guest</Label>
                  <NativeSelect
                    value={guestId}
                    onChange={(e) => setGuestId(e.target.value)}
                    required
                  >
                    {(guestsQuery.data ?? []).map((g) => (
                      <option key={g.id} value={g.id}>
                        {g.full_name} ({g.mobile_number})
                      </option>
                    ))}
                  </NativeSelect>
                </div>

                <div className="space-y-1">
                  <Label>Rate Plan</Label>
                  <NativeSelect
                    value={ratePlanId}
                    onChange={(e) => setRatePlanId(e.target.value)}
                    required
                  >
                    {matchingPlans.map((rp) => (
                      <option key={rp.id} value={rp.id}>
                        {rp.name} ({rp.meal_plan})
                      </option>
                    ))}
                  </NativeSelect>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-1">
                    <Label>Adults</Label>
                    <Input
                      type="number"
                      min={1}
                      value={adults}
                      onChange={(e) => setAdults(Number(e.target.value))}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label>Children</Label>
                    <Input
                      type="number"
                      min={0}
                      value={children}
                      onChange={(e) => setChildren(Number(e.target.value))}
                    />
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-1">
                    <Label>Channel</Label>
                    <NativeSelect
                      value={bookingSource}
                      onChange={(e) => setBookingSource(e.target.value)}
                    >
                      <option value="DIRECT">DIRECT</option>
                      <option value="WEBSITE">WEBSITE</option>
                      <option value="PHONE">PHONE</option>
                      <option value="CORPORATE">CORPORATE</option>
                      <option value="OTA_BOOKING">OTA_BOOKING</option>
                      <option value="OTA_MMT">OTA_MMT</option>
                    </NativeSelect>
                  </div>
                  <div className="space-y-1">
                    <Label>Advance Paid (₹)</Label>
                    <Input
                      type="number"
                      step="0.01"
                      value={advancePaid}
                      onChange={(e) => setAdvancePaid(e.target.value)}
                    />
                  </div>
                </div>

                <div className="space-y-1">
                  <Label>Special Requests</Label>
                  <Input
                    value={specialRequests}
                    onChange={(e) => setSpecialRequests(e.target.value)}
                    placeholder="High floor, airport pickup..."
                  />
                </div>

                <Button type="submit" className="w-full" disabled={submitting || !selectedQuote}>
                  <CheckCircle2 className="h-4 w-4" />
                  {submitting ? "Allocating Nights..." : "Confirm Reservation"}
                </Button>
              </form>
            </CardContent>
          </Card>

          {/* Quick Add Guest */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-2 text-sm">
                <UserPlus className="h-4 w-4 text-primary" />
                Quick Add New Guest
              </CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleQuickCreateGuest} className="space-y-2">
                <Input
                  value={quickGuestName}
                  onChange={(e) => setQuickGuestName(e.target.value)}
                  placeholder="Guest full name"
                  required
                />
                <Input
                  value={quickGuestPhone}
                  onChange={(e) => setQuickGuestPhone(e.target.value)}
                  placeholder="Mobile number"
                  required
                />
                <Button type="submit" size="sm" variant="outline" className="w-full">
                  Create & Select Guest
                </Button>
              </form>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
