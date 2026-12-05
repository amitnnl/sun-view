# Hotel Sun Plaza ERP — Complete Go-Live Guide for cPanel Shared Hosting

This guide walks you step-by-step through taking **Hotel Sun Plaza (`hotelsunplaza.in`)** live on **cPanel Shared Hosting**.

---

## Architecture Overview (Why Shared cPanel Works Best as a Hybrid Setup)

Shared cPanel hosting works well for **WordPress (PHP)**, **MySQL Databases**, **DNS**, and often **Python WSGI apps (`Setup Python App`)**, whereas Next.js 15 builds (`npm run build`) normally exceed shared-hosting CloudLinux RAM caps (`512 MB–1 GB`).

Because of that, the cleanest production layout is:

| Component | Recommended Host | Live URL Example |
|---|---|---|
| **Hotel Website (WordPress)** | **cPanel Shared Hosting (`public_html`)** | `https://hotelsunplaza.in` |
| **ERP Frontend (Next.js 15)** | **Netlify** (already deployed from GitHub) | `https://erp.hotelsunplaza.in` -> `sun-view.netlify.app` |
| **ERP Backend API (FastAPI)** | **cPanel `Setup Python App`** *(Option A)* **or Render/Railway** *(Option B)* | `https://api.hotelsunplaza.in` |
| **MySQL Database** | **cPanel MySQL® Databases** (or managed cloud MySQL) | `127.0.0.1:3306` (on cPanel) |

> **Note:** Redis is **not required** at runtime — rate limiting and in-process WebSocket/state fall back cleanly in Python (`app/core/rate_limit.py`, `app/ws/manager.py`).

---

## Step 1 — Check What Your cPanel Shared Plan Supports

Log into **cPanel** and look for these two icons:
1. **MySQL® Databases** (included on virtually all cPanel plans)
2. **Setup Python App** (CloudLinux Python Selector / Phusion Passenger)

- **If you see `Setup Python App`:** Follow **Option A (Step 4A)** below to host the FastAPI backend directly on your cPanel server using `passenger_wsgi.py`.
- **If you do NOT see `Setup Python App`:** Follow **Option B (Step 4B)** below to host `backend/` on **Render** or **Railway** in ~2 minutes while still keeping `hotelsunplaza.in` WordPress on cPanel and `https://sun-view.netlify.app` on Netlify.

---

## Step 2 — Upload Code to cPanel (Outside `public_html`)

> **Important:** Never upload `backend/` or `.env` files inside `public_html/`, so your source code and database credentials are never publicly readable.

### Method 1: Upload Deploy Zip (Recommended if cPanel Git Deploy is blocked)
1. Open **cPanel -> File Manager**.
2. Go to your home directory (`/home/<cpanel_username>/`, one level **above** `public_html`).
3. Create a folder named `sun-view-erp`.
4. Upload `dist/sun-view-erp-deploy.zip` into `/home/<cpanel_username>/sun-view-erp/` and click **Extract**.

### Method 2: cPanel Git™ Version Control
1. Open **cPanel -> Git™ Version Control -> Manage -> Pull or Deploy**.
2. Confirm **Checked-Out Branch** is `main`.
3. Click **Update from Remote**, then click **Deploy HEAD Commit**.
   *(If `Update from Remote` fails with uncommitted changes, open **cPanel -> Terminal**, `cd` into the repository folder, and run `git fetch origin && git checkout main && git reset --hard origin/main && git clean -fd`.)*

---

## Step 3 — Create the MySQL Database & User in cPanel

1. Open **cPanel -> MySQL® Databases**.
2. Under **Create New Database**, create e.g. `<cpanel_user>_sunplaza_erp`.
3. Under **MySQL Users -> Add New User**, create e.g. `<cpanel_user>_erpuser` with a strong password (avoid `@`, `#`, `/`, `?`, `&`, `%` if you want to avoid URL-encoding the DSN, or URL-encode special characters in `DATABASE_URL`).
4. Under **Add User To Database**, select both the new user and database -> click **Add** -> check **ALL PRIVILEGES** -> **Make Changes**.

*(Verify MySQL/MariaDB compatibility in cPanel -> **Server Information** or phpMyAdmin: MySQL `8.0+` / MariaDB `10.6+` is recommended.)*

