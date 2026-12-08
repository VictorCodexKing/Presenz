# VPS Deployment — Presenz Backend

Brings up the backend stack (FastAPI + PostgreSQL + Nginx/TLS, optional MinIO) on an Ubuntu
VPS using Docker Compose.

## Prerequisites

- Ubuntu 22.04+ VPS with a public IP and a DNS A-record pointing your domain
  (e.g. `api.presenz.example.com`) at it.
- Docker Engine + Compose plugin installed:
  ```bash
  curl -fsSL https://get.docker.com | sh
  ```

## 1. Fetch the code and configure

```bash
git clone https://github.com/VictorCodexKing/Presenz.git
cd Presenz/deploy
cp .env.example .env
# Edit .env: set strong POSTGRES_PASSWORD and JWT_SECRET_KEY (openssl rand -hex 32).
```

Set your real domain in `nginx/conf.d/presenz.conf` (replace `api.presenz.example.com`).

## 2. Obtain TLS certificates

Using Let's Encrypt (certbot) on the host, issue certs for your domain, then copy them in:

```bash
sudo apt-get install -y certbot
sudo certbot certonly --standalone -d api.presenz.example.com

sudo cp /etc/letsencrypt/live/api.presenz.example.com/fullchain.pem nginx/certs/
sudo cp /etc/letsencrypt/live/api.presenz.example.com/privkey.pem  nginx/certs/
```

(For a quick internal test without a public domain, generate a self-signed pair into
`nginx/certs/` as `fullchain.pem` + `privkey.pem`.)

## Local testing (no domain / no TLS)

For a quick local run, `docker-compose.override.yml` (loaded automatically) exposes the API
on `http://localhost:8000`. Bring up just the DB + API:

```bash
cp .env.example .env            # set POSTGRES_PASSWORD + JWT_SECRET_KEY
docker compose --env-file .env up -d --build db api
docker compose exec api python -m app.db.seed    # demo accounts
curl http://localhost:8000/health                # {"status":"ok"}
# Interactive API docs: open http://localhost:8000/docs
```

## 3. Bring up the full stack (production, with Nginx/TLS)

Deploy with the base file explicitly so the local override is NOT applied:

```bash
docker compose -f docker-compose.yml --env-file .env up -d --build
```

The `api` container runs `alembic upgrade head` automatically on start, creating all tables.

Verify:
```bash
curl -k https://api.presenz.example.com/health      # {"status":"ok"}
```

## 4. Seed initial accounts (optional, first deploy)

```bash
docker compose exec api python -m app.db.seed
```

Creates one office (50 m geofence), one admin, and one employee. **Change the default
passwords** in `backend/app/db/seed.py` or create real users before going live.

## 5. Point the mobile app at the API

Build the APK (see [`../docs/BUILD_ANDROID.md`](../docs/BUILD_ANDROID.md)) with:
```bash
EXPO_PUBLIC_API_BASE_URL=https://api.presenz.example.com
```

## Using MinIO instead of local disk

Set `STORAGE_BACKEND=minio` and the `MINIO_*` values in `.env`, add `minio` to
`backend/requirements.txt`, then:
```bash
docker compose --profile minio --env-file .env up -d --build
```

## Operations

```bash
docker compose logs -f api          # tail API logs
docker compose exec db psql -U presenz presenz   # DB shell
docker compose down                 # stop (data persists in named volumes)
```

Certificate renewal: re-run certbot, re-copy the pems, then `docker compose restart nginx`.
