# Hotel & Restaurant Management ERP — MySQL 8+ Database Schema

## 1. Global Database Standards

- **Engine & Charset:** `ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci`
- **Primary Keys:** `BIGINT UNSIGNED AUTO_INCREMENT` surrogate PK (`id`) on all transactional/master tables; public business identifiers (`booking_ref`, `invoice_number`, `order_number`, `ticket_number`, `po_number`) use unique indexed `VARCHAR` columns generated atomically via `document_sequences`.
- **Financial Precision:** `DECIMAL(12,2)` for monetary totals, rates, charges, taxes, discounts, and payments; `DECIMAL(14,4)` for unit ingredient costs and fractional recipes; `DECIMAL(6,4)` for tax percentages (e.g., `9.0000` for 9% CGST). **Never use `FLOAT` or `DOUBLE`.**
- **Quantities:** `DECIMAL(12,3)` for inventory stock quantities (kg, liters, grams, units).
- **Timestamps:** `DATETIME(6)` stored strictly in **UTC**. Application layer converts to `properties.timezone` (e.g., `Asia/Kolkata`) for UI display and fiscal/report date boundaries.
- **Soft Deletion:** `deleted_at DATETIME(6) NULL` on master/operational tables (`users`, `rooms`, `guests`, `menu_items`, `suppliers`, etc.). **Financial ledger tables** (`folio_transactions`, `invoices`, `payments`, `refunds`, `stock_movements`, `audit_logs`, `cash_register_transactions`) are **immutable** (never deleted; corrections use reversing/credit entries).
- **Concurrency & Locking:** Critical operations use explicit `START TRANSACTION`, `SELECT ... FOR UPDATE` on parent rows (`rooms`, `guest_folios`, `document_sequences`, `stock_balances`), and composite unique constraints (`room_night_allocations`, `idempotency_key`).

---

## 2. Entity-Relationship Diagrams (Mermaid)

### 2.1 Authentication, Multi-Tenancy & Audit

```mermaid
erDiagram
    organizations ||--o{ properties : owns
    properties ||--o{ branches : contains
    organizations ||--o{ users : employs
    users ||--o{ user_roles : assigned
    roles ||--o{ user_roles : grants
    roles ||--o{ role_permissions : includes
    permissions ||--o{ role_permissions : mapped_to
    users ||--o{ refresh_tokens : holds
    users ||--o{ audit_logs : triggers
```

### 2.2 Hotel PMS & Housekeeping

```mermaid
erDiagram
    properties ||--o{ room_types : defines
    room_types ||--o{ rooms : categorizes
    rooms ||--o{ room_amenities : has
    amenities ||--o{ room_amenities : linked_to
    rooms ||--o{ room_images : displays
    room_types ||--o{ rate_plans : priced_by
    rate_plans ||--o{ seasonal_rates : overrides

    guests ||--o{ guest_documents : provides
    guests ||--o{ reservations : primary_guest
    reservations ||--o{ reservation_rooms : reserves
    rooms ||--o{ reservation_rooms : assigned_to
    reservation_rooms ||--o{ room_night_allocations : locks_night
    reservations ||--o{ reservation_guests : accommodates
    guests ||--o{ reservation_guests : stays_in

    reservations ||--o| checkin_records : checked_in_via
    reservations ||--o| checkout_records : checked_out_via
    reservations ||--o| guest_folios : settles_via
    guest_folios ||--o{ folio_transactions : records
    reservations ||--o{ room_charges : incurs

    rooms ||--o{ housekeeping_tasks : cleaned_by
    housekeeping_tasks ||--o| room_inspections : verified_by
    rooms ||--o{ maintenance_requests : repaired_via
```

### 2.3 Restaurant, POS & Kitchen Display (KDS)

```mermaid
erDiagram
    branches ||--o{ restaurant_outlets : operates
    restaurant_outlets ||--o{ restaurant_areas : divides_into
    restaurant_areas ||--o{ restaurant_tables : places
    restaurant_outlets ||--o{ kitchen_stations : routes_to
    restaurant_tables ||--o{ table_reservations : booked_for
    restaurant_outlets ||--o{ table_waitlists : queues

    restaurant_outlets ||--o{ menu_categories : organizes
    menu_categories ||--o{ menu_items : contains
    menu_items ||--o{ menu_variants : has_sizes
    menu_items ||--o{ menu_item_addons : allows
    menu_addons ||--o{ menu_item_addons : attached_via

    restaurant_outlets ||--o{ orders : takes
    restaurant_tables ||--o{ orders : dine_in_for
    guest_folios ||--o{ orders : room_service_for
    orders ||--o{ order_items : includes
    order_items ||--o{ order_item_modifiers : customized_with
    orders ||--o{ order_status_history : tracks
    orders ||--o{ kitchen_tickets : generates
    kitchen_stations ||--o{ kitchen_tickets : receives
    kitchen_tickets ||--o{ kitchen_ticket_items : prepares
    kitchen_tickets ||--o{ kot_print_logs : prints
```

### 2.4 Finance, Billing & GST

```mermaid
erDiagram
    tax_categories ||--o{ tax_rates : defines
    guest_folios ||--o{ invoices : billed_as
    orders ||--o{ invoices : billed_as
    invoices ||--o{ invoice_items : itemizes
    invoices ||--o{ payment_allocations : settled_by
    payments ||--o{ payment_allocations : allocates
    payments ||--o{ refunds : refunded_via
    cash_registers ||--o{ cash_register_transactions : logs
    payments ||--o{ cash_register_transactions : recorded_in
    branches ||--o{ expenses : incurs
    branches ||--o{ discounts : offers
```

### 2.5 Inventory, Recipes & Procurement

```mermaid
erDiagram
    inventory_categories ||--o{ inventory_items : classifies
    inventory_items ||--o{ stock_balances : tracked_per_branch
    inventory_items ||--o{ inventory_batches : expiry_tracked
    inventory_items ||--o{ stock_movements : audited_by

    menu_items ||--o{ recipes : defined_by
    recipes ||--o{ recipe_items : consumes
    inventory_items ||--o{ recipe_items : ingredient_in

    suppliers ||--o{ purchase_orders : supplies
    purchase_orders ||--o{ purchase_order_items : orders
    purchase_orders ||--o{ goods_received_notes : fulfilled_by
    goods_received_notes ||--o{ goods_received_note_items : receives
    suppliers ||--o{ vendor_payments : paid_via
    branches ||--o{ stock_transfers : transfers
    stock_transfers ||--o{ stock_transfer_items : moves
    branches ||--o{ inventory_adjustments : adjusts
```

---

## 3. Domain 1: Authentication & Organization Tables (11 Tables)

### 3.1 `organizations`
Top-level tenant entity (hospitality group or standalone company).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT` (PK)
  - `code` `VARCHAR(32) NOT NULL`
  - `name` `VARCHAR(150) NOT NULL`
  - `legal_name` `VARCHAR(200) NOT NULL`
  - `tax_registration_no` `VARCHAR(32) NULL` (Corporate PAN/GSTIN if single)
  - `base_currency` `CHAR(3) NOT NULL DEFAULT 'INR'`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
  - `deleted_at` `DATETIME(6) NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** None
- **Unique Constraints:** `uq_organizations_code (code)`
- **Indexes:** `idx_organizations_active (is_active, deleted_at)`
- **Relationships:** 1:N `properties`, 1:N `users`, 1:N `roles`
- **Business Constraints:** `code` immutable after creation; soft-delete blocked if active properties exist.

### 3.2 `properties`
Individual hotel/resort property with its own GSTIN, state code, and timezone.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `organization_id` `BIGINT UNSIGNED NOT NULL`
  - `code` `VARCHAR(32) NOT NULL`
  - `name` `VARCHAR(150) NOT NULL`
  - `legal_entity_name` `VARCHAR(200) NOT NULL`
  - `gstin` `VARCHAR(15) NULL`
  - `state_code` `VARCHAR(5) NOT NULL` (GST Place of Supply state code, e.g., `'27'`)
  - `address_line1` `VARCHAR(255) NOT NULL`
  - `address_line2` `VARCHAR(255) NULL`
  - `city` `VARCHAR(100) NOT NULL`
  - `state` `VARCHAR(100) NOT NULL`
  - `country` `VARCHAR(100) NOT NULL DEFAULT 'India'`
  - `postal_code` `VARCHAR(20) NOT NULL`
  - `phone` `VARCHAR(30) NOT NULL`
  - `email` `VARCHAR(150) NOT NULL`
  - `timezone` `VARCHAR(64) NOT NULL DEFAULT 'Asia/Kolkata'`
  - `checkin_time` `TIME NOT NULL DEFAULT '14:00:00'`
  - `checkout_time` `TIME NOT NULL DEFAULT '11:00:00'`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
  - `deleted_at` `DATETIME(6) NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_properties_org (organization_id) REFERENCES organizations(id) ON DELETE RESTRICT`
- **Unique Constraints:** `uq_properties_org_code (organization_id, code)`
- **Indexes:** `idx_properties_org (organization_id, is_active)`
- **Relationships:** N:1 `organizations`, 1:N `branches`, 1:N `room_types`, 1:N `rooms`
- **Business Constraints:** `gstin` validated against 15-char India GSTIN format when provided; `state_code` required for GST tax split.

### 3.3 `branches`
Operational branch / wing / sub-location within a property (used for multi-branch scoping, stores, and outlets).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `code` `VARCHAR(32) NOT NULL`
  - `name` `VARCHAR(150) NOT NULL`
  - `is_main_branch` `TINYINT(1) NOT NULL DEFAULT 0`
  - `address` `VARCHAR(255) NULL`
  - `phone` `VARCHAR(30) NULL`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
  - `deleted_at` `DATETIME(6) NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_branches_property (property_id) REFERENCES properties(id) ON DELETE RESTRICT`
- **Unique Constraints:** `uq_branches_prop_code (property_id, code)`
- **Indexes:** `idx_branches_property (property_id, is_active)`
- **Relationships:** N:1 `properties`, 1:N `restaurant_outlets`, 1:N `stock_balances`
- **Business Constraints:** Every property must have at least one active branch.

### 3.4 `users`
Staff, operators, and administrators.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `organization_id` `BIGINT UNSIGNED NOT NULL`
  - `default_property_id` `BIGINT UNSIGNED NULL`
  - `default_branch_id` `BIGINT UNSIGNED NULL`
  - `employee_code` `VARCHAR(32) NULL`
  - `full_name` `VARCHAR(150) NOT NULL`
  - `email` `VARCHAR(150) NOT NULL`
  - `phone` `VARCHAR(30) NULL`
  - `password_hash` `VARCHAR(255) NOT NULL`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `is_super_admin` `TINYINT(1) NOT NULL DEFAULT 0`
  - `failed_login_attempts` `INT UNSIGNED NOT NULL DEFAULT 0`
  - `locked_until` `DATETIME(6) NULL`
  - `last_login_at` `DATETIME(6) NULL`
  - `password_changed_at` `DATETIME(6) NULL`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
  - `deleted_at` `DATETIME(6) NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_users_org (organization_id) REFERENCES organizations(id)`, `fk_users_prop (default_property_id) REFERENCES properties(id) ON DELETE SET NULL`, `fk_users_branch (default_branch_id) REFERENCES branches(id) ON DELETE SET NULL`
- **Unique Constraints:** `uq_users_email (email)`, `uq_users_org_emp (organization_id, employee_code)`
- **Indexes:** `idx_users_org_active (organization_id, is_active, deleted_at)`
- **Relationships:** N:1 `organizations`, M:N `roles` via `user_roles`, 1:N `refresh_tokens`, 1:N `audit_logs`
- **Business Constraints:** Account locks for `ACCOUNT_LOCKOUT_MINUTES` when `failed_login_attempts >= MAX_FAILED_LOGIN_ATTEMPTS`; `password_hash` never returned in API responses.

### 3.5 `roles`
Configurable RBAC roles (seeded with the 11 required roles + custom roles).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `organization_id` `BIGINT UNSIGNED NOT NULL`
  - `slug` `VARCHAR(64) NOT NULL`
  - `name` `VARCHAR(100) NOT NULL`
  - `description` `VARCHAR(255) NULL`
  - `is_system` `TINYINT(1) NOT NULL DEFAULT 0`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_roles_org (organization_id) REFERENCES organizations(id) ON DELETE CASCADE`
- **Unique Constraints:** `uq_roles_org_slug (organization_id, slug)`
- **Indexes:** `idx_roles_org (organization_id)`
- **Relationships:** M:N `permissions` via `role_permissions`, M:N `users` via `user_roles`
- **Business Constraints:** `is_system = 1` roles cannot be deleted or have `slug` renamed.

### 3.6 `permissions`
Global catalog of granular module/action permissions.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `code` `VARCHAR(100) NOT NULL` (e.g., `'reservations:create'`, `'payments:manage_payments'`)
  - `module` `VARCHAR(50) NOT NULL`
  - `action` `VARCHAR(50) NOT NULL`
  - `description` `VARCHAR(255) NOT NULL`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** None
- **Unique Constraints:** `uq_permissions_code (code)`, `uq_permissions_mod_act (module, action)`
- **Indexes:** `idx_permissions_module (module)`
- **Relationships:** M:N `roles` via `role_permissions`
- **Business Constraints:** Seeded and owned by system migrations/seeders.

### 3.7 `role_permissions`
Join table mapping roles to allowed permissions.
- **Columns:**
  - `role_id` `BIGINT UNSIGNED NOT NULL`
  - `permission_id` `BIGINT UNSIGNED NOT NULL`
  - `granted_at` `DATETIME(6) NOT NULL`
  - `granted_by` `BIGINT UNSIGNED NULL`
- **Primary Key:** `PK (role_id, permission_id)`
- **Foreign Keys:** `fk_rp_role (role_id) REFERENCES roles(id) ON DELETE CASCADE`, `fk_rp_perm (permission_id) REFERENCES permissions(id) ON DELETE CASCADE`, `fk_rp_granted_by (granted_by) REFERENCES users(id) ON DELETE SET NULL`
- **Unique Constraints:** Covered by PK
- **Indexes:** `idx_rp_perm (permission_id)`
- **Relationships:** Connects `roles` and `permissions`
- **Business Constraints:** Changes to `role_permissions` trigger an `audit_logs` entry and invalidate cached user permission sets in Redis.

### 3.8 `user_roles`
Assigns roles to users, optionally scoped to a specific property/branch.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `user_id` `BIGINT UNSIGNED NOT NULL`
  - `role_id` `BIGINT UNSIGNED NOT NULL`
  - `property_id` `BIGINT UNSIGNED NULL`
  - `branch_id` `BIGINT UNSIGNED NULL`
  - `assigned_at` `DATETIME(6) NOT NULL`
  - `assigned_by` `BIGINT UNSIGNED NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_ur_user (user_id) REFERENCES users(id) ON DELETE CASCADE`, `fk_ur_role (role_id) REFERENCES roles(id) ON DELETE CASCADE`, `fk_ur_prop (property_id) REFERENCES properties(id) ON DELETE CASCADE`, `fk_ur_branch (branch_id) REFERENCES branches(id) ON DELETE CASCADE`, `fk_ur_assigned_by (assigned_by) REFERENCES users(id) ON DELETE SET NULL`
- **Unique Constraints:** `uq_user_role_scope (user_id, role_id, property_id, branch_id)`
- **Indexes:** `idx_ur_user (user_id)`, `idx_ur_role (role_id)`
- **Relationships:** Connects `users`, `roles`, `properties`, `branches`
- **Business Constraints:** `NULL` `property_id` means organization-wide access for that role (restricted to admin roles).

### 3.9 `refresh_tokens`
Tracks rotating refresh tokens and token families for theft detection.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `user_id` `BIGINT UNSIGNED NOT NULL`
  - `token_family_id` `CHAR(36) NOT NULL`
  - `token_hash` `CHAR(64) NOT NULL` (SHA-256 of opaque refresh token)
  - `ip_address` `VARCHAR(45) NULL`
  - `user_agent` `VARCHAR(512) NULL`
  - `expires_at` `DATETIME(6) NOT NULL`
  - `revoked_at` `DATETIME(6) NULL`
  - `replaced_by_token_id` `BIGINT UNSIGNED NULL`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_rt_user (user_id) REFERENCES users(id) ON DELETE CASCADE`, `fk_rt_replaced (replaced_by_token_id) REFERENCES refresh_tokens(id) ON DELETE SET NULL`
