"use client";

import * as React from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Percent, Save, Settings } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";
import type { DiscountRule, Property, SystemSetting, TaxCategory } from "@/types/erp";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PageHeader } from "@/components/ui/page-header";

export default function SystemSettingsPage() {
  const queryClient = useQueryClient();
  const { user, activePropertyId } = useAuthStore();

  const propertiesQuery = useQuery({
    queryKey: ["properties"],
    queryFn: () => apiRequest<Property[]>("/properties"),
  });

  const settingsQuery = useQuery({
    queryKey: ["system-settings", activePropertyId],
    queryFn: () => apiRequest<SystemSetting[]>(`/system/settings?property_id=${activePropertyId}`),
    enabled: hasPermission(user, "settings:view"),
  });

  const taxesQuery = useQuery({
    queryKey: ["taxes"],
    queryFn: () => apiRequest<TaxCategory[]>("/taxes"),
    enabled: hasPermission(user, "taxes:view"),
  });

  const discountsQuery = useQuery({
    queryKey: ["discounts"],
    queryFn: () => apiRequest<DiscountRule[]>("/discounts"),
    enabled: hasPermission(user, "taxes:view") || hasPermission(user, "pos:view"),
  });

  const activeProp = (propertiesQuery.data ?? []).find((p) => p.id === activePropertyId);
  const [propName, setPropName] = React.useState("");
  const [gstin, setGstin] = React.useState("");
  const [stateCode, setStateCode] = React.useState("");
  const [checkinTime, setCheckinTime] = React.useState("");
  const [checkoutTime, setCheckoutTime] = React.useState("");

  // System setting key-value upsert
  const [settingKey, setSettingKey] = React.useState("inventory_deduction_mode");
  const [settingValText, setSettingValText] = React.useState('{"mode": "ON_KOT_CONFIRM"}');

  // New discount rule
  const [discCode, setDiscCode] = React.useState("");
  const [discName, setDiscName] = React.useState("");
  const [discType, setDiscType] = React.useState("PERCENTAGE");
  const [discValue, setDiscValue] = React.useState("10.00");

  React.useEffect(() => {
    if (activeProp) {
      setPropName(activeProp.name);
      setGstin(activeProp.gstin ?? "");
      setStateCode(activeProp.state_code);
      setCheckinTime(activeProp.checkin_time);
      setCheckoutTime(activeProp.checkout_time);
    }
  }, [activeProp]);

  const handleSaveProperty = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeProp) return;
    try {
      await apiRequest(`/properties/${activeProp.id}`, {
        method: "PATCH",
        body: {
          name: propName.trim(),
          gstin: gstin.trim() || null,
          state_code: stateCode.trim(),
          checkin_time: checkinTime.trim(),
          checkout_time: checkoutTime.trim(),
        },
      });
      toast.success("Property profile & tax identity saved.");
      await queryClient.invalidateQueries({ queryKey: ["properties"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to save property");
    }
  };

  const handleUpsertSetting = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const parsed = JSON.parse(settingValText) as Record<string, unknown>;
      await apiRequest("/system/settings", {
        method: "PUT",
        body: {
          property_id: activePropertyId,
          setting_key: settingKey.trim(),
          setting_value: parsed,
        },
      });
      toast.success(`Setting '${settingKey}' persisted.`);
      await queryClient.invalidateQueries({ queryKey: ["system-settings"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Invalid JSON or permission error");
    }
  };

  const handleAddDiscount = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/discounts", {
        method: "POST",
        body: {
          property_id: activePropertyId,
          code: discCode.trim().toUpperCase(),
          name: discName.trim(),
          discount_type: discType,
          value: discValue,
        },
      });
      toast.success("Discount rule added.");
      setDiscCode("");
      setDiscName("");
      await queryClient.invalidateQueries({ queryKey: ["discounts"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create discount");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="System & Property Settings"
        subtitle="Configure hotel legal GSTIN, Place of Supply state code, check-in rules, GST slabs & discount rules."
      />

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Property Settings */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <Settings className="h-4 w-4 text-primary" />
              Active Property & GST Registration
            </CardTitle>
            <CardDescription>Drives CGST/SGST vs IGST interstate tax determination.</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSaveProperty} className="space-y-3">
              <div className="space-y-1">
                <Label>Property Display Name</Label>
                <Input value={propName} onChange={(e) => setPropName(e.target.value)} required />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1">
                  <Label>GSTIN</Label>
                  <Input
                    value={gstin}
                    onChange={(e) => setGstin(e.target.value)}
                    maxLength={15}
                  />
                </div>
                <div className="space-y-1">
                  <Label>Home State Code</Label>
                  <Input
                    value={stateCode}
                    onChange={(e) => setStateCode(e.target.value)}
                    maxLength={5}
                    required
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1">
                  <Label>Default Check-In Time</Label>
                  <Input
                    value={checkinTime}
                    onChange={(e) => setCheckinTime(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1">
                  <Label>Default Check-Out Time</Label>
                  <Input
                    value={checkoutTime}
                    onChange={(e) => setCheckoutTime(e.target.value)}
                    required
                  />
                </div>
              </div>
              {hasPermission(user, "settings:edit") ? (
                <Button type="submit" size="sm">
                  <Save className="h-4 w-4" />
                  Save Property Settings
                </Button>
              ) : null}
            </form>
          </CardContent>
        </Card>

        {/* System Key-Value Settings */}
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Operational Rules & Flags</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2 text-xs">
              {(settingsQuery.data ?? []).map((st) => (
                <div key={st.id} className="rounded border p-2.5">
                  <div className="font-mono font-semibold">{st.setting_key}</div>
                  <div className="text-muted-foreground">{JSON.stringify(st.setting_value)}</div>
                </div>
              ))}
            </div>
            {hasPermission(user, "settings:edit") ? (
              <form onSubmit={handleUpsertSetting} className="space-y-2 border-t pt-3">
                <div className="space-y-1">
                  <Label>Setting Key</Label>
                  <Input
                    value={settingKey}
                    onChange={(e) => setSettingKey(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1">
                  <Label>JSON Value</Label>
                  <Input
                    value={settingValText}
                    onChange={(e) => setSettingValText(e.target.value)}
                    required
                  />
                </div>
                <Button type="submit" size="sm" variant="outline">
                  Save Configuration Key
                </Button>
              </form>
            ) : null}
          </CardContent>
        </Card>
      </div>

      {/* GST Slabs & Discount Rules */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <Percent className="h-4 w-4 text-primary" />
              Configured India GST Tax Categories
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {(taxesQuery.data ?? []).map((t) => (
              <div key={t.id} className="rounded border p-3">
                <div className="flex items-center justify-between font-semibold">
                  <span>
                    {t.name} ({t.code})
                  </span>
                  <Badge>SAC/HSN {t.sac_hsn_code}</Badge>
                </div>
                <div className="mt-1 text-muted-foreground">
                  {t.tax_rates.map((r) => (
                    <span key={r.id} className="mr-3">
                      CGST {r.cgst_rate}% + SGST {r.sgst_rate}%
                      {r.min_tariff_amount ? ` (₹${r.min_tariff_amount}–${r.max_tariff_amount ?? "∞"})` : ""}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Promotional & Corporate Discounts</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div className="space-y-1.5">
              {(discountsQuery.data ?? []).map((d) => (
                <div key={d.id} className="flex items-center justify-between rounded border p-2">
                  <span>
                    <strong>{d.name}</strong> ({d.code ?? "AUTO"})
                  </span>
                  <Badge>
                    {d.discount_type} {d.value}
                  </Badge>
                </div>
              ))}
            </div>
            {hasPermission(user, "taxes:create") ? (
              <form onSubmit={handleAddDiscount} className="grid grid-cols-4 gap-2 border-t pt-3">
                <Input
                  value={discCode}
                  onChange={(e) => setDiscCode(e.target.value)}
                  placeholder="CORP10"
                  required
                />
                <Input
                  value={discName}
                  onChange={(e) => setDiscName(e.target.value)}
                  placeholder="Corporate 10%"
                  required
                />
                <NativeSelect value={discType} onChange={(e) => setDiscType(e.target.value)}>
                  <option value="PERCENTAGE">%</option>
                  <option value="FIXED_AMOUNT">₹</option>
                </NativeSelect>
                <div className="flex gap-1">
                  <Input
                    type="number"
                    step="0.01"
                    value={discValue}
                    onChange={(e) => setDiscValue(e.target.value)}
                    required
                  />
                  <Button type="submit" size="sm">
                    Add
                  </Button>
                </div>
              </form>
            ) : null}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
