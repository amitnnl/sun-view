"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useTheme } from "next-themes";
import {
  BarChart3,
  BedDouble,
  Bell,
  BookOpen,
  Building2,
  CalendarDays,
  ChefHat,
  CreditCard,
  FileText,
  Hotel,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Package,
  PlusCircle,
  Receipt,
  Search,
  Settings,
  Sparkles,
  Store,
  Sun,
  Truck,
  UserCog,
  Users,
  UtensilsCrossed,
  Wallet,
  X,
} from "lucide-react";
import { toast } from "sonner";
import { apiRequest, refreshAccessToken } from "@/lib/api-client";
import { hasAnyPermission } from "@/lib/permissions";
import { cn } from "@/lib/utils";
import { readStoredAccessSession, useAuthStore } from "@/stores/auth-store";
import type {
  AuthMe,
  Branch,
  GlobalSearchHit,
  NotificationItem,
  Property,
} from "@/types/erp";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input, NativeSelect } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  permissions?: string[];
}

const NAV_ITEMS: NavItem[] = [
  { label: "Overview", href: "/dashboard", icon: LayoutDashboard },
  { label: "Hotel Rooms", href: "/hotel/rooms", icon: BedDouble, permissions: ["rooms:view"] },
  {
    label: "Reservations",
    href: "/hotel/reservations",
    icon: CalendarDays,
    permissions: ["reservations:view"],
  },
  {
    label: "Front Desk",
    href: "/hotel/front-desk",
    icon: Hotel,
    permissions: ["front_desk:view", "front_desk:create"],
  },
  { label: "Guests", href: "/hotel/guests", icon: Users, permissions: ["guests:view"] },
  {
    label: "Housekeeping",
    href: "/housekeeping",
    icon: Sparkles,
    permissions: ["housekeeping:view", "maintenance:view"],
  },
  {
    label: "Floor Map",
    href: "/restaurant/floor-map",
    icon: Store,
    permissions: ["restaurant:view", "tables:view"],
  },
  {
    label: "Table Bookings",
    href: "/restaurant/reservations",
    icon: BookOpen,
    permissions: ["table_reservations:view"],
  },
  { label: "POS Billing", href: "/pos", icon: UtensilsCrossed, permissions: ["pos:view"] },
  { label: "Kitchen Display", href: "/kds", icon: ChefHat, permissions: ["kds:view"] },
  { label: "Menu", href: "/restaurant/menu", icon: BookOpen, permissions: ["menu:view"] },
  { label: "Inventory", href: "/inventory", icon: Package, permissions: ["inventory:view"] },
  {
    label: "Suppliers & POs",
    href: "/inventory/purchases",
    icon: Truck,
    permissions: ["purchases:view", "suppliers:view"],
  },
  { label: "Invoices", href: "/finance/invoices", icon: FileText, permissions: ["invoices:view"] },
  { label: "Payments", href: "/finance/payments", icon: CreditCard, permissions: ["payments:view"] },
  { label: "Expenses", href: "/finance/expenses", icon: Wallet, permissions: ["expenses:view"] },
  {
    label: "Reports & BI",
    href: "/finance/reports",
    icon: BarChart3,
    permissions: ["reports:view_reports"],
  },
  { label: "Staff & Roles", href: "/staff", icon: UserCog, permissions: ["users:view", "roles:view"] },
  { label: "Settings", href: "/settings", icon: Settings, permissions: ["settings:view"] },
];

const ErpMainContent = React.memo(function ErpMainContent({
  children,
}: {
  children: React.ReactNode;
}) {
  return <main className="flex-1 p-4 md:p-6">{children}</main>;
});

function TopbarClock() {
  const [clock, setClock] = React.useState("");

  React.useEffect(() => {
    const updateClock = () => {
      setClock(
        new Date().toLocaleString("en-IN", {
          dateStyle: "medium",
          timeStyle: "short",
        }),
      );
    };
    updateClock();
    const id = setInterval(updateClock, 30_000);
    return () => clearInterval(id);
  }, []);

  return <span className="hidden text-xs text-muted-foreground lg:inline">{clock}</span>;
}