- **Unique Constraints:** `uq_rt_token_hash (token_hash)`
- **Indexes:** `idx_rt_user_family (user_id, token_family_id)`, `idx_rt_expires (expires_at)`
- **Relationships:** N:1 `users`
- **Business Constraints:** Presenting an already-revoked token automatically revokes every active token sharing `token_family_id`.

### 3.10 `login_attempts` (Supporting Security Table)
Records login success/failure telemetry for rate-limiting and security investigations.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `email` `VARCHAR(150) NOT NULL`
  - `user_id` `BIGINT UNSIGNED NULL`
  - `ip_address` `VARCHAR(45) NOT NULL`
  - `succeeded` `TINYINT(1) NOT NULL`
  - `failure_reason` `VARCHAR(100) NULL`
  - `attempted_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_la_user (user_id) REFERENCES users(id) ON DELETE SET NULL`
- **Unique Constraints:** None
- **Indexes:** `idx_la_email_time (email, attempted_at)`, `idx_la_ip_time (ip_address, attempted_at)`
- **Relationships:** N:1 `users`
- **Business Constraints:** Append-only security log.

### 3.11 `audit_logs`
Immutable audit trail of sensitive business & administrative actions.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `organization_id` `BIGINT UNSIGNED NOT NULL`
  - `property_id` `BIGINT UNSIGNED NULL`
  - `user_id` `BIGINT UNSIGNED NULL`
  - `action` `VARCHAR(100) NOT NULL` (e.g., `'CHECKOUT_OVERRIDE'`, `'ORDER_ITEM_CANCEL'`, `'ROLE_PERM_UPDATE'`)
  - `entity_type` `VARCHAR(80) NOT NULL`
  - `entity_id` `VARCHAR(64) NOT NULL`
  - `before_state` `JSON NULL`
  - `after_state` `JSON NULL`
  - `reason` `VARCHAR(500) NULL`
  - `ip_address` `VARCHAR(45) NULL`
  - `request_id` `VARCHAR(64) NULL`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_audit_org (organization_id) REFERENCES organizations(id)`, `fk_audit_prop (property_id) REFERENCES properties(id) ON DELETE SET NULL`, `fk_audit_user (user_id) REFERENCES users(id) ON DELETE SET NULL`
- **Unique Constraints:** None
- **Indexes:** `idx_audit_entity (entity_type, entity_id)`, `idx_audit_org_time (organization_id, created_at)`, `idx_audit_user (user_id, created_at)`
- **Relationships:** N:1 `organizations`, `properties`, `users`
- **Business Constraints:** Strictly append-only; no UPDATE/DELETE operations permitted by application layer.

---

## 4. Domain 2: Hotel PMS Tables (18 Tables)

### 4.1 `room_types`
Room categories (Single, Double, Twin, Deluxe, Premium, Executive, Family, Suite, Presidential Suite).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `code` `VARCHAR(32) NOT NULL`
  - `name` `VARCHAR(100) NOT NULL`
  - `category` `ENUM('SINGLE','DOUBLE','TWIN','DELUXE','PREMIUM','EXECUTIVE','FAMILY','SUITE','PRESIDENTIAL_SUITE') NOT NULL`
  - `base_occupancy_adults` `TINYINT UNSIGNED NOT NULL DEFAULT 2`
  - `max_occupancy_adults` `TINYINT UNSIGNED NOT NULL DEFAULT 2`
  - `max_occupancy_children` `TINYINT UNSIGNED NOT NULL DEFAULT 1`
  - `max_total_occupancy` `TINYINT UNSIGNED NOT NULL DEFAULT 3`
  - `bed_configuration` `VARCHAR(120) NOT NULL`
  - `base_price` `DECIMAL(12,2) NOT NULL`
  - `extra_adult_charge` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `extra_child_charge` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `tax_category_id` `BIGINT UNSIGNED NOT NULL`
  - `description` `TEXT NULL`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
  - `deleted_at` `DATETIME(6) NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_rt_prop (property_id) REFERENCES properties(id)`, `fk_rt_taxcat (tax_category_id) REFERENCES tax_categories(id)`
- **Unique Constraints:** `uq_room_types_prop_code (property_id, code)`
- **Indexes:** `idx_room_types_prop_cat (property_id, category, is_active)`
- **Relationships:** N:1 `properties`, `tax_categories`; 1:N `rooms`, `rate_plans`
- **Business Constraints:** `base_price >= 0`; `max_total_occupancy >= base_occupancy_adults`.

### 4.2 `rooms`
Physical room inventory per property/branch.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `branch_id` `BIGINT UNSIGNED NOT NULL`
  - `room_type_id` `BIGINT UNSIGNED NOT NULL`
  - `room_number` `VARCHAR(20) NOT NULL`
  - `floor` `VARCHAR(20) NOT NULL`
  - `wing` `VARCHAR(50) NULL`
  - `bed_configuration` `VARCHAR(120) NULL` (Overrides `room_types.bed_configuration` if distinct)
  - `status` `ENUM('AVAILABLE','RESERVED','OCCUPIED','DIRTY','CLEANING_IN_PROGRESS','INSPECTED','OUT_OF_SERVICE','UNDER_MAINTENANCE') NOT NULL DEFAULT 'AVAILABLE'`
  - `housekeeping_status` `ENUM('CLEAN','DIRTY','INSPECTED','IN_PROGRESS') NOT NULL DEFAULT 'CLEAN'`
  - `base_price_override` `DECIMAL(12,2) NULL`
  - `description` `TEXT NULL`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
  - `deleted_at` `DATETIME(6) NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_rooms_prop (property_id) REFERENCES properties(id)`, `fk_rooms_branch (branch_id) REFERENCES branches(id)`, `fk_rooms_type (room_type_id) REFERENCES room_types(id)`
- **Unique Constraints:** `uq_rooms_prop_num (property_id, room_number)`
- **Indexes:** `idx_rooms_filter (property_id, status, floor, room_type_id)`, `idx_rooms_hk (property_id, housekeeping_status)`
- **Relationships:** N:1 `room_types`, `branches`; 1:N `room_amenities`, `room_images`, `room_night_allocations`, `housekeeping_tasks`
- **Business Constraints:** Rooms in `OUT_OF_SERVICE` or `UNDER_MAINTENANCE` cannot be checked into or allocated for overlapping maintenance dates.

### 4.3 `amenities` (Supporting Master Table)
Catalog of room amenities (Wi-Fi, Jacuzzi, Sea View, Minibar, Safe).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `organization_id` `BIGINT UNSIGNED NOT NULL`
  - `name` `VARCHAR(100) NOT NULL`
  - `icon` `VARCHAR(64) NULL`
  - `category` `VARCHAR(64) NULL`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_amenities_org (organization_id) REFERENCES organizations(id)`
- **Unique Constraints:** `uq_amenities_org_name (organization_id, name)`
- **Indexes:** `idx_amenities_org (organization_id)`
- **Relationships:** 1:N `room_amenities`
- **Business Constraints:** Standardized names across organization.

### 4.4 `room_amenities`
Join table linking rooms to amenities.
- **Columns:**
  - `room_id` `BIGINT UNSIGNED NOT NULL`
  - `amenity_id` `BIGINT UNSIGNED NOT NULL`
  - `notes` `VARCHAR(255) NULL`
- **Primary Key:** `PK (room_id, amenity_id)`
- **Foreign Keys:** `fk_ra_room (room_id) REFERENCES rooms(id) ON DELETE CASCADE`, `fk_ra_amenity (amenity_id) REFERENCES amenities(id) ON DELETE RESTRICT`
- **Unique Constraints:** Covered by PK
- **Indexes:** `idx_ra_amenity (amenity_id)`
- **Relationships:** M:N `rooms` <-> `amenities`
- **Business Constraints:** Cascade removal only when room link removed.

### 4.5 `room_images` (Supporting Table)
Links rooms or room types to stored image files.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `room_id` `BIGINT UNSIGNED NULL`
  - `room_type_id` `BIGINT UNSIGNED NULL`
  - `file_id` `BIGINT UNSIGNED NOT NULL`
  - `sort_order` `INT UNSIGNED NOT NULL DEFAULT 0`
  - `is_primary` `TINYINT(1) NOT NULL DEFAULT 0`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_ri_room (room_id) REFERENCES rooms(id) ON DELETE CASCADE`, `fk_ri_rt (room_type_id) REFERENCES room_types(id) ON DELETE CASCADE`, `fk_ri_file (file_id) REFERENCES files(id) ON DELETE CASCADE`
- **Unique Constraints:** None
- **Indexes:** `idx_ri_room (room_id, sort_order)`, `idx_ri_rt (room_type_id, sort_order)`
- **Relationships:** N:1 `rooms`, `room_types`, `files`
- **Business Constraints:** At least one of `room_id` or `room_type_id` must be non-null (enforced via `CHECK`).

### 4.6 `guests`
Master guest directory across stays (supports individual, corporate, and loyalty guests).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `organization_id` `BIGINT UNSIGNED NOT NULL`
  - `guest_code` `VARCHAR(32) NOT NULL`
  - `full_name` `VARCHAR(150) NOT NULL`
  - `mobile_number` `VARCHAR(30) NOT NULL`
  - `email` `VARCHAR(150) NULL`
  - `address` `VARCHAR(255) NULL`
  - `city` `VARCHAR(100) NULL`
  - `state` `VARCHAR(100) NULL`
  - `country` `VARCHAR(100) NULL`
  - `nationality` `VARCHAR(100) NULL`
  - `gstin` `VARCHAR(15) NULL` (For B2B GST invoicing)
  - `company_name` `VARCHAR(150) NULL`
  - `emergency_contact_name` `VARCHAR(150) NULL`
  - `emergency_contact_phone` `VARCHAR(30) NULL`
  - `preferences` `JSON NULL` (Room floor, pillow, dietary notes)
  - `is_vip` `TINYINT(1) NOT NULL DEFAULT 0`
  - `is_blacklisted` `TINYINT(1) NOT NULL DEFAULT 0`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
  - `deleted_at` `DATETIME(6) NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_guests_org (organization_id) REFERENCES organizations(id)`
- **Unique Constraints:** `uq_guests_org_code (organization_id, guest_code)`
- **Indexes:** `idx_guests_mobile (organization_id, mobile_number)`, `idx_guests_email (organization_id, email)`, `idx_guests_name (organization_id, full_name)`
- **Relationships:** 1:N `guest_documents`, 1:N `reservations`, M:N `reservations` via `reservation_guests`
- **Business Constraints:** Blacklisted guests require manager override permission to check in.

### 4.7 `guest_documents`
Sensitive guest identity proofs stored encrypted/masked with restricted RBAC access.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `guest_id` `BIGINT UNSIGNED NOT NULL`
  - `id_proof_type` `ENUM('PASSPORT','AADHAAR','DRIVING_LICENSE','VOTER_ID','PAN','NATIONAL_ID','OTHER') NOT NULL`
  - `id_proof_number_encrypted` `VARBINARY(512) NOT NULL` (Fernet/AES encrypted)
  - `id_proof_last4` `VARCHAR(8) NOT NULL` (Masked display value)
  - `issuing_country` `VARCHAR(100) NULL`
  - `expiry_date` `DATE NULL`
  - `front_file_id` `BIGINT UNSIGNED NULL`
  - `back_file_id` `BIGINT UNSIGNED NULL`
  - `verified_by` `BIGINT UNSIGNED NULL`
  - `verified_at` `DATETIME(6) NULL`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
  - `deleted_at` `DATETIME(6) NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_gd_guest (guest_id) REFERENCES guests(id) ON DELETE CASCADE`, `fk_gd_front (front_file_id) REFERENCES files(id) ON DELETE SET NULL`, `fk_gd_back (back_file_id) REFERENCES files(id) ON DELETE SET NULL`, `fk_gd_verified_by (verified_by) REFERENCES users(id) ON DELETE SET NULL`
- **Unique Constraints:** None
- **Indexes:** `idx_gd_guest (guest_id)`
- **Relationships:** N:1 `guests`, `files`
- **Business Constraints:** Full `id_proof_number` only decrypted for users holding `guest_documents:view_sensitive` and every decryption is logged in `audit_logs`.

### 4.8 `rate_plans`
Pricing plans (e.g., EP Room Only, CP Bed & Breakfast, MAP Half Board, Corporate Rate).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `room_type_id` `BIGINT UNSIGNED NOT NULL`
  - `code` `VARCHAR(32) NOT NULL`
  - `name` `VARCHAR(120) NOT NULL`
  - `meal_plan` `ENUM('EP','CP','MAP','AP') NOT NULL DEFAULT 'EP'`
  - `base_nightly_rate` `DECIMAL(12,2) NOT NULL`
  - `is_tax_inclusive` `TINYINT(1) NOT NULL DEFAULT 0`
  - `cancellation_policy_json` `JSON NULL` (Free cancel hours, penalty % or nights)
  - `early_checkin_hourly_fee` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `late_checkout_hourly_fee` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `is_corporate` `TINYINT(1) NOT NULL DEFAULT 0`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
  - `deleted_at` `DATETIME(6) NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_rp_prop (property_id) REFERENCES properties(id)`, `fk_rp_rt (room_type_id) REFERENCES room_types(id)`
- **Unique Constraints:** `uq_rate_plans_code (property_id, code)`
- **Indexes:** `idx_rate_plans_rt (room_type_id, is_active)`
- **Relationships:** N:1 `room_types`; 1:N `seasonal_rates`, `reservation_rooms`
- **Business Constraints:** `base_nightly_rate >= 0`.

### 4.9 `seasonal_rates`
Date-wise and seasonal dynamic price overrides.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `room_type_id` `BIGINT UNSIGNED NOT NULL`
  - `rate_plan_id` `BIGINT UNSIGNED NULL`
  - `name` `VARCHAR(120) NOT NULL` (e.g., `'Peak Winter'`, `'Diwali Weekend'`)
  - `start_date` `DATE NOT NULL`
  - `end_date` `DATE NOT NULL`
  - `day_of_week_mask` `TINYINT UNSIGNED NOT NULL DEFAULT 127` (Bitmask Sun..Sat)
  - `override_price` `DECIMAL(12,2) NULL`
  - `adjustment_type` `ENUM('FIXED_PRICE','PERCENT_MARKUP','PERCENT_DISCOUNT') NOT NULL DEFAULT 'FIXED_PRICE'`
  - `adjustment_value` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `priority` `INT NOT NULL DEFAULT 10`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_sr_prop (property_id) REFERENCES properties(id)`, `fk_sr_rt (room_type_id) REFERENCES room_types(id)`, `fk_sr_rp (rate_plan_id) REFERENCES rate_plans(id) ON DELETE CASCADE`
