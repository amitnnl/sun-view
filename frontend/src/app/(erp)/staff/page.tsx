"use client";

import * as React from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Shield, UserPlus } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { formatDateTime } from "@/lib/formatters";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";
import type { AuditLogItem, PermissionItem, RoleItem, StaffUser } from "@/types/erp";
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
import {
  DataTableContainer,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
} from "@/components/ui/table";

export default function StaffAndRolesPage() {
  const queryClient = useQueryClient();
  const { user, activePropertyId, activeBranchId } = useAuthStore();
  const [tab, setTab] = React.useState<"users" | "roles" | "audit">("users");

  const [createOpen, setCreateOpen] = React.useState(false);
  const [fullName, setFullName] = React.useState("");
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [roleId, setRoleId] = React.useState("");

  const [selectedRole, setSelectedRole] = React.useState<RoleItem | null>(null);
  const [editedPerms, setEditedPerms] = React.useState<Set<string>>(new Set());

  const usersQuery = useQuery({
    queryKey: ["staff-users"],
    queryFn: () => apiRequest<StaffUser[]>("/users"),
    enabled: hasPermission(user, "users:view"),
  });

  const rolesQuery = useQuery({
    queryKey: ["roles"],
    queryFn: () => apiRequest<RoleItem[]>("/roles"),
    enabled: hasPermission(user, "roles:view"),
  });

  const permissionsQuery = useQuery({
    queryKey: ["permissions"],
    queryFn: () => apiRequest<PermissionItem[]>("/permissions"),
    enabled: tab === "roles" && hasPermission(user, "roles:view"),
  });

  const auditQuery = useQuery({
    queryKey: ["audit-logs"],
    queryFn: () => apiRequest<AuditLogItem[]>("/audit-logs"),
    enabled: tab === "audit" && hasPermission(user, "audit_logs:view"),
  });

  React.useEffect(() => {
    if (!roleId && rolesQuery.data?.length) setRoleId(String(rolesQuery.data[0].id));
  }, [roleId, rolesQuery.data]);

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/users", {
        method: "POST",
        body: {
          full_name: fullName.trim(),
          email: email.trim(),
          password,
          default_property_id: activePropertyId,
          default_branch_id: activeBranchId,
          role_assignments: roleId ? [{ role_id: Number(roleId), property_id: activePropertyId }] : [],
        },
      });
      toast.success("Staff user created cleanly.");
      setCreateOpen(false);
      setFullName("");
      setEmail("");
      setPassword("");
      await queryClient.invalidateQueries({ queryKey: ["staff-users"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create staff user");
    }
  };

  const handleToggleUserStatus = async (u: StaffUser) => {
    try {
      await apiRequest(`/users/${u.id}`, {
        method: "PATCH",
        body: { is_active: !u.is_active },
      });
      toast.success(`${u.full_name} ${u.is_active ? "deactivated" : "activated"}.`);
      await queryClient.invalidateQueries({ queryKey: ["staff-users"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update user");
    }
  };

  const handleSaveRolePerms = async () => {
    if (!selectedRole) return;
    try {
      await apiRequest(`/roles/${selectedRole.id}/permissions`, {
        method: "PUT",
        body: { permission_codes: Array.from(editedPerms) },
      });
      toast.success(`Permissions updated for role ${selectedRole.name}`);
      await queryClient.invalidateQueries({ queryKey: ["roles"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update permissions");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Staff, RBAC Roles & Audit Trail"
        subtitle="Manage multi-role staff accounts, dynamic module:action permissions, and security audit logs."
        actions={
          hasPermission(user, "users:create") ? (
            <Button size="sm" onClick={() => setCreateOpen(true)}>
              <UserPlus className="h-4 w-4" />
              Add Staff Account
            </Button>
          ) : null
        }
      />

      <div className="flex gap-2">
        <Button
          size="sm"
          variant={tab === "users" ? "default" : "outline"}
          onClick={() => setTab("users")}
        >
          Staff Accounts
        </Button>
        <Button
          size="sm"
          variant={tab === "roles" ? "default" : "outline"}
          onClick={() => setTab("roles")}
        >
          Roles & Permission Matrix
        </Button>
        {hasPermission(user, "audit_logs:view") ? (
          <Button
            size="sm"
            variant={tab === "audit" ? "default" : "outline"}
            onClick={() => setTab("audit")}
          >
            Security Audit Trail
          </Button>
        ) : null}
      </div>

      {tab === "users" ? (
        <DataTableContainer>
          <TableHead>
            <TableRow>
              <TableHeaderCell>Name</TableHeaderCell>
              <TableHeaderCell>Email</TableHeaderCell>
              <TableHeaderCell>Assigned Roles</TableHeaderCell>
              <TableHeaderCell>Status</TableHeaderCell>
              <TableHeaderCell>Action</TableHeaderCell>
            </TableRow>
          </TableHead>
          <tbody>
            {(usersQuery.data ?? []).map((u) => (
              <TableRow key={u.id}>
                <TableCell className="font-medium">{u.full_name}</TableCell>
                <TableCell className="text-xs">{u.email}</TableCell>
                <TableCell className="space-x-1">
                  {u.roles.map((r) => (
                    <Badge key={r}>{r}</Badge>
                  ))}
                </TableCell>
                <TableCell>
                  <Badge status={u.is_active ? "ACTIVE" : "BLOCKED"}>
                    {u.is_active ? "ACTIVE" : "DISABLED"}
                  </Badge>
                </TableCell>
                <TableCell>
                  {hasPermission(user, "users:edit") && u.id !== user?.id ? (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => handleToggleUserStatus(u)}
                    >
                      {u.is_active ? "Disable" : "Enable"}
                    </Button>
                  ) : null}
                </TableCell>
              </TableRow>
            ))}
          </tbody>
        </DataTableContainer>
      ) : tab === "roles" ? (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Configured Roles ({rolesQuery.data?.length ?? 0})</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {(rolesQuery.data ?? []).map((role) => (
                <button
                  key={role.id}
                  type="button"
                  onClick={() => {
                    setSelectedRole(role);
                    setEditedPerms(new Set(role.permissions));
                  }}
                  className={`w-full rounded-lg border p-3 text-left text-xs transition-colors ${
                    selectedRole?.id === role.id
                      ? "border-primary bg-primary/5"
                      : "hover:bg-muted/40"
                  }`}
                >
                  <div className="flex items-center justify-between font-semibold">
                    <span>{role.name}</span>
                    <Badge>{role.permissions.length} perms</Badge>
                  </div>
                  <div className="mt-1 text-muted-foreground">{role.slug}</div>
                </button>
              ))}
            </CardContent>
          </Card>

          <Card className="lg:col-span-2">
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle className="flex items-center gap-2 text-sm">
                  <Shield className="h-4 w-4 text-primary" />
                  {selectedRole
                    ? `Permission Matrix: ${selectedRole.name}`
                    : "Select a role to view permissions"}
                </CardTitle>
                <CardDescription>Enforced live on FastAPI endpoints & Next.js navigation.</CardDescription>
              </div>
              {selectedRole && hasPermission(user, "roles:edit") ? (
                <Button size="sm" onClick={handleSaveRolePerms}>
                  Save Matrix
                </Button>
              ) : null}
            </CardHeader>
            <CardContent className="grid max-h-[420px] gap-2 overflow-y-auto sm:grid-cols-2">
              {(permissionsQuery.data ?? []).map((p) => {
                const checked = editedPerms.has(p.code);
                return (
                  <label
                    key={p.id}
                    className="flex items-start gap-2 rounded border p-2 text-xs hover:bg-muted/30"
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      disabled={!selectedRole || !hasPermission(user, "roles:edit")}
                      onChange={() => {
                        const next = new Set(editedPerms);
                        if (checked) next.delete(p.code);
                        else next.add(p.code);
                        setEditedPerms(next);
                      }}
                    />
                    <div>
                      <div className="font-mono font-medium">{p.code}</div>
                      <div className="text-[11px] text-muted-foreground">{p.description}</div>
                    </div>
                  </label>
                );
              })}
            </CardContent>
          </Card>
        </div>
      ) : (
        <DataTableContainer>
          <TableHead>
            <TableRow>
              <TableHeaderCell>Timestamp</TableHeaderCell>
              <TableHeaderCell>Action</TableHeaderCell>
              <TableHeaderCell>Entity</TableHeaderCell>
              <TableHeaderCell>User ID</TableHeaderCell>
              <TableHeaderCell>Reason / IP</TableHeaderCell>
            </TableRow>
          </TableHead>
          <tbody>
            {(auditQuery.data ?? []).map((log) => (
              <TableRow key={log.id}>
                <TableCell className="text-xs">{formatDateTime(log.created_at)}</TableCell>
                <TableCell>
                  <Badge>{log.action}</Badge>
                </TableCell>
                <TableCell className="font-mono text-xs">
                  {log.entity_type} #{log.entity_id}
                </TableCell>
                <TableCell>{log.user_id ?? "System"}</TableCell>
                <TableCell className="text-xs text-muted-foreground">
                  {log.reason ?? log.ip_address ?? "—"}
                </TableCell>
              </TableRow>
            ))}
          </tbody>
        </DataTableContainer>
      )}

      {/* Create Staff Dialog */}
      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Create Staff Account</DialogTitle>
            <DialogDescription>Passwords are Argon2id hashed and never stored in plaintext.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCreateUser} className="space-y-3">
            <div className="space-y-1">
              <Label>Full Name</Label>
              <Input value={fullName} onChange={(e) => setFullName(e.target.value)} required />
            </div>
            <div className="space-y-1">
              <Label>Email</Label>
              <Input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>
            <div className="space-y-1">
              <Label>Initial Password (min 8 chars)</Label>
              <Input
                type="password"
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            <div className="space-y-1">
              <Label>Primary Role</Label>
              <NativeSelect value={roleId} onChange={(e) => setRoleId(e.target.value)}>
                {(rolesQuery.data ?? []).map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name}
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setCreateOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Create Staff</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
