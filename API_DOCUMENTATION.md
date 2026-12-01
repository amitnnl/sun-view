# REST API & WebSocket Architecture Specification

> **Status:** Phase 1 Baseline Contract (Endpoints will be implemented and auto-documented via FastAPI OpenAPI `/openapi.json`, `/docs`, `/redoc` across Phases 2–6).

---

## 1. API Conventions

- **Base Path:** `/api/v1`
- **Content-Type:** `application/json` (except `multipart/form-data` for file/document uploads and `application/pdf` / `text/csv` / `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` for exports).
- **Authentication:** `Authorization: Bearer <access_token>` (short-lived JWT) + HttpOnly `Secure` `SameSite=Lax` cookie (or encrypted mobile payload) for rotating refresh tokens.
- **Idempotency:** Critical state-changing endpoints (`POST /reservations`, `POST /orders`, `POST /orders/{id}/kot`, `POST /payments`, `POST /refunds`, `POST /check-out`) accept `Idempotency-Key: <uuid>` stored in Redis/DB to prevent duplicate financial or operational writes on network retries.
- **Timestamps & Currency:** All timestamps are ISO-8601 UTC (`2026-11-30T09:35:00Z`). All monetary amounts are serialized as decimal strings or fixed-precision numbers derived strictly from `Decimal(12,2)` (never binary float math).

### Standard Success Envelope
```json
{
  "success": true,
  "data": {},
  "meta": {
    "page": 1,
    "page_size": 25,
    "total": 140,
    "total_pages": 6
  },
  "request_id": "req_01J..."
}
```

### Standard Error Envelope
```json
{
  "success": false,
  "error": {
    "code": "OUTSTANDING_FOLIO_BALANCE",
    "message": "Checkout blocked: folio has an unpaid balance of 4250.00.",
    "details": {
      "folio_id": 42,
      "balance_due": "4250.00"
    }
  },
  "request_id": "req_01J..."
}
```

### Standard HTTP Status Codes
- `200 OK` / `201 Created` / `204 No Content`
- `400 Bad Request` — Business rule violation (e.g., unpaid checkout without override, negative stock)
- `401 Unauthorized` — Missing/expired/invalid JWT
- `403 Forbidden` — Authenticated user lacks required `module:action` permission or property scope
- `404 Not Found` — Resource does not exist or outside tenant scope
- `409 Conflict` — Double-booking overlap, duplicate idempotency mismatch, optimistic version conflict
- `422 Unprocessable Entity` — Pydantic schema validation error
- `429 Too Many Requests` — Rate limit exceeded (login, OTP/exports, public endpoints)

### Pagination, Search & Filtering
- Query params: `?page=1&page_size=25&search=...&sort_by=created_at&sort_dir=desc`
- Module filters: e.g., `?property_id=1&status=occupied&floor=2&date_from=2026-12-01&date_to=2026-12-05`

---

## 2. RBAC Permission Model

Permissions follow `<module>:<action>` granularity across the 10 core actions (`view`, `create`, `edit`, `delete`, `approve`, `cancel`, `print`, `export`, `manage_payments`, `view_reports`) plus specialized operational guards (e.g., `checkout:override_balance`, `guest_documents:view_sensitive`, `pos:apply_discount`).

Default seeded roles:
1. `super_admin`
2. `hotel_admin`
3. `front_desk_receptionist`
4. `hotel_manager`
5. `restaurant_manager`
6. `cashier`
7. `waiter`
8. `kitchen_staff`
9. `housekeeping_staff`
10. `inventory_manager`
11. `accountant`

---

## 3. Versioned REST Endpoint Catalog (`/api/v1`)

