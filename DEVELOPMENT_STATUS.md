# Hotel & Restaurant Management ERP — Development Status

**Last Updated:** 2026-11-30  
**Current Phase:** Phase 9 — Production Deployment (**All 9 Phases Completed**)

---

## Phase Progress Tracker

| Phase | Name | Status | Notes |
|---|---|---|---|
| **Phase 1** | Architecture & Database Design | **Completed** | Technical architecture, Mermaid system & ER diagrams, full normalized MySQL 8 schema, API contract baseline, folder structure, dependency manifests, `.env.example`, migration strategy, and roadmap created. |
| **Phase 2** | Database & Backend Foundation | **Completed** | FastAPI app factory, centralized exception/logging/security middleware, Decimal & DocumentSequence services, SQLAlchemy 2.0 models (Auth/Org/RBAC + System), Alembic migration `0001_phase2_foundation`, Argon2id + JWT + rotating refresh token auth, account lockout, 11-role RBAC + audit logs, idempotent seeder, and 10/10 passing pytest tests. |
| **Phase 3** | Hotel PMS | **Completed** | Rooms, room types, amenities, rate plans, seasonal pricing, configurable GST calculation, transactional anti-overlap reservation engine (`room_night_allocations` + `SELECT ... FOR UPDATE`), encrypted guest ID documents with RBAC reveal & audit, walk-in & reservation check-in, guest folios & charges, unpaid-checkout guard + override, housekeeping tasks/inspections, maintenance blocking, Alembic migration `0002_phase3_hotel_pms`, and 14/14 passing pytest tests. |
| **Phase 4** | Restaurant Management | **Completed** | Multi-outlet config, dining areas, interactive floor-map tables, table reservations (overlap check) & waitlists, menu/variants/modifiers, POS (Dine-In/Takeaway/Room Service, split/merge/transfer/hold/cancel), idempotent KOT generation, financially isolated KDS (`/kitchen/tickets` + `/ws/v1/kds` & `/ws/v1/pos`), Room-Service Guest Folio transfer, Alembic migration `0003_phase4_restaurant_pos_kds`, and 17/17 passing pytest tests. |
| **Phase 5** | Billing & Financial Management | **Completed** | Unified GST invoices (Hotel Folio & POS Single/Equal/Items/Guest splits with exact penny reconciliation), CGST/SGST vs IGST Place of Supply, ReportLab PDF invoices, multi-mode/partial payments with PAN rejection & idempotency, traceable refunds, cash register shifts & variance, expenses, live DB-computed BI KPIs + CSV/XLSX/PDF exports, Alembic migration `0004_phase5_finance_billing`, and 20/20 passing pytest tests. |
| **Phase 6** | Inventory & Procurement | **Completed** | Normalized 16-table inventory & procurement schema (82 tables total), FEFO expiry batch tracking & weighted average cost, suppliers, PO lifecycle & approval, partial/full GRN receipts & vendor payments, wastage/physical adjustments, inter-branch transfers, low-stock & expiry alerts, POS recipe auto-deduction (`ON_KOT_CONFIRM`/`ON_BILL_FINALIZE`) & cancel reversal, Alembic migration `0005_phase6_inventory_procurement`, and 23/23 passing pytest tests. |
| **Phase 7** | Next.js Frontend | **Completed** | Next.js 15 App Router UI with Shadcn/Radix primitives, light/dark themes, RBAC sidebar & topbar (global search, notifications, property switcher), auto-refresh JWT + `/ws/v1/kds` & `/ws/v1/pos` WebSockets, all 23+ ERP screens wired to live FastAPI APIs, `tsc --noEmit` + ESLint + Next.js production build clean, and 24/24 backend pytest tests passing. |
| **Phase 8** | Testing & Optimization | **Completed** | Sliding-window auth rate limiter (`429 RATE_LIMIT_EXCEEDED`), composite DB performance indexes (`0006_phase8_performance_indexes`), concurrent KOT/payment `IntegrityError` idempotency recovery, idempotent operational demo seeder (`--with-demo`), security/SQLi/RBAC tests (28/28 pytest passing), Vitest (6/6 passing), Playwright E2E suite, and Ruff/TypeScript/ESLint/Next build clean. |
| **Phase 9** | Production Deployment | **Completed** | Non-root multi-stage `backend/Dockerfile` & `frontend/Dockerfile` (`output: "standalone"`), `docker-compose.yml`, MySQL 8 `my.cnf`, Redis 7 `redis.conf`, Nginx reverse proxy + WebSocket upgrade + SSL config, automated `backup_mysql.sh` & `restore_mysql.sh` scripts, `DEPLOYMENT_GUIDE.md`, `USER_GUIDE.md`, and full final verification (`28/28` pytest, `6/6` Vitest, `tsc --noEmit`, `eslint`, standalone `next build`, `ruff check`). |

