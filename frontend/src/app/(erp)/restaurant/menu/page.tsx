"use client";

import * as React from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { formatCurrency } from "@/lib/formatters";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";
import type {
  KitchenStation,
  MenuCategory,
  MenuItem,
  Outlet,
  TaxCategory,
} from "@/types/erp";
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

export default function MenuManagementPage() {
  const queryClient = useQueryClient();
  const { user, activePropertyId } = useAuthStore();
  const [outletId, setOutletId] = React.useState<number | null>(null);
  const [catName, setCatName] = React.useState("");

  const [itemOpen, setItemOpen] = React.useState(false);
  const [catId, setCatId] = React.useState("");
  const [stationId, setStationId] = React.useState("");
  const [taxId, setTaxId] = React.useState("");
  const [sku, setSku] = React.useState("");
  const [name, setName] = React.useState("");
  const [price, setPrice] = React.useState("299.00");
  const [dietaryType, setDietaryType] = React.useState("VEG");

  const outletsQuery = useQuery({
    queryKey: ["outlets", activePropertyId],
    queryFn: () => apiRequest<Outlet[]>(`/outlets?property_id=${activePropertyId}`),
  });

  React.useEffect(() => {
    if (!outletId && outletsQuery.data?.length) setOutletId(outletsQuery.data[0].id);
  }, [outletId, outletsQuery.data]);

  const catsQuery = useQuery({
    queryKey: ["menu-cats", outletId],
    queryFn: () => apiRequest<MenuCategory[]>(`/menu/categories?outlet_id=${outletId}`),
    enabled: Boolean(outletId),
  });

  const stationsQuery = useQuery({
    queryKey: ["stations", outletId],
    queryFn: () => apiRequest<KitchenStation[]>(`/outlets/${outletId}/stations`),
    enabled: Boolean(outletId),
  });

  const itemsQuery = useQuery({
    queryKey: ["menu-items", outletId],
    queryFn: () => apiRequest<MenuItem[]>(`/menu/items?outlet_id=${outletId}`),
    enabled: Boolean(outletId),
  });

  const taxesQuery = useQuery({
    queryKey: ["taxes"],
    queryFn: () => apiRequest<TaxCategory[]>("/taxes"),
    enabled: hasPermission(user, "taxes:view") || hasPermission(user, "menu:create"),
  });

  React.useEffect(() => {
    if (!catId && catsQuery.data?.length) setCatId(String(catsQuery.data[0].id));
  }, [catId, catsQuery.data]);

  React.useEffect(() => {
    if (!stationId && stationsQuery.data?.length) setStationId(String(stationsQuery.data[0].id));
  }, [stationId, stationsQuery.data]);

  React.useEffect(() => {
    if (!taxId && taxesQuery.data?.length) {
      const fb = taxesQuery.data.find((t) => t.code.includes("RESTAURANT")) ?? taxesQuery.data[0];
      setTaxId(String(fb.id));
    }
  }, [taxId, taxesQuery.data]);

  const handleCreateCategory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!outletId) return;
    try {
      await apiRequest("/menu/categories", {
        method: "POST",
        body: { outlet_id: outletId, name: catName.trim() },
      });
      toast.success("Menu category created.");
      setCatName("");
      await queryClient.invalidateQueries({ queryKey: ["menu-cats", outletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create category");
    }
  };

  const handleCreateItem = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!outletId) return;
    try {
      await apiRequest("/menu/items", {
        method: "POST",
        body: {
          outlet_id: outletId,
          category_id: Number(catId),
          kitchen_station_id: Number(stationId),
          sku: sku.trim().toUpperCase(),
          name: name.trim(),
          selling_price: price,
          tax_category_id: Number(taxId),
          dietary_type: dietaryType,
        },
      });
      toast.success(`Menu item ${name} created.`);
      setItemOpen(false);
      setSku("");
      setName("");
      await queryClient.invalidateQueries({ queryKey: ["menu-items", outletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create item");
    }
  };

  const handleToggleAvailability = async (item: MenuItem) => {
    try {
      await apiRequest(`/menu/items/${item.id}`, {
        method: "PATCH",
        body: { is_available: !item.is_available },
      });
      toast.success(`${item.name} marked ${!item.is_available ? "Available" : "86 / Out of Stock"}`);
      await queryClient.invalidateQueries({ queryKey: ["menu-items", outletId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to toggle availability");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Menu & Pricing Management"
        subtitle="Manage outlet menu categories, GST-mapped dishes, kitchen routing & live 86 availability."
        actions={
          hasPermission(user, "menu:create") &&
          outletId &&
          (catsQuery.data?.length ?? 0) > 0 &&
          (stationsQuery.data?.length ?? 0) > 0 ? (
            <Button size="sm" onClick={() => setItemOpen(true)}>
              <Plus className="h-4 w-4" />
              Add Menu Item
            </Button>
          ) : null
        }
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

      {/* Category Creation */}
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">Menu Categories ({catsQuery.data?.length ?? 0})</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap gap-2">
            {(catsQuery.data ?? []).map((c) => (
              <Badge key={c.id}>{c.name}</Badge>
            ))}
          </div>
          {hasPermission(user, "menu:create") ? (
            <form onSubmit={handleCreateCategory} className="flex max-w-md gap-2">
              <Input
                value={catName}
                onChange={(e) => setCatName(e.target.value)}
                placeholder="New category (e.g., Starters, Woodfire Mains)"
                required
              />
              <Button type="submit" size="sm">
                Add Category
              </Button>
            </form>
          ) : null}
        </CardContent>
      </Card>

      {/* Menu Items Table */}
      {itemsQuery.isLoading ? (
        <TableSkeleton rows={5} />
      ) : (
        <DataTableContainer>
          <TableHead>
            <TableRow>
              <TableHeaderCell>SKU</TableHeaderCell>
              <TableHeaderCell>Item Name</TableHeaderCell>
              <TableHeaderCell>Dietary</TableHeaderCell>
              <TableHeaderCell>Selling Price</TableHeaderCell>
              <TableHeaderCell>Availability</TableHeaderCell>
              <TableHeaderCell>Action</TableHeaderCell>
            </TableRow>
          </TableHead>
          <tbody>
            {(itemsQuery.data ?? []).map((item) => (
              <TableRow key={item.id}>
                <TableCell className="font-mono text-xs">{item.sku}</TableCell>
                <TableCell className="font-medium">{item.name}</TableCell>
                <TableCell>
                  <Badge>{item.dietary_type}</Badge>
                </TableCell>
                <TableCell className="font-semibold">{formatCurrency(item.selling_price)}</TableCell>
                <TableCell>
                  <Badge status={item.is_available ? "AVAILABLE" : "OUT_OF_ORDER"}>
                    {item.is_available ? "AVAILABLE" : "86 / OUT"}
                  </Badge>
                </TableCell>
                <TableCell>
                  {hasPermission(user, "menu:edit") ? (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => handleToggleAvailability(item)}
                    >
                      {item.is_available ? "Mark 86 / Out" : "Restore"}
                    </Button>
                  ) : null}
                </TableCell>
              </TableRow>
            ))}
          </tbody>
        </DataTableContainer>
      )}

      {/* Add Menu Item Modal */}
      <Dialog open={itemOpen} onOpenChange={setItemOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add Menu Dish</DialogTitle>
            <DialogDescription>Links dish to a category, kitchen station & GST slab.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCreateItem} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Category</Label>
                <NativeSelect value={catId} onChange={(e) => setCatId(e.target.value)} required>
                  {(catsQuery.data ?? []).map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </NativeSelect>
              </div>
              <div className="space-y-1">
                <Label>Kitchen Station</Label>
                <NativeSelect
                  value={stationId}
                  onChange={(e) => setStationId(e.target.value)}
                  required
                >
                  {(stationsQuery.data ?? []).map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </NativeSelect>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>SKU</Label>
                <Input value={sku} onChange={(e) => setSku(e.target.value)} required />
              </div>
              <div className="space-y-1">
                <Label>Dietary Type</Label>
                <NativeSelect value={dietaryType} onChange={(e) => setDietaryType(e.target.value)}>
                  <option value="VEG">VEG</option>
                  <option value="NON_VEG">NON_VEG</option>
                  <option value="VEGAN">VEGAN</option>
                  <option value="EGG">EGG</option>
                  <option value="BEVERAGE">BEVERAGE</option>
                </NativeSelect>
              </div>
            </div>
            <div className="space-y-1">
              <Label>Dish Name</Label>
              <Input value={name} onChange={(e) => setName(e.target.value)} required />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Price (₹)</Label>
                <Input
                  type="number"
                  step="0.01"
                  value={price}
                  onChange={(e) => setPrice(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-1">
                <Label>Tax Category</Label>
                <NativeSelect value={taxId} onChange={(e) => setTaxId(e.target.value)} required>
                  {(taxesQuery.data ?? []).map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
                </NativeSelect>
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setItemOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Create Dish</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