- **Unique Constraints:** None
- **Indexes:** `idx_sr_lookup (property_id, room_type_id, start_date, end_date, is_active)`
- **Relationships:** N:1 `room_types`, `rate_plans`
- **Business Constraints:** `CHECK (end_date >= start_date)`; highest `priority` active rule wins for a given stay date.

### 4.10 `reservations`
Booking header supporting single/multiple-room, walk-in, group, corporate, and online bookings.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `branch_id` `BIGINT UNSIGNED NOT NULL`
  - `booking_ref` `VARCHAR(32) NOT NULL`
  - `primary_guest_id` `BIGINT UNSIGNED NOT NULL`
  - `booking_type` `ENUM('ADVANCE','WALK_IN','TELEPHONE','ONLINE','GROUP','CORPORATE') NOT NULL`
  - `booking_source` `ENUM('DIRECT','WEBSITE','WALK_IN','PHONE','CORPORATE','OTA_BOOKING','OTA_EXPEDIA','OTA_MMT','OTHER') NOT NULL DEFAULT 'DIRECT'`
  - `status` `ENUM('PENDING','CONFIRMED','CHECKED_IN','CHECKED_OUT','CANCELLED','NO_SHOW') NOT NULL DEFAULT 'CONFIRMED'`
  - `check_in_date` `DATE NOT NULL`
  - `check_out_date` `DATE NOT NULL`
  - `total_adults` `INT UNSIGNED NOT NULL DEFAULT 1`
  - `total_children` `INT UNSIGNED NOT NULL DEFAULT 0`
  - `estimated_subtotal` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `discount_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `estimated_tax` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `estimated_total` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `advance_paid` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `discount_id` `BIGINT UNSIGNED NULL`
  - `special_requests` `TEXT NULL`
  - `cancellation_reason` `VARCHAR(500) NULL`
  - `cancelled_at` `DATETIME(6) NULL`
  - `cancelled_by` `BIGINT UNSIGNED NULL`
  - `idempotency_key` `VARCHAR(64) NULL`
  - `created_by` `BIGINT UNSIGNED NOT NULL`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_res_prop (property_id) REFERENCES properties(id)`, `fk_res_branch (branch_id) REFERENCES branches(id)`, `fk_res_guest (primary_guest_id) REFERENCES guests(id)`, `fk_res_disc (discount_id) REFERENCES discounts(id) ON DELETE SET NULL`, `fk_res_created_by (created_by) REFERENCES users(id)`, `fk_res_cancelled_by (cancelled_by) REFERENCES users(id) ON DELETE SET NULL`
- **Unique Constraints:** `uq_res_ref (property_id, booking_ref)`, `uq_res_idem (property_id, idempotency_key)`
- **Indexes:** `idx_res_dates (property_id, status, check_in_date, check_out_date)`, `idx_res_guest (primary_guest_id)`
- **Relationships:** N:1 `guests`, `properties`; 1:N `reservation_rooms`, `reservation_guests`, `room_charges`; 1:1 `guest_folios`, `checkin_records`, `checkout_records`
- **Business Constraints:** `CHECK (check_out_date > check_in_date)`; `total_adults >= 1`.

### 4.11 `reservation_rooms`
Individual rooms booked within a reservation (supports multi-room group bookings).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `reservation_id` `BIGINT UNSIGNED NOT NULL`
  - `room_type_id` `BIGINT UNSIGNED NOT NULL`
  - `room_id` `BIGINT UNSIGNED NULL` (Assigned room; required by check-in)
  - `rate_plan_id` `BIGINT UNSIGNED NOT NULL`
  - `check_in_date` `DATE NOT NULL`
  - `check_out_date` `DATE NOT NULL`
  - `adults` `TINYINT UNSIGNED NOT NULL DEFAULT 1`
  - `children` `TINYINT UNSIGNED NOT NULL DEFAULT 0`
  - `nightly_rate` `DECIMAL(12,2) NOT NULL`
  - `extra_person_charge` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `discount_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `status` `ENUM('RESERVED','CHECKED_IN','CHECKED_OUT','CANCELLED','NO_SHOW') NOT NULL DEFAULT 'RESERVED'`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_rr_res (reservation_id) REFERENCES reservations(id) ON DELETE CASCADE`, `fk_rr_rt (room_type_id) REFERENCES room_types(id)`, `fk_rr_room (room_id) REFERENCES rooms(id) ON DELETE RESTRICT`, `fk_rr_rp (rate_plan_id) REFERENCES rate_plans(id)`
- **Unique Constraints:** None
- **Indexes:** `idx_rr_res (reservation_id)`, `idx_rr_room_dates (room_id, status, check_in_date, check_out_date)`
- **Relationships:** N:1 `reservations`, `room_types`, `rooms`, `rate_plans`; 1:N `room_night_allocations`
- **Business Constraints:** `CHECK (check_out_date > check_in_date)`.

### 4.12 `room_night_allocations` (Concurrency Anti-Overlap Lock Table)
Materializes each night (`[check_in_date, check_out_date)`) an active room is held so MySQL InnoDB enforces zero overlapping reservations at the storage engine level.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `room_id` `BIGINT UNSIGNED NOT NULL`
  - `reservation_room_id` `BIGINT UNSIGNED NOT NULL`
  - `stay_date` `DATE NOT NULL`
  - `nightly_price` `DECIMAL(12,2) NOT NULL`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_rna_prop (property_id) REFERENCES properties(id)`, `fk_rna_room (room_id) REFERENCES rooms(id)`, `fk_rna_rr (reservation_room_id) REFERENCES reservation_rooms(id) ON DELETE CASCADE`
- **Unique Constraints:** `uq_rna_room_date (room_id, stay_date)`
- **Indexes:** `idx_rna_prop_date (property_id, stay_date)`, `idx_rna_rr (reservation_room_id)`
- **Relationships:** N:1 `rooms`, `reservation_rooms`
- **Business Constraints:** Rows are deleted atomically inside the cancellation/modification transaction when nights are released. Simultaneous bookings for the same `room_id` and `stay_date` immediately collide on `uq_rna_room_date` inside the transaction.

### 4.13 `reservation_guests`
Links multiple guests to a reservation (supports primary and accompanying guests).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `reservation_id` `BIGINT UNSIGNED NOT NULL`
  - `reservation_room_id` `BIGINT UNSIGNED NULL`
  - `guest_id` `BIGINT UNSIGNED NOT NULL`
  - `is_primary` `TINYINT(1) NOT NULL DEFAULT 0`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_rg_res (reservation_id) REFERENCES reservations(id) ON DELETE CASCADE`, `fk_rg_rr (reservation_room_id) REFERENCES reservation_rooms(id) ON DELETE SET NULL`, `fk_rg_guest (guest_id) REFERENCES guests(id)`
- **Unique Constraints:** `uq_rg_res_guest (reservation_id, guest_id)`
- **Indexes:** `idx_rg_guest (guest_id)`
- **Relationships:** M:N `reservations` <-> `guests`
- **Business Constraints:** Every reservation must have at least one `is_primary = 1` record.

### 4.14 `checkin_records`
Front desk check-in execution audit record.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `reservation_id` `BIGINT UNSIGNED NOT NULL`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `checked_in_at` `DATETIME(6) NOT NULL`
  - `checked_in_by` `BIGINT UNSIGNED NOT NULL`
  - `id_verified` `TINYINT(1) NOT NULL DEFAULT 0`
  - `security_deposit_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `early_checkin_fee` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `key_cards_issued` `TINYINT UNSIGNED NOT NULL DEFAULT 1`
  - `slip_number` `VARCHAR(32) NOT NULL`
  - `notes` `VARCHAR(500) NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_ci_res (reservation_id) REFERENCES reservations(id)`, `fk_ci_prop (property_id) REFERENCES properties(id)`, `fk_ci_user (checked_in_by) REFERENCES users(id)`
- **Unique Constraints:** `uq_ci_res (reservation_id)`, `uq_ci_slip (property_id, slip_number)`
- **Indexes:** `idx_ci_prop_time (property_id, checked_in_at)`
- **Relationships:** 1:1 `reservations`
- **Business Constraints:** `id_verified = 1` required unless explicit manager note; sets assigned `rooms.status = 'OCCUPIED'`.

### 4.15 `checkout_records`
Front desk check-out execution record including settlement exception approvals.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `reservation_id` `BIGINT UNSIGNED NOT NULL`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `guest_folio_id` `BIGINT UNSIGNED NOT NULL`
  - `checked_out_at` `DATETIME(6) NOT NULL`
  - `checked_out_by` `BIGINT UNSIGNED NOT NULL`
  - `late_checkout_fee` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `outstanding_balance_at_checkout` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `credit_exception_approved` `TINYINT(1) NOT NULL DEFAULT 0`
  - `credit_approved_by` `BIGINT UNSIGNED NULL`
  - `credit_approval_reason` `VARCHAR(500) NULL`
  - `final_invoice_id` `BIGINT UNSIGNED NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_co_res (reservation_id) REFERENCES reservations(id)`, `fk_co_prop (property_id) REFERENCES properties(id)`, `fk_co_folio (guest_folio_id) REFERENCES guest_folios(id)`, `fk_co_user (checked_out_by) REFERENCES users(id)`, `fk_co_approver (credit_approved_by) REFERENCES users(id) ON DELETE SET NULL`, `fk_co_invoice (final_invoice_id) REFERENCES invoices(id) ON DELETE SET NULL`
- **Unique Constraints:** `uq_co_res (reservation_id)`
- **Indexes:** `idx_co_prop_time (property_id, checked_out_at)`
- **Relationships:** 1:1 `reservations`, N:1 `guest_folios`, `invoices`
- **Business Constraints:** Checkout is **blocked** if `outstanding_balance_at_checkout > 0.00` unless `credit_exception_approved = 1` AND `credit_approved_by` holds `checkout:override_balance`. Marks room `DIRTY` and spawns a `housekeeping_tasks` row.

### 4.16 `guest_folios`
Consolidated financial folio for a hotel stay.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `reservation_id` `BIGINT UNSIGNED NOT NULL`
  - `guest_id` `BIGINT UNSIGNED NOT NULL`
  - `folio_number` `VARCHAR(32) NOT NULL`
  - `status` `ENUM('OPEN','SETTLED','CLOSED_WITH_CREDIT') NOT NULL DEFAULT 'OPEN'`
  - `total_charges` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `total_taxes` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `total_discounts` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `total_payments` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `balance_due` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `opened_at` `DATETIME(6) NOT NULL`
  - `closed_at` `DATETIME(6) NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_gf_prop (property_id) REFERENCES properties(id)`, `fk_gf_res (reservation_id) REFERENCES reservations(id)`, `fk_gf_guest (guest_id) REFERENCES guests(id)`
- **Unique Constraints:** `uq_gf_res (reservation_id)`, `uq_gf_number (property_id, folio_number)`
- **Indexes:** `idx_gf_prop_status (property_id, status)`, `idx_gf_guest (guest_id)`
- **Relationships:** 1:1 `reservations`; 1:N `folio_transactions`, `orders` (room service), `invoices`
- **Business Constraints:** Summary totals are always recomputed inside the same DB transaction whenever a `folio_transactions` or `payments` row is posted (`SELECT ... FOR UPDATE` on `guest_folios`).

### 4.17 `room_charges`
Structured hotel ancillary & nightly charges posted to a stay (room tariff, extra person, laundry, minibar, transport, early/late fees).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `reservation_id` `BIGINT UNSIGNED NOT NULL`
  - `reservation_room_id` `BIGINT UNSIGNED NULL`
  - `charge_type` `ENUM('ROOM_TARIFF','EXTRA_PERSON','LAUNDRY','TRANSPORT','MINIBAR','EARLY_CHECKIN','LATE_CHECKOUT','DAMAGE','MISC') NOT NULL`
  - `charge_date` `DATE NOT NULL`
  - `description` `VARCHAR(255) NOT NULL`
  - `quantity` `DECIMAL(10,2) NOT NULL DEFAULT 1.00`
  - `unit_price` `DECIMAL(12,2) NOT NULL`
  - `tax_category_id` `BIGINT UNSIGNED NOT NULL`
  - `tax_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `total_amount` `DECIMAL(12,2) NOT NULL`
  - `posted_by` `BIGINT UNSIGNED NOT NULL`
  - `idempotency_key` `VARCHAR(80) NULL`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_rc_prop (property_id) REFERENCES properties(id)`, `fk_rc_res (reservation_id) REFERENCES reservations(id)`, `fk_rc_rr (reservation_room_id) REFERENCES reservation_rooms(id) ON DELETE SET NULL`, `fk_rc_taxcat (tax_category_id) REFERENCES tax_categories(id)`, `fk_rc_user (posted_by) REFERENCES users(id)`
- **Unique Constraints:** `uq_rc_idem (property_id, idempotency_key)`
- **Indexes:** `idx_rc_res_date (reservation_id, charge_date)`
- **Relationships:** N:1 `reservations`, `tax_categories`
- **Business Constraints:** Every `room_charges` row generates a corresponding immutable `folio_transactions` entry. Nightly automated tariff postings use a deterministic `idempotency_key` (`tariff:{reservation_room_id}:{charge_date}`) so multiple ancillary charges (e.g., two minibar entries on the same day) remain allowed while nightly tariff postings remain idempotent.

### 4.18 `folio_transactions`
Immutable ledger of every debit (charge/tax) and credit (payment/discount/reversal) on a `guest_folios` account.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `guest_folio_id` `BIGINT UNSIGNED NOT NULL`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `transaction_type` `ENUM('CHARGE','PAYMENT','DISCOUNT','REFUND','ADJUSTMENT_CREDIT','ADJUSTMENT_DEBIT') NOT NULL`
  - `source_type` `ENUM('ROOM_CHARGE','POS_ORDER','PAYMENT','REFUND','MANUAL_ADJUSTMENT') NOT NULL`
  - `source_id` `BIGINT UNSIGNED NOT NULL`
  - `description` `VARCHAR(255) NOT NULL`
  - `base_amount` `DECIMAL(12,2) NOT NULL`
  - `tax_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `net_amount` `DECIMAL(12,2) NOT NULL` (Signed: +debit, -credit)
  - `posted_at` `DATETIME(6) NOT NULL`
  - `posted_by` `BIGINT UNSIGNED NOT NULL`
  - `reversal_of_id` `BIGINT UNSIGNED NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_ft_folio (guest_folio_id) REFERENCES guest_folios(id)`, `fk_ft_prop (property_id) REFERENCES properties(id)`, `fk_ft_user (posted_by) REFERENCES users(id)`, `fk_ft_reversal (reversal_of_id) REFERENCES folio_transactions(id)`
- **Unique Constraints:** `uq_ft_source (guest_folio_id, source_type, source_id, transaction_type)` (Prevents duplicate room-service/room-charge transfers to folio)
- **Indexes:** `idx_ft_folio_time (guest_folio_id, posted_at)`
- **Relationships:** N:1 `guest_folios`, `users`
- **Business Constraints:** Strictly immutable append-only ledger.

---

## 5. Domain 3: Housekeeping & Maintenance Tables (3 Tables)