### 3.1 Authentication (`/auth`)
| Method | Endpoint | Auth / Permission | Purpose |
|---|---|---|---|
| `POST` | `/auth/login` | Public (Rate-limited + lockout check) | Issue access token + rotating refresh token |
| `POST` | `/auth/logout` | Authenticated | Revoke current refresh token family |
| `POST` | `/auth/refresh` | Valid Refresh Token | Rotate refresh token & issue new access token |
| `GET` | `/auth/me` | Authenticated | Return user profile, assigned properties/outlets, effective permissions |
| `POST` | `/auth/change-password` | Authenticated | Verify current password, update Argon2id hash, revoke other sessions |

### 3.2 Users & Permissions (`/users`, `/roles`, `/permissions`)
| Method | Endpoint | Permission | Purpose |
|---|---|---|---|
| `GET` / `POST` | `/users` | `users:view` / `users:create` | List/search staff or create user with role & branch assignments |
| `GET` / `PATCH` / `DELETE` | `/users/{id}` | `users:view` / `users:edit` / `users:delete` | Inspect, update, lock/unlock, or soft-delete staff account |
| `GET` / `POST` | `/roles` | `roles:view` / `roles:create` | Manage roles |
| `PUT` | `/roles/{id}/permissions` | `roles:edit` | Replace/sync role permission matrix (audited) |
| `GET` | `/permissions` | `roles:view` | List all system permission definitions |

### 3.3 Hotel PMS (`/rooms`, `/room-types`, `/reservations`, `/availability`, `/guests`, `/check-in`, `/check-out`, `/guest-folios`, `/room-charges`)
| Method | Endpoint | Permission | Purpose |
|---|---|---|---|
| `GET` / `POST` | `/room-types` | `rooms:view` / `rooms:create` | Manage room categories, base pricing, max occupancy |
| `GET` / `POST` | `/rooms` | `rooms:view` / `rooms:create` | Filterable room grid (floor, category, status, price) & creation |
| `GET` / `PATCH` / `DELETE` | `/rooms/{id}` | `rooms:view` / `rooms:edit` / `rooms:delete` | Room details, status updates, amenity mapping |
| `GET` | `/availability` | `reservations:view` | Real-time date-range room availability & dynamic/seasonal quote |
| `GET` / `POST` | `/reservations` | `reservations:view` / `reservations:create` | List/calendar bookings or atomically create single/multi-room booking |
| `GET` / `PATCH` | `/reservations/{id}` | `reservations:view` / `reservations:edit` | Modify dates, rooms, rate plan, or guests transactionally |
| `POST` | `/reservations/{id}/cancel` | `reservations:cancel` | Apply cancellation policy, release `room_night_allocations`, record refund eligibility |
| `GET` / `POST` | `/guests` | `guests:view` / `guests:create` | Search/create guest profiles |
| `GET` / `PATCH` | `/guests/{id}` | `guests:view` / `guests:edit` | Guest profile, stay history, preferences |
| `POST` / `GET` | `/guests/{id}/documents` | `guest_documents:create` / `guest_documents:view_sensitive` | Upload/fetch encrypted/protected ID proof metadata & files |
| `POST` | `/check-in` | `front_desk:create` | Execute reservation or walk-in check-in, verify ID, deposit, mark room occupied |
| `POST` | `/check-out` | `front_desk:create` (+ `checkout:override_balance` if unpaid) | Finalize folio, validate balance = 0 (or approved exception), generate final invoice, trigger dirty housekeeping task |
| `GET` | `/guest-folios/{id}` | `folios:view` | Consolidated room, POS room-service, and misc folio ledger |
| `POST` | `/room-charges` | `folios:create` | Post laundry, minibar, transport, early check-in, late check-out, or misc charges |

### 3.4 Housekeeping & Maintenance (`/housekeeping/*`, `/maintenance`)
| Method | Endpoint | Permission | Purpose |
|---|---|---|---|
| `GET` / `POST` | `/housekeeping/tasks` | `housekeeping:view` / `housekeeping:create` | List/assign room cleaning tasks |
| `PATCH` | `/housekeeping/tasks/{id}/status` | `housekeeping:edit` | Start cleaning, mark completed (logs timestamps & staff) |
| `POST` | `/housekeeping/inspections` | `housekeeping:approve` | Supervisor room inspection & approval -> marks room `Inspected` / `Available` |
| `GET` / `POST` / `PATCH` | `/maintenance` | `maintenance:view` / `create` / `edit` | Create/assign/resolve maintenance tickets; toggle `Under Maintenance` / `Out of Service` |

