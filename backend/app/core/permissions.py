"""RBAC permission catalog, 11 default roles, and FastAPI permission dependencies."""

from dataclasses import dataclass
from typing import Callable, Dict, List, Set, Tuple

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.exceptions import AuthenticationError, PermissionDeniedError
from app.core.security import decode_access_token
from app.models.auth import Role, RolePermission, User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)

# Standardized permission catalog: (module, action, description)
SYSTEM_PERMISSIONS: List[Tuple[str, str, str]] = [
    # Users & RBAC
    ("users", "view", "View staff users"),
    ("users", "create", "Create staff users"),
    ("users", "edit", "Edit staff users and status"),
    ("users", "delete", "Soft-delete staff users"),
    ("roles", "view", "View roles and permission matrix"),
    ("roles", "create", "Create custom roles"),
    ("roles", "edit", "Edit roles and assign permissions"),
    ("roles", "delete", "Delete custom roles"),
    ("audit_logs", "view", "View security and operational audit trail"),
    ("audit_logs", "export", "Export audit logs"),
    # Hotel PMS
    ("rooms", "view", "View rooms and room types"),
    ("rooms", "create", "Create rooms and room types"),
    ("rooms", "edit", "Edit rooms, pricing, and statuses"),
    ("rooms", "delete", "Delete rooms and room types"),
    ("reservations", "view", "View hotel reservations and availability"),
    ("reservations", "create", "Create hotel reservations"),
    ("reservations", "edit", "Modify hotel reservations"),
    ("reservations", "cancel", "Cancel hotel reservations"),
    ("reservations", "print", "Print booking confirmation receipts"),
    ("guests", "view", "View guest profiles"),
    ("guests", "create", "Create guest profiles"),
    ("guests", "edit", "Edit guest profiles"),
    ("guest_documents", "create", "Upload guest identity documents"),
    ("guest_documents", "view_sensitive", "View decrypted guest identity numbers and ID files"),
    ("front_desk", "view", "View front desk arrivals and departures"),
    ("front_desk", "create", "Execute guest check-in and check-out"),
    ("front_desk", "print", "Print check-in slips and folios"),
    ("checkout", "override_balance", "Approve guest checkout with outstanding balance"),
    ("folios", "view", "View guest folios"),
    ("folios", "create", "Post room and service charges to guest folios"),
    ("folios", "edit", "Post authorized folio adjustments"),
    # Housekeeping & Maintenance
    ("housekeeping", "view", "View housekeeping dashboard and tasks"),
    ("housekeeping", "create", "Create and assign housekeeping tasks"),
    ("housekeeping", "edit", "Update cleaning task status"),
    ("housekeeping", "approve", "Inspect and approve cleaned rooms"),
    ("maintenance", "view", "View maintenance requests"),
    ("maintenance", "create", "Create maintenance requests"),
    ("maintenance", "edit", "Update and resolve maintenance requests"),
    # Restaurant, POS & KDS
    ("restaurant", "view", "View restaurant outlets and floor plans"),
    ("restaurant", "create", "Create outlets and dining areas"),
    ("restaurant", "edit", "Edit outlet settings and taxes"),
    ("tables", "view", "View restaurant table map"),
    ("tables", "create", "Create restaurant tables"),
    ("tables", "edit", "Rearrange tables and update table status"),
    ("table_reservations", "view", "View table reservations and waitlists"),
    ("table_reservations", "create", "Create table reservations and waitlist entries"),
    ("table_reservations", "edit", "Modify table reservations"),
    ("table_reservations", "cancel", "Cancel table reservations"),
    ("menu", "view", "View menu categories, items, variants, and add-ons"),
    ("menu", "create", "Create menu items and categories"),
    ("menu", "edit", "Edit menu pricing and availability"),
    ("menu", "delete", "Delete menu items"),
    ("pos", "view", "View POS orders"),
    ("pos", "create", "Create POS orders (Dine-In, Takeaway, Room Service)"),
    ("pos", "edit", "Modify, split, merge, hold, or transfer POS orders"),
    ("pos", "cancel", "Cancel POS orders or items with reason"),
    ("pos", "approve", "Approve POS discounts"),
    ("pos", "print", "Print KOTs and restaurant bills"),
    ("kds", "view", "View Kitchen Display System tickets"),
    ("kds", "edit", "Update KDS ticket preparation statuses"),
    # Billing & Finance
    ("billing", "create", "Generate bills from orders and folios"),
    ("invoices", "view", "View invoices"),
    ("invoices", "create", "Issue GST invoices"),
    ("invoices", "cancel", "Void issued invoices with authorization"),
    ("invoices", "print", "Print or download PDF invoices"),
    ("invoices", "export", "Export invoice registers"),
    ("payments", "view", "View payment records"),
    ("payments", "manage_payments", "Collect single, partial, and mixed-mode payments"),
    ("payments", "approve", "Approve and issue refunds"),
    ("taxes", "view", "View tax categories and GST rates"),
    ("taxes", "create", "Create tax categories and rates"),
    ("taxes", "edit", "Edit tax configurations"),
    ("expenses", "view", "View expenses"),
    ("expenses", "create", "Record operational expenses"),
    ("expenses", "edit", "Edit expenses"),
    ("expenses", "approve", "Approve operational expenses"),
    # Inventory & Procurement
    ("inventory", "view", "View inventory stock levels and movements"),
    ("inventory", "create", "Create inventory items and recipes"),
    ("inventory", "edit", "Perform stock adjustments, wastage, and transfers"),
    ("suppliers", "view", "View suppliers"),
    ("suppliers", "create", "Create suppliers"),
    ("suppliers", "edit", "Edit suppliers and vendor payments"),
    ("purchases", "view", "View purchase orders and GRNs"),
    ("purchases", "create", "Create purchase orders and receive GRNs"),
    ("purchases", "approve", "Approve purchase orders"),
    # Reports & Settings
    ("reports", "view_reports", "View executive, hotel, restaurant, and financial KPIs"),
    ("reports", "export", "Export reports to CSV, Excel, or PDF"),
    ("settings", "view", "View property and ERP settings"),
    ("settings", "edit", "Modify property and ERP settings"),
]