### 5.1 `housekeeping_tasks`
Room cleaning and turn-down task workflow.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `room_id` `BIGINT UNSIGNED NOT NULL`
  - `task_type` `ENUM('CHECKOUT_CLEAN','STAYOVER_CLEAN','DEEP_CLEAN','TURNDOWN') NOT NULL`
  - `priority` `ENUM('LOW','NORMAL','HIGH','URGENT') NOT NULL DEFAULT 'NORMAL'`
  - `status` `ENUM('PENDING','ASSIGNED','IN_PROGRESS','COMPLETED','INSPECTED','CANCELLED') NOT NULL DEFAULT 'PENDING'`
  - `assigned_to` `BIGINT UNSIGNED NULL`
  - `assigned_by` `BIGINT UNSIGNED NULL`
  - `scheduled_for` `DATETIME(6) NULL`
  - `started_at` `DATETIME(6) NULL`
  - `completed_at` `DATETIME(6) NULL`
  - `notes` `VARCHAR(500) NULL`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_hk_prop (property_id) REFERENCES properties(id)`, `fk_hk_room (room_id) REFERENCES rooms(id)`, `fk_hk_assignee (assigned_to) REFERENCES users(id) ON DELETE SET NULL`, `fk_hk_assigner (assigned_by) REFERENCES users(id) ON DELETE SET NULL`
- **Unique Constraints:** None
- **Indexes:** `idx_hk_prop_status (property_id, status, priority)`, `idx_hk_room (room_id, created_at)`, `idx_hk_staff (assigned_to, status)`
- **Relationships:** N:1 `rooms`, `users`; 1:1 `room_inspections`
- **Business Constraints:** Moving to `IN_PROGRESS` sets `rooms.status = 'CLEANING_IN_PROGRESS'`; `COMPLETED` triggers supervisor inspection requirement.

### 5.2 `room_inspections`
Supervisor quality verification and approval of cleaned rooms.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `room_id` `BIGINT UNSIGNED NOT NULL`
  - `housekeeping_task_id` `BIGINT UNSIGNED NULL`
  - `inspector_id` `BIGINT UNSIGNED NOT NULL`
  - `result` `ENUM('APPROVED','REJECTED') NOT NULL`
  - `checklist_json` `JSON NULL`
  - `remarks` `VARCHAR(500) NULL`
  - `inspected_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_ri_prop (property_id) REFERENCES properties(id)`, `fk_insp_room (room_id) REFERENCES rooms(id)`, `fk_insp_task (housekeeping_task_id) REFERENCES housekeeping_tasks(id) ON DELETE SET NULL`, `fk_insp_user (inspector_id) REFERENCES users(id)`
- **Unique Constraints:** `uq_insp_task (housekeeping_task_id)`
- **Indexes:** `idx_insp_room_time (room_id, inspected_at)`
- **Relationships:** N:1 `rooms`, `users`; 1:1 `housekeeping_tasks`
- **Business Constraints:** `APPROVED` marks `rooms.housekeeping_status = 'INSPECTED'` and (if unoccupied) `rooms.status = 'AVAILABLE'`; `REJECTED` reverts room to `DIRTY` and reopens cleaning task.

### 5.3 `maintenance_requests`
Facility & room repair tickets with priority and out-of-service control.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `room_id` `BIGINT UNSIGNED NULL`
  - `location_label` `VARCHAR(120) NULL` (For lobby, kitchen, or common areas)
  - `title` `VARCHAR(150) NOT NULL`
  - `description` `TEXT NOT NULL`
  - `priority` `ENUM('LOW','MEDIUM','HIGH','CRITICAL') NOT NULL DEFAULT 'MEDIUM'`
  - `status` `ENUM('OPEN','ASSIGNED','IN_PROGRESS','RESOLVED','CLOSED','CANCELLED') NOT NULL DEFAULT 'OPEN'`
  - `blocks_room_sale` `TINYINT(1) NOT NULL DEFAULT 0`
  - `reported_by` `BIGINT UNSIGNED NOT NULL`
  - `assigned_to` `BIGINT UNSIGNED NULL`
  - `resolved_at` `DATETIME(6) NULL`
  - `resolution_notes` `TEXT NULL`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_mr_prop (property_id) REFERENCES properties(id)`, `fk_mr_room (room_id) REFERENCES rooms(id) ON DELETE SET NULL`, `fk_mr_reporter (reported_by) REFERENCES users(id)`, `fk_mr_assignee (assigned_to) REFERENCES users(id) ON DELETE SET NULL`
- **Unique Constraints:** None
- **Indexes:** `idx_mr_prop_status (property_id, status, priority)`, `idx_mr_room (room_id, status)`
- **Relationships:** N:1 `rooms`, `users`
- **Business Constraints:** When `blocks_room_sale = 1` on an unoccupied room, `rooms.status` transitions to `UNDER_MAINTENANCE`.

---

## 6. Domain 4: Restaurant Management Tables (11 Tables)

### 6.1 `restaurant_outlets`
Multiple dining outlets within a property/branch (e.g., Main Dining, Rooftop Bar, Cafe).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `branch_id` `BIGINT UNSIGNED NOT NULL`
  - `code` `VARCHAR(32) NOT NULL`
  - `name` `VARCHAR(150) NOT NULL`
  - `outlet_type` `ENUM('RESTAURANT','CAFE','BAR','BANQUET','ROOM_SERVICE','BAKERY') NOT NULL DEFAULT 'RESTAURANT'`
  - `operating_hours_json` `JSON NOT NULL`
  - `service_charge_percent` `DECIMAL(5,2) NOT NULL DEFAULT 0.00`
  - `default_tax_category_id` `BIGINT UNSIGNED NOT NULL`
  - `inventory_deduction_mode` `ENUM('ON_KOT_CONFIRM','ON_BILL_FINALIZE') NOT NULL DEFAULT 'ON_KOT_CONFIRM'`
  - `allow_negative_stock` `TINYINT(1) NOT NULL DEFAULT 0`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
  - `deleted_at` `DATETIME(6) NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_ro_prop (property_id) REFERENCES properties(id)`, `fk_ro_branch (branch_id) REFERENCES branches(id)`, `fk_ro_taxcat (default_tax_category_id) REFERENCES tax_categories(id)`
- **Unique Constraints:** `uq_ro_prop_code (property_id, code)`
- **Indexes:** `idx_ro_branch (branch_id, is_active)`
- **Relationships:** N:1 `properties`, `branches`; 1:N `restaurant_areas`, `kitchen_stations`, `menu_categories`, `orders`
- **Business Constraints:** `service_charge_percent >= 0 AND <= 100`.

### 6.2 `restaurant_areas`
Floor zones / dining areas (e.g., Indoor Hall, Patio, Private Dining).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `outlet_id` `BIGINT UNSIGNED NOT NULL`
  - `name` `VARCHAR(100) NOT NULL`
  - `floor_layout_json` `JSON NULL` (Canvas dimensions, grid, walls/decor)
  - `sort_order` `INT UNSIGNED NOT NULL DEFAULT 0`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_ra_outlet (outlet_id) REFERENCES restaurant_outlets(id) ON DELETE CASCADE`
- **Unique Constraints:** `uq_ra_outlet_name (outlet_id, name)`
- **Indexes:** `idx_ra_outlet (outlet_id, is_active)`
- **Relationships:** N:1 `restaurant_outlets`; 1:N `restaurant_tables`
- **Business Constraints:** Active area required before adding tables.

### 6.3 `restaurant_tables`
Physical tables with interactive floor-plan coordinates and live status.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `outlet_id` `BIGINT UNSIGNED NOT NULL`
  - `area_id` `BIGINT UNSIGNED NOT NULL`
  - `table_number` `VARCHAR(20) NOT NULL`
  - `seating_capacity` `TINYINT UNSIGNED NOT NULL`
  - `shape` `ENUM('SQUARE','ROUND','RECTANGLE') NOT NULL DEFAULT 'SQUARE'`
  - `pos_x` `INT NOT NULL DEFAULT 0`
  - `pos_y` `INT NOT NULL DEFAULT 0`
  - `width` `INT NOT NULL DEFAULT 80`
  - `height` `INT NOT NULL DEFAULT 80`
  - `status` `ENUM('AVAILABLE','RESERVED','OCCUPIED','ORDER_PLACED','WAITING_FOR_FOOD','BILL_REQUESTED','CLEANING','OUT_OF_SERVICE') NOT NULL DEFAULT 'AVAILABLE'`
  - `current_order_id` `BIGINT UNSIGNED NULL`
  - `assigned_waiter_id` `BIGINT UNSIGNED NULL`
  - `occupied_since` `DATETIME(6) NULL`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_rtbl_outlet (outlet_id) REFERENCES restaurant_outlets(id)`, `fk_rtbl_area (area_id) REFERENCES restaurant_areas(id)`, `fk_rtbl_waiter (assigned_waiter_id) REFERENCES users(id) ON DELETE SET NULL` (Plus nullable `current_order_id` FK added after `orders` table)
- **Unique Constraints:** `uq_rtbl_outlet_num (outlet_id, table_number)`
- **Indexes:** `idx_rtbl_area_status (area_id, status)`
- **Relationships:** N:1 `restaurant_areas`, `restaurant_outlets`; 1:N `table_reservations`, `orders`
- **Business Constraints:** `seating_capacity >= 1`; cannot be deleted while `current_order_id IS NOT NULL`.

### 6.4 `table_reservations`
Time-slot dining table reservations with overlap prevention.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `outlet_id` `BIGINT UNSIGNED NOT NULL`
  - `table_id` `BIGINT UNSIGNED NULL`
  - `reservation_code` `VARCHAR(32) NOT NULL`
  - `customer_name` `VARCHAR(150) NOT NULL`
  - `customer_phone` `VARCHAR(30) NOT NULL`
  - `customer_email` `VARCHAR(150) NULL`
  - `guest_id` `BIGINT UNSIGNED NULL`
  - `party_size` `TINYINT UNSIGNED NOT NULL`
  - `reservation_date` `DATE NOT NULL`
  - `start_time` `TIME NOT NULL`
  - `end_time` `TIME NOT NULL`
  - `status` `ENUM('PENDING','CONFIRMED','SEATED','COMPLETED','CANCELLED','NO_SHOW') NOT NULL DEFAULT 'CONFIRMED'`
  - `special_requests` `VARCHAR(500) NULL`
  - `created_by` `BIGINT UNSIGNED NOT NULL`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_tres_outlet (outlet_id) REFERENCES restaurant_outlets(id)`, `fk_tres_table (table_id) REFERENCES restaurant_tables(id) ON DELETE SET NULL`, `fk_tres_guest (guest_id) REFERENCES guests(id) ON DELETE SET NULL`, `fk_tres_user (created_by) REFERENCES users(id)`
- **Unique Constraints:** `uq_tres_code (outlet_id, reservation_code)`
- **Indexes:** `idx_tres_overlap (table_id, reservation_date, status, start_time, end_time)`
- **Relationships:** N:1 `restaurant_outlets`, `restaurant_tables`, `guests`
- **Business Constraints:** `CHECK (end_time > start_time)`; booking service acquires `SELECT ... FOR UPDATE` on `restaurant_tables` to block overlapping `(table_id, reservation_date, start_time..end_time)` slots.

### 6.5 `table_waitlists`
Walk-in queue when all tables are occupied.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `outlet_id` `BIGINT UNSIGNED NOT NULL`
  - `customer_name` `VARCHAR(150) NOT NULL`
  - `customer_phone` `VARCHAR(30) NOT NULL`
  - `party_size` `TINYINT UNSIGNED NOT NULL`
  - `estimated_wait_minutes` `INT UNSIGNED NULL`
  - `status` `ENUM('WAITING','NOTIFIED','SEATED','CANCELLED','LEFT') NOT NULL DEFAULT 'WAITING'`
  - `table_id` `BIGINT UNSIGNED NULL`
  - `notes` `VARCHAR(255) NULL`
  - `joined_at` `DATETIME(6) NOT NULL`
  - `seated_at` `DATETIME(6) NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_tw_outlet (outlet_id) REFERENCES restaurant_outlets(id)`, `fk_tw_table (table_id) REFERENCES restaurant_tables(id) ON DELETE SET NULL`
- **Unique Constraints:** None
- **Indexes:** `idx_tw_outlet_status (outlet_id, status, joined_at)`
- **Relationships:** N:1 `restaurant_outlets`, `restaurant_tables`
- **Business Constraints:** `party_size >= 1`.

### 6.6 `kitchen_stations`
Preparation stations (Main Kitchen, Tandoor, Chinese Kitchen, Bakery, Beverage Counter, Dessert Counter).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `outlet_id` `BIGINT UNSIGNED NOT NULL`
  - `code` `VARCHAR(32) NOT NULL`
  - `name` `VARCHAR(100) NOT NULL`
  - `printer_identifier` `VARCHAR(120) NULL`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_ks_outlet (outlet_id) REFERENCES restaurant_outlets(id)`
- **Unique Constraints:** `uq_ks_outlet_code (outlet_id, code)`
- **Indexes:** `idx_ks_outlet (outlet_id, is_active)`
- **Relationships:** N:1 `restaurant_outlets`; 1:N `menu_items`, `kitchen_tickets`
- **Business Constraints:** KDS screens filter tickets by `kitchen_station_id`.

### 6.7 `menu_categories`
Menu groupings (Breakfast, Starters, Main Course, Indian, Chinese, Continental, Beverages, Desserts, Snacks, Special Menu).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `outlet_id` `BIGINT UNSIGNED NOT NULL`
  - `parent_id` `BIGINT UNSIGNED NULL`
  - `name` `VARCHAR(100) NOT NULL`
  - `description` `VARCHAR(255) NULL`
  - `sort_order` `INT UNSIGNED NOT NULL DEFAULT 0`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
  - `deleted_at` `DATETIME(6) NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_mc_outlet (outlet_id) REFERENCES restaurant_outlets(id)`, `fk_mc_parent (parent_id) REFERENCES menu_categories(id) ON DELETE SET NULL`
- **Unique Constraints:** `uq_mc_outlet_name (outlet_id, name)`
- **Indexes:** `idx_mc_outlet_sort (outlet_id, is_active, sort_order)`
- **Relationships:** N:1 `restaurant_outlets`; 1:N `menu_items`
- **Business Constraints:** Supports optional sub-categories via `parent_id`.

### 6.8 `menu_items`
POS & QR menu items with pricing, tax category, and preparation station routing.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `outlet_id` `BIGINT UNSIGNED NOT NULL`
  - `category_id` `BIGINT UNSIGNED NOT NULL`
  - `kitchen_station_id` `BIGINT UNSIGNED NOT NULL`
  - `sku` `VARCHAR(64) NOT NULL`
  - `name` `VARCHAR(150) NOT NULL`
  - `description` `TEXT NULL`
  - `image_file_id` `BIGINT UNSIGNED NULL`
  - `selling_price` `DECIMAL(12,2) NOT NULL`
  - `cost_price` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `tax_category_id` `BIGINT UNSIGNED NOT NULL`
  - `is_tax_inclusive` `TINYINT(1) NOT NULL DEFAULT 0`
  - `dietary_type` `ENUM('VEG','NON_VEG','VEGAN','EGG','BEVERAGE') NOT NULL DEFAULT 'VEG'`
  - `prep_time_minutes` `TINYINT UNSIGNED NOT NULL DEFAULT 15`
  - `is_available` `TINYINT(1) NOT NULL DEFAULT 1`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
  - `deleted_at` `DATETIME(6) NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_mi_outlet (outlet_id) REFERENCES restaurant_outlets(id)`, `fk_mi_cat (category_id) REFERENCES menu_categories(id)`, `fk_mi_station (kitchen_station_id) REFERENCES kitchen_stations(id)`, `fk_mi_taxcat (tax_category_id) REFERENCES tax_categories(id)`, `fk_mi_img (image_file_id) REFERENCES files(id) ON DELETE SET NULL`
- **Unique Constraints:** `uq_mi_outlet_sku (outlet_id, sku)`
- **Indexes:** `idx_mi_outlet_cat (outlet_id, category_id, is_available, is_active)`
- **Relationships:** N:1 `menu_categories`, `kitchen_stations`, `tax_categories`; 1:N `menu_variants`, `menu_item_addons`, `recipes`
- **Business Constraints:** `selling_price >= 0`; `is_available = 0` prevents adding item to new POS orders.