function GlobalSearchBox({ activePropertyId }: { activePropertyId: number }) {
  const [searchQuery, setSearchQuery] = React.useState("");
  const [debouncedQuery, setDebouncedQuery] = React.useState("");

  React.useEffect(() => {
    const trimmed = searchQuery.trim();
    if (trimmed.length < 2) {
      setDebouncedQuery("");
      return;
    }
    const timer = setTimeout(() => setDebouncedQuery(trimmed), 250);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  const searchResultsQuery = useQuery({
    queryKey: ["global-search", debouncedQuery, activePropertyId],
    queryFn: () =>
      apiRequest<GlobalSearchHit[]>(
        `/search?q=${encodeURIComponent(debouncedQuery)}&property_id=${activePropertyId}`,
      ),
    enabled: debouncedQuery.length >= 2,
  });

  return (
    <div className="relative w-52 sm:w-72">
      <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
      <Input
        value={searchQuery}
        onChange={(e) => setSearchQuery(e.target.value)}
        placeholder="Search rooms, guests, orders..."
        className="pl-8"
      />
      {debouncedQuery.length >= 2 && searchResultsQuery.data ? (
        <div className="absolute left-0 top-10 z-50 w-80 rounded-lg border bg-popover p-2 shadow-lg">
          {searchResultsQuery.data.length === 0 ? (
            <div className="px-2 py-3 text-xs text-muted-foreground">
              No matching records found.
            </div>
          ) : (
            searchResultsQuery.data.map((hit) => (
              <Link
                key={`${hit.kind}-${hit.id}`}
                href={hit.href}
                onClick={() => {
                  setSearchQuery("");
                  setDebouncedQuery("");
                }}
                className="flex flex-col rounded-md px-2.5 py-1.5 text-xs hover:bg-secondary"
              >
                <div className="flex items-center justify-between font-medium">
                  <span>{hit.title}</span>
                  <Badge className="text-[10px]">{hit.kind}</Badge>
                </div>
                <span className="text-muted-foreground">{hit.subtitle}</span>
              </Link>
            ))
          )}
        </div>
      ) : null}
    </div>
  );
}

export function ErpShell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const queryClient = useQueryClient();
  const { theme, setTheme } = useTheme();
  const {
    user,
    accessToken,
    hydrated,
    activePropertyId,
    setSession,
    setPropertyContext,
    clearSession,
    markHydrated,
  } = useAuthStore();

  const [sidebarOpen, setSidebarOpen] = React.useState(false);
  const [notifOpen, setNotifOpen] = React.useState(false);
  const [pwOpen, setPwOpen] = React.useState(false);
  const [currentPassword, setCurrentPassword] = React.useState("");
  const [newPassword, setNewPassword] = React.useState("");

  // Bootstrap session from refresh cookie / sessionStorage on page reload
  React.useEffect(() => {
    let mounted = true;
    const bootstrap = async () => {
      if (accessToken && user) {
        markHydrated();
        return;
      }
      const stored = readStoredAccessSession();
      if (stored.accessToken && stored.user) {
        setSession({
          accessToken: stored.accessToken,
          refreshToken: stored.refreshToken,
          user: stored.user,
        });
        return;
      }
      const nextToken = await refreshAccessToken();
      if (!nextToken) {
        markHydrated();
        router.replace("/login");
        return;
      }
      try {
        const me = await apiRequest<AuthMe>("/auth/me");
        if (mounted) {
          setSession({ accessToken: nextToken, user: me });
        }
      } catch {
        clearSession();
        if (mounted) router.replace("/login");
      }
    };
    void bootstrap();
    return () => {
      mounted = false;
    };
  }, [accessToken, user, clearSession, markHydrated, router, setSession]);

  const propertiesQuery = useQuery({
    queryKey: ["properties"],
    queryFn: () => apiRequest<Property[]>("/properties"),
    enabled: Boolean(user),
  });

  const branchesQuery = useQuery({
    queryKey: ["branches", activePropertyId],
    queryFn: () => apiRequest<Branch[]>(`/branches?property_id=${activePropertyId}`),
    enabled: Boolean(user && activePropertyId),
  });

  React.useEffect(() => {
    if (branchesQuery.data?.length) {
      const firstBranch = branchesQuery.data[0];
      if (firstBranch && firstBranch.property_id === activePropertyId) {
        setPropertyContext(activePropertyId, firstBranch.id);
      }
    }
  }, [activePropertyId, branchesQuery.data, setPropertyContext]);

  const notificationsQuery = useQuery({
    queryKey: ["notifications"],
    queryFn: () => apiRequest<NotificationItem[]>("/notifications"),
    enabled: Boolean(user),
    refetchInterval: 60_000,
  });

  const visibleNav = React.useMemo(
    () =>
      user
        ? NAV_ITEMS.filter(
            (item) => !item.permissions || hasAnyPermission(user, item.permissions),
          )
        : [],
    [user],
  );

  const handleLogout = async () => {
    try {
      await apiRequest("/auth/logout", { method: "POST" });
    } catch {
      // Proceed cleanly even if token already expired
    }
    clearSession();
    queryClient.clear();
    router.replace("/login");
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/auth/change-password", {
        method: "POST",
        body: { current_password: currentPassword, new_password: newPassword },
      });
      toast.success("Password updated. Please sign in again.");
      setPwOpen(false);
      setCurrentPassword("");
      setNewPassword("");
      await handleLogout();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update password");
    }
  };

  const handleMarkNotifRead = async (id: number) => {
    try {
      await apiRequest(`/notifications/${id}/read`, { method: "POST" });
      await notificationsQuery.refetch();
    } catch {
      // Ignore transient
    }
  };

  if (!hydrated || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background">
        <div className="flex flex-col items-center gap-3 text-sm text-muted-foreground">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-primary border-t-transparent" />
          <p>Loading Hotel Sun Plaza ERP workspace...</p>
        </div>
      </div>
    );
  }

  const unreadCount = (notificationsQuery.data ?? []).filter((n) => n.status !== "READ").length;

  return (
    <div className="flex min-h-screen bg-background">
      {/* Mobile Sidebar Backdrop */}
      {sidebarOpen ? (
        <div
          className="fixed inset-0 z-40 bg-black/50 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      ) : null}

      {/* Sidebar */}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r bg-card transition-transform lg:static lg:translate-x-0",
          sidebarOpen ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="flex h-14 items-center justify-between border-b px-4">
          <Link href="/dashboard" className="flex items-center gap-2 font-bold tracking-tight">
            <Building2 className="h-5 w-5 text-amber-500" />
            <span className="truncate">Hotel Sun Plaza</span>
          </Link>
          <Button
            variant="ghost"
            size="icon"
            className="lg:hidden"
            onClick={() => setSidebarOpen(false)}
          >
            <X className="h-4 w-4" />
          </Button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto p-3">
          {visibleNav.map((item) => {
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setSidebarOpen(false)}
                className={cn(
                  "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  active
                    ? "bg-primary text-primary-foreground shadow-sm"
                    : "text-muted-foreground hover:bg-secondary hover:text-foreground",
                )}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="border-t p-3 text-xs text-muted-foreground">
          <div className="truncate font-medium text-foreground">{user.full_name}</div>
          <div className="truncate">{user.roles.join(", ") || "Staff"}</div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Topbar */}
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b bg-card/95 px-4 backdrop-blur">
          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="icon"
              className="lg:hidden"
              onClick={() => setSidebarOpen(true)}
            >
              <Menu className="h-5 w-5" />
            </Button>

            <GlobalSearchBox activePropertyId={activePropertyId} />
          </div>

          <div className="flex items-center gap-2">
            {/* Property Switcher */}
            {propertiesQuery.data?.length ? (
              <div className="hidden items-center gap-1.5 md:flex">
                <NativeSelect
                  value={String(activePropertyId)}
                  onChange={(e) => setPropertyContext(Number(e.target.value))}
                  className="h-8 w-44 text-xs"
                  aria-label="Current Property"
                >
                  {propertiesQuery.data.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </NativeSelect>
              </div>
            ) : null}

            {/* Quick Actions */}
            {hasAnyPermission(user, ["reservations:create", "pos:create"]) ? (
              <div className="hidden items-center gap-1 xl:flex">
                {hasAnyPermission(user, ["reservations:create"]) ? (
                  <Button asChild size="sm" variant="outline">
                    <Link href="/hotel/reservations/new">
                      <PlusCircle className="h-3.5 w-3.5" />
                      New Booking
                    </Link>
                  </Button>
                ) : null}
                {hasAnyPermission(user, ["pos:create"]) ? (
                  <Button asChild size="sm" variant="outline">
                    <Link href="/pos">
                      <Receipt className="h-3.5 w-3.5" />
                      Open POS
                    </Link>
                  </Button>
                ) : null}
              </div>
            ) : null}

            <TopbarClock />

            {/* Theme Toggle */}
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
              aria-label="Toggle theme"
            >
              <Sun className="h-4 w-4 dark:hidden" />
              <Moon className="hidden h-4 w-4 dark:block" />
            </Button>

            {/* Notifications */}
            <div className="relative">
              <Button
                variant="ghost"
                size="icon"
                onClick={() => setNotifOpen((v) => !v)}
                aria-label="Notifications"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 ? (
                  <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-rose-500" />
                ) : null}
              </Button>
              {notifOpen ? (
                <div className="absolute right-0 top-10 z-50 w-80 rounded-lg border bg-popover p-3 shadow-lg">
                  <div className="mb-2 flex items-center justify-between text-xs font-semibold">
                    <span>Notifications ({unreadCount} unread)</span>
                    <button
                      type="button"
                      className="text-muted-foreground hover:text-foreground"
                      onClick={() => setNotifOpen(false)}
                    >
                      Close
                    </button>
                  </div>
                  <div className="max-h-64 space-y-2 overflow-y-auto">
                    {(notificationsQuery.data ?? []).length === 0 ? (
                      <p className="py-4 text-center text-xs text-muted-foreground">
                        No recent notifications.
                      </p>
                    ) : (
                      (notificationsQuery.data ?? []).map((n) => (
                        <div
                          key={n.id}
                          className="rounded-md border p-2 text-xs"
                        >
                          <div className="flex items-center justify-between font-medium">
                            <span>{n.title}</span>
                            {n.status !== "READ" ? (
                              <button
                                type="button"
                                onClick={() => handleMarkNotifRead(n.id)}
                                className="text-[11px] text-primary hover:underline"
                              >
                                Mark read
                              </button>
                            ) : null}
                          </div>
                          <p className="mt-1 text-muted-foreground">{n.body}</p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              ) : null}
            </div>

            {/* User Profile / Actions */}
            <Button size="sm" variant="ghost" onClick={() => setPwOpen(true)}>
              <span className="hidden sm:inline">{user.full_name.split(" ")[0]}</span>
            </Button>
            <Button variant="ghost" size="icon" onClick={handleLogout} title="Sign Out">
              <LogOut className="h-4 w-4" />
            </Button>
          </div>
        </header>

        <ErpMainContent>{children}</ErpMainContent>
      </div>

      {/* Change Password Dialog */}
      <Dialog open={pwOpen} onOpenChange={setPwOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Account Profile & Password</DialogTitle>
            <DialogDescription>
              Signed in as {user.email} ({user.roles.join(", ")})
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleChangePassword} className="space-y-3">
            <div className="space-y-1">
              <Label>Current Password</Label>
              <Input
                type="password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                required
              />
            </div>
            <div className="space-y-1">
              <Label>New Password (min 8 chars)</Label>
              <Input
                type="password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                minLength={8}
                required
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setPwOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Update Password</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