### 3.5 Restaurant & Menu (`/outlets`, `/tables`, `/table-reservations`, `/menu/*`)
| Method | Endpoint | Permission | Purpose |
|---|---|---|---|
| `GET` / `POST` / `PATCH` | `/outlets` | `restaurant:view` / `create` / `edit` | Multi-outlet config, hours, outlet tax/service-charge rules, areas |
| `GET` / `POST` / `PATCH` | `/tables` | `tables:view` / `create` / `edit` | Interactive floor map coordinates, status, seating capacity |
| `GET` / `POST` / `PATCH` | `/table-reservations` | `table_reservations:view` / `create` / `edit` | Time-slot table booking, overlap check, waitlist, no-show tracking |
| `GET` / `POST` / `PATCH` | `/menu/categories` | `menu:view` / `create` / `edit` | Manage menu categories |
| `GET` / `POST` / `PATCH` | `/menu/items` | `menu:view` / `create` / `edit` | Manage menu items, variants, add-ons, modifiers, station, availability |

### 3.6 POS (`/orders`)
| Method | Endpoint | Permission | Purpose |
|---|---|---|---|
| `GET` / `POST` | `/orders` | `pos:view` / `pos:create` | List active/held orders or create Dine-In / Takeaway / Room-Service order |
| `POST` / `PATCH` | `/orders/{id}/items` | `pos:edit` | Add/update items, modifiers, quantities, special instructions; generate KOT |
| `POST` | `/orders/{id}/split` | `pos:edit` | Split order by items, equal share, or guest |
| `POST` | `/orders/{id}/transfer` | `pos:edit` | Transfer order to another table or merge tables |
| `POST` | `/orders/{id}/cancel` | `pos:cancel` | Cancel item/order with mandatory reason & audit trail |
| `POST` | `/orders/{id}/bill` | `billing:create` | Lock order total, calculate taxes/service charge, generate bill or post to guest folio |

### 3.7 Kitchen Display System (`/kitchen/tickets`)
| Method | Endpoint | Permission | Purpose |
|---|---|---|---|
| `GET` | `/kitchen/tickets` | `kds:view` | Station-filtered active & completed tickets (no financial data exposed) |
| `POST` | `/kitchen/tickets/{id}/accept` | `kds:edit` | Idempotent `Pending -> Accepted` |
| `POST` | `/kitchen/tickets/{id}/prepare` | `kds:edit` | Idempotent `Accepted -> Preparing` |
| `POST` | `/kitchen/tickets/{id}/ready` | `kds:edit` | Idempotent `Preparing -> Ready` |
| `POST` | `/kitchen/tickets/{id}/complete` | `kds:edit` | Idempotent `Ready -> Served` |

### 3.8 Finance & Reporting (`/invoices`, `/payments`, `/refunds`, `/taxes`, `/expenses`, `/reports`)
| Method | Endpoint | Permission | Purpose |
|---|---|---|---|
| `GET` / `POST` | `/invoices` | `invoices:view` / `invoices:create` | Generate GST-compliant invoices, download PDF (`GET /invoices/{id}/pdf`) |
| `GET` / `POST` | `/payments` | `payments:manage_payments` | Record single/partial/mixed-mode payments with `Idempotency-Key` & allocations |
| `GET` / `POST` | `/refunds` | `payments:approve` | Process traceable refunds against paid transactions |
| `GET` / `POST` / `PATCH` | `/taxes` | `taxes:view` / `create` / `edit` | Configure tax categories, CGST/SGST/IGST/Cess rates, SAC/HSN codes |
| `GET` / `POST` / `PATCH` | `/expenses` | `expenses:view` / `create` / `edit` | Track operational expenses & cash register movements |
| `GET` | `/reports` | `reports:view_reports` | Real-time Hotel, Restaurant, Financial & GST reports + CSV/Excel/PDF exports |