---

## Step 4A — Deploy Backend on cPanel (`Setup Python App`)

### 1. Create the API Subdomain
1. Open **cPanel -> Domains -> Create A New Domain**.
2. Domain: `api.hotelsunplaza.in` (let cPanel configure its document root).
3. Wait for **cPanel -> SSL/TLS Status -> Run AutoSSL** so `https://api.hotelsunplaza.in` has valid HTTPS.

### 2. Create `backend/.env`
In **cPanel -> File Manager**, create `/home/<cpanel_user>/sun-view-erp/backend/.env`:

```env
APP_NAME="Hotel Sun Plaza ERP"
APP_ENV=production
DEBUG=false
API_V1_PREFIX=/api/v1
DEFAULT_TIMEZONE=Asia/Kolkata

# Allow WordPress, Netlify, and your custom ERP domain
CORS_ORIGINS=["https://hotelsunplaza.in","https://www.hotelsunplaza.in","https://erp.hotelsunplaza.in","https://sun-view.netlify.app"]

# cPanel Local MySQL (use 127.0.0.1, NOT localhost)
DATABASE_URL=mysql+aiomysql://<cpanel_user>_erpuser:<DB_PASSWORD>@127.0.0.1:3306/<cpanel_user>_sunplaza_erp?charset=utf8mb4
DATABASE_URL_SYNC=mysql+pymysql://<cpanel_user>_erpuser:<DB_PASSWORD>@127.0.0.1:3306/<cpanel_user>_sunplaza_erp?charset=utf8mb4
DB_USE_NULL_POOL=true

# Security Keys (generate unique values below!)
JWT_SECRET_KEY=REPLACE_WITH_64_HEX_CHARS
PII_ENCRYPTION_KEY=REPLACE_WITH_FERNET_KEY
REFRESH_COOKIE_SECURE=true

# Initial Admin Account (change password after first login!)
BOOTSTRAP_ADMIN_EMAIL=admin@hotelsunplaza.in
BOOTSTRAP_ADMIN_PASSWORD=REPLACE_WITH_STRONG_ADMIN_PASSWORD

STORAGE_BACKEND=local
UPLOAD_DIR=/home/<cpanel_user>/sun-view-erp/storage
```

### 3. Create the Python App in cPanel
1. Open **cPanel -> Setup Python App -> Create Application**.
2. Fill in:
   - **Python version:** `3.11` or `3.12` (recommended; minimum `3.10`)
   - **Application root:** `sun-view-erp/backend`
   - **Application URL:** `api.hotelsunplaza.in`
   - **Application startup file:** `passenger_wsgi.py`
   - **Application Entry point:** `application`
3. Click **Create**.
4. Under **Configuration files**, add `requirements.txt` and click **Run Pip Install** (or copy the virtualenv activation command shown at the top of the page and run it in **cPanel -> Terminal**).

### 4. Generate Secret Keys, Migrate DB & Seed Hotel Sun Plaza Data
Open **cPanel -> Terminal** and activate the virtualenv command shown in **Setup Python App** (for example `source /home/<cpanel_user>/virtualenv/sun-view-erp/backend/3.11/bin/activate && cd /home/<cpanel_user>/sun-view-erp/backend`):

```bash
# 1. Generate JWT_SECRET_KEY and PII_ENCRYPTION_KEY (paste outputs into backend/.env)
python -c "import secrets; from cryptography.fernet import Fernet; print('JWT_SECRET_KEY=' + secrets.token_hex(32)); print('PII_ENCRYPTION_KEY=' + Fernet.generate_key().decode())"

# 2. Run Alembic migrations (creates all 82 InnoDB tables)
alembic upgrade head

# 3. Seed Hotel Sun Plaza Narnaul (11 RBAC roles, rooms, restaurant menu, admin user)
python -m app.seeds.run --with-demo
```

5. Go back to **cPanel -> Setup Python App** and click **Restart** on your Python app.
6. Test in browser:
   - `https://api.hotelsunplaza.in/api/v1/health` -> should return `{"status":"ok",...}`
   - `https://api.hotelsunplaza.in/api/v1/public/property` -> should return **Hotel Sun Plaza** JSON (`Narnaul`, `3` room types, menu items).

