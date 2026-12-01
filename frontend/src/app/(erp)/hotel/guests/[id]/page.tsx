"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Eye, EyeOff, FilePlus2, ShieldCheck } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { formatCurrency } from "@/lib/formatters";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";
import type { Guest, GuestDocument, Reservation } from "@/types/erp";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PageHeader } from "@/components/ui/page-header";
import { TableSkeleton } from "@/components/ui/skeleton";

export default function GuestProfilePage() {
  const params = useParams<{ id: string }>();
  const guestId = Number(params.id);
  const queryClient = useQueryClient();
  const { user } = useAuthStore();

  const [revealDocs, setRevealDocs] = React.useState(false);
  const [idType, setIdType] = React.useState("PASSPORT");
  const [idNumber, setIdNumber] = React.useState("");
  const [issuingCountry, setIssuingCountry] = React.useState("India");

  const guestQuery = useQuery({
    queryKey: ["guest", guestId],
    queryFn: () => apiRequest<Guest>(`/guests/${guestId}`),
    enabled: Number.isFinite(guestId),
  });

  const staysQuery = useQuery({
    queryKey: ["guest-stays", guestId],
    queryFn: () => apiRequest<Reservation[]>(`/guests/${guestId}/stays`),
    enabled: Number.isFinite(guestId),
  });

  const docsQuery = useQuery({
    queryKey: ["guest-docs", guestId, revealDocs],
    queryFn: () =>
      apiRequest<GuestDocument[]>(
        `/guests/${guestId}/documents?reveal=${revealDocs ? "true" : "false"}`,
      ),
    enabled: Number.isFinite(guestId),
  });

  const canRevealSensitive = hasPermission(user, "guest_documents:view_sensitive");

  const handleToggleVip = async () => {
    if (!guestQuery.data) return;
    try {
      await apiRequest(`/guests/${guestId}`, {
        method: "PATCH",
        body: { is_vip: !guestQuery.data.is_vip },
      });
      toast.success("Guest VIP flag updated.");
      await queryClient.invalidateQueries({ queryKey: ["guest", guestId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update guest");
    }
  };

  const handleUploadDoc = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest(`/guests/${guestId}/documents`, {
        method: "POST",
        body: {
          id_proof_type: idType,
          id_proof_number: idNumber.trim(),
          issuing_country: issuingCountry.trim() || null,
          mark_verified: true,
        },
      });
      toast.success("Encrypted ID document stored cleanly.");
      setIdNumber("");
      await queryClient.invalidateQueries({ queryKey: ["guest-docs", guestId] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to store document");
    }
  };

  if (guestQuery.isLoading) return <TableSkeleton rows={5} />;
  const guest = guestQuery.data;
  if (!guest) return <p className="text-sm text-destructive">Guest not found.</p>;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`${guest.full_name} (${guest.guest_code})`}
        subtitle={`${guest.mobile_number}${guest.email ? ` • ${guest.email}` : ""}`}
        actions={
          <div className="flex gap-2">
            <Button asChild variant="outline" size="sm">
              <Link href="/hotel/guests">
                <ArrowLeft className="h-4 w-4" />
                Back to Directory
              </Link>
            </Button>
            {hasPermission(user, "guests:edit") ? (
              <Button size="sm" variant="secondary" onClick={handleToggleVip}>
                {guest.is_vip ? "Remove VIP" : "Mark as VIP"}
              </Button>
            ) : null}
          </div>
        }
      />

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Identity Documents (Fernet Encrypted) */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-primary" />
                Encrypted Identity Documents
              </CardTitle>
              <CardDescription>
                Numbers are encrypted at rest; unmasked access requires `guest_documents:view_sensitive` & is audited.
              </CardDescription>
            </div>
            {canRevealSensitive ? (
              <Button
                size="sm"
                variant="outline"
                onClick={() => setRevealDocs((v) => !v)}
              >
                {revealDocs ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                {revealDocs ? "Mask PII" : "Reveal PII"}
              </Button>
            ) : null}
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              {(docsQuery.data ?? []).map((doc) => (
                <div
                  key={doc.id}
                  className="flex items-center justify-between rounded-lg border p-3 text-xs"
                >
                  <div>
                    <div className="font-semibold">{doc.id_proof_type}</div>
                    <div className="mt-0.5 font-mono">
                      {revealDocs && doc.id_proof_number_plain
                        ? doc.id_proof_number_plain
                        : doc.id_proof_masked}
                    </div>
                  </div>
                  <Badge status="CONFIRMED">{doc.issuing_country ?? "Verified"}</Badge>
                </div>
              ))}
              {(docsQuery.data ?? []).length === 0 ? (
                <p className="text-xs text-muted-foreground">No ID documents uploaded yet.</p>
              ) : null}
            </div>

            {hasPermission(user, "guest_documents:create") ? (
              <form onSubmit={handleUploadDoc} className="space-y-2 border-t pt-3">
                <div className="text-xs font-semibold flex items-center gap-1.5">
                  <FilePlus2 className="h-3.5 w-3.5 text-primary" />
                  Add Verified ID Proof
                </div>
                <div className="grid grid-cols-3 gap-2">
                  <NativeSelect value={idType} onChange={(e) => setIdType(e.target.value)}>
                    <option value="PASSPORT">PASSPORT</option>
                    <option value="AADHAAR">AADHAAR</option>
                    <option value="DRIVING_LICENSE">DRIVING_LICENSE</option>
                    <option value="PAN">PAN</option>
                    <option value="NATIONAL_ID">NATIONAL_ID</option>
                  </NativeSelect>
                  <Input
                    value={idNumber}
                    onChange={(e) => setIdNumber(e.target.value)}
                    placeholder="Document number"
                    minLength={4}
                    required
                  />
                  <Input
                    value={issuingCountry}
                    onChange={(e) => setIssuingCountry(e.target.value)}
                    placeholder="Country"
                  />
                </div>
                <Button type="submit" size="sm">
                  Encrypt & Save ID
                </Button>
              </form>
            ) : null}
          </CardContent>
        </Card>

        {/* Stay History */}
        <Card>
          <CardHeader>
            <CardTitle>Stay & Reservation History ({staysQuery.data?.length ?? 0})</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {(staysQuery.data ?? []).map((st) => (
              <div key={st.id} className="flex items-center justify-between rounded-lg border p-3">
                <div>
                  <div className="font-semibold">{st.booking_ref}</div>
                  <div className="text-muted-foreground">
                    {st.check_in_date} → {st.check_out_date} • {st.rooms.length} room(s)
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span className="font-medium">{formatCurrency(st.estimated_total)}</span>
                  <Badge status={st.status} />
                </div>
              </div>
            ))}
            {(staysQuery.data ?? []).length === 0 ? (
              <p className="text-muted-foreground">No stay history recorded yet.</p>
            ) : null}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