### 6.9 `menu_variants`
Portion/size variants (e.g., Half Portion, Full Portion, Regular, Large).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `menu_item_id` `BIGINT UNSIGNED NOT NULL`
  - `name` `VARCHAR(80) NOT NULL`
  - `sku_suffix` `VARCHAR(32) NULL`
  - `selling_price` `DECIMAL(12,2) NOT NULL`
  - `cost_price` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `is_default` `TINYINT(1) NOT NULL DEFAULT 0`
  - `is_available` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_mv_item (menu_item_id) REFERENCES menu_items(id) ON DELETE CASCADE`
- **Unique Constraints:** `uq_mv_item_name (menu_item_id, name)`
- **Indexes:** `idx_mv_item (menu_item_id)`
- **Relationships:** N:1 `menu_items`; 1:N `recipes`
- **Business Constraints:** If variants exist, order items capture `menu_variant_id` and snapshot `selling_price`.

### 6.10 `menu_addons`
Reusable modifiers & paid add-ons (Extra Cheese, Extra Butter, Less Spicy, No Onion, No Garlic).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `outlet_id` `BIGINT UNSIGNED NOT NULL`
  - `name` `VARCHAR(100) NOT NULL`
  - `addon_type` `ENUM('MODIFIER','PAID_ADDON') NOT NULL DEFAULT 'PAID_ADDON'`
  - `price` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `tax_category_id` `BIGINT UNSIGNED NULL`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_ma_outlet (outlet_id) REFERENCES restaurant_outlets(id)`, `fk_ma_taxcat (tax_category_id) REFERENCES tax_categories(id) ON DELETE SET NULL`
- **Unique Constraints:** `uq_ma_outlet_name (outlet_id, name)`
- **Indexes:** `idx_ma_outlet (outlet_id, is_active)`
- **Relationships:** M:N `menu_items` via `menu_item_addons`
- **Business Constraints:** `price >= 0`; cooking preference modifiers (`Less Spicy`, `No Garlic`) have `price = 0.00`.

### 6.11 `menu_item_addons`
Links available modifiers/add-ons to specific menu items.
- **Columns:**
  - `menu_item_id` `BIGINT UNSIGNED NOT NULL`
  - `menu_addon_id` `BIGINT UNSIGNED NOT NULL`
  - `max_quantity` `TINYINT UNSIGNED NOT NULL DEFAULT 5`
- **Primary Key:** `PK (menu_item_id, menu_addon_id)`
- **Foreign Keys:** `fk_mia_item (menu_item_id) REFERENCES menu_items(id) ON DELETE CASCADE`, `fk_mia_addon (menu_addon_id) REFERENCES menu_addons(id) ON DELETE CASCADE`
- **Unique Constraints:** Covered by PK
- **Indexes:** `idx_mia_addon (menu_addon_id)`
- **Relationships:** Connects `menu_items` and `menu_addons`
- **Business Constraints:** `max_quantity >= 1`.


---

## 7. Domain 5: POS & Kitchen Display System Tables (7 Tables)

### 7.1 `orders`
POS order header supporting Dine-In, Takeaway, and Room Service.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `outlet_id` `BIGINT UNSIGNED NOT NULL`
  - `order_number` `VARCHAR(32) NOT NULL`
  - `order_type` `ENUM('DINE_IN','TAKEAWAY','ROOM_SERVICE') NOT NULL`
  - `status` `ENUM('OPEN','HELD','IN_KITCHEN','READY','SERVED','BILLED','SETTLED','CANCELLED') NOT NULL DEFAULT 'OPEN'`
  - `table_id` `BIGINT UNSIGNED NULL`
  - `reservation_id` `BIGINT UNSIGNED NULL` (Required for `ROOM_SERVICE`)
  - `room_id` `BIGINT UNSIGNED NULL`
  - `guest_folio_id` `BIGINT UNSIGNED NULL` (Linked active guest folio for Room Service)
  - `posted_to_folio_at` `DATETIME(6) NULL`
  - `guest_id` `BIGINT UNSIGNED NULL`
  - `customer_name` `VARCHAR(150) NULL`
  - `customer_phone` `VARCHAR(30) NULL`
  - `pickup_time` `DATETIME(6) NULL` (For `TAKEAWAY`)
  - `guest_count` `TINYINT UNSIGNED NOT NULL DEFAULT 1`
  - `waiter_id` `BIGINT UNSIGNED NULL`
  - `subtotal` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `discount_id` `BIGINT UNSIGNED NULL`
  - `discount_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `service_charge_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `tax_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `round_off` `DECIMAL(6,2) NOT NULL DEFAULT 0.00`
  - `grand_total` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `special_instructions` `VARCHAR(500) NULL`
  - `cancellation_reason` `VARCHAR(500) NULL`
  - `cancelled_by` `BIGINT UNSIGNED NULL`
  - `idempotency_key` `VARCHAR(64) NULL`
  - `created_by` `BIGINT UNSIGNED NOT NULL`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_ord_prop (property_id) REFERENCES properties(id)`, `fk_ord_outlet (outlet_id) REFERENCES restaurant_outlets(id)`, `fk_ord_table (table_id) REFERENCES restaurant_tables(id) ON DELETE SET NULL`, `fk_ord_res (reservation_id) REFERENCES reservations(id) ON DELETE RESTRICT`, `fk_ord_room (room_id) REFERENCES rooms(id) ON DELETE SET NULL`, `fk_ord_folio (guest_folio_id) REFERENCES guest_folios(id) ON DELETE RESTRICT`, `fk_ord_guest (guest_id) REFERENCES guests(id) ON DELETE SET NULL`, `fk_ord_waiter (waiter_id) REFERENCES users(id) ON DELETE SET NULL`, `fk_ord_disc (discount_id) REFERENCES discounts(id) ON DELETE SET NULL`, `fk_ord_user (created_by) REFERENCES users(id)`, `fk_ord_cancel (cancelled_by) REFERENCES users(id) ON DELETE SET NULL`
- **Unique Constraints:** `uq_ord_num (outlet_id, order_number)`, `uq_ord_idem (outlet_id, idempotency_key)`
- **Indexes:** `idx_ord_outlet_status (outlet_id, status, created_at)`, `idx_ord_table (table_id, status)`, `idx_ord_folio (guest_folio_id)`
- **Relationships:** N:1 `restaurant_outlets`, `restaurant_tables`, `guest_folios`; 1:N `order_items`, `kitchen_tickets`, `order_status_history`
- **Business Constraints:** `ROOM_SERVICE` orders require an active `CHECKED_IN` reservation and `guest_folio_id` with `status = 'OPEN'`. `DINE_IN` orders require `table_id`.

### 7.2 `order_items`
Line items within a POS order with snapshotted pricing and item-level tax breakdown.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `order_id` `BIGINT UNSIGNED NOT NULL`
  - `menu_item_id` `BIGINT UNSIGNED NOT NULL`
  - `menu_variant_id` `BIGINT UNSIGNED NULL`
  - `kitchen_station_id` `BIGINT UNSIGNED NOT NULL`
  - `item_name_snapshot` `VARCHAR(150) NOT NULL`
  - `variant_name_snapshot` `VARCHAR(80) NULL`
  - `quantity` `DECIMAL(10,2) NOT NULL`
  - `unit_price` `DECIMAL(12,2) NOT NULL`
  - `modifiers_total` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `discount_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `tax_category_id` `BIGINT UNSIGNED NOT NULL`
  - `taxable_amount` `DECIMAL(12,2) NOT NULL`
  - `cgst_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `sgst_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `igst_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `cess_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `line_total` `DECIMAL(12,2) NOT NULL`
  - `special_instructions` `VARCHAR(255) NULL`
  - `kot_status` `ENUM('NEW','SENT_TO_KITCHEN','PREPARING','READY','SERVED','CANCELLED') NOT NULL DEFAULT 'NEW'`
  - `inventory_deducted` `TINYINT(1) NOT NULL DEFAULT 0`
  - `cancellation_reason` `VARCHAR(255) NULL`
  - `cancelled_by` `BIGINT UNSIGNED NULL`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_oi_order (order_id) REFERENCES orders(id) ON DELETE CASCADE`, `fk_oi_mi (menu_item_id) REFERENCES menu_items(id)`, `fk_oi_mv (menu_variant_id) REFERENCES menu_variants(id) ON DELETE SET NULL`, `fk_oi_station (kitchen_station_id) REFERENCES kitchen_stations(id)`, `fk_oi_taxcat (tax_category_id) REFERENCES tax_categories(id)`, `fk_oi_cancel (cancelled_by) REFERENCES users(id) ON DELETE SET NULL`
- **Unique Constraints:** None
- **Indexes:** `idx_oi_order (order_id, kot_status)`
- **Relationships:** N:1 `orders`, `menu_items`, `kitchen_stations`; 1:N `order_item_modifiers`, `kitchen_ticket_items`
- **Business Constraints:** `quantity > 0`; cancelled items require `cancellation_reason` and `cancelled_by` and never count toward `orders.grand_total`.

### 7.3 `order_item_modifiers`
Selected modifiers and paid add-ons for an `order_items` row.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `order_item_id` `BIGINT UNSIGNED NOT NULL`
  - `menu_addon_id` `BIGINT UNSIGNED NOT NULL`
  - `name_snapshot` `VARCHAR(100) NOT NULL`
  - `quantity` `TINYINT UNSIGNED NOT NULL DEFAULT 1`
  - `unit_price` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `total_price` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_oim_oi (order_item_id) REFERENCES order_items(id) ON DELETE CASCADE`, `fk_oim_addon (menu_addon_id) REFERENCES menu_addons(id)`
- **Unique Constraints:** None
- **Indexes:** `idx_oim_oi (order_item_id)`
- **Relationships:** N:1 `order_items`, `menu_addons`
- **Business Constraints:** `quantity >= 1`.

### 7.4 `kitchen_tickets`
Station-routed Kitchen Order Ticket (KOT) synced in real time via WebSockets.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `outlet_id` `BIGINT UNSIGNED NOT NULL`
  - `order_id` `BIGINT UNSIGNED NOT NULL`
  - `kitchen_station_id` `BIGINT UNSIGNED NOT NULL`
  - `ticket_number` `VARCHAR(32) NOT NULL`
  - `status` `ENUM('PENDING','ACCEPTED','PREPARING','READY','SERVED','CANCELLED') NOT NULL DEFAULT 'PENDING'`
  - `priority` `ENUM('NORMAL','HIGH','RUSH') NOT NULL DEFAULT 'NORMAL'`
  - `table_label` `VARCHAR(50) NULL` (e.g., `'T-12'`, `'Room 304'`, `'Takeaway'`)
  - `idempotency_key` `VARCHAR(64) NOT NULL`
  - `accepted_at` `DATETIME(6) NULL`
  - `accepted_by` `BIGINT UNSIGNED NULL`
  - `preparing_at` `DATETIME(6) NULL`
  - `ready_at` `DATETIME(6) NULL`
  - `served_at` `DATETIME(6) NULL`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_kt_outlet (outlet_id) REFERENCES restaurant_outlets(id)`, `fk_kt_order (order_id) REFERENCES orders(id)`, `fk_kt_station (kitchen_station_id) REFERENCES kitchen_stations(id)`, `fk_kt_acc (accepted_by) REFERENCES users(id) ON DELETE SET NULL`
- **Unique Constraints:** `uq_kt_num (outlet_id, ticket_number)`, `uq_kt_idem (outlet_id, idempotency_key)`
- **Indexes:** `idx_kt_kds_board (outlet_id, kitchen_station_id, status, created_at)`
- **Relationships:** N:1 `orders`, `kitchen_stations`; 1:N `kitchen_ticket_items`, `kot_print_logs`
- **Business Constraints:** `uq_kt_idem` prevents duplicate KOT generation on retry; financial totals are never queried into KDS DTOs.

### 7.5 `kitchen_ticket_items`
Item-level preparation status on a KOT.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `kitchen_ticket_id` `BIGINT UNSIGNED NOT NULL`
  - `order_item_id` `BIGINT UNSIGNED NOT NULL`
  - `quantity` `DECIMAL(10,2) NOT NULL`
  - `status` `ENUM('PENDING','ACCEPTED','PREPARING','READY','SERVED','CANCELLED') NOT NULL DEFAULT 'PENDING'`
  - `prep_notes` `VARCHAR(255) NULL`
  - `ready_at` `DATETIME(6) NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_kti_kt (kitchen_ticket_id) REFERENCES kitchen_tickets(id) ON DELETE CASCADE`, `fk_kti_oi (order_item_id) REFERENCES order_items(id)`
- **Unique Constraints:** `uq_kti_ticket_item (kitchen_ticket_id, order_item_id)`
- **Indexes:** `idx_kti_ticket (kitchen_ticket_id)`
- **Relationships:** N:1 `kitchen_tickets`, `order_items`
- **Business Constraints:** Ticket transitions to `READY` only when all non-cancelled `kitchen_ticket_items` reach `READY`.

### 7.6 `order_status_history`
Audit trail of every POS order state transition (including splits, merges, transfers, holds, cancellations).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `order_id` `BIGINT UNSIGNED NOT NULL`
  - `from_status` `VARCHAR(32) NULL`
  - `to_status` `VARCHAR(32) NOT NULL`
  - `event_action` `VARCHAR(64) NOT NULL` (e.g., `'TABLE_TRANSFER'`, `'SPLIT_BILL'`, `'KOT_SENT'`)
  - `notes` `VARCHAR(500) NULL`
  - `changed_by` `BIGINT UNSIGNED NOT NULL`
  - `changed_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_osh_order (order_id) REFERENCES orders(id) ON DELETE CASCADE`, `fk_osh_user (changed_by) REFERENCES users(id)`
- **Unique Constraints:** None
- **Indexes:** `idx_osh_order_time (order_id, changed_at)`
- **Relationships:** N:1 `orders`, `users`
- **Business Constraints:** Append-only history.

### 7.7 `kot_print_logs`
Tracks KOT print/reprint events and prevents accidental duplicate thermal prints.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `kitchen_ticket_id` `BIGINT UNSIGNED NOT NULL`
  - `print_type` `ENUM('INITIAL','REPRINT','VOID_NOTICE') NOT NULL`
  - `printer_identifier` `VARCHAR(120) NULL`
  - `printed_by` `BIGINT UNSIGNED NOT NULL`
  - `printed_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_kpl_kt (kitchen_ticket_id) REFERENCES kitchen_tickets(id) ON DELETE CASCADE`, `fk_kpl_user (printed_by) REFERENCES users(id)`
- **Unique Constraints:** None
- **Indexes:** `idx_kpl_kt (kitchen_ticket_id, printed_at)`
- **Relationships:** N:1 `kitchen_tickets`, `users`
- **Business Constraints:** Only one `INITIAL` print per ticket unless explicitly flagged as `REPRINT`.

---

## 8. Domain 6: Finance, Billing & GST Tables (11 Tables)