> **Shared Hosting Note:** cPanel Phusion Passenger runs synchronous WSGI via `a2wsgi` and does not proxy WebSocket upgrades (`wss://`). Your POS and KDS screens still work normally using their built-in React Query refresh/Sync buttons.

---

## Step 4B — Alternative If Your cPanel Has NO `Setup Python App`

If your shared hosting plan does not offer Python apps:
1. Push your repo to GitHub (already done: `amitnnl/sun-view`).
2. Deploy `backend/` on **Render** (uses root `render.yaml`) or **Railway** (`backend/Procfile`).
3. Database options:
   - Use a managed MySQL database on Railway/Aiven/TiDB Cloud, **or**
   - Whitelist your Render/Railway outbound IP in **cPanel -> Remote MySQL®** (only works if your cPanel host allows remote port `3306`).
4. Paste the same env vars (`DATABASE_URL`, `JWT_SECRET_KEY`, `PII_ENCRYPTION_KEY`, `BOOTSTRAP_ADMIN_EMAIL`, `BOOTSTRAP_ADMIN_PASSWORD`, `CORS_ORIGINS`) into Render/Railway.
5. Once live, point a `CNAME` in **cPanel -> Zone Editor** (`api` -> your Render/Railway hostname) or use the `.onrender.com` / `.up.railway.app` HTTPS URL directly.

---

## Step 5 — Connect Live Frontend (`sun-view.netlify.app` / `erp.hotelsunplaza.in`)

Your Next.js ERP frontend is already live on Netlify at `https://sun-view.netlify.app`.

1. *(Optional custom domain)* Open **cPanel -> Zone Editor** for `hotelsunplaza.in`:
   - Add a `CNAME` record: Name = `erp`, Record = `sun-view.netlify.app`.
   - In **Netlify -> Domain management**, add custom domain `erp.hotelsunplaza.in` (Netlify provisions free HTTPS automatically).
2. Open **Netlify -> Site configuration -> Environment variables** and add:
   - `NEXT_PUBLIC_API_URL` = `https://api.hotelsunplaza.in/api/v1` *(or your Render/Railway URL + `/api/v1`)*
   - `NEXT_PUBLIC_WS_URL` = `wss://api.hotelsunplaza.in/ws/v1`
   - `NEXT_PUBLIC_APP_NAME` = `Hotel Sun Plaza ERP`
3. Trigger **Deploys -> Trigger deploy -> Clear cache and deploy site** on Netlify so the frontend compiles with your live backend API URL.

---

## Step 6 — Connect Your Live WordPress Website (`https://hotelsunplaza.in/`)

1. Log into WordPress Admin (`https://hotelsunplaza.in/wp-admin`).
2. Go to **Plugins -> Add New -> Upload Plugin**.
3. Upload `dist/hotel-sunplaza-erp-bridge.zip` and click **Install Now -> Activate**.
4. Open **Settings -> Sun Plaza ERP** and enter:
   - **ERP API Base URL:** `https://api.hotelsunplaza.in/api/v1`
5. Embed live ERP widgets on any WordPress / Elementor page using shortcodes:
   - `[sunplaza_rooms_live]` — Live room categories & pricing
   - `[sunplaza_booking_widget]` — Direct online room reservation form (writes straight into ERP Front Desk & Reservations)
   - `[sunplaza_table_booking]` — Dining table reservation widget

---

## Step 7 — Post-Go-Live Verification & Security Checklist

- [ ] Visit `https://erp.hotelsunplaza.in/login` (or `https://sun-view.netlify.app/login`) and sign in with `BOOTSTRAP_ADMIN_EMAIL` / `BOOTSTRAP_ADMIN_PASSWORD`.
- [ ] Immediately change the admin password from the top-right profile menu inside the ERP.
- [ ] Submit a test booking on `hotelsunplaza.in` (`[sunplaza_booking_widget]`) and confirm it appears under **Hotel -> Reservations** in the ERP.
- [ ] Test **POS -> Bill & GST Invoice -> Print 80mm / Print A4** and **Invoices -> PDF** to verify Hotel Sun Plaza Narnaul GST details print cleanly.
- [ ] Enable automated MySQL backups in **cPanel -> Backup** (or schedule `mysqldump` via **cPanel -> Cron Jobs**).