ALL_PERMISSION_CODES: Set[str] = {f"{m}:{a}" for m, a, _ in SYSTEM_PERMISSIONS}

# Default role definitions for the 11 required roles from Section 2
DEFAULT_ROLES: Dict[str, Tuple[str, str, Set[str]]] = {
    "super_admin": (
        "Super Admin",
        "Full unrestricted platform administration across all properties.",
        ALL_PERMISSION_CODES,
    ),
    "hotel_admin": (
        "Hotel Administrator",
        "Property-wide administration of staff, rooms, restaurant, finance, and settings.",
        ALL_PERMISSION_CODES - {"roles:delete"},
    ),
    "hotel_manager": (
        "Hotel Manager",
        "Manages hotel operations, overrides checkouts, approves discounts and expenses.",
        {
            "users:view",
            "roles:view",
            "audit_logs:view",
            "rooms:view",
            "rooms:create",
            "rooms:edit",
            "reservations:view",
            "reservations:create",
            "reservations:edit",
            "reservations:cancel",
            "reservations:print",
            "guests:view",
            "guests:create",
            "guests:edit",
            "guest_documents:create",
            "guest_documents:view_sensitive",
            "front_desk:view",
            "front_desk:create",
            "front_desk:print",
            "checkout:override_balance",
            "folios:view",
            "folios:create",
            "folios:edit",
            "housekeeping:view",
            "housekeeping:create",
            "housekeeping:edit",
            "housekeeping:approve",
            "maintenance:view",
            "maintenance:create",
            "maintenance:edit",
            "restaurant:view",
            "tables:view",
            "table_reservations:view",
            "pos:view",
            "pos:approve",
            "invoices:view",
            "invoices:print",
            "payments:view",
            "payments:approve",
            "expenses:view",
            "expenses:approve",
            "reports:view_reports",
            "reports:export",
            "settings:view",
        },
    ),
    "front_desk_receptionist": (
        "Front Desk Receptionist",
        "Handles reservations, guest check-in/check-out, folios, and front desk payments.",
        {
            "rooms:view",
            "reservations:view",
            "reservations:create",
            "reservations:edit",
            "reservations:cancel",
            "reservations:print",
            "guests:view",
            "guests:create",
            "guests:edit",
            "guest_documents:create",
            "guest_documents:view_sensitive",
            "front_desk:view",
            "front_desk:create",
            "front_desk:print",
            "folios:view",
            "folios:create",
            "housekeeping:view",
            "housekeeping:create",
            "maintenance:create",
            "billing:create",
            "invoices:view",
            "invoices:create",
            "invoices:print",
            "payments:view",
            "payments:manage_payments",
        },
    ),
    "restaurant_manager": (
        "Restaurant Manager",
        "Manages outlets, tables, menus, POS operations, KDS oversight, and F&B reports.",
        {
            "restaurant:view",
            "restaurant:create",
            "restaurant:edit",
            "tables:view",
            "tables:create",
            "tables:edit",
            "table_reservations:view",
            "table_reservations:create",
            "table_reservations:edit",
            "table_reservations:cancel",
            "menu:view",
            "menu:create",
            "menu:edit",
            "menu:delete",
            "pos:view",
            "pos:create",
            "pos:edit",
            "pos:cancel",
            "pos:approve",
            "pos:print",
            "kds:view",
            "kds:edit",
            "billing:create",
            "invoices:view",
            "invoices:create",
            "invoices:print",
            "payments:view",
            "payments:manage_payments",
            "payments:approve",
            "inventory:view",
            "reports:view_reports",
            "reports:export",
        },
    ),
    "cashier": (
        "Cashier",
        "Handles billing, invoice printing, payment collection, and cash register shifts.",
        {
            "pos:view",
            "pos:print",
            "folios:view",
            "billing:create",
            "invoices:view",
            "invoices:create",
            "invoices:print",
            "payments:view",
            "payments:manage_payments",
        },
    ),
    "waiter": (
        "Waiter / Service Staff",
        "Takes Dine-In, Takeaway, and Room Service orders and manages assigned tables.",
        {
            "tables:view",
            "tables:edit",
            "table_reservations:view",
            "table_reservations:create",
            "menu:view",
            "pos:view",
            "pos:create",
            "pos:edit",
            "pos:print",
            "kds:view",
        },
    ),
    "kitchen_staff": (
        "Kitchen Staff",
        "Operates Kitchen Display System without access to billing or financial metrics.",
        {
            "kds:view",
            "kds:edit",
            "menu:view",
        },
    ),
    "housekeeping_staff": (
        "Housekeeping Staff",
        "Updates room cleaning progress and submits maintenance issues.",
        {
            "rooms:view",
            "housekeeping:view",
            "housekeeping:edit",
            "maintenance:view",
            "maintenance:create",
        },
    ),
    "inventory_manager": (
        "Inventory Manager",
        "Manages stock levels, recipes, suppliers, purchase orders, GRNs, and wastage.",
        {
            "menu:view",
            "inventory:view",
            "inventory:create",
            "inventory:edit",
            "suppliers:view",
            "suppliers:create",
            "suppliers:edit",
            "purchases:view",
            "purchases:create",
            "purchases:approve",
            "reports:view_reports",
            "reports:export",
        },
    ),
    "accountant": (
        "Accountant",
        "Manages GST configuration, invoices, payments, refunds, expenses, and financial reports.",
        {
            "audit_logs:view",
            "audit_logs:export",
            "folios:view",
            "invoices:view",
            "invoices:create",
            "invoices:cancel",
            "invoices:print",
            "invoices:export",
            "payments:view",
            "payments:manage_payments",
            "payments:approve",
            "taxes:view",
            "taxes:create",
            "taxes:edit",
            "expenses:view",
            "expenses:create",
            "expenses:edit",
            "expenses:approve",
            "purchases:view",
            "suppliers:view",
            "reports:view_reports",
            "reports:export",
        },
    ),
}


