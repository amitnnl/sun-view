"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ChefHat, Plus, Store, UtensilsCrossed } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";
import type { DiningArea, DiningTable, KitchenStation, Outlet, TaxCategory } from "@/types/erp";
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

export default function RestaurantFloorMapPage() {
  const queryClient = useQueryClient();
  const { user, activePropertyId, activeBranchId } = useAuthStore();
  const [selectedOutletId, setSelectedOutletId] = React.useState<number | null>(null);

  const [outletOpen, setOutletOpen] = React.useState(false);
  const [tableOpen, setTableOpen] = React.useState(false);

  const [oCode, setOCode] = React.useState("");
  const [oName, setOName] = React.useState("");
  const [oType, setOType] = React.useState("RESTAURANT");
  const [oTaxId, setOTaxId] = React.useState("");

  const [areaName, setAreaName] = React.useState("");
  const [stationCode, setStationCode] = React.useState("");
  const [stationName, setStationName] = React.useState("");

  const [tAreaId, setTAreaId] = React.useState("");
  const [tNumber, setTNumber] = React.useState("");
  const [tCapacity, setTCapacity] = React.useState(4);
  const [tShape, setTShape] = React.useState("SQUARE");
  const [tPosX, setTPosX] = React.useState(40);
  const [tPosY, setTPosY] = React.useState(40);

  const outletsQuery = useQuery({
    queryKey: ["outlets", activePropertyId],
    queryFn: () => apiRequest<Outlet[]>(`/outlets?property_id=${activePropertyId}`),
  });

  const taxesQuery = useQuery({
    queryKey: ["taxes"],
    queryFn: () => apiRequest<TaxCategory[]>("/taxes"),
    enabled: hasPermission(user, "taxes:view") || hasPermission(user, "restaurant:create"),
  });

  React.useEffect(() => {
    if (!selectedOutletId && outletsQuery.data?.length) {
      setSelectedOutletId(outletsQuery.data[0].id);
    }
  }, [outletsQuery.data, selectedOutletId]);

  React.useEffect(() => {
    if (!oTaxId && taxesQuery.data?.length) {
      const fb = taxesQuery.data.find((t) => t.code.includes("RESTAURANT")) ?? taxesQuery.data[0];
      setOTaxId(String(fb.id));
    }
  }, [oTaxId, taxesQuery.data]);

  const areasQuery = useQuery({
    queryKey: ["areas", selectedOutletId],
    queryFn: () => apiRequest<DiningArea[]>(`/outlets/${selectedOutletId}/areas`),
    enabled: Boolean(selectedOutletId),
  });

  const stationsQuery = useQuery({
    queryKey: ["stations", selectedOutletId],
    queryFn: () => apiRequest<KitchenStation[]>(`/outlets/${selectedOutletId}/stations`),
    enabled: Boolean(selectedOutletId),
  });

  const tablesQuery = useQuery({
    queryKey: ["tables", selectedOutletId],
    queryFn: () => apiRequest<DiningTable[]>(`/tables?outlet_id=${selectedOutletId}`),
    enabled: Boolean(selectedOutletId),
  });

  React.useEffect(() => {
    if (!tAreaId && areasQuery.data?.length) {
      setTAreaId(String(areasQuery.data[0].id));
    }
  }, [areasQuery.data, tAreaId]);

  const handleCreateOutlet = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const created = await apiRequest<Outlet>("/outlets", {
        method: "POST",
        body: {
          property_id: activePropertyId,
          branch_id: activeBranchId,
          code: oCode.trim().toUpperCase(),
          name: oName.trim(),
          outlet_type: oType,
          default_tax_category_id: Number(oTaxId),
        },
      });
      toast.success(`Outlet ${created.name} created.`);
      setOutletOpen(false);
      setOCode("");
      setOName("");
      await queryClient.invalidateQueries({ queryKey: ["outlets"] });
      setSelectedOutletId(created.id);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create outlet");
    }
  };

  const handleCreateArea = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedOutletId) return;
    try {
      await apiRequest(`/outlets/${selectedOutletId}/areas`, {
        method: "POST",
        body: { outlet_id: selectedOutletId, name: areaName.trim() },
      });
      toast.success("Dining area added.");
      setAreaName("");
      await queryClient.invalidateQueries({ queryKey: ["areas", selectedOutletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to add dining area");
    }
  };

  const handleCreateStation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedOutletId) return;
    try {
      await apiRequest(`/outlets/${selectedOutletId}/stations`, {
        method: "POST",
        body: {
          outlet_id: selectedOutletId,
          code: stationCode.trim().toUpperCase(),
          name: stationName.trim(),
        },
      });
      toast.success("Kitchen station added.");
      setStationCode("");
      setStationName("");
      await queryClient.invalidateQueries({ queryKey: ["stations", selectedOutletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to add station");
    }
  };

  const handleCreateTable = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedOutletId) return;
    try {
      await apiRequest("/tables", {
        method: "POST",
        body: {
          outlet_id: selectedOutletId,
          area_id: Number(tAreaId),
          table_number: tNumber.trim(),
          seating_capacity: tCapacity,
          shape: tShape,
          pos_x: tPosX,
          pos_y: tPosY,
        },
      });
      toast.success(`Table ${tNumber} placed on floor map.`);
      setTableOpen(false);
      setTNumber("");
      await queryClient.invalidateQueries({ queryKey: ["tables", selectedOutletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to add table");
    }
  };

  const handleTableStatus = async (tableId: number, status: string) => {
    try {
      await apiRequest(`/tables/${tableId}`, {
        method: "PATCH",
        body: { status },
      });
      toast.success(`Table status set to ${status}`);
      await queryClient.invalidateQueries({ queryKey: ["tables", selectedOutletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update table");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Restaurant Outlets & Floor Map"
        subtitle="Configure outlets, dining zones, kitchen stations, and interactive spatial tables."
        actions={
          <div className="flex flex-wrap gap-2">
            {hasPermission(user, "restaurant:create") ? (
              <Button size="sm" variant="outline" onClick={() => setOutletOpen(true)}>
                <Store className="h-4 w-4" />
                Add Outlet
              </Button>
            ) : null}
            {hasPermission(user, "tables:create") && selectedOutletId && (areasQuery.data?.length ?? 0) > 0 ? (
              <Button size="sm" onClick={() => setTableOpen(true)}>
                <Plus className="h-4 w-4" />
                Add Table
              </Button>
            ) : null}
            {hasPermission(user, "pos:view") ? (
              <Button asChild size="sm" variant="secondary">
                <Link href="/pos">
                  <UtensilsCrossed className="h-4 w-4" />
                  Open POS
                </Link>
              </Button>
            ) : null}
          </div>
        }
      />

      {/* Outlet Selector */}
      <div className="flex flex-wrap gap-2">
        {(outletsQuery.data ?? []).map((o) => (
          <Button
            key={o.id}
            size="sm"
            variant={selectedOutletId === o.id ? "default" : "outline"}
            onClick={() => setSelectedOutletId(o.id)}
          >
            {o.name} ({o.outlet_type})
          </Button>
        ))}
      </div>

      {outletsQuery.isLoading ? (
        <TableSkeleton rows={4} />
      ) : !selectedOutletId ? (
        <Card>
          <CardContent className="py-10 text-center text-sm text-muted-foreground">
            Create a restaurant outlet to configure dining areas, kitchen stations, and tables.
          </CardContent>
        </Card>
      ) : (
        <>
          {/* Interactive Spatial Floor Map */}
          <Card>
            <CardHeader>
              <CardTitle>Interactive Dining Floor Canvas</CardTitle>
              <CardDescription>
                Live table states synced with POS & Table Reservations. Click any status button to transition cleanly.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="relative min-h-[340px] w-full overflow-auto rounded-xl border bg-muted/20 p-4">
                {(tablesQuery.data ?? []).length === 0 ? (
                  <p className="py-20 text-center text-xs text-muted-foreground">
                    No tables placed yet. Add a Dining Area below and then add tables.
                  </p>
                ) : (
                  <div className="grid gap-4 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4">
                    {(tablesQuery.data ?? []).map((tb) => (
                      <div
                        key={tb.id}
                        className="flex flex-col justify-between rounded-xl border bg-card p-4 shadow-sm"
                      >
                        <div className="flex items-start justify-between">
                          <div>
                            <div className="text-base font-bold">Table {tb.table_number}</div>
                            <div className="text-xs text-muted-foreground">
                              Seats {tb.seating_capacity} • {tb.shape}
                            </div>
                          </div>
                          <Badge status={tb.status} />
                        </div>
                        <div className="mt-4 flex flex-wrap gap-1.5">
                          <Button asChild size="sm" variant="outline" className="flex-1">
                            <Link href={`/pos?outletId=${selectedOutletId}&tableId=${tb.id}`}>
                              POS Order
                            </Link>
                          </Button>
                          {hasPermission(user, "tables:edit") && tb.status !== "AVAILABLE" ? (
                            <Button
                              size="sm"
                              variant="secondary"
                              onClick={() => handleTableStatus(tb.id, "AVAILABLE")}
                            >
                              Free
                            </Button>
                          ) : null}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </CardContent>
          </Card>

          {/* Areas & Kitchen Stations Setup */}
          <div className="grid gap-6 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Dining Areas ({areasQuery.data?.length ?? 0})</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                <div className="flex flex-wrap gap-2">
                  {(areasQuery.data ?? []).map((a) => (
                    <Badge key={a.id}>{a.name}</Badge>
                  ))}
                </div>
                {hasPermission(user, "restaurant:create") ? (
                  <form onSubmit={handleCreateArea} className="flex gap-2">
                    <Input
                      value={areaName}
                      onChange={(e) => setAreaName(e.target.value)}
                      placeholder="e.g., Main Hall / Rooftop Deck"
                      required
                    />
                    <Button type="submit" size="sm">
                      Add Area
                    </Button>
                  </form>
                ) : null}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <ChefHat className="h-4 w-4 text-primary" />
                  Kitchen Stations ({stationsQuery.data?.length ?? 0})
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                <div className="flex flex-wrap gap-2">
                  {(stationsQuery.data ?? []).map((s) => (
                    <Badge key={s.id}>
                      {s.name} ({s.code})
                    </Badge>
                  ))}
                </div>
                {hasPermission(user, "restaurant:create") ? (
                  <form onSubmit={handleCreateStation} className="flex gap-2">
                    <Input
                      value={stationCode}
                      onChange={(e) => setStationCode(e.target.value)}
                      placeholder="HOT / BAR"
                      className="w-28"
                      required
                    />
                    <Input
                      value={stationName}
                      onChange={(e) => setStationName(e.target.value)}
                      placeholder="Hot Kitchen / Beverage Bar"
                      required
                    />
                    <Button type="submit" size="sm">
                      Add Station
                    </Button>
                  </form>
                ) : null}
              </CardContent>
            </Card>
          </div>
        </>
      )}

      {/* Create Outlet Modal */}
      <Dialog open={outletOpen} onOpenChange={setOutletOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Create F&B Outlet</DialogTitle>
            <DialogDescription>Configure a restaurant, cafe, bar, or room service kitchen.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCreateOutlet} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Outlet Code</Label>
                <Input
                  value={oCode}
                  onChange={(e) => setOCode(e.target.value)}
                  placeholder="MAIN-REST"
                  required
                />
              </div>
              <div className="space-y-1">
                <Label>Type</Label>
                <NativeSelect value={oType} onChange={(e) => setOType(e.target.value)}>
                  <option value="RESTAURANT">RESTAURANT</option>
                  <option value="CAFE">CAFE</option>
                  <option value="BAR">BAR</option>
                  <option value="ROOM_SERVICE">ROOM_SERVICE</option>
                </NativeSelect>
              </div>
            </div>
            <div className="space-y-1">
              <Label>Outlet Name</Label>
              <Input
                value={oName}
                onChange={(e) => setOName(e.target.value)}
                placeholder="The Verandah All-Day Dining"
                required
              />
            </div>
            <div className="space-y-1">
              <Label>Default Tax Category</Label>
              <NativeSelect value={oTaxId} onChange={(e) => setOTaxId(e.target.value)} required>
                {(taxesQuery.data ?? []).map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name} ({t.code})
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setOutletOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Save Outlet</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Create Table Modal */}
      <Dialog open={tableOpen} onOpenChange={setTableOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add Dining Table</DialogTitle>
            <DialogDescription>Place a new table into a dining zone.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCreateTable} className="space-y-3">
            <div className="space-y-1">
              <Label>Area</Label>
              <NativeSelect value={tAreaId} onChange={(e) => setTAreaId(e.target.value)} required>
                {(areasQuery.data ?? []).map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div className="space-y-1">
                <Label>Table No</Label>
                <Input
                  value={tNumber}
                  onChange={(e) => setTNumber(e.target.value)}
                  placeholder="T1"
                  required
                />
              </div>
              <div className="space-y-1">
                <Label>Seats</Label>
                <Input
                  type="number"
                  min={1}
                  value={tCapacity}
                  onChange={(e) => setTCapacity(Number(e.target.value))}
                  required
                />
              </div>
              <div className="space-y-1">
                <Label>Shape</Label>
                <NativeSelect value={tShape} onChange={(e) => setTShape(e.target.value)}>
                  <option value="SQUARE">SQUARE</option>
                  <option value="ROUND">ROUND</option>
                  <option value="RECTANGLE">RECTANGLE</option>
                </NativeSelect>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Pos X</Label>
                <Input
                  type="number"
                  value={tPosX}
                  onChange={(e) => setTPosX(Number(e.target.value))}
                />
              </div>
              <div className="space-y-1">
                <Label>Pos Y</Label>
                <Input
                  type="number"
                  value={tPosY}
                  onChange={(e) => setTPosY(Number(e.target.value))}
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setTableOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Add Table</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
