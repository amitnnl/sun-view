"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Search, UserPlus } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";
import type { Guest } from "@/types/erp";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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

export default function GuestsDirectoryPage() {
  const queryClient = useQueryClient();
  const { user } = useAuthStore();
  const [search, setSearch] = React.useState("");
  const [createOpen, setCreateOpen] = React.useState(false);

  const [fullName, setFullName] = React.useState("");
  const [mobileNumber, setMobileNumber] = React.useState("");
  const [email, setEmail] = React.useState("");
  const [city, setCity] = React.useState("");
  const [gstin, setGstin] = React.useState("");
  const [isVip, setIsVip] = React.useState(false);

  const guestsQuery = useQuery({
    queryKey: ["guests", search],
    queryFn: () =>
      apiRequest<Guest[]>(
        `/guests${search.trim() ? `?search=${encodeURIComponent(search.trim())}` : ""}`,
      ),
  });

  const handleCreateGuest = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest<Guest>("/guests", {
        method: "POST",
        body: {
          full_name: fullName.trim(),
          mobile_number: mobileNumber.trim(),
          email: email.trim() || null,
          city: city.trim() || null,
          gstin: gstin.trim() || null,
          is_vip: isVip,
        },
      });
      toast.success("Guest profile registered.");
      setCreateOpen(false);
      setFullName("");
      setMobileNumber("");
      setEmail("");
      await queryClient.invalidateQueries({ queryKey: ["guests"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create guest");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Guest CRM Directory"
        subtitle="Search guest profiles, VIP tags, GST details & stay histories."
        actions={
          hasPermission(user, "guests:create") ? (
            <Button size="sm" onClick={() => setCreateOpen(true)}>
              <UserPlus className="h-4 w-4" />
              Register Guest
            </Button>
          ) : null
        }
      />

      <div className="relative max-w-sm">
        <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
        <Input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search name, phone, guest code..."
          className="pl-9"
        />
      </div>

      {guestsQuery.isLoading ? (
        <TableSkeleton rows={5} />
      ) : (
        <DataTableContainer>
          <TableHead>
            <TableRow>
              <TableHeaderCell>Code</TableHeaderCell>
              <TableHeaderCell>Full Name</TableHeaderCell>
              <TableHeaderCell>Mobile</TableHeaderCell>
              <TableHeaderCell>Email / City</TableHeaderCell>
              <TableHeaderCell>Flags</TableHeaderCell>
              <TableHeaderCell>Action</TableHeaderCell>
            </TableRow>
          </TableHead>
          <tbody>
            {(guestsQuery.data ?? []).map((g) => (
              <TableRow key={g.id}>
                <TableCell className="font-mono text-xs">{g.guest_code}</TableCell>
                <TableCell className="font-medium">{g.full_name}</TableCell>
                <TableCell>{g.mobile_number}</TableCell>
                <TableCell className="text-xs text-muted-foreground">
                  {g.email || "—"} {g.city ? `• ${g.city}` : ""}
                </TableCell>
                <TableCell className="space-x-1">
                  {g.is_vip ? <Badge status="CONFIRMED">VIP</Badge> : null}
                  {g.is_blacklisted ? <Badge status="BLOCKED">BLACKLISTED</Badge> : null}
                  {!g.is_vip && !g.is_blacklisted ? <Badge>STANDARD</Badge> : null}
                </TableCell>
                <TableCell>
                  <Button asChild size="sm" variant="outline">
                    <Link href={`/hotel/guests/${g.id}`}>Open Profile</Link>
                  </Button>
                </TableCell>
              </TableRow>
            ))}
          </tbody>
        </DataTableContainer>
      )}

      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Register New Guest</DialogTitle>
            <DialogDescription>Create an organization-wide guest CRM record.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCreateGuest} className="space-y-3">
            <div className="space-y-1">
              <Label>Full Name</Label>
              <Input value={fullName} onChange={(e) => setFullName(e.target.value)} required />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Mobile</Label>
                <Input
                  value={mobileNumber}
                  onChange={(e) => setMobileNumber(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-1">
                <Label>Email</Label>
                <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>City</Label>
                <Input value={city} onChange={(e) => setCity(e.target.value)} />
              </div>
              <div className="space-y-1">
                <Label>GSTIN (Optional)</Label>
                <Input value={gstin} onChange={(e) => setGstin(e.target.value)} maxLength={15} />
              </div>
            </div>
            <label className="flex items-center gap-2 text-xs">
              <input
                type="checkbox"
                checked={isVip}
                onChange={(e) => setIsVip(e.target.checked)}
              />
              Mark as VIP Guest
            </label>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setCreateOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Save Guest</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
