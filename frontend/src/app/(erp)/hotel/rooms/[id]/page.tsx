"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Sparkles, Wrench } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { formatCurrency } from "@/lib/formatters";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";
import type { HousekeepingTask, MaintenanceRequest, Room } from "@/types/erp";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PageHeader } from "@/components/ui/page-header";
import { TableSkeleton } from "@/components/ui/skeleton";

export default function RoomDetailPage() {
  const params = useParams<{ id: string }>();
  const roomId = Number(params.id);
  const queryClient = useQueryClient();
  const { user, activePropertyId } = useAuthStore();

  const [statusVal, setStatusVal] = React.useState("");
  const [priceOverride, setPriceOverride] = React.useState("");

  const roomQuery = useQuery({
    queryKey: ["room", roomId],
    queryFn: () => apiRequest<Room>(`/rooms/${roomId}`),
    enabled: Number.isFinite(roomId),
  });

  const hkQuery = useQuery({
    queryKey: ["housekeeping", activePropertyId],
    queryFn: () =>
      apiRequest<HousekeepingTask[]>(`/housekeeping/tasks?property_id=${activePropertyId}`),
    enabled: hasPermission(user, "housekeeping:view"),
  });

  const maintQuery = useQuery({
    queryKey: ["maintenance", activePropertyId],
    queryFn: () =>
      apiRequest<MaintenanceRequest[]>(`/maintenance?property_id=${activePropertyId}`),
    enabled: hasPermission(user, "maintenance:view"),
  });

  React.useEffect(() => {
    if (roomQuery.data) {
      setStatusVal(roomQuery.data.status);
      setPriceOverride(roomQuery.data.base_price_override ?? "");
    }
  }, [roomQuery.data]);

  const handleSaveRoom = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest(`/rooms/${roomId}`, {
        method: "PATCH",
        body: {
          status: statusVal,
          base_price_override: priceOverride.trim() ? priceOverride.trim() : null,
        },
      });
      toast.success("Room configuration updated.");
      await queryClient.invalidateQueries({ queryKey: ["room", roomId] });
      await queryClient.invalidateQueries({ queryKey: ["rooms"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update room");
    }
  };

  const handleRequestCleaning = async () => {
    try {
      await apiRequest("/housekeeping/tasks", {
        method: "POST",
        body: {
          property_id: activePropertyId,
          room_id: roomId,
          task_type: "DEEP_CLEAN",
          priority: "HIGH",
          notes: "Triggered from Room Detail panel",
        },
      });
      toast.success("Housekeeping task created.");
      await queryClient.invalidateQueries({ queryKey: ["housekeeping"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create task");
    }
  };

  if (roomQuery.isLoading) return <TableSkeleton rows={6} />;
  const room = roomQuery.data;
  if (!room) {
    return (
      <div className="space-y-4">
        <Button asChild variant="outline" size="sm">
          <Link href="/hotel/rooms">
            <ArrowLeft className="h-4 w-4" />
            Back to Rooms
          </Link>
        </Button>
        <p className="text-sm text-destructive">Room not found.</p>
      </div>
    );
  }

  const roomTasks = (hkQuery.data ?? []).filter((t) => t.room_id === roomId);
  const roomMaint = (maintQuery.data ?? []).filter((m) => m.room_id === roomId);

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Room ${room.room_number} — ${room.room_type_name ?? "Room"}`}
        subtitle={`Floor ${room.floor}${room.wing ? ` • Wing ${room.wing}` : ""} • ${room.bed_configuration ?? "Standard Bed"}`}
        actions={
          <div className="flex gap-2">
            <Button asChild variant="outline" size="sm">
              <Link href="/hotel/rooms">
                <ArrowLeft className="h-4 w-4" />
                Back to Grid
              </Link>
            </Button>
            {hasPermission(user, "housekeeping:create") ? (
              <Button size="sm" onClick={handleRequestCleaning}>
                <Sparkles className="h-4 w-4" />
                Dispatch Housekeeping
              </Button>
            ) : null}
          </div>
        }
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Status & Pricing Override</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSaveRoom} className="space-y-4">
              <div className="flex items-center justify-between text-sm">
                <span className="text-muted-foreground">Current Housekeeping State</span>
                <Badge status={room.housekeeping_status} />
              </div>
              <div className="flex items-center justify-between text-sm">
                <span className="text-muted-foreground">Effective Nightly Base Rate</span>
                <span className="font-semibold">
                  {formatCurrency(room.effective_base_price ?? 0)}
                </span>
              </div>
              <div className="space-y-1.5">
                <Label>Operational Status</Label>
                <NativeSelect
                  value={statusVal}
                  onChange={(e) => setStatusVal(e.target.value)}
                  disabled={!hasPermission(user, "rooms:edit")}
                >
                  {[
                    "AVAILABLE",
                    "RESERVED",
                    "OCCUPIED",
                    "DIRTY",
                    "CLEANING_IN_PROGRESS",
                    "INSPECTED",
                    "OUT_OF_SERVICE",
                    "UNDER_MAINTENANCE",
                  ].map((st) => (
                    <option key={st} value={st}>
                      {st}
                    </option>
                  ))}
                </NativeSelect>
              </div>
              <div className="space-y-1.5">
                <Label>Room Price Override (Optional ₹)</Label>
                <Input
                  type="number"
                  step="0.01"
                  value={priceOverride}
                  onChange={(e) => setPriceOverride(e.target.value)}
                  placeholder="Leave empty to inherit room type base tariff"
                  disabled={!hasPermission(user, "rooms:edit")}
                />
              </div>
              {hasPermission(user, "rooms:edit") ? (
                <Button type="submit">Save Room Changes</Button>
              ) : null}
            </form>
          </CardContent>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Amenities</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2">
              {room.amenities.length === 0 ? (
                <span className="text-xs text-muted-foreground">No amenities assigned.</span>
              ) : (
                room.amenities.map((a) => <Badge key={a}>{a}</Badge>)
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-primary" />
                Recent Housekeeping Tasks ({roomTasks.length})
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {roomTasks.slice(0, 5).map((t) => (
                <div key={t.id} className="flex items-center justify-between rounded border p-2">
                  <span>
                    {t.task_type} ({t.priority})
                  </span>
                  <Badge status={t.status} />
                </div>
              ))}
              {roomTasks.length === 0 ? (
                <p className="text-muted-foreground">No housekeeping logs for this room.</p>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Wrench className="h-4 w-4 text-amber-500" />
                Maintenance Tickets ({roomMaint.length})
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {roomMaint.slice(0, 5).map((m) => (
                <div key={m.id} className="flex items-center justify-between rounded border p-2">
                  <span>
                    {m.title} {m.blocks_room_sale ? "• BLOCKS SALE" : ""}
                  </span>
                  <Badge status={m.status} />
                </div>
              ))}
              {roomMaint.length === 0 ? (
                <p className="text-muted-foreground">No maintenance requests logged.</p>
              ) : null}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