### 8.1 `tax_categories`
Configurable tax classifications (e.g., Hotel Accommodation <=7500, Hotel Accommodation >7500, Restaurant F&B 5%, Liquor, Laundry).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `organization_id` `BIGINT UNSIGNED NOT NULL`
  - `code` `VARCHAR(32) NOT NULL`
  - `name` `VARCHAR(120) NOT NULL`
  - `sac_hsn_code` `VARCHAR(16) NOT NULL` (India GST SAC/HSN code, e.g., `'996311'`, `'996331'`)
  - `description` `VARCHAR(255) NULL`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_tc_org (organization_id) REFERENCES organizations(id)`
- **Unique Constraints:** `uq_tc_org_code (organization_id, code)`
- **Indexes:** `idx_tc_org (organization_id, is_active)`
- **Relationships:** 1:N `tax_rates`, `room_types`, `menu_items`, `room_charges`
- **Business Constraints:** Tax rates are never hardcoded; every billable service references a `tax_categories` record.

### 8.2 `tax_rates`
Date-effective and slab-aware India GST rates (`CGST`, `SGST`, `IGST`, `CESS`).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `tax_category_id` `BIGINT UNSIGNED NOT NULL`
  - `name` `VARCHAR(100) NOT NULL`
  - `cgst_rate` `DECIMAL(6,4) NOT NULL DEFAULT 0.0000`
  - `sgst_rate` `DECIMAL(6,4) NOT NULL DEFAULT 0.0000`
  - `igst_rate` `DECIMAL(6,4) NOT NULL DEFAULT 0.0000`
  - `cess_rate` `DECIMAL(6,4) NOT NULL DEFAULT 0.0000`
  - `min_unit_price` `DECIMAL(12,2) NOT NULL DEFAULT 0.00` (Supports tariff slab rules)
  - `max_unit_price` `DECIMAL(12,2) NULL`
  - `effective_from` `DATE NOT NULL`
  - `effective_to` `DATE NULL`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_tr_cat (tax_category_id) REFERENCES tax_categories(id) ON DELETE CASCADE`
- **Unique Constraints:** None
- **Indexes:** `idx_tr_lookup (tax_category_id, is_active, effective_from, effective_to)`
- **Relationships:** N:1 `tax_categories`
- **Business Constraints:** `CHECK (igst_rate = cgst_rate + sgst_rate OR igst_rate = 0)` validated in service; rates stored as percentages (e.g., `2.5000`, `6.0000`, `9.0000`).

### 8.3 `discounts`
Configurable promotional, corporate, coupon, and staff-authorized discounts.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `organization_id` `BIGINT UNSIGNED NOT NULL`
  - `property_id` `BIGINT UNSIGNED NULL`
  - `code` `VARCHAR(40) NULL`
  - `name` `VARCHAR(120) NOT NULL`
  - `applies_to` `ENUM('HOTEL','RESTAURANT','BOTH') NOT NULL DEFAULT 'BOTH'`
  - `discount_type` `ENUM('PERCENTAGE','FIXED_AMOUNT') NOT NULL`
  - `value` `DECIMAL(12,2) NOT NULL`
  - `max_discount_cap` `DECIMAL(12,2) NULL`
  - `min_order_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `requires_approval` `TINYINT(1) NOT NULL DEFAULT 0`
  - `valid_from` `DATETIME(6) NULL`
  - `valid_to` `DATETIME(6) NULL`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_disc_org (organization_id) REFERENCES organizations(id)`, `fk_disc_prop (property_id) REFERENCES properties(id) ON DELETE CASCADE`
- **Unique Constraints:** `uq_disc_org_code (organization_id, code)`
- **Indexes:** `idx_disc_active (organization_id, applies_to, is_active)`
- **Relationships:** Referenced by `reservations`, `orders`, `invoices`
- **Business Constraints:** Percentage discounts cannot exceed `100.00`.

### 8.4 `invoices`
GST-compliant unified tax invoices (Hotel Folio, Restaurant POS, Split Bills).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `branch_id` `BIGINT UNSIGNED NOT NULL`
  - `outlet_id` `BIGINT UNSIGNED NULL`
  - `invoice_number` `VARCHAR(40) NOT NULL`
  - `invoice_type` `ENUM('HOTEL_FOLIO','POS_ORDER','SPLIT_BILL','ROOM_SERVICE','CONSOLIDATED') NOT NULL`
  - `guest_folio_id` `BIGINT UNSIGNED NULL`
  - `order_id` `BIGINT UNSIGNED NULL`
  - `guest_id` `BIGINT UNSIGNED NULL`
  - `split_group_id` `CHAR(36) NULL`
  - `customer_name` `VARCHAR(150) NOT NULL`
  - `customer_phone` `VARCHAR(30) NULL`
  - `customer_email` `VARCHAR(150) NULL`
  - `customer_address` `VARCHAR(300) NULL`
  - `customer_gstin` `VARCHAR(15) NULL`
  - `place_of_supply_state_code` `VARCHAR(5) NOT NULL`
  - `is_interstate` `TINYINT(1) NOT NULL DEFAULT 0`
  - `taxable_amount` `DECIMAL(12,2) NOT NULL`
  - `discount_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `service_charge_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `cgst_total` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `sgst_total` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `igst_total` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `cess_total` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `round_off` `DECIMAL(6,2) NOT NULL DEFAULT 0.00`
  - `grand_total` `DECIMAL(12,2) NOT NULL`
  - `paid_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `balance_due` `DECIMAL(12,2) NOT NULL`
  - `payment_status` `ENUM('UNPAID','PARTIALLY_PAID','PAID','REFUNDED','PARTIALLY_REFUNDED') NOT NULL DEFAULT 'UNPAID'`
  - `status` `ENUM('ISSUED','VOIDED') NOT NULL DEFAULT 'ISSUED'`
  - `void_reason` `VARCHAR(500) NULL`
  - `voided_by` `BIGINT UNSIGNED NULL`
  - `pdf_file_id` `BIGINT UNSIGNED NULL`
  - `issued_at` `DATETIME(6) NOT NULL`
  - `issued_by` `BIGINT UNSIGNED NOT NULL`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_inv_prop (property_id) REFERENCES properties(id)`, `fk_inv_branch (branch_id) REFERENCES branches(id)`, `fk_inv_outlet (outlet_id) REFERENCES restaurant_outlets(id) ON DELETE SET NULL`, `fk_inv_folio (guest_folio_id) REFERENCES guest_folios(id) ON DELETE RESTRICT`, `fk_inv_order (order_id) REFERENCES orders(id) ON DELETE RESTRICT`, `fk_inv_guest (guest_id) REFERENCES guests(id) ON DELETE SET NULL`, `fk_inv_void_user (voided_by) REFERENCES users(id) ON DELETE SET NULL`, `fk_inv_pdf (pdf_file_id) REFERENCES files(id) ON DELETE SET NULL`, `fk_inv_issued_by (issued_by) REFERENCES users(id)`
- **Unique Constraints:** `uq_inv_prop_num (property_id, invoice_number)`
- **Indexes:** `idx_inv_prop_date (property_id, issued_at, payment_status)`, `idx_inv_folio (guest_folio_id)`, `idx_inv_order (order_id)`
- **Relationships:** N:1 `guest_folios`, `orders`, `guests`; 1:N `invoice_items`, `payment_allocations`
- **Business Constraints:** `ISSUED` invoices are never deleted; cancellation requires `invoices:cancel` authorization, sets `status = 'VOIDED'` with `void_reason`, and writes `audit_logs`.

### 8.5 `invoice_items`
Immutable line items snapshotting SAC/HSN codes, taxable values, and GST split.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `invoice_id` `BIGINT UNSIGNED NOT NULL`
  - `source_type` `ENUM('ROOM_CHARGE','POS_ORDER_ITEM','SERVICE_CHARGE','OTHER') NOT NULL`
  - `source_id` `BIGINT UNSIGNED NULL`
  - `description` `VARCHAR(255) NOT NULL`
  - `sac_hsn_code` `VARCHAR(16) NOT NULL`
  - `quantity` `DECIMAL(10,2) NOT NULL`
  - `unit_price` `DECIMAL(12,2) NOT NULL`
  - `discount_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `taxable_amount` `DECIMAL(12,2) NOT NULL`
  - `cgst_rate` `DECIMAL(6,4) NOT NULL DEFAULT 0.0000`
  - `cgst_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `sgst_rate` `DECIMAL(6,4) NOT NULL DEFAULT 0.0000`
  - `sgst_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `igst_rate` `DECIMAL(6,4) NOT NULL DEFAULT 0.0000`
  - `igst_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `cess_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `line_total` `DECIMAL(12,2) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_ii_inv (invoice_id) REFERENCES invoices(id) ON DELETE CASCADE`
- **Unique Constraints:** None
- **Indexes:** `idx_ii_inv (invoice_id)`
- **Relationships:** N:1 `invoices`
- **Business Constraints:** Sum of `invoice_items` totals equals parent `invoices` totals (plus/minus `round_off`).

### 8.6 `payments`
Immutable payment receipts across all supported payment modes (never stores raw card PAN or CVV).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `branch_id` `BIGINT UNSIGNED NOT NULL`
  - `payment_number` `VARCHAR(40) NOT NULL`
  - `guest_id` `BIGINT UNSIGNED NULL`
  - `reservation_id` `BIGINT UNSIGNED NULL`
  - `guest_folio_id` `BIGINT UNSIGNED NULL`
  - `payment_method` `ENUM('CASH','CREDIT_CARD','DEBIT_CARD','UPI','BANK_TRANSFER','DIGITAL_WALLET','ONLINE_GATEWAY','CORPORATE_CREDIT') NOT NULL`
  - `amount` `DECIMAL(12,2) NOT NULL`
  - `refunded_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `currency` `CHAR(3) NOT NULL DEFAULT 'INR'`
  - `gateway_name` `VARCHAR(64) NULL`
  - `external_reference` `VARCHAR(120) NULL` (UPI UTR, auth code, gateway txn id — **never raw card/CVV**)
  - `card_last4` `CHAR(4) NULL`
  - `status` `ENUM('CAPTURED','PENDING','FAILED','REFUNDED','PARTIALLY_REFUNDED') NOT NULL DEFAULT 'CAPTURED'`
  - `idempotency_key` `VARCHAR(64) NOT NULL`
  - `received_at` `DATETIME(6) NOT NULL`
  - `received_by` `BIGINT UNSIGNED NOT NULL`
  - `notes` `VARCHAR(500) NULL`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_pay_prop (property_id) REFERENCES properties(id)`, `fk_pay_branch (branch_id) REFERENCES branches(id)`, `fk_pay_guest (guest_id) REFERENCES guests(id) ON DELETE SET NULL`, `fk_pay_res (reservation_id) REFERENCES reservations(id) ON DELETE SET NULL`, `fk_pay_folio (guest_folio_id) REFERENCES guest_folios(id) ON DELETE SET NULL`, `fk_pay_user (received_by) REFERENCES users(id)`
- **Unique Constraints:** `uq_pay_num (property_id, payment_number)`, `uq_pay_idem (property_id, idempotency_key)`
- **Indexes:** `idx_pay_prop_date (property_id, received_at, payment_method)`, `idx_pay_folio (guest_folio_id)`
- **Relationships:** 1:N `payment_allocations`, `refunds`, `cash_register_transactions`
- **Business Constraints:** `CHECK (amount > 0)`; `CHECK (refunded_amount <= amount)`; `uq_pay_idem` blocks duplicate payment submissions.

### 8.7 `payment_allocations`
Maps each payment (including partial or mixed-mode payments) to one or more `invoices`.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `payment_id` `BIGINT UNSIGNED NOT NULL`
  - `invoice_id` `BIGINT UNSIGNED NOT NULL`
  - `allocated_amount` `DECIMAL(12,2) NOT NULL`
  - `allocated_at` `DATETIME(6) NOT NULL`
  - `allocated_by` `BIGINT UNSIGNED NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_pa_pay (payment_id) REFERENCES payments(id)`, `fk_pa_inv (invoice_id) REFERENCES invoices(id)`, `fk_pa_user (allocated_by) REFERENCES users(id)`
- **Unique Constraints:** None
- **Indexes:** `idx_pa_pay (payment_id)`, `idx_pa_inv (invoice_id)`
- **Relationships:** M:N `payments` <-> `invoices`
- **Business Constraints:** `CHECK (allocated_amount > 0)`; total allocations per `payment_id` cannot exceed `payments.amount`.

### 8.8 `refunds`
Traceable refunds linked directly to the original captured payment and optional invoice/folio.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `payment_id` `BIGINT UNSIGNED NOT NULL`
  - `invoice_id` `BIGINT UNSIGNED NULL`
  - `refund_number` `VARCHAR(40) NOT NULL`
  - `amount` `DECIMAL(12,2) NOT NULL`
  - `refund_method` `ENUM('CASH','ORIGINAL_SOURCE','UPI','BANK_TRANSFER','CREDIT_NOTE') NOT NULL`
  - `external_reference` `VARCHAR(120) NULL`
  - `reason` `VARCHAR(500) NOT NULL`
  - `status` `ENUM('PROCESSED','PENDING','FAILED') NOT NULL DEFAULT 'PROCESSED'`
  - `idempotency_key` `VARCHAR(64) NOT NULL`
  - `approved_by` `BIGINT UNSIGNED NOT NULL`
  - `processed_by` `BIGINT UNSIGNED NOT NULL`
  - `refunded_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_ref_prop (property_id) REFERENCES properties(id)`, `fk_ref_pay (payment_id) REFERENCES payments(id)`, `fk_ref_inv (invoice_id) REFERENCES invoices(id) ON DELETE SET NULL`, `fk_ref_app (approved_by) REFERENCES users(id)`, `fk_ref_proc (processed_by) REFERENCES users(id)`
- **Unique Constraints:** `uq_ref_num (property_id, refund_number)`, `uq_ref_idem (property_id, idempotency_key)`
- **Indexes:** `idx_ref_pay (payment_id)`, `idx_ref_prop_date (property_id, refunded_at)`
- **Relationships:** N:1 `payments`, `invoices`, `users`
- **Business Constraints:** `CHECK (amount > 0)`; transactional check ensures `payments.refunded_amount + refund.amount <= payments.amount`.

### 8.9 `expenses`
Operational property/restaurant expenses for Net Operating Performance reporting.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `branch_id` `BIGINT UNSIGNED NOT NULL`
  - `outlet_id` `BIGINT UNSIGNED NULL`
  - `expense_number` `VARCHAR(40) NOT NULL`
  - `category` `VARCHAR(100) NOT NULL` (Utilities, Salaries, Maintenance, Marketing, Supplies, Vendor)
  - `vendor_name` `VARCHAR(150) NULL`
  - `expense_date` `DATE NOT NULL`
  - `amount` `DECIMAL(12,2) NOT NULL`
  - `tax_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `total_amount` `DECIMAL(12,2) NOT NULL`
  - `payment_method` `ENUM('CASH','BANK_TRANSFER','UPI','CARD','CHEQUE') NOT NULL`
  - `reference_no` `VARCHAR(100) NULL`
  - `receipt_file_id` `BIGINT UNSIGNED NULL`
  - `description` `VARCHAR(500) NULL`
  - `approved_by` `BIGINT UNSIGNED NULL`
  - `created_by` `BIGINT UNSIGNED NOT NULL`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_exp_prop (property_id) REFERENCES properties(id)`, `fk_exp_branch (branch_id) REFERENCES branches(id)`, `fk_exp_outlet (outlet_id) REFERENCES restaurant_outlets(id) ON DELETE SET NULL`, `fk_exp_file (receipt_file_id) REFERENCES files(id) ON DELETE SET NULL`, `fk_exp_app (approved_by) REFERENCES users(id) ON DELETE SET NULL`, `fk_exp_user (created_by) REFERENCES users(id)`
- **Unique Constraints:** `uq_exp_num (property_id, expense_number)`
- **Indexes:** `idx_exp_prop_date (property_id, expense_date, category)`
- **Relationships:** N:1 `properties`, `branches`, `restaurant_outlets`
- **Business Constraints:** `CHECK (total_amount >= 0)`.

### 8.10 `cash_registers`
Front desk & POS cash drawer shifts with opening/closing reconciliation.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `branch_id` `BIGINT UNSIGNED NOT NULL`
  - `outlet_id` `BIGINT UNSIGNED NULL`
  - `register_name` `VARCHAR(100) NOT NULL`
  - `opened_by` `BIGINT UNSIGNED NOT NULL`
  - `closed_by` `BIGINT UNSIGNED NULL`
  - `status` `ENUM('OPEN','CLOSED') NOT NULL DEFAULT 'OPEN'`
  - `opening_balance` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `expected_closing_balance` `DECIMAL(12,2) NULL`
  - `actual_closing_balance` `DECIMAL(12,2) NULL`
  - `variance_amount` `DECIMAL(12,2) NULL`
  - `opened_at` `DATETIME(6) NOT NULL`
  - `closed_at` `DATETIME(6) NULL`
  - `notes` `VARCHAR(500) NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_cr_prop (property_id) REFERENCES properties(id)`, `fk_cr_branch (branch_id) REFERENCES branches(id)`, `fk_cr_outlet (outlet_id) REFERENCES restaurant_outlets(id) ON DELETE SET NULL`, `fk_cr_open (opened_by) REFERENCES users(id)`, `fk_cr_close (closed_by) REFERENCES users(id) ON DELETE SET NULL`
- **Unique Constraints:** None
- **Indexes:** `idx_cr_status (property_id, branch_id, status)`
- **Relationships:** 1:N `cash_register_transactions`
- **Business Constraints:** Only one `OPEN` shift per `register_name` at a time.

### 8.11 `cash_register_transactions`
Immutable cash-in / cash-out ledger per register shift.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `cash_register_id` `BIGINT UNSIGNED NOT NULL`
  - `transaction_type` `ENUM('OPENING_FLOAT','CASH_SALE','CASH_REFUND','PAY_IN','PAY_OUT','CLOSING_COUNT') NOT NULL`
  - `payment_id` `BIGINT UNSIGNED NULL`
  - `refund_id` `BIGINT UNSIGNED NULL`
  - `amount` `DECIMAL(12,2) NOT NULL` (Signed: +inflow, -outflow)
  - `description` `VARCHAR(255) NOT NULL`
  - `created_by` `BIGINT UNSIGNED NOT NULL`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_crt_reg (cash_register_id) REFERENCES cash_registers(id)`, `fk_crt_pay (payment_id) REFERENCES payments(id)`, `fk_crt_ref (refund_id) REFERENCES refunds(id)`, `fk_crt_user (created_by) REFERENCES users(id)`
