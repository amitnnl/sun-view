# SunView Hospitality ERP — Production Deployment Guide

This guide describes how to deploy the **Hotel & Restaurant Management ERP** cleanly on a VPS or cloud VM using Docker Compose, MySQL 8, Redis 7, and Nginx with TLS.

---

## 1. Prerequisites

- Linux VPS / Cloud VM (Ubuntu 22.04/24.04 or Debian 12 recommended, >= 4 GB RAM, >= 2 vCPU)
- **Docker Engine** (`>= 24.x`) & **Docker Compose** plugin (`>= 2.20`)
- A domain or subdomain (e.g., `erp.example.com`) pointed to your server's public IP

---

## 2. Environment Configuration (Zero Hardcoded Secrets)

1. Copy the template file:
   ```bash
   cp .env.example .env
   chmod 600 .env
   ```
2. Generate cryptographic secrets and store them in `.env` (never commit `.env` to Git):
   ```bash
   # 64-byte JWT secret
   openssl rand -hex 64

   # 32-byte Fernet encryption key for guest identity PII
   python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```
3. Populate mandatory variables in `.env`:
   - `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_ROOT_PASSWORD`
   - `DATABASE_URL` (`mysql+aiomysql://<user>:<password>@mysql:3306/<db>?charset=utf8mb4`)
   - `DATABASE_URL_SYNC` (`mysql+pymysql://<user>:<password>@mysql:3306/<db>?charset=utf8mb4`)
   - `REDIS_PASSWORD`, `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`
   - `JWT_SECRET_KEY`, `PII_ENCRYPTION_KEY`
   - `CORS_ORIGINS=["https://erp.example.com"]`
   - `REFRESH_COOKIE_SECURE=true` (when running over HTTPS)
   - `BOOTSTRAP_ADMIN_EMAIL` and `BOOTSTRAP_ADMIN_PASSWORD` (for initial setup only; change password immediately after first login and set `RUN_BOOTSTRAP_SEED=false`)

---

## 3. SSL / TLS Setup (Let's Encrypt / Certbot)

1. Provision certificates on the host (with port 80 open):
   ```bash
   sudo certbot certonly --standalone -d erp.example.com
   mkdir -p infra/nginx/ssl
   sudo cp /etc/letsencrypt/live/erp.example.com/fullchain.pem infra/nginx/ssl/fullchain.pem
   sudo cp /etc/letsencrypt/live/erp.example.com/privkey.pem infra/nginx/ssl/privkey.pem
   ```
2. Uncomment the HTTPS `server { listen 443 ssl http2; ... }` block in [infra/nginx/nginx.conf](infra/nginx/nginx.conf), update `server_name`, and optionally redirect port 80 traffic cleanly to HTTPS.

---

## 4. Build, Migrate & Launch

```bash
# 1. Build production images & start MySQL + Redis + Backend + Frontend + Nginx
docker compose up -d --build

# 2. Verify backend container health and Alembic schema version
docker compose exec backend alembic current
curl -fsS http://127.0.0.1/api/v1/health

# 3. Initial idempotent RBAC + India GST seed (run once; add --with-demo for sample hotel/restaurant data)
docker compose exec backend python -m app.seeds.run
# Optional sample dataset:
# docker compose exec backend python -m app.seeds.run --with-demo
```

---

## 5. Automated Backups & Disaster Recovery

### Scheduled Nightly Backups (`cron`)
Add the bundled backup script to root or deploy-user crontab (`crontab -e`):
```cron
0 2 * * * /opt/sun-view/infra/scripts/backup_mysql.sh >> /var/log/sunview_backup.log 2>&1
```
Backups are stored compressed in `./backups/sunview_erp_YYYYMMDD_HHMMSS.sql.gz`, verified via `gzip -t`, and pruned after `BACKUP_RETENTION_DAYS` (default `30`).

### Restoring from Backup
```bash
chmod +x infra/scripts/restore_mysql.sh
./infra/scripts/restore_mysql.sh ./backups/sunview_erp_20261130_020000.sql.gz
```

---

## 6. Monitoring & Operations

- **Health Check:** `GET /api/v1/health` returns `{"success": true, "data": {"status": "healthy", "database": "connected"}}`.
- **Logs:** Every HTTP response includes an `X-Request-ID` header matching structured application logs (`docker compose logs -f backend`).
- **Database Slow Queries:** Logged to `/var/lib/mysql/mysql-slow.log` inside `mysql_data` for queries exceeding `1s`.
- **Upgrades:**
  ```bash
  git pull
  docker compose build backend frontend
  docker compose up -d
  ```
  `backend/entrypoint.sh` automatically applies pending `alembic upgrade head` migrations before Uvicorn starts serving traffic.
