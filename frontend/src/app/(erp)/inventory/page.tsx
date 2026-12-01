"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ArrowLeftRight, ChefHat, PackagePlus, Plus } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { formatCurrency, formatDateTime, formatQuantity } from "@/lib/formatters";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";
import type {
  Branch,
  InventoryAlerts,
  InventoryCategory,
  InventoryItem,
  MenuItem,
  Outlet,
  StockBalance,
  StockMovement,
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
import { PageHeader, StatCard } from "@/components/ui/page-header";
import { TableSkeleton } from "@/components/ui/skeleton";
import {
  DataTableContainer,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
} from "@/components/ui/table";

export default function InventoryDashboardPage() {
  const queryClient = useQueryClient();
  const { user, activePropertyId, activeBranchId } = useAuthStore();
  const [tab, setTab] = React.useState<"stock" | "movements" | "recipes">("stock");

  const [itemOpen, setItemOpen] = React.useState(false);
  const [adjOpen, setAdjOpen] = React.useState(false);
  const [transferOpen, setTransferOpen] = React.useState(false);

  // Category & Item state
  const [catName, setCatName] = React.useState("");
  const [catType, setCatType] = React.useState("FOOD");
  const [itemCatId, setItemCatId] = React.useState("");
  const [sku, setSku] = React.useState("");
  const [itemName, setItemName] = React.useState("");
  const [uom, setUom] = React.useState("KG");
  const [reorderLevel, setReorderLevel] = React.useState("5.000");
  const [stdCost, setStdCost] = React.useState("50.0000");
  const [trackExpiry, setTrackExpiry] = React.useState(true);

  // Adjustment / Wastage state
  const [adjItemId, setAdjItemId] = React.useState("");
  const [adjType, setAdjType] = React.useState("PHYSICAL_COUNT");
  const [adjDelta, setAdjDelta] = React.useState("10.000");
  const [adjReason, setAdjReason] = React.useState("");

  // Transfer state
  const [toBranchId, setToBranchId] = React.useState("");
  const [trItemId, setTrItemId] = React.useState("");
  const [trQty, setTrQty] = React.useState("1.000");

  // Recipe builder
  const [recipeOutletId, setRecipeOutletId] = React.useState("");
  const [recipeMenuItemId, setRecipeMenuItemId] = React.useState("");
  const [recipeIngId, setRecipeIngId] = React.useState("");
  const [recipeQty, setRecipeQty] = React.useState("0.2500");
  const [recipeWastage, setRecipeWastage] = React.useState("10.00");

  const categoriesQuery = useQuery({
    queryKey: ["inv-categories"],
    queryFn: () => apiRequest<InventoryCategory[]>("/inventory/categories"),
  });

  const itemsQuery = useQuery({
    queryKey: ["inv-items"],
    queryFn: () => apiRequest<InventoryItem[]>("/inventory/items"),
  });

  const stockQuery = useQuery({
    queryKey: ["inv-stock", activePropertyId, activeBranchId],
    queryFn: () =>
      apiRequest<StockBalance[]>(
        `/inventory/stock?property_id=${activePropertyId}&branch_id=${activeBranchId}`,
      ),
  });

  const alertsQuery = useQuery({
    queryKey: ["inv-alerts", activePropertyId, activeBranchId],
    queryFn: () =>
      apiRequest<InventoryAlerts>(
        `/inventory/alerts?property_id=${activePropertyId}&branch_id=${activeBranchId}&expiry_days=7`,
      ),
  });

  const movementsQuery = useQuery({
    queryKey: ["inv-movements", activePropertyId, activeBranchId],
    queryFn: () =>
      apiRequest<StockMovement[]>(
        `/inventory/movements?property_id=${activePropertyId}&branch_id=${activeBranchId}`,
      ),
    enabled: tab === "movements",
  });

  const branchesQuery = useQuery({
    queryKey: ["branches", activePropertyId],
    queryFn: () => apiRequest<Branch[]>(`/branches?property_id=${activePropertyId}`),
  });

  const outletsQuery = useQuery({
    queryKey: ["outlets", activePropertyId],
    queryFn: () => apiRequest<Outlet[]>(`/outlets?property_id=${activePropertyId}`),
    enabled: tab === "recipes",
  });

  const menuItemsQuery = useQuery({
    queryKey: ["menu-items", recipeOutletId],
    queryFn: () => apiRequest<MenuItem[]>(`/menu/items?outlet_id=${recipeOutletId}`),
    enabled: tab === "recipes" && Boolean(recipeOutletId),
  });

  React.useEffect(() => {
    if (!itemCatId && categoriesQuery.data?.length) setItemCatId(String(categoriesQuery.data[0].id));
  }, [categoriesQuery.data, itemCatId]);

  React.useEffect(() => {
    if (itemsQuery.data?.length) {
      if (!adjItemId) setAdjItemId(String(itemsQuery.data[0].id));
      if (!trItemId) setTrItemId(String(itemsQuery.data[0].id));
      if (!recipeIngId) setRecipeIngId(String(itemsQuery.data[0].id));
    }
  }, [adjItemId, itemsQuery.data, recipeIngId, trItemId]);

  React.useEffect(() => {
    if (!recipeOutletId && outletsQuery.data?.length) setRecipeOutletId(String(outletsQuery.data[0].id));
  }, [outletsQuery.data, recipeOutletId]);

  const handleCreateCategory = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/inventory/categories", {
        method: "POST",
        body: { name: catName.trim(), category_type: catType },
      });
      toast.success("Inventory category created.");
      setCatName("");
      await queryClient.invalidateQueries({ queryKey: ["inv-categories"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create category");
    }
  };

  const handleCreateItem = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/inventory/items", {
        method: "POST",
        body: {
          category_id: Number(itemCatId),
          sku: sku.trim().toUpperCase(),
          name: itemName.trim(),
          unit_of_measure: uom,
          reorder_level: reorderLevel,
          standard_cost: stdCost,
          track_expiry: trackExpiry,
        },
      });
      toast.success(`SKU ${sku} added.`);
      setItemOpen(false);
      setSku("");
      setItemName("");
      await queryClient.invalidateQueries({ queryKey: ["inv-items"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create item");
    }
  };

  const handleCreateAdjustment = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/inventory/adjustments", {
        method: "POST",
        body: {
          property_id: activePropertyId,
          branch_id: activeBranchId,
          inventory_item_id: Number(adjItemId),
          adjustment_type: adjType,
          quantity_delta: adjDelta,
          reason: adjReason.trim(),
        },
      });
      toast.success("Stock adjustment recorded.");
      setAdjOpen(false);
      setAdjReason("");
      await queryClient.invalidateQueries({ queryKey: ["inv-stock"] });
      await queryClient.invalidateQueries({ queryKey: ["inv-alerts"] });
      await queryClient.invalidateQueries({ queryKey: ["inv-movements"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Adjustment failed");
    }
  };

  const handleDispatchTransfer = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/inventory/transfers", {
        method: "POST",
        body: {
          from_branch_id: activeBranchId,
          to_branch_id: Number(toBranchId),
          items: [{ inventory_item_id: Number(trItemId), quantity: trQty }],
        },
      });
      toast.success("Inter-branch stock transfer dispatched.");
      setTransferOpen(false);
      await queryClient.invalidateQueries({ queryKey: ["inv-stock"] });
      await queryClient.invalidateQueries({ queryKey: ["inv-movements"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Transfer failed");
    }
  };

  const handleSaveRecipe = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/inventory/recipes", {
        method: "POST",
        body: {
          outlet_id: Number(recipeOutletId),
          menu_item_id: Number(recipeMenuItemId),
          yield_quantity: "1.00",
          items: [
            {
              inventory_item_id: Number(recipeIngId),
              quantity: recipeQty,
              wastage_factor_percent: recipeWastage,
            },
          ],
        },
      });
      toast.success("Recipe linked — POS orders will now auto-deduct stock cleanly.");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to save recipe");
    }
  };

  const otherBranches = (branchesQuery.data ?? []).filter((b) => b.id !== activeBranchId);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Inventory & Recipe Stock Control"
        subtitle="Real-time branch stock balances, FEFO expiry alerts, wastage logging & POS recipe deduction."
        actions={
          <div className="flex flex-wrap gap-2">
            <Button asChild size="sm" variant="outline">
              <Link href="/inventory/purchases">Suppliers & Purchases</Link>
            </Button>
            {hasPermission(user, "inventory:create") ? (
              <Button
                size="sm"
                onClick={() => setItemOpen(true)}
                disabled={(categoriesQuery.data?.length ?? 0) === 0}
              >
                <Plus className="h-4 w-4" />
                Add SKU
              </Button>
            ) : null}
            {hasPermission(user, "inventory:edit") ? (
              <>
                <Button size="sm" variant="secondary" onClick={() => setAdjOpen(true)}>
                  <PackagePlus className="h-4 w-4" />
                  Stock / Wastage Adj
                </Button>
                {otherBranches.length > 0 ? (
                  <Button size="sm" variant="outline" onClick={() => setTransferOpen(true)}>
                    <ArrowLeftRight className="h-4 w-4" />
                    Transfer
                  </Button>
                ) : null}
              </>
            ) : null}
          </div>
        }
      />

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Active SKUs" value={itemsQuery.data?.length ?? 0} />
        <StatCard
          label="Low Stock Alerts"
          value={alertsQuery.data?.low_stock_items.length ?? 0}
          icon={<AlertTriangle className="h-4 w-4 text-amber-500" />}
        />
        <StatCard
          label="Expiring Batches (7d)"
          value={alertsQuery.data?.expiring_batches.length ?? 0}
          icon={<AlertTriangle className="h-4 w-4 text-rose-500" />}
        />
      </div>

      {/* Category quick add */}
      {hasPermission(user, "inventory:create") ? (
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">Inventory Categories</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap items-center gap-3">
            <div className="flex flex-wrap gap-1.5">
              {(categoriesQuery.data ?? []).map((c) => (
                <Badge key={c.id}>{c.name}</Badge>
              ))}
            </div>
            <form onSubmit={handleCreateCategory} className="ml-auto flex gap-2">
              <Input
                value={catName}
                onChange={(e) => setCatName(e.target.value)}
                placeholder="Category name"
                className="h-8 w-44 text-xs"
                required
              />
              <NativeSelect
                value={catType}
                onChange={(e) => setCatType(e.target.value)}
                className="h-8 w-32 text-xs"
              >
                <option value="FOOD">FOOD</option>
                <option value="BEVERAGE">BEVERAGE</option>
                <option value="HOTEL_AMENITY">HOTEL_AMENITY</option>
                <option value="CLEANING_SUPPLY">CLEANING_SUPPLY</option>
              </NativeSelect>
              <Button type="submit" size="sm">
                Add Category
              </Button>
            </form>
          </CardContent>
        </Card>
      ) : null}

      <div className="flex gap-2">
        <Button
          size="sm"
          variant={tab === "stock" ? "default" : "outline"}
          onClick={() => setTab("stock")}
        >
          Live Stock Balances
        </Button>
        <Button
          size="sm"
          variant={tab === "movements" ? "default" : "outline"}
          onClick={() => setTab("movements")}
        >
          Movement Audit Ledger
        </Button>
        <Button
          size="sm"
          variant={tab === "recipes" ? "default" : "outline"}
          onClick={() => setTab("recipes")}
        >
          <ChefHat className="h-4 w-4" />
          POS Recipes
        </Button>
      </div>

      {tab === "stock" ? (
        stockQuery.isLoading ? (
          <TableSkeleton rows={5} />
        ) : (
          <DataTableContainer>
            <TableHead>
              <TableRow>
                <TableHeaderCell>SKU</TableHeaderCell>
                <TableHeaderCell>Item Name</TableHeaderCell>
                <TableHeaderCell>On Hand</TableHeaderCell>
                <TableHeaderCell>Reorder Level</TableHeaderCell>
                <TableHeaderCell>Weighted Avg Cost</TableHeaderCell>
                <TableHeaderCell>Health</TableHeaderCell>
              </TableRow>
            </TableHead>
            <tbody>
              {(stockQuery.data ?? []).map((s) => {
                const isLow =
                  s.reorder_level !== null && Number(s.quantity_on_hand) <= Number(s.reorder_level);
                return (
                  <TableRow key={s.id}>
                    <TableCell className="font-mono text-xs">{s.sku}</TableCell>
                    <TableCell className="font-medium">{s.item_name}</TableCell>
                    <TableCell className="font-semibold">
                      {formatQuantity(s.quantity_on_hand)} {s.unit_of_measure}
                    </TableCell>
                    <TableCell>{s.reorder_level ?? "0.000"}</TableCell>
                    <TableCell>{formatCurrency(s.average_unit_cost)}</TableCell>
                    <TableCell>
                      <Badge status={isLow ? "HIGH" : "AVAILABLE"}>
                        {isLow ? "LOW STOCK" : "HEALTHY"}
                      </Badge>
                    </TableCell>
                  </TableRow>
                );
              })}
            </tbody>
          </DataTableContainer>
        )
      ) : tab === "movements" ? (
        <DataTableContainer>
          <TableHead>
            <TableRow>
              <TableHeaderCell>Timestamp</TableHeaderCell>
              <TableHeaderCell>Type</TableHeaderCell>
              <TableHeaderCell>Reference</TableHeaderCell>
              <TableHeaderCell>Qty Change</TableHeaderCell>
              <TableHeaderCell>Balance After</TableHeaderCell>
              <TableHeaderCell>Notes</TableHeaderCell>
            </TableRow>
          </TableHead>
          <tbody>
            {(movementsQuery.data ?? []).map((m) => (
              <TableRow key={m.id}>
                <TableCell className="text-xs">{formatDateTime(m.created_at)}</TableCell>
                <TableCell>
                  <Badge>{m.movement_type}</Badge>
                </TableCell>
                <TableCell className="text-xs">
                  {m.reference_type} #{m.reference_id}
                </TableCell>
                <TableCell className="font-semibold">{m.quantity_change}</TableCell>
                <TableCell>{m.balance_after}</TableCell>
                <TableCell className="text-xs text-muted-foreground">{m.notes ?? "—"}</TableCell>
              </TableRow>
            ))}
          </tbody>
        </DataTableContainer>
      ) : (
        <Card className="max-w-xl">
          <CardHeader>
            <CardTitle>Link Recipe to Menu Dish</CardTitle>
            <CardDescription>
              Automatically deducts ingredient stock with wastage factor on KOT or Bill finalize.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSaveRecipe} className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1">
                  <Label>Outlet</Label>
                  <NativeSelect
                    value={recipeOutletId}
                    onChange={(e) => setRecipeOutletId(e.target.value)}
                    required
                  >
                    {(outletsQuery.data ?? []).map((o) => (
                      <option key={o.id} value={o.id}>
                        {o.name}
                      </option>
                    ))}
                  </NativeSelect>
                </div>
                <div className="space-y-1">
                  <Label>Menu Dish</Label>
                  <NativeSelect
                    value={recipeMenuItemId}
                    onChange={(e) => setRecipeMenuItemId(e.target.value)}
                    required
                  >
                    <option value="">Select dish...</option>
                    {(menuItemsQuery.data ?? []).map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name}
                      </option>
                    ))}
                  </NativeSelect>
                </div>
              </div>
              <div className="grid grid-cols-3 gap-3">
                <div className="space-y-1">
                  <Label>Ingredient</Label>
                  <NativeSelect
                    value={recipeIngId}
                    onChange={(e) => setRecipeIngId(e.target.value)}
                    required
                  >
                    {(itemsQuery.data ?? []).map((it) => (
                      <option key={it.id} value={it.id}>
                        {it.name} ({it.unit_of_measure})
                      </option>
                    ))}
                  </NativeSelect>
                </div>
                <div className="space-y-1">
                  <Label>Qty / Portion</Label>
                  <Input
                    type="number"
                    step="0.0001"
                    value={recipeQty}
                    onChange={(e) => setRecipeQty(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1">
                  <Label>Wastage %</Label>
                  <Input
                    type="number"
                    step="0.01"
                    value={recipeWastage}
                    onChange={(e) => setRecipeWastage(e.target.value)}
                  />
                </div>
              </div>
              <Button type="submit" size="sm">
                Save Recipe Mapping
              </Button>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Add Item Dialog */}
      <Dialog open={itemOpen} onOpenChange={setItemOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add Inventory SKU</DialogTitle>
            <DialogDescription>Register raw ingredients or operational consumables.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCreateItem} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Category</Label>
                <NativeSelect value={itemCatId} onChange={(e) => setItemCatId(e.target.value)}>
                  {(categoriesQuery.data ?? []).map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </NativeSelect>
              </div>
              <div className="space-y-1">
                <Label>UOM</Label>
                <NativeSelect value={uom} onChange={(e) => setUom(e.target.value)}>
                  <option value="KG">KG</option>
                  <option value="GRAM">GRAM</option>
                  <option value="LITER">LITER</option>
                  <option value="ML">ML</option>
                  <option value="PIECE">PIECE</option>
                  <option value="BOTTLE">BOTTLE</option>
                  <option value="BOX">BOX</option>
                </NativeSelect>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>SKU</Label>
                <Input value={sku} onChange={(e) => setSku(e.target.value)} required />
              </div>
              <div className="space-y-1">
                <Label>Name</Label>
                <Input value={itemName} onChange={(e) => setItemName(e.target.value)} required />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Reorder Level</Label>
                <Input
                  type="number"
                  step="0.001"
                  value={reorderLevel}
                  onChange={(e) => setReorderLevel(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label>Standard Cost (₹)</Label>
                <Input
                  type="number"
                  step="0.0001"
                  value={stdCost}
                  onChange={(e) => setStdCost(e.target.value)}
                />
              </div>
            </div>
            <label className="flex items-center gap-2 text-xs">
              <input
                type="checkbox"
                checked={trackExpiry}
                onChange={(e) => setTrackExpiry(e.target.checked)}
              />
              Enable FEFO Batch & Expiry Date Tracking
            </label>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setItemOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Save SKU</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Stock Adjustment / Wastage Dialog */}
      <Dialog open={adjOpen} onOpenChange={setAdjOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Record Stock Adjustment or Wastage</DialogTitle>
            <DialogDescription>
              Use positive delta for physical stock counts or negative delta for wastage/spoilage.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCreateAdjustment} className="space-y-3">
            <div className="space-y-1">
              <Label>Item</Label>
              <NativeSelect value={adjItemId} onChange={(e) => setAdjItemId(e.target.value)}>
                {(itemsQuery.data ?? []).map((it) => (
                  <option key={it.id} value={it.id}>
                    {it.name} ({it.sku})
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Type</Label>
                <NativeSelect value={adjType} onChange={(e) => setAdjType(e.target.value)}>
                  <option value="PHYSICAL_COUNT">PHYSICAL_COUNT</option>
                  <option value="WASTAGE">WASTAGE</option>
                  <option value="EXPIRY">EXPIRY</option>
                  <option value="DAMAGE">DAMAGE</option>
                  <option value="INTERNAL_USE">INTERNAL_USE</option>
                </NativeSelect>
              </div>
              <div className="space-y-1">
                <Label>Quantity Delta (+/-)</Label>
                <Input
                  type="number"
                  step="0.001"
                  value={adjDelta}
                  onChange={(e) => setAdjDelta(e.target.value)}
                  required
                />
              </div>
            </div>
            <div className="space-y-1">
              <Label>Audit Reason</Label>
              <Input
                value={adjReason}
                onChange={(e) => setAdjReason(e.target.value)}
                minLength={3}
                required
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setAdjOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Apply Adjustment</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Inter-branch Transfer Dialog */}
      <Dialog open={transferOpen} onOpenChange={setTransferOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Inter-Branch Stock Transfer</DialogTitle>
            <DialogDescription>Transfer inventory from current branch to another branch.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleDispatchTransfer} className="space-y-3">
            <div className="space-y-1">
              <Label>Destination Branch</Label>
              <NativeSelect
                value={toBranchId}
                onChange={(e) => setToBranchId(e.target.value)}
                required
              >
                <option value="">Select branch...</option>
                {otherBranches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name} ({b.code})
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Item</Label>
                <NativeSelect value={trItemId} onChange={(e) => setTrItemId(e.target.value)}>
                  {(itemsQuery.data ?? []).map((it) => (
                    <option key={it.id} value={it.id}>
                      {it.name}
                    </option>
                  ))}
                </NativeSelect>
              </div>
              <div className="space-y-1">
                <Label>Quantity</Label>
                <Input
                  type="number"
                  step="0.001"
                  value={trQty}
                  onChange={(e) => setTrQty(e.target.value)}
                  required
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setTransferOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Dispatch Stock</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
