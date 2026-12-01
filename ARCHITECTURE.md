# Hotel & Restaurant Management ERP — Technical Architecture (Phase 1)

## 1. Executive Summary

This document defines the production architecture for the **Hotel & Restaurant Management ERP**—a unified Property Management System (PMS), Housekeeping & Maintenance module, Multi-Outlet Restaurant & Table Management system, Touch POS, Real-Time Kitchen Display System (KDS), Unified GST-Compliant Billing & Accounting engine, and Recipe-Linked Inventory & Procurement platform.

### Core Architectural Tenets
1. **Strict Frontend/Backend Separation:** Next.js (App Router) communicates exclusively with FastAPI over versioned REST (`/api/v1/*`) and WebSocket (`/ws/v1/*`) endpoints. The frontend never accesses MySQL or Redis directly.
2. **Backend-Enforced Business Logic & RBAC:** All pricing, tax, availability locking, folio transfers, stock deductions, and permission checks (`resource:action`) are enforced inside FastAPI service-layer transactions.
3. **Zero-Float Financial Arithmetic:** All monetary values use `Decimal` in Python and `DECIMAL(12,2)` (or `DECIMAL(14,4)` for unit costs/tax rates) in MySQL.
4. **Concurrency & Idempotency First:** Room double-booking, duplicate KOTs, duplicate payments, and duplicate recipe stock deductions are prevented at both database constraint level and transactional locking / idempotency-key level.
5. **Multi-Tenant / Multi-Property Ready:** Every operational table scopes cleanly to `organization_id`, `property_id`, `branch_id`, and (for dining) `outlet_id`.

---

## 2. System Architecture Diagram

```mermaid
flowchart TB
    subgraph Clients["Client Layer"]
        WEB["Next.js Web App (Admin, Front Desk, POS, Housekeeping)"]
        KDS_UI["Next.js KDS Display (Kitchen Stations)"]
        MOBILE["Future Mobile Apps / QR Ordering"]
    end

    subgraph Edge["Edge & Proxy"]
        NGINX["Nginx Reverse Proxy (TLS, Rate Limiting, Static/Media, WS Upgrade)"]
    end

    subgraph Backend["FastAPI Backend Cluster (Python 3.12+)"]
        API["REST Routers (/api/v1)"]
        WS["WebSocket Gateway (/ws/v1)"]
        AUTH["Auth & RBAC Middleware (JWT + Refresh Rotation)"]
        SVC["Domain Services & Transaction Boundaries"]
        REPO["Repositories (SQLAlchemy 2.0 Async)"]
    end

    subgraph AsyncWorkers["Background Processing"]
        CELERY["Celery Workers (PDF Invoices, Reports, Notifications, Backups)"]
        BEAT["Celery Beat (Night Audit, Expiry Alerts, Cleanup)"]
    end

    subgraph Data["Data & Messaging Layer"]
        MYSQL["MySQL 8+ InnoDB (Primary Relational Store)"]
        REDIS["Redis (Cache, Rate Limits, Celery Broker, WS Pub/Sub)"]
        STORAGE["Object / Local Secure File Storage (Guest IDs, Invoices, Images)"]
    end

    WEB -->|HTTPS REST| NGINX
    KDS_UI -->|HTTPS + WSS| NGINX
    MOBILE -->|HTTPS REST| NGINX

    NGINX -->|/api/v1/*| API
    NGINX -->|/ws/v1/*| WS

    API --> AUTH --> SVC --> REPO --> MYSQL
    WS <--> REDIS
    WS --> SVC
    SVC --> REDIS
    SVC --> STORAGE

    CELERY <--> REDIS
    BEAT --> REDIS
    CELERY --> MYSQL
    CELERY --> STORAGE
```

---

## 3. Technology Stack Breakdown

| Layer | Technology | Role |
|---|---|---|
| **Frontend UI** | Next.js (App Router), React, TypeScript | SSR/CSR hybrid enterprise app, modular route groups (`(auth)`, `(erp)`, `(kds)`, `(pos)`) |
| **Styling & Components** | Tailwind CSS, Shadcn/UI, Radix UI, Lucide Icons, Framer Motion | Accessible luxury hospitality UI with light/dark theme tokens |
| **Forms & Validation** | React Hook Form + Zod | Schema-driven client validation mirroring Pydantic contracts |
| **State & Data** | TanStack Query + Zustand | Server-state caching/invalidation + lightweight UI/POS cart state |
| **Charts** | Recharts | Executive KPIs, occupancy trends, revenue breakdowns |
| **Backend API** | Python 3.12+, FastAPI, Pydantic v2 | Async REST APIs, strict request/response schemas, OpenAPI 3.1 |
| **ORM & Migrations** | SQLAlchemy 2.0 (Async) + Alembic | Clean repository layer + versioned schema migrations |
| **Database** | MySQL 8+ (InnoDB) | ACID transactions, row locks (`SELECT ... FOR UPDATE`), `DECIMAL` precision |
| **Cache & Broker** | Redis 7+ | JWT blacklist/session tracking, rate limiting, WS Pub/Sub fanout, Celery broker |
| **Task Queue** | Celery + Celery Beat | Async PDF generation, notifications (Email/SMS/WhatsApp), scheduled night-audit & alerts |
| **Infrastructure** | Docker, Docker Compose, Nginx | Containerized services, TLS termination, WS upgrade, automated backups |