---

## Phase 1 Deliverables Checklist

- [x] Complete technical architecture & system architecture diagram ([ARCHITECTURE.md](file:///c:/xampp/htdocs/sun-view/ARCHITECTURE.md))
- [x] Complete normalized MySQL 8+ schema, constraints, indexes, relationships & Mermaid ER diagrams ([DATABASE_SCHEMA.md](file:///c:/xampp/htdocs/sun-view/DATABASE_SCHEMA.md))
- [x] Project folder structure for frontend, backend, and infra ([ARCHITECTURE.md](file:///c:/xampp/htdocs/sun-view/ARCHITECTURE.md))
- [x] Python dependencies ([backend/requirements.txt](file:///c:/xampp/htdocs/sun-view/backend/requirements.txt), [backend/requirements-dev.txt](file:///c:/xampp/htdocs/sun-view/backend/requirements-dev.txt))
- [x] Frontend package dependencies ([frontend/package.json](file:///c:/xampp/htdocs/sun-view/frontend/package.json))
- [x] Environment variable template ([.env.example](file:///c:/xampp/htdocs/sun-view/.env.example))
- [x] Database migration strategy & 9-phase roadmap ([ARCHITECTURE.md](file:///c:/xampp/htdocs/sun-view/ARCHITECTURE.md))
- [x] Versioned REST API & WebSocket baseline specification ([API_DOCUMENTATION.md](file:///c:/xampp/htdocs/sun-view/API_DOCUMENTATION.md))

---

## Phase 2 Deliverables Checklist

- [x] FastAPI application factory & lifespan ([backend/app/main.py](file:///c:/xampp/htdocs/sun-view/backend/app/main.py))
- [x] Environment config, Decimal utilities, structured logging, centralized exception handlers ([backend/app/core/](file:///c:/xampp/htdocs/sun-view/backend/app/core/config.py))
- [x] SQLAlchemy 2.0 Domain 1 & Domain 8 models ([backend/app/models/auth.py](file:///c:/xampp/htdocs/sun-view/backend/app/models/auth.py), [backend/app/models/system.py](file:///c:/xampp/htdocs/sun-view/backend/app/models/system.py))
- [x] Alembic configuration & initial migration `0001_phase2_foundation` ([backend/alembic/versions/0001_phase2_auth_rbac_system.py](file:///c:/xampp/htdocs/sun-view/backend/alembic/versions/0001_phase2_auth_rbac_system.py))
- [x] Argon2id + JWT + rotating refresh tokens + account lockout + audit trail ([backend/app/services/auth_service.py](file:///c:/xampp/htdocs/sun-view/backend/app/services/auth_service.py))
- [x] 11-role RBAC permission catalog, centralized role/permission management & idempotent seeder ([backend/app/core/permissions.py](file:///c:/xampp/htdocs/sun-view/backend/app/core/permissions.py), [backend/app/seeds/seed_rbac.py](file:///c:/xampp/htdocs/sun-view/backend/app/seeds/seed_rbac.py))
- [x] REST endpoints (`/api/v1/health`, `/auth/*`, `/users`, `/roles`, `/permissions`, `/audit-logs`)
- [x] Verified pytest suite (10/10 passing) & MySQL InnoDB DDL compilation

---

## Open Decisions / Confirmed Assumptions for Phase 2 Sign-off

1. **Double-Booking Guarantee:** Enforced via `room_night_allocations` (`UNIQUE(room_id, stay_date)`) inside transactions locking the `rooms` row (`SELECT ... FOR UPDATE`).
2. **Inventory Deduction Timing:** Configurable per outlet (`ON_KOT_CONFIRM` vs `ON_BILL_FINALIZE`), defaulted to `ON_KOT_CONFIRM` with idempotent unique keys and automatic reversal/wastage tracking on cancellations.
3. **India GST Default Behavior:** Intra-state (`property.state_code == place_of_supply_code`) splits tax evenly into `CGST` + `SGST`; inter-state applies `IGST`; optional `Cess` supported per `tax_rates` row.
4. **Password Hashing:** `Argon2id` via `argon2-cffi` / `pwdlib` (modern Python 3.12+ standard, avoids deprecated `crypt` warnings).