- **Unique Constraints:** None
- **Indexes:** `idx_crt_reg_time (cash_register_id, created_at)`
- **Relationships:** N:1 `cash_registers`, `payments`, `refunds`
- **Business Constraints:** Append-only cash drawer log.

---

## 9. Domain 7: Inventory & Procurement Tables (16 Tables)

### 9.1 `inventory_categories`
Classifications (Food Ingredients, Beverages, Restaurant Consumables, Hotel Amenities, Cleaning Supplies, Kitchen Supplies, General Store).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `organization_id` `BIGINT UNSIGNED NOT NULL`
  - `parent_id` `BIGINT UNSIGNED NULL`
  - `name` `VARCHAR(100) NOT NULL`
  - `category_type` `ENUM('FOOD','BEVERAGE','RESTAURANT_CONSUMABLE','HOTEL_AMENITY','CLEANING_SUPPLY','KITCHEN_SUPPLY','GENERAL_STORE') NOT NULL`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_ic_org (organization_id) REFERENCES organizations(id)`, `fk_ic_parent (parent_id) REFERENCES inventory_categories(id) ON DELETE SET NULL`
- **Unique Constraints:** `uq_ic_org_name (organization_id, name)`
- **Indexes:** `idx_ic_org (organization_id, category_type)`
- **Relationships:** 1:N `inventory_items`
- **Business Constraints:** Prevents deletion if active items reference category.

### 9.2 `inventory_items`
Master catalog of stock-tracked items.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `organization_id` `BIGINT UNSIGNED NOT NULL`
  - `category_id` `BIGINT UNSIGNED NOT NULL`
  - `sku` `VARCHAR(64) NOT NULL`
  - `name` `VARCHAR(150) NOT NULL`
  - `unit_of_measure` `ENUM('KG','GRAM','LITER','ML','PIECE','PACK','BOTTLE','BOX','DOZEN') NOT NULL`
  - `reorder_level` `DECIMAL(12,3) NOT NULL DEFAULT 0.000`
  - `reorder_quantity` `DECIMAL(12,3) NOT NULL DEFAULT 0.000`
  - `standard_cost` `DECIMAL(14,4) NOT NULL DEFAULT 0.0000`
  - `track_expiry` `TINYINT(1) NOT NULL DEFAULT 0`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
  - `deleted_at` `DATETIME(6) NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_ii_org (organization_id) REFERENCES organizations(id)`, `fk_ii_cat (category_id) REFERENCES inventory_categories(id)`
- **Unique Constraints:** `uq_ii_org_sku (organization_id, sku)`
- **Indexes:** `idx_ii_cat (category_id, is_active)`
- **Relationships:** N:1 `inventory_categories`; 1:N `stock_balances`, `inventory_batches`, `stock_movements`, `recipe_items`
- **Business Constraints:** `reorder_level >= 0`; `standard_cost >= 0`.

### 9.3 `stock_balances` (Supporting Table)
Row-lockable current on-hand quantity per branch and item for fast lookups & concurrency safety.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `branch_id` `BIGINT UNSIGNED NOT NULL`
  - `inventory_item_id` `BIGINT UNSIGNED NOT NULL`
  - `quantity_on_hand` `DECIMAL(12,3) NOT NULL DEFAULT 0.000`
  - `reserved_quantity` `DECIMAL(12,3) NOT NULL DEFAULT 0.000`
  - `average_unit_cost` `DECIMAL(14,4) NOT NULL DEFAULT 0.0000`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_sb_prop (property_id) REFERENCES properties(id)`, `fk_sb_branch (branch_id) REFERENCES branches(id)`, `fk_sb_item (inventory_item_id) REFERENCES inventory_items(id)`
- **Unique Constraints:** `uq_sb_branch_item (branch_id, inventory_item_id)`
- **Indexes:** `idx_sb_prop (property_id, quantity_on_hand)`
- **Relationships:** N:1 `branches`, `inventory_items`
- **Business Constraints:** Locked via `SELECT ... FOR UPDATE` on every stock deduction/addition; blocks negative `quantity_on_hand` unless outlet/system `allow_negative_stock = 1`.

### 9.4 `inventory_batches` (Supporting Expiry Tracking Table)
Lot/expiry tracking for perishable ingredients and consumables.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `branch_id` `BIGINT UNSIGNED NOT NULL`
  - `inventory_item_id` `BIGINT UNSIGNED NOT NULL`
  - `batch_number` `VARCHAR(64) NOT NULL`
  - `expiry_date` `DATE NULL`
  - `received_quantity` `DECIMAL(12,3) NOT NULL`
  - `remaining_quantity` `DECIMAL(12,3) NOT NULL`
  - `unit_cost` `DECIMAL(14,4) NOT NULL`
  - `grn_id` `BIGINT UNSIGNED NULL`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_ib_branch (branch_id) REFERENCES branches(id)`, `fk_ib_item (inventory_item_id) REFERENCES inventory_items(id)`
- **Unique Constraints:** `uq_ib_branch_item_batch (branch_id, inventory_item_id, batch_number)`
- **Indexes:** `idx_ib_expiry (branch_id, expiry_date, remaining_quantity)`
- **Relationships:** N:1 `branches`, `inventory_items`
- **Business Constraints:** FEFO (First-Expired, First-Out) selection when deducting expiry-tracked items.

### 9.5 `suppliers`
Vendor directory for procurement and vendor payments.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `organization_id` `BIGINT UNSIGNED NOT NULL`
  - `code` `VARCHAR(32) NOT NULL`
  - `name` `VARCHAR(150) NOT NULL`
  - `contact_person` `VARCHAR(120) NULL`
  - `phone` `VARCHAR(30) NOT NULL`
  - `email` `VARCHAR(150) NULL`
  - `gstin` `VARCHAR(15) NULL`
  - `address` `VARCHAR(255) NULL`
  - `payment_terms_days` `INT UNSIGNED NOT NULL DEFAULT 30`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
  - `deleted_at` `DATETIME(6) NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_sup_org (organization_id) REFERENCES organizations(id)`
- **Unique Constraints:** `uq_sup_org_code (organization_id, code)`
- **Indexes:** `idx_sup_org_name (organization_id, name, is_active)`
- **Relationships:** 1:N `purchase_orders`, `vendor_payments`
- **Business Constraints:** Soft-delete blocked while open POs or unpaid balances exist.

### 9.6 `purchase_orders`
Procurement orders to suppliers.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `branch_id` `BIGINT UNSIGNED NOT NULL`
  - `supplier_id` `BIGINT UNSIGNED NOT NULL`
  - `po_number` `VARCHAR(40) NOT NULL`
  - `status` `ENUM('DRAFT','PENDING_APPROVAL','APPROVED','PARTIALLY_RECEIVED','RECEIVED','CANCELLED') NOT NULL DEFAULT 'DRAFT'`
  - `order_date` `DATE NOT NULL`
  - `expected_delivery_date` `DATE NULL`
  - `subtotal` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `tax_amount` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `grand_total` `DECIMAL(12,2) NOT NULL DEFAULT 0.00`
  - `notes` `VARCHAR(500) NULL`
  - `approved_by` `BIGINT UNSIGNED NULL`
  - `approved_at` `DATETIME(6) NULL`
  - `created_by` `BIGINT UNSIGNED NOT NULL`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_po_prop (property_id) REFERENCES properties(id)`, `fk_po_branch (branch_id) REFERENCES branches(id)`, `fk_po_sup (supplier_id) REFERENCES suppliers(id)`, `fk_po_app (approved_by) REFERENCES users(id) ON DELETE SET NULL`, `fk_po_user (created_by) REFERENCES users(id)`
- **Unique Constraints:** `uq_po_num (property_id, po_number)`
- **Indexes:** `idx_po_sup_status (supplier_id, status, order_date)`
- **Relationships:** N:1 `suppliers`, `branches`; 1:N `purchase_order_items`, `goods_received_notes`, `vendor_payments`
- **Business Constraints:** GRNs can only be created against `APPROVED` or `PARTIALLY_RECEIVED` POs.

### 9.7 `purchase_order_items`
Ordered items and quantities on a purchase order.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `purchase_order_id` `BIGINT UNSIGNED NOT NULL`
  - `inventory_item_id` `BIGINT UNSIGNED NOT NULL`
  - `ordered_quantity` `DECIMAL(12,3) NOT NULL`
  - `received_quantity` `DECIMAL(12,3) NOT NULL DEFAULT 0.000`
  - `unit_price` `DECIMAL(14,4) NOT NULL`
  - `tax_rate` `DECIMAL(6,4) NOT NULL DEFAULT 0.0000`
  - `line_total` `DECIMAL(12,2) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_poi_po (purchase_order_id) REFERENCES purchase_orders(id) ON DELETE CASCADE`, `fk_poi_item (inventory_item_id) REFERENCES inventory_items(id)`
- **Unique Constraints:** `uq_poi_po_item (purchase_order_id, inventory_item_id)`
- **Indexes:** `idx_poi_item (inventory_item_id)`
- **Relationships:** N:1 `purchase_orders`, `inventory_items`
- **Business Constraints:** `CHECK (ordered_quantity > 0)`.

### 9.8 `goods_received_notes`
Records physical delivery of goods against a PO or direct purchase.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `branch_id` `BIGINT UNSIGNED NOT NULL`
  - `purchase_order_id` `BIGINT UNSIGNED NULL`
  - `supplier_id` `BIGINT UNSIGNED NOT NULL`
  - `grn_number` `VARCHAR(40) NOT NULL`
  - `supplier_invoice_no` `VARCHAR(64) NULL`
  - `received_date` `DATE NOT NULL`
  - `total_amount` `DECIMAL(12,2) NOT NULL`
  - `notes` `VARCHAR(500) NULL`
  - `received_by` `BIGINT UNSIGNED NOT NULL`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_grn_prop (property_id) REFERENCES properties(id)`, `fk_grn_branch (branch_id) REFERENCES branches(id)`, `fk_grn_po (purchase_order_id) REFERENCES purchase_orders(id) ON DELETE RESTRICT`, `fk_grn_sup (supplier_id) REFERENCES suppliers(id)`, `fk_grn_user (received_by) REFERENCES users(id)`
- **Unique Constraints:** `uq_grn_num (property_id, grn_number)`
- **Indexes:** `idx_grn_po (purchase_order_id)`, `idx_grn_sup_date (supplier_id, received_date)`
- **Relationships:** N:1 `purchase_orders`, `suppliers`; 1:N `goods_received_note_items`
- **Business Constraints:** Posting a GRN atomically updates `stock_balances`, inserts `inventory_batches`, updates `purchase_order_items.received_quantity`, and inserts `stock_movements`.

### 9.9 `goods_received_note_items` (Supporting Normalized GRN Lines)
Line-item breakdown of received quantities, unit costs, and batch/expiry metadata.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `grn_id` `BIGINT UNSIGNED NOT NULL`
  - `purchase_order_item_id` `BIGINT UNSIGNED NULL`
  - `inventory_item_id` `BIGINT UNSIGNED NOT NULL`
  - `received_quantity` `DECIMAL(12,3) NOT NULL`
  - `unit_cost` `DECIMAL(14,4) NOT NULL`
  - `batch_number` `VARCHAR(64) NULL`
  - `expiry_date` `DATE NULL`
  - `line_total` `DECIMAL(12,2) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_grni_grn (grn_id) REFERENCES goods_received_notes(id) ON DELETE CASCADE`, `fk_grni_poi (purchase_order_item_id) REFERENCES purchase_order_items(id) ON DELETE SET NULL`, `fk_grni_item (inventory_item_id) REFERENCES inventory_items(id)`
- **Unique Constraints:** None
- **Indexes:** `idx_grni_grn (grn_id)`
- **Relationships:** N:1 `goods_received_notes`, `inventory_items`
- **Business Constraints:** `CHECK (received_quantity > 0)`.

### 9.10 `vendor_payments` (Supporting Table)
Tracks disbursements against supplier GRNs / POs.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `supplier_id` `BIGINT UNSIGNED NOT NULL`
  - `purchase_order_id` `BIGINT UNSIGNED NULL`
  - `grn_id` `BIGINT UNSIGNED NULL`
  - `payment_number` `VARCHAR(40) NOT NULL`
  - `payment_date` `DATE NOT NULL`
  - `amount` `DECIMAL(12,2) NOT NULL`
  - `payment_method` `ENUM('CASH','BANK_TRANSFER','UPI','CHEQUE','CARD') NOT NULL`
  - `reference_no` `VARCHAR(100) NULL`
  - `notes` `VARCHAR(500) NULL`
  - `paid_by` `BIGINT UNSIGNED NOT NULL`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_vp_prop (property_id) REFERENCES properties(id)`, `fk_vp_sup (supplier_id) REFERENCES suppliers(id)`, `fk_vp_po (purchase_order_id) REFERENCES purchase_orders(id) ON DELETE SET NULL`, `fk_vp_grn (grn_id) REFERENCES goods_received_notes(id) ON DELETE SET NULL`, `fk_vp_user (paid_by) REFERENCES users(id)`