---

## 4. Clean Backend Architecture

Each backend domain follows a strict 4-layer separation:

```text
HTTP / WS Request
   │
   ▼
1. Router Layer (`app/api/v1/routers/*.py`)
   - Request parsing via Pydantic schemas
   - Authentication & RBAC dependency (`Depends(require_permission("reservations:create"))`)
   - Idempotency key extraction
   - Maps domain exceptions to standardized HTTP responses
   │
   ▼
2. Service Layer (`app/services/*.py`)
   - Owns business rules, state transitions, cross-module orchestration
   - Owns database transaction boundaries (`async with uow:`)
   - Publishes domain events (e.g., `kitchen.ticket.created`) after commit
   │
   ▼
3. Repository Layer (`app/repositories/*.py`)
   - Encapsulates SQLAlchemy 2.0 queries, eager loading, row-level locking
   - Zero business logic; returns ORM models or typed projections
   │
   ▼
4. Model & Schema Layers (`app/models/*.py`, `app/schemas/*.py`)
   - SQLAlchemy declarative models + MySQL constraints
   - Strict Pydantic input/output DTOs (never expose ORM models directly)
```

### Centralized Exception & Response Handling
- Every unhandled or domain exception passes through global FastAPI exception handlers returning a deterministic envelope:
  ```json
  {
    "success": false,
    "error": {
      "code": "RESERVATION_OVERLAP",
      "message": "Room 204 is already allocated for 2026-12-05.",
      "details": {}
    },
    "request_id": "req_01J..."
  }
  ```

---

## 5. Project Folder Structure

```text
sun-view/
├── ARCHITECTURE.md
├── DATABASE_SCHEMA.md
├── API_DOCUMENTATION.md
├── DEVELOPMENT_STATUS.md
├── .env.example
├── docker-compose.yml                  # (Phase 9 / Phase 2 local dev)
├── infra/
│   ├── nginx/
│   │   └── nginx.conf
│   ├── mysql/
│   │   └── my.cnf
│   └── scripts/
│       ├── backup_mysql.sh
│       └── restore_mysql.sh
├── backend/
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   ├── app/
│   │   ├── main.py                     # FastAPI app factory, lifespan, middleware
│   │   ├── core/
│   │   │   ├── config.py               # Pydantic BaseSettings from env
│   │   │   ├── database.py             # Async engine, session factory, UoW
│   │   │   ├── redis.py                # Redis client & pub/sub helpers
│   │   │   ├── security.py             # Argon2id hashing, JWT, refresh rotation
│   │   │   ├── permissions.py          # RBAC dependencies & permission catalog
│   │   │   ├── exceptions.py           # Domain exceptions & global handlers
│   │   │   ├── logging.py              # Structured JSON logging + request_id
│   │   │   └── decimal_utils.py        # Rounding (ROUND_HALF_UP) & tax helpers
│   │   ├── models/                     # SQLAlchemy 2.0 models by domain
│   │   │   ├── base.py                 # Mixins (TimestampMixin, SoftDeleteMixin, TenantMixin)
│   │   │   ├── auth.py                 # orgs, properties, branches, users, roles, perms, tokens, audit
│   │   │   ├── hotel.py                # room_types, rooms, guests, reservations, folios, check-in/out
│   │   │   ├── housekeeping.py         # tasks, inspections, maintenance
│   │   │   ├── restaurant.py           # outlets, areas, tables, table_res, menu, stations
│   │   │   ├── pos.py                  # orders, order_items, kitchen_tickets, kot_logs
│   │   │   ├── finance.py              # invoices, payments, refunds, taxes, discounts, expenses, registers
│   │   │   ├── inventory.py            # categories, items, suppliers, POs, GRNs, recipes, stock_movements
│   │   │   └── system.py               # notifications, settings, document_sequences, files, jobs
│   │   ├── schemas/                    # Pydantic v2 request/response DTOs by domain
│   │   ├── repositories/               # Data access classes by domain
│   │   ├── services/                   # Business logic & transaction orchestration
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── router.py           # Aggregates all module routers under /api/v1
│   │   │       └── endpoints/          # auth, users, hotel, housekeeping, restaurant, pos, kitchen, finance, inventory, reports, system
│   │   ├── ws/
│   │   │   ├── manager.py              # Connection manager + Redis Pub/Sub bridge
│   │   │   └── endpoints.py            # /ws/v1/kds, /ws/v1/housekeeping, /ws/v1/pos
│   │   ├── tasks/                      # Celery app & background jobs (PDFs, alerts, backups)
│   │   └── seeds/                      # Idempotent initial roles, permissions, taxes, demo data
│   └── tests/
│       ├── conftest.py
│       ├── unit/
│       ├── integration/
│       └── concurrency/                # Parallel reservation, POS, and payment race tests
└── frontend/
    ├── package.json
    ├── tsconfig.json
    ├── next.config.ts
    ├── tailwind.config.ts
    ├── components.json                 # Shadcn/UI configuration
    ├── src/
    │   ├── app/
    │   │   ├── layout.tsx              # Root providers (Theme, QueryClient, Toast)
    │   │   ├── (auth)/login/page.tsx
    │   │   ├── (erp)/                  # Main authenticated ERP shell (Sidebar + Topbar)
    │   │   │   ├── dashboard/page.tsx
    │   │   │   ├── hotel/
    │   │   │   │   ├── rooms/page.tsx
    │   │   │   │   ├── rooms/[id]/page.tsx
    │   │   │   │   ├── reservations/page.tsx
    │   │   │   │   ├── reservations/new/page.tsx
    │   │   │   │   ├── front-desk/page.tsx
    │   │   │   │   ├── guests/page.tsx
    │   │   │   │   ├── guests/[id]/page.tsx
    │   │   │   │   └── folios/[id]/page.tsx
    │   │   │   ├── housekeeping/page.tsx
    │   │   │   ├── restaurant/
    │   │   │   │   ├── floor-map/page.tsx
    │   │   │   │   ├── reservations/page.tsx
    │   │   │   │   └── menu/page.tsx
    │   │   │   ├── pos/page.tsx
    │   │   │   ├── kds/page.tsx
    │   │   │   ├── inventory/
    │   │   │   │   ├── page.tsx
    │   │   │   │   ├── purchases/page.tsx
    │   │   │   │   └── suppliers/page.tsx
    │   │   │   ├── finance/
    │   │   │   │   ├── invoices/page.tsx
    │   │   │   │   ├── payments/page.tsx
    │   │   │   │   ├── expenses/page.tsx
    │   │   │   │   └── reports/page.tsx
    │   │   │   ├── staff/page.tsx
    │   │   │   └── settings/page.tsx
    │   ├── components/
    │   │   ├── ui/                     # Shadcn/UI primitives
    │   │   ├── layout/                 # Sidebar, Topbar, PropertySwitcher, GlobalSearch
    │   │   └── modules/                # Feature components (RoomCard, FloorCanvas, PosCart, KdsTicket)
    │   ├── lib/
    │   │   ├── api-client.ts           # Fetch/Axios wrapper with token refresh & error normalization
    │   │   ├── ws-client.ts            # Auto-reconnecting WS client with event dedup
    │   │   ├── permissions.ts          # UI permission guard helpers (mirroring backend RBAC)
    │   │   └── formatters.ts           # Currency, GST, and property-timezone formatters
    │   ├── hooks/                      # TanStack Query hooks per domain
    │   ├── stores/                     # Zustand stores (auth/ui/pos-cart)
    │   └── types/                      # TypeScript interfaces matching OpenAPI schemas
    └── tests/
        ├── components/                 # Vitest + React Testing Library
        └── e2e/                        # Playwright E2E suites
```

---

## 6. Database Migration Strategy

1. **Tooling:** Alembic configured with SQLAlchemy 2.0 metadata and `compare_type=True`, `compare_server_default=True`.
2. **Strict Schema Ownership:** Manual `ALTER TABLE` on staging or production is prohibited. Every DDL change enters through a reviewed Alembic revision (`alembic revision --autogenerate -m "..."`, manually audited before commit).
3. **Zero-Downtime Discipline:**
   - Add nullable columns or new tables first, backfill in batches, then add `NOT NULL` / FK constraints in a subsequent migration if operating on live data.
   - Never rename or drop active columns in a single destructive step without backwards-compatible transition.
4. **Migration Execution Flow:**
   - Pre-migration automated `mysqldump` snapshot.
   - Run `alembic upgrade head` in an init/job step before starting new API container replicas.
   - Idempotent seed runner (`python -m app.seeds.run`) upserts system permissions, default roles, tax categories, and document sequences without overwriting custom property edits.

---

## 7. Key Architectural Decisions & Documented Assumptions

| Decision Area | Choice | Rationale & Edge-Case Protection |
|---|---|---|
| **Double-Booking Prevention** | `room_night_allocations` table with `UNIQUE(room_id, stay_date)` + `SELECT ... FOR UPDATE` on `rooms` | Range-overlap queries alone are vulnerable to MySQL gap/phantom race conditions under simultaneous checkouts/bookings. Inserting one row per allocated night inside a DB transaction guarantees atomic exclusivity at the storage-engine level. |
| **Multi-Property & Multi-Outlet Scoping** | Explicit `organization_id`, `property_id`, `branch_id`, and `outlet_id` columns | Supports single-hotel deployments cleanly while avoiding future schema rewrites for chains, multi-branch operations, and multiple restaurant outlets. |
| **Financial & GST Precision** | Python `Decimal` (`ROUND_HALF_UP`) + MySQL `DECIMAL(12,2)` / `DECIMAL(14,4)` + immutable ledger rows | Eliminates IEEE-754 floating-point drift. Supports India GST (`CGST` + `SGST` intra-state vs `IGST` inter-state based on Property state vs Guest/Corporate Place of Supply, plus `Cess`), tax-inclusive and tax-exclusive pricing, and SAC/HSN codes. |
| **Folio & Room-Service Sync** | `orders` linked to `guest_folios.id` + `folio_transactions` with `UNIQUE(source_type, source_id)` | Ensures a finalized room-service order posts exactly once to the active stay's folio. Credits/adjustments append reversing transactions rather than mutating historical rows. |
| **KDS Real-Time Reliability** | Persistent `kitchen_tickets` in MySQL + Redis Pub/Sub + `event_id` + `Idempotency-Key` | Reconnecting KDS tablets fetch current authoritative state via REST (`GET /api/v1/kitchen/tickets`) and subscribe to WS deltas with `event_id` deduplication so tickets are never duplicated or lost. |
| **Inventory Recipe Deduction** | Triggered on configurable order milestone (default: KOT confirmation / order finalization) with `UNIQUE(reference_type, reference_id, inventory_item_id, movement_type)` | Prevents duplicate deductions on network retries. Cancellations/voids post explicit `REVERSAL` or `WASTAGE` stock movements depending on whether prep already began. |
| **Authentication & Guest PII** | Argon2id password hashing + short-lived JWT access token + HttpOnly rotating refresh token (`token_family_id`) + encrypted/masked PII fields | Reuse of an invalidated refresh token revokes the entire `token_family_id` session chain. Guest ID proof images are stored outside the web root and served only via permission-checked signed/authenticated endpoints. |
| **Document Numbering** | Row-locked `document_sequences` table (`SELECT ... FOR UPDATE`) | Guarantees gap-free, sequential, fiscal-year-aware numbering for Booking Refs, KOTs, Invoices (`INV/2026-27/00001`), Receipts, and POs under concurrent requests. |

---

## 8. 9-Phase Development Roadmap

| Phase | Scope | Exit Gate |
|---|---|---|
| **Phase 1 (Current)** | Architecture, complete MySQL schema, ER diagrams, folder structure, dependencies, env template, API baseline | User sign-off on Phase 1 deliverables |
| **Phase 2** | FastAPI core, SQLAlchemy models, Alembic initial migration, JWT + refresh rotation, RBAC (`11` roles, granular permissions), audit log, base tests | Auth, RBAC, and health/migration tests passing |
| **Phase 3** | Hotel PMS: room types/rooms, availability engine (`room_night_allocations`), reservations, guests & docs, check-in/out, guest folios, housekeeping & maintenance | Reservation concurrency & checkout-balance guard tests passing |
| **Phase 4** | Restaurant & POS/KDS: outlets, floor map & tables, table reservations/waitlist, menu/variants/addons, POS orders (Dine-in/Takeaway/Room Service), KOT, WebSocket KDS | Room-service folio sync & KDS idempotency tests passing |
| **Phase 5** | Unified Billing & Finance: GST engine (CGST/SGST/IGST/Cess), invoices + PDF, split billing, multi-mode payments, refunds, cash registers, expenses, BI KPIs | Decimal tax rounding, split-bill & duplicate-payment tests passing |
| **Phase 6** | Inventory & Procurement: items, suppliers, POs, GRNs, batches/expiry, stock transfers/adjustments/wastage, recipe deduction & cancellation reversals | Recipe deduction & negative-stock guard tests passing |
| **Phase 7** | Next.js Frontend: all 23 screens with Shadcn/UI, Tailwind, dark/light mode, RBAC-aware navigation, real API/WS integration, Zod forms, Recharts BI | All screens wired to live FastAPI endpoints |
| **Phase 8** | Testing & Optimization: pytest unit/integration/concurrency, Vitest component tests, Playwright E2E, security audit, MySQL query/index tuning | Full test suite green with zero critical security/perf issues |
| **Phase 9** | Production Deployment: Dockerfiles, Docker Compose, Nginx + SSL, automated MySQL backup/restore scripts, monitoring, deployment & user docs | Verified containerized build & deployment runbook |
