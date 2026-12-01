import type { AuthMe } from "@/types/erp";

export function hasPermission(user: AuthMe | null | undefined, permission?: string): boolean {
  if (!user) return false;
  if (!permission) return true;
  if (user.is_super_admin) return true;
  return user.permissions.includes(permission);
}

export function hasAnyPermission(
  user: AuthMe | null | undefined,
  permissions: string[],
): boolean {
  if (!user) return false;
  if (user.is_super_admin) return true;
  return permissions.some((p) => user.permissions.includes(p));
}

export function getStatusBadgeTone(status: string): string {
  const normalized = status.toUpperCase();
  if (
    [
      "AVAILABLE",
      "PAID",
      "COMPLETED",
      "APPROVED",
      "READY",
      "CONFIRMED",
      "CHECKED_IN",
      "ACTIVE",
      "OPEN",
      "RECEIVED",
      "CLEAN",
    ].includes(normalized)
  ) {
    return "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30";
  }
  if (
    [
      "PENDING",
      "DIRTY",
      "CLEANING",
      "PREPARING",
      "PARTIALLY_PAID",
      "PARTIALLY_RECEIVED",
      "HOLD",
      "RESERVED",
      "OCCUPIED",
      "WAITLISTED",
      "DRAFT",
    ].includes(normalized)
  ) {
    return "bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30";
  }
  if (
    [
      "CANCELLED",
      "VOID",
      "MAINTENANCE",
      "OUT_OF_ORDER",
      "BLOCKED",
      "REJECTED",
      "NO_SHOW",
      "RUSH",
      "HIGH",
    ].includes(normalized)
  ) {
    return "bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/30";
  }
  return "bg-slate-500/15 text-slate-700 dark:text-slate-300 border-slate-500/30";
}