### 3.9 Inventory & Procurement (`/inventory/*`, `/suppliers`, `/purchase-orders`)
| Method | Endpoint | Permission | Purpose |
|---|---|---|---|
| `GET` / `POST` / `PATCH` | `/inventory/items` | `inventory:view` / `create` / `edit` | Manage stock items, UOMs, reorder levels, recipes |
| `GET` / `POST` | `/inventory/stock` | `inventory:view` / `edit` | Current stock balances, batch/expiry views, stock adjustments, wastage, transfers |
| `GET` | `/inventory/movements` | `inventory:view` | Immutable stock ledger (`PURCHASE`, `SALE_DEDUCTION`, `REVERSAL`, `ADJUSTMENT`, `WASTAGE`, `TRANSFER`) |
| `GET` / `POST` / `PATCH` | `/suppliers` | `suppliers:view` / `create` / `edit` | Vendor directory & vendor payment tracking |
| `GET` / `POST` / `PATCH` | `/purchase-orders` | `purchases:view` / `create` / `approve` | Create/approve POs and record Goods Received Notes (GRNs) |

### 3.10 System Configuration, Properties, Notifications & Search
| Method | Endpoint | Permission | Purpose |
|---|---|---|---|
| `GET` | `/health` | Public | Liveness & MySQL database connectivity probe |
| `GET` / `PATCH` | `/properties` | Authenticated / `settings:edit` | List active organization properties or update GSTIN, state code & check-in/out times |
| `GET` | `/branches` | Authenticated | List operational branches for the selected property |
| `GET` / `POST` | `/notifications` | Authenticated | List recent operational alerts or mark notification as read (`POST /notifications/{id}/read`) |
| `GET` / `PUT` | `/system/settings` | `settings:view` / `settings:edit` | Read or upsert property/outlet JSON rules (e.g., `inventory_deduction_mode`) |
| `GET` | `/search` | Authenticated | Permission-scoped global search across rooms, reservations, guests, POS orders & invoices |
| `GET` | `/guest-folios` | `folios:view` | List guest folios filterable by `property_id` or `reservation_id` |

> **Auth Rate Limiting:** `POST /api/v1/auth/login` and `POST /api/v1/auth/refresh` enforce a sliding-window per-IP rate limit (`LOGIN_RATE_LIMIT_PER_MINUTE`, returning `429 RATE_LIMIT_EXCEEDED`).

---

## 4. Real-Time WebSocket Architecture (`/ws/v1`)

| Channel | Subscribers | Key Server-Pushed Events |
|---|---|---|
| `/ws/v1/kds?outlet_id={id}&station_id={id}` | Kitchen Display screens | `kds.ticket.created`, `kds.ticket.updated`, `kds.item.updated`, `kds.ticket.cancelled` |
| `/ws/v1/pos?outlet_id={id}` | POS terminals & waiters | `pos.table.status_changed`, `pos.order.ready`, `pos.bill.requested` |
| `/ws/v1/housekeeping?property_id={id}` | Housekeeping & Front Desk | `hk.task.assigned`, `hk.task.updated`, `room.status_changed`, `maintenance.created` |

### WebSocket Payload & Deduplication Contract
```json
{
  "event_id": "evt_01J...",
  "event_type": "kds.ticket.created",
  "sequence": 1084,
  "occurred_at": "2026-11-30T09:35:01.120Z",
  "payload": {}
}
```
- **Reconnection Rule:** Clients track processed `event_id`s in memory to guarantee idempotent rendering, and perform a clean REST snapshot sync (`GET /api/v1/kitchen/tickets` or `/housekeeping/tasks`) immediately upon WebSocket reconnect so no state transition during a network drop is missed.
