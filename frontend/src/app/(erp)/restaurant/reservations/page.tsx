"use client";

import * as React from "react";
import { format } from "date-fns";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarClock, Plus, Users } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";
import type { DiningTable, Outlet, TableReservation, WaitlistEntry } from "@/types/erp";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PageHeader } from "@/components/ui/page-header";

export default function TableReservationsPage() {
  const queryClient = useQueryClient();
  const { user, activePropertyId } = useAuthStore();
  const [outletId, setOutletId] = React.useState<number | null>(null);

  const [customerName, setCustomerName] = React.useState("");
  const [customerPhone, setCustomerPhone] = React.useState("");
  const [partySize, setPartySize] = React.useState(4);
  const [resDate, setResDate] = React.useState(format(new Date(), "yyyy-MM-dd"));
  const [startTime, setStartTime] = React.useState("19:00:00");
  const [endTime, setEndTime] = React.useState("20:30:00");
  const [tableId, setTableId] = React.useState("");

  const [wlName, setWlName] = React.useState("");
  const [wlPhone, setWlPhone] = React.useState("");
  const [wlSize, setWlSize] = React.useState(2);

  const outletsQuery = useQuery({
    queryKey: ["outlets", activePropertyId],
    queryFn: () => apiRequest<Outlet[]>(`/outlets?property_id=${activePropertyId}`),
  });

  React.useEffect(() => {
    if (!outletId && outletsQuery.data?.length) setOutletId(outletsQuery.data[0].id);
  }, [outletId, outletsQuery.data]);

  const tablesQuery = useQuery({
    queryKey: ["tables", outletId],
    queryFn: () => apiRequest<DiningTable[]>(`/tables?outlet_id=${outletId}`),
    enabled: Boolean(outletId),
  });

  const bookingsQuery = useQuery({
    queryKey: ["table-reservations", outletId],
    queryFn: () => apiRequest<TableReservation[]>(`/table-reservations?outlet_id=${outletId}`),
    enabled: Boolean(outletId),
  });

  const waitlistQuery = useQuery({
    queryKey: ["table-waitlist", outletId],
    queryFn: () => apiRequest<WaitlistEntry[]>(`/table-waitlists?outlet_id=${outletId}`),
    enabled: Boolean(outletId),
  });

  const handleBookTable = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!outletId) return;
    try {
      await apiRequest("/table-reservations", {
        method: "POST",
        body: {
          outlet_id: outletId,
          table_id: tableId ? Number(tableId) : null,
          customer_name: customerName.trim(),
          customer_phone: customerPhone.trim(),
          party_size: partySize,
          reservation_date: resDate,
          start_time: startTime,
          end_time: endTime,
        },
      });
      toast.success("Table reservation confirmed.");
      setCustomerName("");
      setCustomerPhone("");
      await queryClient.invalidateQueries({ queryKey: ["table-reservations", outletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to book table");
    }
  };

  const handleUpdateBooking = async (id: number, status: string) => {
    try {
      await apiRequest(`/table-reservations/${id}/status`, {
        method: "PATCH",
        body: { status },
      });
      toast.success(`Table booking updated to ${status}`);
      await queryClient.invalidateQueries({ queryKey: ["table-reservations", outletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Status update failed");
    }
  };

  const handleAddWaitlist = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!outletId) return;
    try {
      await apiRequest("/table-waitlists", {
        method: "POST",
        body: {
          outlet_id: outletId,
          customer_name: wlName.trim(),
          customer_phone: wlPhone.trim(),
          party_size: wlSize,
          estimated_wait_minutes: 20,
        },
      });
      toast.success("Guest added to dining waitlist.");
      setWlName("");
      setWlPhone("");
      await queryClient.invalidateQueries({ queryKey: ["table-waitlist", outletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to add waitlist entry");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Table Reservations & Waitlist"
        subtitle="Overlap-safe dining slot scheduling and live walk-in queue management."
      />

      <div className="flex flex-wrap gap-2">
        {(outletsQuery.data ?? []).map((o) => (
          <Button
            key={o.id}
            size="sm"
            variant={outletId === o.id ? "default" : "outline"}
            onClick={() => setOutletId(o.id)}
          >
            {o.name}
          </Button>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Book Table Form */}
        {hasPermission(user, "table_reservations:create") ? (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-sm">
                <CalendarClock className="h-4 w-4 text-primary" />
                New Table Reservation
              </CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleBookTable} className="space-y-3">
                <div className="space-y-1">
                  <Label>Guest Name</Label>
                  <Input
                    value={customerName}
                    onChange={(e) => setCustomerName(e.target.value)}
                    required
                  />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div className="space-y-1">
                    <Label>Phone</Label>
                    <Input
                      value={customerPhone}
                      onChange={(e) => setCustomerPhone(e.target.value)}
                      required
                    />
                  </div>
                  <div className="space-y-1">
                    <Label>Party Size</Label>
                    <Input
                      type="number"
                      min={1}
                      value={partySize}
                      onChange={(e) => setPartySize(Number(e.target.value))}
                      required
                    />
                  </div>
                </div>
                <div className="space-y-1">
                  <Label>Assign Table</Label>
                  <NativeSelect value={tableId} onChange={(e) => setTableId(e.target.value)}>
                    <option value="">Auto / Any Available</option>
                    {(tablesQuery.data ?? []).map((t) => (
                      <option key={t.id} value={t.id}>
                        Table {t.table_number} ({t.seating_capacity} seats)
                      </option>
                    ))}
                  </NativeSelect>
                </div>
                <div className="space-y-1">
                  <Label>Date</Label>
                  <Input
                    type="date"
                    value={resDate}
                    onChange={(e) => setResDate(e.target.value)}
                    required
                  />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div className="space-y-1">
                    <Label>From</Label>
                    <Input
                      type="time"
                      step="1"
                      value={startTime}
                      onChange={(e) => setStartTime(e.target.value)}
                      required
                    />
                  </div>
                  <div className="space-y-1">
                    <Label>To</Label>
                    <Input
                      type="time"
                      step="1"
                      value={endTime}
                      onChange={(e) => setEndTime(e.target.value)}
                      required
                    />
                  </div>
                </div>
                <Button type="submit" size="sm" className="w-full">
                  <Plus className="h-4 w-4" />
                  Book Table Slot
                </Button>
              </form>
            </CardContent>
          </Card>
        ) : null}

        {/* Reservations & Waitlist */}
        <div className="space-y-6 lg:col-span-2">
          <Card>
            <CardHeader>
              <CardTitle>Scheduled Table Reservations ({bookingsQuery.data?.length ?? 0})</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5 text-xs">
              {(bookingsQuery.data ?? []).map((b) => (
                <div
                  key={b.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border p-3"
                >
                  <div>
                    <div className="font-semibold">
                      {b.customer_name} ({b.party_size} guests) • {b.reservation_code}
                    </div>
                    <div className="text-muted-foreground">
                      {b.reservation_date} • {b.start_time.slice(0, 5)}–{b.end_time.slice(0, 5)}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge status={b.status} />
                    {hasPermission(user, "table_reservations:edit") && b.status === "CONFIRMED" ? (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => handleUpdateBooking(b.id, "SEATED")}
                      >
                        Seat
                      </Button>
                    ) : null}
                    {hasPermission(user, "table_reservations:cancel") &&
                    ["CONFIRMED", "SEATED"].includes(b.status) ? (
                      <Button
                        size="sm"
                        variant="destructive"
                        onClick={() => handleUpdateBooking(b.id, "CANCELLED")}
                      >
                        Cancel
                      </Button>
                    ) : null}
                  </div>
                </div>
              ))}
              {(bookingsQuery.data ?? []).length === 0 ? (
                <p className="py-4 text-center text-muted-foreground">No table reservations.</p>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-sm">
                <Users className="h-4 w-4 text-primary" />
                Live Walk-In Waitlist ({waitlistQuery.data?.length ?? 0})
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {hasPermission(user, "table_reservations:create") ? (
                <form onSubmit={handleAddWaitlist} className="grid grid-cols-4 gap-2">
                  <Input
                    value={wlName}
                    onChange={(e) => setWlName(e.target.value)}
                    placeholder="Guest Name"
                    required
                  />
                  <Input
                    value={wlPhone}
                    onChange={(e) => setWlPhone(e.target.value)}
                    placeholder="Phone"
                    required
                  />
                  <Input
                    type="number"
                    min={1}
                    value={wlSize}
                    onChange={(e) => setWlSize(Number(e.target.value))}
                    required
                  />
                  <Button type="submit" size="sm">
                    Join Waitlist
                  </Button>
                </form>
              ) : null}

              <div className="space-y-2">
                {(waitlistQuery.data ?? []).map((w) => (
                  <div
                    key={w.id}
                    className="flex items-center justify-between rounded border p-2.5"
                  >
                    <span>
                      <strong>{w.customer_name}</strong> ({w.party_size} pax) • {w.customer_phone}
                    </span>
                    <Badge status={w.status} />
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