@dataclass
class CurrentUserContext:
    """Authenticated user identity and effective RBAC permissions."""

    user: User
    role_slugs: Set[str]
    permissions: Set[str]

    def has_permission(self, permission_code: str) -> bool:
        if self.user.is_super_admin:
            return True
        return permission_code in self.permissions


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> CurrentUserContext:
    """Validate Bearer JWT and resolve active user + granted permissions."""
    if credentials is None or not credentials.credentials:
        raise AuthenticationError("Missing authentication credentials.", code="MISSING_TOKEN")

    payload = decode_access_token(credentials.credentials)
    try:
        user_id = int(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise AuthenticationError("Malformed token subject.", code="INVALID_TOKEN") from exc

    stmt = (
        select(User)
        .options(
            selectinload(User.user_roles)
            .selectinload(UserRole.role)
            .selectinload(Role.role_permissions)
            .selectinload(RolePermission.permission)
        )
        .where(User.id == user_id, User.deleted_at.is_(None))
    )
    user = (await db.execute(stmt)).scalar_one_or_none()
    if user is None or not user.is_active:
        raise AuthenticationError("Account is inactive or unavailable.", code="INACTIVE_ACCOUNT")

    if payload.get("ver") != user.token_version:
        raise AuthenticationError(
            "Session invalidated. Please sign in again.", code="SESSION_REVOKED"
        )

    role_slugs: Set[str] = set()
    perms: Set[str] = set()
    for ur in user.user_roles:
        if ur.role and ur.role.is_active:
            role_slugs.add(ur.role.slug)
            for rp in ur.role.role_permissions:
                if rp.permission:
                    perms.add(rp.permission.code)

    if user.is_super_admin:
        perms.update(ALL_PERMISSION_CODES)

    return CurrentUserContext(user=user, role_slugs=role_slugs, permissions=perms)


def require_permission(permission_code: str) -> Callable[[CurrentUserContext], CurrentUserContext]:
    """Dependency factory enforcing backend RBAC for a specific permission code."""

    async def _dependency(
        ctx: CurrentUserContext = Depends(get_current_user),
    ) -> CurrentUserContext:
        if not ctx.has_permission(permission_code):
            raise PermissionDeniedError(
                message=f"Permission '{permission_code}' is required for this operation.",
                details={"required_permission": permission_code},
            )
        return ctx

    return _dependency
