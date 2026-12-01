"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BedDouble, Plus, Settings2 } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { formatCurrency } from "@/lib/formatters";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";
import type { Room, RoomType, TaxCategory } from "@/types/erp";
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
import { EmptyState } from "@/components/ui/empty-state";
import { Input, NativeSelect } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PageHeader } from "@/components/ui/page-header";
import { TableSkeleton } from "@/components/ui/skeleton";

export default function RoomsInventoryPage() {
  const queryClient = useQueryClient();
  const { user, activePropertyId, activeBranchId } = useAuthStore();
  const [statusFilter, setStatusFilter] = React.useState("");
  const [roomModalOpen, setRoomModalOpen] = React.useState(false);
  const [rtModalOpen, setRtModalOpen] = React.useState(false);

  // New Room Type form
  const [rtCode, setRtCode] = React.useState("");
  const [rtName, setRtName] = React.useState("");
  const [rtCategory, setRtCategory] = React.useState("DELUXE");
  const [rtBedConfig, setRtBedConfig] = React.useState("1 King Bed");
  const [rtBasePrice, setRtBasePrice] = React.useState("3500.00");
  const [rtTaxCategoryId, setRtTaxCategoryId] = React.useState("");

  // New Room form
  const [roomNumber, setRoomNumber] = React.useState("");
  const [roomFloor, setRoomFloor] = React.useState("1");
  const [roomTypeId, setRoomTypeId] = React.useState("");
  const [roomWing, setRoomWing] = React.useState("Main");

  const roomsQuery = useQuery({
    queryKey: ["rooms", activePropertyId, statusFilter],
    queryFn: () =>
      apiRequest<Room[]>(
        `/rooms?property_id=${activePropertyId}${statusFilter ? `&status=${statusFilter}` : ""}`,
      ),
  });

  const roomTypesQuery = useQuery({
    queryKey: ["room-types", activePropertyId],
    queryFn: () => apiRequest<RoomType[]>(`/room-types?property_id=${activePropertyId}`),
  });

  const taxesQuery = useQuery({
    queryKey: ["taxes"],
    queryFn: () => apiRequest<TaxCategory[]>("/taxes"),
    enabled: hasPermission(user, "taxes:view") || hasPermission(user, "rooms:create"),
  });

  React.useEffect(() => {
    if (!roomTypeId && roomTypesQuery.data?.length) {
      setRoomTypeId(String(roomTypesQuery.data[0].id));
    }
  }, [roomTypeId, roomTypesQuery.data]);

  React.useEffect(() => {
    if (!rtTaxCategoryId && taxesQuery.data?.length) {
      const hotelTax = taxesQuery.data.find((t) => t.code.includes("ROOM")) ?? taxesQuery.data[0];
      setRtTaxCategoryId(String(hotelTax.id));
    }
  }, [rtTaxCategoryId, taxesQuery.data]);

  const handleCreateRoomType = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/room-types", {
        method: "POST",
        body: {
          property_id: activePropertyId,
          code: rtCode.trim().toUpperCase(),
          name: rtName.trim(),
          category: rtCategory,
          bed_configuration: rtBedConfig.trim(),
          base_price: rtBasePrice,
          tax_category_id: Number(rtTaxCategoryId),
        },
      });
      toast.success("Room type created.");
      setRtModalOpen(false);
      setRtCode("");
      setRtName("");
      await queryClient.invalidateQueries({ queryKey: ["room-types"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create room type");
    }
  };

  const handleCreateRoom = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/rooms", {
        method: "POST",
        body: {
          property_id: activePropertyId,
          branch_id: activeBranchId,
          room_type_id: Number(roomTypeId),
          room_number: roomNumber.trim(),
          floor: roomFloor.trim(),
          wing: roomWing.trim() || null,
        },
      });
      toast.success(`Room ${roomNumber} added to inventory.`);
      setRoomModalOpen(false);
      setRoomNumber("");
      await queryClient.invalidateQueries({ queryKey: ["rooms"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create room");
    }
  };

  const handleQuickStatus = async (roomId: number, status: string) => {
    try {
      await apiRequest(`/rooms/${roomId}`, {
        method: "PATCH",
        body: { status },
      });
      toast.success(`Room status updated to ${status}`);
      await queryClient.invalidateQueries({ queryKey: ["rooms"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update room status");
    }
  };

  const rooms = roomsQuery.data ?? [];
  const roomTypes = roomTypesQuery.data ?? [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Room Inventory & Categories"
        subtitle="Manage live room availability, housekeeping status, room types & pricing overrides."
        actions={
          hasPermission(user, "rooms:create") ? (
            <div className="flex gap-2">
              <Button variant="outline" size="sm" onClick={() => setRtModalOpen(true)}>
                <Settings2 className="h-4 w-4" />
                Add Room Type
              </Button>
              <Button
                size="sm"
                onClick={() => setRoomModalOpen(true)}
                disabled={roomTypes.length === 0}
              >
                <Plus className="h-4 w-4" />
                Add Room
              </Button>
            </div>
          ) : null
        }
      />

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center gap-2">
        {["", "AVAILABLE", "OCCUPIED", "RESERVED", "DIRTY", "UNDER_MAINTENANCE"].map((st) => (
          <Button
            key={st || "ALL"}
            size="sm"
            variant={statusFilter === st ? "default" : "outline"}
            onClick={() => setStatusFilter(st)}
          >
            {st ? st.replaceAll("_", " ") : "All Rooms"}
          </Button>
        ))}
      </div>

      {/* Rooms Grid */}
      {roomsQuery.isLoading ? (
        <TableSkeleton rows={5} />
      ) : rooms.length === 0 ? (
        <EmptyState
          title="No rooms match this filter"
          description="Add room types and rooms to begin accepting reservations and walk-in check-ins."
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {rooms.map((room) => (
            <Card key={room.id} className="flex flex-col justify-between transition-shadow hover:shadow-md">
              <CardHeader className="pb-3">
                <div className="flex items-start justify-between">
                  <div>
                    <CardTitle className="flex items-center gap-2 text-lg">
                      <BedDouble className="h-4 w-4 text-primary" />
                      Room {room.room_number}
                    </CardTitle>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {room.room_type_name ?? "Standard"} • Floor {room.floor}
                    </p>
                  </div>
                  <Badge status={room.status} />
                </div>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-muted-foreground">Housekeeping</span>
                  <Badge status={room.housekeeping_status} />
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-muted-foreground">Nightly Base</span>
                  <span className="font-semibold">
                    {formatCurrency(room.effective_base_price ?? room.base_price_override ?? 0)}
                  </span>
                </div>
                <div className="flex gap-2 pt-2">
                  <Button asChild size="sm" variant="outline" className="flex-1">
                    <Link href={`/hotel/rooms/${room.id}`}>Details</Link>
                  </Button>
                  {hasPermission(user, "rooms:edit") && room.status === "DIRTY" ? (
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => handleQuickStatus(room.id, "AVAILABLE")}
                    >
                      Mark Ready
                    </Button>
                  ) : null}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Room Types Reference */}
      {roomTypes.length > 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>Configured Room Categories ({roomTypes.length})</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {roomTypes.map((rt) => (
                <div key={rt.id} className="rounded-lg border p-3 text-xs">
                  <div className="flex items-center justify-between font-semibold">
                    <span>
                      {rt.name} ({rt.code})
                    </span>
                    <Badge>{rt.category}</Badge>
                  </div>
                  <div className="mt-1.5 text-muted-foreground">
                    {rt.bed_configuration} • Max {rt.max_total_occupancy} guests
                  </div>
                  <div className="mt-1 font-medium">
                    Base Tariff: {formatCurrency(rt.base_price)} / night
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      ) : null}

      {/* Create Room Type Modal */}
      <Dialog open={rtModalOpen} onOpenChange={setRtModalOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Create Room Type</DialogTitle>
            <DialogDescription>Configure category pricing and occupancy limits.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCreateRoomType} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Code</Label>
                <Input
                  value={rtCode}
                  onChange={(e) => setRtCode(e.target.value)}
                  placeholder="DLX"
                  required
                />
              </div>
              <div className="space-y-1">
                <Label>Category</Label>
                <NativeSelect value={rtCategory} onChange={(e) => setRtCategory(e.target.value)}>
                  <option value="SINGLE">SINGLE</option>
                  <option value="DOUBLE">DOUBLE</option>
                  <option value="DELUXE">DELUXE</option>
                  <option value="PREMIUM">PREMIUM</option>
                  <option value="SUITE">SUITE</option>
                </NativeSelect>
              </div>
            </div>
            <div className="space-y-1">
              <Label>Display Name</Label>
              <Input
                value={rtName}
                onChange={(e) => setRtName(e.target.value)}
                placeholder="Deluxe King"
                required
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Bed Config</Label>
                <Input
                  value={rtBedConfig}
                  onChange={(e) => setRtBedConfig(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-1">
                <Label>Base Price (₹)</Label>
                <Input
                  type="number"
                  step="0.01"
                  value={rtBasePrice}
                  onChange={(e) => setRtBasePrice(e.target.value)}
                  required
                />
              </div>
            </div>
            <div className="space-y-1">
              <Label>GST Tax Category</Label>
              <NativeSelect
                value={rtTaxCategoryId}
                onChange={(e) => setRtTaxCategoryId(e.target.value)}
                required
              >
                {(taxesQuery.data ?? []).map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name} ({t.code})
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setRtModalOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Save Room Type</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Create Room Modal */}
      <Dialog open={roomModalOpen} onOpenChange={setRoomModalOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add Physical Room</DialogTitle>
            <DialogDescription>Assign a room number to an active room category.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCreateRoom} className="space-y-3">
            <div className="space-y-1">
              <Label>Room Type</Label>
              <NativeSelect
                value={roomTypeId}
                onChange={(e) => setRoomTypeId(e.target.value)}
                required
              >
                {roomTypes.map((rt) => (
                  <option key={rt.id} value={rt.id}>
                    {rt.name} ({formatCurrency(rt.base_price)})
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div className="space-y-1">
                <Label>Room No</Label>
                <Input
                  value={roomNumber}
                  onChange={(e) => setRoomNumber(e.target.value)}
                  placeholder="101"
                  required
                />
              </div>
              <div className="space-y-1">
                <Label>Floor</Label>
                <Input
                  value={roomFloor}
                  onChange={(e) => setRoomFloor(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-1">
                <Label>Wing</Label>
                <Input value={roomWing} onChange={(e) => setRoomWing(e.target.value)} />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setRoomModalOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Create Room</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
