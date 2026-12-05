# Hotel Sun Plaza ERP — Complete Go-Live Guide for Hostinger hPanel

Unlike cPanel (which sometimes includes `Setup Python App`), **Hostinger Shared / Premium / Business Web Hosting (hPanel)** does **not** run persistent Python FastAPI (`uvicorn`) servers. However, Hostinger hPanel includes **WordPress**, **MySQL + Remote MySQL**, **DNS Zone Editor**, and (on Business/Cloud plans) **Node.js Web Apps**.

This guide gives you the exact **2 working paths** on Hostinger:
- **Plan A (Recommended for Shared / Premium / Business hPanel):** Keep **WordPress + MySQL + DNS** on Hostinger hPanel, host **FastAPI `backend/`** on Render/Railway, and host **Next.js `frontend/`** on Netlify (`https://sun-view.netlify.app`, already live) or Hostinger Node.js App.
- **Plan B (Hostinger KVM VPS):** Run the entire stack (`backend/` + `frontend/` + MySQL + Redis) in one place using `docker-compose.yml`.

---

## Plan A — Go Live on Hostinger Shared / Business hPanel (Recommended)

### Step 1 — Create Your Database & Enable Remote MySQL in hPanel
1. Log into **Hostinger hPanel -> Websites -> Manage (hotelsunplaza.in)**.
2. Open **Databases -> Management**:
   - Create a new MySQL database (e.g. `u123456789_sunplaza_erp`) and user (e.g. `u123456789_erp`), with a strong password.
   - Note the **MySQL Hostname** shown on the same page (usually an IP or `srvXXXX.hstgr.io`, **not** `localhost`, for external access).
3. Open **Databases -> Remote MySQL**:
   - Select your database (`u123456789_sunplaza_erp`).
   - Add the outbound IP addresses of your backend host (**Render/Railway**), or check **Any Host (`%`)** if your backend uses dynamic outbound IPs. Click **Create**.

*(If your Hostinger plan blocks Remote MySQL or your MySQL version is older than MySQL 8.0 / MariaDB 10.6, you can instead create a free/managed MySQL 8 database on Railway / Aiven / TiDB Cloud in Step 2.)*

---

### Step 2 — Deploy the FastAPI Backend (`backend/`) on Render or Railway

