# SunView Hospitality ERP — Staff & Operations User Guide

Welcome to **SunView Hospitality ERP**, unifying Hotel Property Management (PMS), Housekeeping, Restaurant POS, Kitchen Display (KDS), Inventory/Procurement, GST Billing, and BI Reporting.

---

## 1. Signing In & Workspace Controls

1. Navigate to `/login` and sign in with your staff email and password.
2. **Account Security:** After 5 consecutive failed logins, accounts lock automatically for 15 minutes. Passwords can be updated anytime via your name button in the Topbar.
3. **Topbar Tools:**
   - **Global Search:** Search room numbers, reservation refs (`RES-...`), guest names/mobiles, POS orders, or invoices (`INV-...`).
   - **Property Switcher:** Switch active hotel property/branch context dynamically.
   - **Notifications & Theme:** Review real-time alerts and switch between Light and Dark mode.

---

## 2. Hotel Operations (PMS & Housekeeping)

- **Room Inventory (`/hotel/rooms` & `/hotel/rooms/[id]`):** Configure room categories, base tariffs, amenities, operational statuses (`AVAILABLE`, `OCCUPIED`, `DIRTY`, `UNDER_MAINTENANCE`), and individual room price overrides.
- **Reservations & Booking Wizard (`/hotel/reservations` & `/hotel/reservations/new`):** View the 7-day room occupancy matrix, run live GST-inclusive quotes, create overlap-protected bookings, modify dates, or cancel reservations.
- **Front Desk (`/hotel/front-desk`):**
  - Check in pre-booked arrivals or complete Walk-In instant check-ins.
  - Review live Guest Folio balances (`balance_due`). Checkout refuses unpaid balances unless an authorized manager enables **Approve Credit Exception**.
- **Guest Profiles (`/hotel/guests/[id]`):** Store encrypted government ID documents (`PASSPORT`, `AADHAAR`, etc.). Numbers remain masked unless users holding `guest_documents:view_sensitive` toggle Reveal PII (every reveal is logged in `audit_logs`).
- **Housekeeping & Maintenance (`/housekeeping`):** Checkout automatically marks rooms `DIRTY` and queues a cleaning task. Staff transition tasks `PENDING -> IN_PROGRESS -> COMPLETED`, and supervisors approve inspection before rooms become `AVAILABLE`. Maintenance tickets with **Blocks Room Sale** immediately exclude rooms from booking availability.

---

## 3. Restaurant, POS, Menu & Kitchen Display

- **Floor Map (`/restaurant/floor-map`):** Configure F&B outlets, dining zones, kitchen prep stations (`HOT`, `BAR`, etc.), and spatial tables.
- **Table Reservations & Waitlist (`/restaurant/reservations`):** Schedule conflict-checked dining reservations and track walk-in waiting guests.
- **Menu (`/restaurant/menu`):** Manage dish categories, GST categories, station routing, and toggle live `86 / Out of Stock` availability.
- **POS Terminal (`/pos`):** Open `DINE_IN`, `TAKEAWAY`, or `ROOM_SERVICE` checks; add items; apply authorized discounts; `Hold/Resume`, `Split`, or `Transfer Table`; fire idempotent station-routed KOTs; and bill directly to a GST invoice or an in-house guest's hotel folio.
- **Kitchen Display (`/kds`):** Real-time WebSocket prep board (`NEW -> ACCEPTED -> PREPARING -> READY -> SERVED`) completely isolated from prices, discounts, and billing totals.

---

## 4. Inventory & Procurement

- **Stock & Recipes (`/inventory`):** Monitor branch balances, low-stock & 7-day FEFO batch expiry alerts, record wastage/physical counts, dispatch inter-branch transfers, and link dish recipes (automatically deducting ingredient stock on KOT/Bill and restoring on cancellation).
- **Procurement (`/inventory/purchases`):** Register vendors, draft & approve Purchase Orders, receive partial/full Goods Received Notes (GRNs) with batch/expiry dates, and track vendor payments.

---

## 5. GST Billing, Payments, Reports & Admin

- **GST Invoices (`/finance/invoices`):** Issue Hotel Folio or POS invoices (`SINGLE` or penny-reconciled `EQUAL` splits), automatically splitting intra-state (`CGST + SGST`) vs interstate (`IGST`) taxes from Place of Supply, download ReportLab PDF invoices, or void invoices with audit reason.
- **Payments & Cash Registers (`/finance/payments`):** Collect Cash/Card/UPI/Bank payments (raw card PAN digits are rejected automatically), open/close cashier shifts with variance tracking, and process traceable refunds.
- **Expenses & BI Reports (`/finance/expenses` & `/finance/reports`):** Record operational spend and inspect live Occupancy %, ADR, RevPAR, revenue mixes, and export reports to **CSV**, **Excel (`.xlsx`)**, or **PDF**.
- **Staff, Roles & Settings (`/staff` & `/settings`):** Manage staff users, customize the 11-role RBAC permission matrix, audit security logs, and maintain property GSTIN, state code, tax slabs, and promotional discounts.