- **Unique Constraints:** `uq_vp_num (property_id, payment_number)`
- **Indexes:** `idx_vp_sup_date (supplier_id, payment_date)`
- **Relationships:** N:1 `suppliers`, `purchase_orders`, `goods_received_notes`
- **Business Constraints:** `CHECK (amount > 0)`.

### 9.11 `recipes`
Defines ingredient consumption for a menu item (or specific variant).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `outlet_id` `BIGINT UNSIGNED NOT NULL`
  - `menu_item_id` `BIGINT UNSIGNED NOT NULL`
  - `menu_variant_id` `BIGINT UNSIGNED NULL`
  - `yield_quantity` `DECIMAL(10,2) NOT NULL DEFAULT 1.00`
  - `instructions` `TEXT NULL`
  - `is_active` `TINYINT(1) NOT NULL DEFAULT 1`
  - `created_at` `DATETIME(6) NOT NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_rec_outlet (outlet_id) REFERENCES restaurant_outlets(id)`, `fk_rec_mi (menu_item_id) REFERENCES menu_items(id) ON DELETE CASCADE`, `fk_rec_mv (menu_variant_id) REFERENCES menu_variants(id) ON DELETE CASCADE`
- **Unique Constraints:** `uq_rec_item_variant (menu_item_id, menu_variant_id)`
- **Indexes:** `idx_rec_outlet (outlet_id, is_active)`
- **Relationships:** N:1 `menu_items`, `menu_variants`; 1:N `recipe_items`
- **Business Constraints:** `yield_quantity > 0`.

### 9.12 `recipe_items`
Ingredient quantities required per recipe yield.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `recipe_id` `BIGINT UNSIGNED NOT NULL`
  - `inventory_item_id` `BIGINT UNSIGNED NOT NULL`
  - `quantity` `DECIMAL(12,4) NOT NULL` (In `inventory_items.unit_of_measure`)
  - `wastage_factor_percent` `DECIMAL(5,2) NOT NULL DEFAULT 0.00`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_reci_rec (recipe_id) REFERENCES recipes(id) ON DELETE CASCADE`, `fk_reci_item (inventory_item_id) REFERENCES inventory_items(id)`
- **Unique Constraints:** `uq_reci_rec_item (recipe_id, inventory_item_id)`
- **Indexes:** `idx_reci_item (inventory_item_id)`
- **Relationships:** N:1 `recipes`, `inventory_items`
- **Business Constraints:** `CHECK (quantity > 0)`.

### 9.13 `stock_movements`
Immutable audit ledger of every inventory change across the ERP.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `branch_id` `BIGINT UNSIGNED NOT NULL`
  - `inventory_item_id` `BIGINT UNSIGNED NOT NULL`
  - `batch_id` `BIGINT UNSIGNED NULL`
  - `movement_type` `ENUM('PURCHASE_GRN','SALE_DEDUCTION','ORDER_CANCEL_REVERSAL','TRANSFER_OUT','TRANSFER_IN','ADJUSTMENT_ADD','ADJUSTMENT_SUB','WASTAGE','OPENING_STOCK') NOT NULL`
  - `reference_type` `VARCHAR(50) NOT NULL` (e.g., `'ORDER_ITEM'`, `'GRN'`, `'ADJUSTMENT'`, `'TRANSFER'`)
  - `reference_id` `BIGINT UNSIGNED NOT NULL`
  - `quantity_change` `DECIMAL(12,3) NOT NULL` (Signed: +in, -out)
  - `balance_after` `DECIMAL(12,3) NOT NULL`
  - `unit_cost` `DECIMAL(14,4) NOT NULL`
  - `notes` `VARCHAR(255) NULL`
  - `created_by` `BIGINT UNSIGNED NOT NULL`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_sm_prop (property_id) REFERENCES properties(id)`, `fk_sm_branch (branch_id) REFERENCES branches(id)`, `fk_sm_item (inventory_item_id) REFERENCES inventory_items(id)`, `fk_sm_batch (batch_id) REFERENCES inventory_batches(id) ON DELETE SET NULL`, `fk_sm_user (created_by) REFERENCES users(id)`
- **Unique Constraints:** `uq_sm_idempotent (branch_id, movement_type, reference_type, reference_id, inventory_item_id)` (Prevents duplicate recipe deductions on retries)
- **Indexes:** `idx_sm_item_time (branch_id, inventory_item_id, created_at)`, `idx_sm_ref (reference_type, reference_id)`
- **Relationships:** N:1 `inventory_items`, `branches`, `inventory_batches`
- **Business Constraints:** Strictly append-only; order cancellation reverses via `ORDER_CANCEL_REVERSAL` rather than deleting `SALE_DEDUCTION`.

### 9.14 `inventory_adjustments`
Manual stock counts, shrinkage, spoilage, and wastage records.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `branch_id` `BIGINT UNSIGNED NOT NULL`
  - `inventory_item_id` `BIGINT UNSIGNED NOT NULL`
  - `batch_id` `BIGINT UNSIGNED NULL`
  - `adjustment_type` `ENUM('PHYSICAL_COUNT','WASTAGE','EXPIRY','DAMAGE','INTERNAL_USE') NOT NULL`
  - `quantity_delta` `DECIMAL(12,3) NOT NULL`
  - `reason` `VARCHAR(500) NOT NULL`
  - `approved_by` `BIGINT UNSIGNED NULL`
  - `created_by` `BIGINT UNSIGNED NOT NULL`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_ia_prop (property_id) REFERENCES properties(id)`, `fk_ia_branch (branch_id) REFERENCES branches(id)`, `fk_ia_item (inventory_item_id) REFERENCES inventory_items(id)`, `fk_ia_batch (batch_id) REFERENCES inventory_batches(id) ON DELETE SET NULL`, `fk_ia_app (approved_by) REFERENCES users(id) ON DELETE SET NULL`, `fk_ia_user (created_by) REFERENCES users(id)`
- **Unique Constraints:** None
- **Indexes:** `idx_ia_branch_time (branch_id, adjustment_type, created_at)`
- **Relationships:** N:1 `inventory_items`, `branches`
- **Business Constraints:** Every adjustment atomically updates `stock_balances` and writes `stock_movements`.

### 9.15 `stock_transfers` (Supporting Inter-Branch Transfer Table)
Tracks stock movement between branches/stores.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `organization_id` `BIGINT UNSIGNED NOT NULL`
  - `from_branch_id` `BIGINT UNSIGNED NOT NULL`
  - `to_branch_id` `BIGINT UNSIGNED NOT NULL`
  - `transfer_number` `VARCHAR(40) NOT NULL`
  - `status` `ENUM('DRAFT','DISPATCHED','RECEIVED','CANCELLED') NOT NULL DEFAULT 'DRAFT'`
  - `dispatched_at` `DATETIME(6) NULL`
  - `received_at` `DATETIME(6) NULL`
  - `created_by` `BIGINT UNSIGNED NOT NULL`
  - `received_by` `BIGINT UNSIGNED NULL`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_st_org (organization_id) REFERENCES organizations(id)`, `fk_st_from (from_branch_id) REFERENCES branches(id)`, `fk_st_to (to_branch_id) REFERENCES branches(id)`, `fk_st_user (created_by) REFERENCES users(id)`, `fk_st_rec (received_by) REFERENCES users(id) ON DELETE SET NULL`
- **Unique Constraints:** `uq_st_num (organization_id, transfer_number)`
- **Indexes:** `idx_st_branches (from_branch_id, to_branch_id, status)`
- **Relationships:** 1:N `stock_transfer_items`
- **Business Constraints:** `CHECK (from_branch_id <> to_branch_id)`.

### 9.16 `stock_transfer_items` (Supporting Table)
Line items for inter-branch stock transfers.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `stock_transfer_id` `BIGINT UNSIGNED NOT NULL`
  - `inventory_item_id` `BIGINT UNSIGNED NOT NULL`
  - `quantity` `DECIMAL(12,3) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_sti_st (stock_transfer_id) REFERENCES stock_transfers(id) ON DELETE CASCADE`, `fk_sti_item (inventory_item_id) REFERENCES inventory_items(id)`
- **Unique Constraints:** `uq_sti_st_item (stock_transfer_id, inventory_item_id)`
- **Indexes:** None beyond UK
- **Relationships:** N:1 `stock_transfers`, `inventory_items`
- **Business Constraints:** `CHECK (quantity > 0)`.

---

## 10. Domain 8: System & Infrastructure Tables (5 Tables)

### 10.1 `notifications`
In-app alerts and outbound Email/SMS/WhatsApp notification queue log.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `organization_id` `BIGINT UNSIGNED NOT NULL`
  - `property_id` `BIGINT UNSIGNED NULL`
  - `user_id` `BIGINT UNSIGNED NULL`
  - `channel` `ENUM('IN_APP','EMAIL','SMS','WHATSAPP') NOT NULL DEFAULT 'IN_APP'`
  - `event_type` `VARCHAR(80) NOT NULL`
  - `recipient` `VARCHAR(150) NULL`
  - `title` `VARCHAR(200) NOT NULL`
  - `body` `TEXT NOT NULL`
  - `status` `ENUM('PENDING','SENT','FAILED','READ') NOT NULL DEFAULT 'PENDING'`
  - `read_at` `DATETIME(6) NULL`
  - `sent_at` `DATETIME(6) NULL`
  - `error_message` `VARCHAR(500) NULL`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_not_org (organization_id) REFERENCES organizations(id)`, `fk_not_prop (property_id) REFERENCES properties(id) ON DELETE CASCADE`, `fk_not_user (user_id) REFERENCES users(id) ON DELETE CASCADE`
- **Unique Constraints:** None
- **Indexes:** `idx_not_user_unread (user_id, status, created_at)`, `idx_not_dispatch (channel, status)`
- **Relationships:** N:1 `users`, `properties`
- **Business Constraints:** Outbound channels dispatched asynchronously via Celery.

### 10.2 `settings`
Hierarchical key-value configuration (organization, property, or outlet level).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `organization_id` `BIGINT UNSIGNED NOT NULL`
  - `property_id` `BIGINT UNSIGNED NULL`
  - `outlet_id` `BIGINT UNSIGNED NULL`
  - `setting_key` `VARCHAR(100) NOT NULL`
  - `setting_value` `JSON NOT NULL`
  - `is_encrypted` `TINYINT(1) NOT NULL DEFAULT 0`
  - `updated_by` `BIGINT UNSIGNED NULL`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_set_org (organization_id) REFERENCES organizations(id)`, `fk_set_prop (property_id) REFERENCES properties(id) ON DELETE CASCADE`, `fk_set_outlet (outlet_id) REFERENCES restaurant_outlets(id) ON DELETE CASCADE`, `fk_set_user (updated_by) REFERENCES users(id) ON DELETE SET NULL`
- **Unique Constraints:** `uq_set_scope_key (organization_id, property_id, outlet_id, setting_key)`
- **Indexes:** `idx_set_key (setting_key)`
- **Relationships:** N:1 `organizations`, `properties`, `restaurant_outlets`
- **Business Constraints:** Encrypted settings never returned in plaintext on general settings reads.

### 10.3 `document_sequences`
Atomic, gap-free document numbering counters (Booking Ref, Folio, Invoice, Payment, KOT, PO, GRN).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `property_id` `BIGINT UNSIGNED NOT NULL`
  - `doc_type` `ENUM('BOOKING','CHECKIN_SLIP','FOLIO','INVOICE','PAYMENT','REFUND','ORDER','KOT','PO','GRN','EXPENSE','TRANSFER','GUEST','VENDOR_PAYMENT') NOT NULL`
  - `fiscal_year` `VARCHAR(16) NOT NULL` (e.g., `'2026-27'` or `'GLOBAL'`)
  - `prefix` `VARCHAR(24) NOT NULL`
  - `next_number` `BIGINT UNSIGNED NOT NULL DEFAULT 1`
  - `padding` `TINYINT UNSIGNED NOT NULL DEFAULT 5`
  - `updated_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_ds_prop (property_id) REFERENCES properties(id)`
- **Unique Constraints:** `uq_ds_prop_type_fy (property_id, doc_type, fiscal_year)`
- **Indexes:** None beyond UK
- **Relationships:** N:1 `properties`
- **Business Constraints:** Always acquired with `SELECT ... FOR UPDATE` inside the creating transaction before committing.

### 10.4 `files`
Metadata registry for uploaded images, guest ID proofs, expense receipts, and generated invoice PDFs.
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `organization_id` `BIGINT UNSIGNED NOT NULL`
  - `property_id` `BIGINT UNSIGNED NULL`
  - `storage_backend` `ENUM('LOCAL','S3') NOT NULL DEFAULT 'LOCAL'`
  - `storage_path` `VARCHAR(500) NOT NULL`
  - `original_filename` `VARCHAR(255) NOT NULL`
  - `mime_type` `VARCHAR(100) NOT NULL`
  - `size_bytes` `BIGINT UNSIGNED NOT NULL`
  - `sha256_checksum` `CHAR(64) NOT NULL`
  - `is_sensitive` `TINYINT(1) NOT NULL DEFAULT 0`
  - `uploaded_by` `BIGINT UNSIGNED NULL`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_file_org (organization_id) REFERENCES organizations(id)`, `fk_file_prop (property_id) REFERENCES properties(id) ON DELETE SET NULL`, `fk_file_user (uploaded_by) REFERENCES users(id) ON DELETE SET NULL`
- **Unique Constraints:** `uq_file_path (storage_path)`
- **Indexes:** `idx_file_org_sens (organization_id, is_sensitive, created_at)`
- **Relationships:** Referenced by `room_images`, `guest_documents`, `menu_items`, `invoices`, `expenses`
- **Business Constraints:** `is_sensitive = 1` files are never served via public static routes; always streamed through RBAC-checked API handlers.

### 10.5 `background_jobs`
Tracks asynchronous Celery tasks (Night Audit, Bulk Exports, Automated Backups, Notification Batches).
- **Columns:**
  - `id` `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT`
  - `organization_id` `BIGINT UNSIGNED NULL`
  - `property_id` `BIGINT UNSIGNED NULL`
  - `celery_task_id` `VARCHAR(64) NOT NULL`
  - `job_type` `VARCHAR(80) NOT NULL`
  - `status` `ENUM('QUEUED','RUNNING','SUCCEEDED','FAILED','CANCELLED') NOT NULL DEFAULT 'QUEUED'`
  - `payload_json` `JSON NULL`
  - `result_json` `JSON NULL`
  - `error_message` `TEXT NULL`
  - `triggered_by` `BIGINT UNSIGNED NULL`
  - `started_at` `DATETIME(6) NULL`
  - `finished_at` `DATETIME(6) NULL`
  - `created_at` `DATETIME(6) NOT NULL`
- **Primary Key:** `PK (id)`
- **Foreign Keys:** `fk_bj_org (organization_id) REFERENCES organizations(id) ON DELETE SET NULL`, `fk_bj_prop (property_id) REFERENCES properties(id) ON DELETE SET NULL`, `fk_bj_user (triggered_by) REFERENCES users(id) ON DELETE SET NULL`
- **Unique Constraints:** `uq_bj_celery_id (celery_task_id)`
- **Indexes:** `idx_bj_type_status (job_type, status, created_at)`
- **Relationships:** N:1 `organizations`, `properties`, `users`
- **Business Constraints:** Provides observable job status polling for long-running exports and scheduled backups.

---

## 11. Deferred Cross-Table Foreign Key Note

Because `restaurant_tables.current_order_id` references `orders(id)` and `orders.table_id` references `restaurant_tables(id)`, the Alembic initial migration will create both tables first and attach `fk_rtbl_current_order (current_order_id) REFERENCES orders(id) ON DELETE SET NULL` via `ALTER TABLE` immediately afterward.
