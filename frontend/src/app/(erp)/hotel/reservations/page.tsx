"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { addDays, format, parseISO } from "date-fns";
import { CalendarPlus, Search } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { formatCurrency } from "@/lib/formatters";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";
import type { AvailableRoomQuote, Reservation, Room } from "@/types/erp";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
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

export default function ReservationsCalendarPage() {
  const queryClient = useQueryClient();
  const { user, activePropertyId } = useAuthStore();

  const todayStr = format(new Date(), "yyyy-MM-dd");
  const tomorrowStr = format(addDays(new Date(), 1), "yyyy-MM-dd");
  const [checkIn, setCheckIn] = React.useState(todayStr);
  const [checkOut, setCheckOut] = React.useState(tomorrowStr);

  // Modify dialog state
  const [modifyTarget, setModifyTarget] = React.useState<Reservation | null>(null);
  const [modCheckIn, setModCheckIn] = React.useState("");
  const [modCheckOut, setModCheckOut] = React.useState("");

  // Cancel confirmation state
  const [cancelTarget, setCancelTarget] = React.useState<Reservation | null>(null);
  const [cancelReason, setCancelReason] = React.useState("Guest requested cancellation");

  const roomsQuery = useQuery({
    queryKey: ["rooms", activePropertyId],
    queryFn: () => apiRequest<Room[]>(`/rooms?property_id=${activePropertyId}`),
  });

  const reservationsQuery = useQuery({
    queryKey: ["reservations", activePropertyId],
    queryFn: () => apiRequest<Reservation[]>(`/reservations?property_id=${activePropertyId}`),
  });

  const availabilityQuery = useQuery({
    queryKey: ["availability", activePropertyId, checkIn, checkOut],
    queryFn: () =>
      apiRequest<AvailableRoomQuote[]>(
        `/availability?property_id=${activePropertyId}&check_in_date=${checkIn}&check_out_date=${checkOut}`,
      ),
    enabled: Boolean(checkIn && checkOut && checkOut > checkIn),
  });

  const handleModifySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!modifyTarget) return;
    try {
      await apiRequest(`/reservations/${modifyTarget.id}`, {
        method: "PATCH",
        body: { check_in_date: modCheckIn, check_out_date: modCheckOut },
      });
      toast.success(`Reservation ${modifyTarget.booking_ref} dates updated.`);
      setModifyTarget(null);
      await queryClient.invalidateQueries({ queryKey: ["reservations"] });
      await queryClient.invalidateQueries({ queryKey: ["availability"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to modify dates");
    }
  };

  const handleCancelConfirm = async () => {
    if (!cancelTarget) return;
    try {
      await apiRequest(`/reservations/${cancelTarget.id}/cancel`, {
        method: "POST",
        body: { reason: cancelReason.trim() || "Cancelled by front desk" },
      });
      toast.success(`Reservation ${cancelTarget.booking_ref} cancelled.`);
      setCancelTarget(null);
      await queryClient.invalidateQueries({ queryKey: ["reservations"] });
      await queryClient.invalidateQueries({ queryKey: ["availability"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to cancel reservation");
    }
  };

  // Build 7-day calendar columns starting at checkIn
  const calendarDays = React.useMemo(() => {
    try {
      const start = parseISO(checkIn);
      return Array.from({ length: 7 }).map((_, i) => format(addDays(start, i), "yyyy-MM-dd"));
    } catch {
      return [];
    }
  }, [checkIn]);

  const reservations = reservationsQuery.data ?? [];
  const rooms = roomsQuery.data ?? [];

  const getRoomDayBooking = (roomId: number, dayStr: string): Reservation | undefined => {
    return reservations.find(
      (res) =>
        !["CANCELLED", "NO_SHOW"].includes(res.status) &&
        res.check_in_date <= dayStr &&
        dayStr < res.check_out_date &&
        res.rooms.some((rr) => rr.room_id === roomId),
    );
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reservations & Stay Calendar"
        subtitle="Check transactional room availability, view the 7-day room tape chart, modify dates, or cancel bookings."
        actions={
          hasPermission(user, "reservations:create") ? (
            <Button asChild size="sm">
              <Link href="/hotel/reservations/new">
                <CalendarPlus className="h-4 w-4" />
                New Booking Wizard
              </Link>
            </Button>
          ) : null
        }
      />

      {/* Availability Check Bar */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <Search className="h-4 w-4 text-primary" />
            Live Availability Search & Tape Chart Window
          </CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap items-end gap-4">
          <div className="space-y-1">
            <Label>Check-In Date</Label>
            <Input
              type="date"
              value={checkIn}
              onChange={(e) => setCheckIn(e.target.value)}
            />
          </div>
          <div className="space-y-1">
            <Label>Check-Out Date</Label>
            <Input
              type="date"
              value={checkOut}
              onChange={(e) => setCheckOut(e.target.value)}
            />
          </div>
          <div className="text-sm text-muted-foreground">
            {availabilityQuery.data ? (
              <span>
                <strong className="text-foreground">{availabilityQuery.data.length}</strong> rooms
                available for selected range
              </span>
            ) : null}
          </div>
        </CardContent>
      </Card>

      {/* 7-Day Visual Room Calendar Matrix */}
      <Card>
        <CardHeader>
          <CardTitle>7-Day Room Occupancy Matrix</CardTitle>
        </CardHeader>
        <CardContent>
          <DataTableContainer>
            <TableHead>
              <TableRow>
                <TableHeaderCell>Room</TableHeaderCell>
                {calendarDays.map((d) => (
                  <TableHeaderCell key={d}>{d.slice(5)}</TableHeaderCell>
                ))}
              </TableRow>
            </TableHead>
            <tbody>
              {rooms.map((rm) => (
                <TableRow key={rm.id}>
                  <TableCell className="font-medium">
                    <Link href={`/hotel/rooms/${rm.id}`} className="hover:underline">
                      {rm.room_number} ({rm.room_type_name})
                    </Link>
                  </TableCell>
                  {calendarDays.map((d) => {
                    const hit = getRoomDayBooking(rm.id, d);
                    return (
                      <TableCell key={d}>
                        {hit ? (
                          <Badge status={hit.status} className="text-[11px]">
                            {hit.booking_ref}
                          </Badge>
                        ) : (
                          <span className="text-xs text-emerald-600 dark:text-emerald-400">Open</span>
                        )}
                      </TableCell>
                    );
                  })}
                </TableRow>
              ))}
            </tbody>
          </DataTableContainer>
        </CardContent>
      </Card>

      {/* Reservations Register */}
      <Card>
        <CardHeader>
          <CardTitle>Reservations Register ({reservations.length})</CardTitle>
        </CardHeader>
        <CardContent>
          {reservationsQuery.isLoading ? (
            <TableSkeleton rows={5} />
          ) : (
            <DataTableContainer>
              <TableHead>
                <TableRow>
                  <TableHeaderCell>Booking Ref</TableHeaderCell>
                  <TableHeaderCell>Stay Dates</TableHeaderCell>
                  <TableHeaderCell>Source / Type</TableHeaderCell>
                  <TableHeaderCell>Est. Total</TableHeaderCell>
                  <TableHeaderCell>Status</TableHeaderCell>
                  <TableHeaderCell>Actions</TableHeaderCell>
                </TableRow>
              </TableHead>
              <tbody>
                {reservations.map((res) => (
                  <TableRow key={res.id}>
                    <TableCell className="font-medium">{res.booking_ref}</TableCell>
                    <TableCell>
                      {res.check_in_date} → {res.check_out_date}
                    </TableCell>
                    <TableCell>
                      {res.booking_source} • {res.booking_type}
                    </TableCell>
                    <TableCell>{formatCurrency(res.estimated_total)}</TableCell>
                    <TableCell>
                      <Badge status={res.status} />
                    </TableCell>
                    <TableCell>
                      <div className="flex flex-wrap gap-1.5">
                        {hasPermission(user, "reservations:edit") &&
                        ["CONFIRMED", "PENDING"].includes(res.status) ? (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => {
                              setModifyTarget(res);
                              setModCheckIn(res.check_in_date);
                              setModCheckOut(res.check_out_date);
                            }}
                          >
                            Modify
                          </Button>
                        ) : null}
                        {hasPermission(user, "reservations:cancel") &&
                        ["CONFIRMED", "PENDING"].includes(res.status) ? (
                          <Button
                            size="sm"
                            variant="destructive"
                            onClick={() => setCancelTarget(res)}
                          >
                            Cancel
                          </Button>
                        ) : null}
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </tbody>
            </DataTableContainer>
          )}
        </CardContent>
      </Card>

      {/* Modify Dates Dialog */}
      <Dialog open={Boolean(modifyTarget)} onOpenChange={(o) => !o && setModifyTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Modify Stay Dates ({modifyTarget?.booking_ref})</DialogTitle>
            <DialogDescription>
              Re-allocates room nights transactionally with overlap protection.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleModifySubmit} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>New Check-In</Label>
                <Input
                  type="date"
                  value={modCheckIn}
                  onChange={(e) => setModCheckIn(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-1">
                <Label>New Check-Out</Label>
                <Input
                  type="date"
                  value={modCheckOut}
                  onChange={(e) => setModCheckOut(e.target.value)}
                  required
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setModifyTarget(null)}>
                Close
              </Button>
              <Button type="submit">Update Dates</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Cancel Confirm Dialog */}
      <ConfirmDialog
        open={Boolean(cancelTarget)}
        onOpenChange={(o) => !o && setCancelTarget(null)}
        title={`Cancel Booking ${cancelTarget?.booking_ref ?? ""}?`}
        description="This releases allocated room nights back to live inventory immediately."
        confirmLabel="Cancel Reservation"
        destructive
        onConfirm={handleCancelConfirm}
      />
    </div>
  );
}