1. Sign in to **Render** (or **Railway**) with your GitHub account (`amitnnl/sun-view`).
2. **On Render:** Click **New + -> Blueprint**, select `amitnnl/sun-view` (it automatically detects `render.yaml`).
3. Set these **Environment Variables** in Render/Railway:
   ```env
   APP_ENV=production
   DEBUG=false
   REFRESH_COOKIE_SECURE=true
   DATABASE_URL=mysql+aiomysql://u123456789_erp:<DB_PASSWORD>@<HOSTINGER_MYSQL_HOST>:3306/u123456789_sunplaza_erp?charset=utf8mb4
   PII_ENCRYPTION_KEY=<GENERATE_WITH_FERNET_COMMAND_BELOW>
   BOOTSTRAP_ADMIN_EMAIL=admin@hotelsunplaza.in
   BOOTSTRAP_ADMIN_PASSWORD=<STRONG_INITIAL_ADMIN_PASSWORD>
   CORS_ORIGINS=["https://hotelsunplaza.in","https://www.hotelsunplaza.in","https://erp.hotelsunplaza.in","https://sun-view.netlify.app"]
   ```
   *(Generate a valid `PII_ENCRYPTION_KEY` locally using Python: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`)*
4. Deploy! Render automatically runs:
   `alembic upgrade head && python -m app.seeds.run --with-demo && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. Verify your new backend URL in a browser:
   - `https://<your-backend>.onrender.com/api/v1/health` -> `{"status":"ok",...}`
   - `https://<your-backend>.onrender.com/api/v1/public/property` -> returns **Hotel Sun Plaza Narnaul** JSON.

---

### Step 3 — Point `erp.hotelsunplaza.in` to Netlify in Hostinger DNS

Your Next.js frontend is already live on Netlify at `https://sun-view.netlify.app`.

1. Open **Hostinger hPanel -> Domains -> DNS / Nameservers** for `hotelsunplaza.in`.
2. Add a **CNAME** record:
   - **Type:** `CNAME`
   - **Name:** `erp`
   - **Target:** `sun-view.netlify.app`
   - **TTL:** `300` (or default)
3. Open **Netlify -> sun-view -> Domain management** and add `erp.hotelsunplaza.in` (Netlify provisions SSL automatically).
4. *(Optional: Using Hostinger Business Node.js Web App instead of Netlify)*
   - If you prefer hosting `frontend/` inside Hostinger Business/Cloud hPanel, open **hPanel -> Websites -> Add Website -> Node.js**, connect `amitnnl/sun-view`, set root directory to `frontend`, build command `npm run build`, start command `npm start`, and add `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_WS_URL`, and `NEXT_PUBLIC_APP_NAME` in hPanel Environment Variables.
5. **Update Netlify Environment Variables** (**Site configuration -> Environment variables**):
   - `NEXT_PUBLIC_API_URL` = `https://<your-backend>.onrender.com/api/v1` *(or `https://api.hotelsunplaza.in/api/v1`)*
   - `NEXT_PUBLIC_WS_URL` = `wss://<your-backend>.onrender.com/ws/v1`
   - `NEXT_PUBLIC_APP_NAME` = `Hotel Sun Plaza ERP`
6. Click **Deploys -> Trigger deploy -> Clear cache and deploy site** on Netlify.

---

### Step 4 — Connect WordPress on Hostinger (`https://hotelsunplaza.in/`)

1. Log into WordPress Admin (`https://hotelsunplaza.in/wp-admin`).
2. Go to **Plugins -> Add New -> Upload Plugin**.
3. Upload `dist/hotel-sunplaza-erp-bridge.zip`, click **Install Now**, and click **Activate**.
4. Open **Settings -> Sun Plaza ERP** and enter:
   - **ERP API Base URL:** `https://<your-backend>.onrender.com/api/v1`
5. Place shortcodes on your WordPress / Elementor pages:
   - `[sunplaza_rooms_live]` — Live Deluxe / Executive / Plaza Suite availability & rates
   - `[sunplaza_booking_widget]` — Direct online room reservation form
   - `[sunplaza_table_booking]` — Multi-cuisine restaurant table reservation form

---

## Plan B — All-in-One on Hostinger KVM VPS (If You Upgrade from Shared Hosting)

If you use a **Hostinger VPS** (Ubuntu 22.04/24.04 with Docker):
1. In **Hostinger hPanel -> DNS / Nameservers**, point `A` records for `erp` and `api` (or `erp.hotelsunplaza.in`) to your VPS public IP.
2. SSH into the VPS (`ssh root@<VPS_IP>`) and run:
   ```bash
   git clone https://github.com/amitnnl/sun-view.git /opt/sun-view
   cd /opt/sun-view
   cp .env.example .env
   # Edit .env with strong MYSQL_PASSWORD, REDIS_PASSWORD, JWT_SECRET_KEY, PII_ENCRYPTION_KEY,
   # BOOTSTRAP_ADMIN_EMAIL, BOOTSTRAP_ADMIN_PASSWORD, CORS_ORIGINS, NEXT_PUBLIC_API_URL
   docker compose up -d --build
   docker compose exec backend alembic upgrade head
   docker compose exec backend python -m app.seeds.run --with-demo
   ```
3. Configure SSL certificates (`certbot`) for `infra/nginx/nginx.conf` so HTTPS serves both the ERP frontend and `/api/v1/` backend cleanly on one VPS.

---

## Post-Go-Live Checklist
- [ ] Sign in at `https://erp.hotelsunplaza.in/login` and immediately change the initial admin password.
- [ ] Make one test booking via `[sunplaza_booking_widget]` on `hotelsunplaza.in` and verify it shows under **Hotel -> Reservations**.
- [ ] Test **POS -> Bill & GST Invoice -> Print 80mm / Print A4** and **Invoices -> PDF**.
- [ ] Enable automated backups in **Hostinger hPanel -> Files -> Backups** (and/or database backups).
