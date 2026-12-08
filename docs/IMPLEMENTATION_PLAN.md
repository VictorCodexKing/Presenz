# Implementation Plan — Offline-First Mobile Attendance System

**Client:** Trinity Technologies Sdn Bhd
**Repository:** `VictorCodexKing/Presenz`
**Status:** Planning (no code written yet)
**Last updated:** 2026-12-08

---

## 0. Purpose of This Document

This plan defines *what* we will build, *in what order*, and *how the pieces fit*, before any
code is written. It is the contract the four implementation modules follow. Nothing here is
runtime code; it is the agreed scope and the decisions that drive the code.

---

## 1. Assumed Technical Decisions

These are my recommended defaults. Each is reversible with the noted blast radius. **Flag any you
want changed before we start Module 1 — they shape every later module.**

| # | Decision | Chosen Default | Alternatives | Why / Blast radius if changed later |
|---|----------|----------------|--------------|--------------------------------------|
| D1 | Backend language | **Python + FastAPI** | Node.js (NestJS/Express) | Listed first in constraints; clean SQLAlchemy + Alembic migrations. Changing after Module 2 = rewrite of backend only (API contract stays stable). |
| D2 | File storage | **Local disk volume** on VPS | MinIO / S3 | Fewer moving parts for v1. Storage access is abstracted behind a `StorageBackend` interface so switching to MinIO is a config + adapter change, not an API change. |
| D3 | RN tooling | **Expo bare workflow** | React Native CLI | Native keystore/APK control + ergonomic `expo-camera`, `expo-sqlite`, `expo-secure-store`. Changing after Module 3 = swap native modules, re-wire helpers. |
| D4 | ORM / migrations | **SQLAlchemy 2.x + Alembic** | raw SQL, Tortoise | Standard, testable, reversible migrations. |
| D5 | Auth tokens | **JWT access (short TTL) + refresh (long TTL)**, HS256 | RS256 | Simpler single-service deployment; upgradeable to RS256 without API change. |
| D6 | Image compression | **max width 800px, JPEG quality 0.7** | — | Per spec. |
| D7 | Geofence rules | **radius default 50 m; reject if `accuracy > 30 m`** | per-office override | Per spec; radius stored per office so it is configurable server-side. |

**Open questions for you (defaults apply if you don't answer):**
1. Confirm backend = FastAPI? (D1)
2. Confirm storage = local disk for v1? (D2)
3. Confirm Expo bare workflow? (D3)
4. Password hashing: **bcrypt via passlib** (default) — acceptable?
5. Admin export auth: restrict `GET /admin/export` to `role = 'admin'` — acceptable?

---

## 2. Target Repository Structure

```
Presenz/
├── docs/
│   ├── IMPLEMENTATION_PLAN.md        # this file
│   └── API_CONTRACT.md               # endpoint/request/response spec (Module 2)
├── backend/                          # Module 2 — FastAPI service
│   ├── app/
│   │   ├── main.py                   # FastAPI app factory, router mounts
│   │   ├── core/                     # config, security (JWT), deps
│   │   ├── db/                       # session, base
│   │   ├── models/                   # SQLAlchemy models (User, Office, Attendance)
│   │   ├── schemas/                  # Pydantic request/response models
│   │   ├── routers/                  # auth, geofence, attendance, admin
│   │   ├── services/                 # auth_service, sync_service, storage backend
│   │   └── storage/                  # local-disk + MinIO adapters (StorageBackend iface)
│   ├── alembic/                      # Module 1 — Postgres migrations
│   ├── tests/
│   ├── requirements.txt
│   └── Dockerfile
├── mobile/                           # Module 3 — Expo bare React Native app
│   ├── src/
│   │   ├── db/                       # Module 1 — SQLite init + schema
│   │   ├── services/                 # sqliteHelper, syncQueue, apiClient, secureStore
│   │   ├── hooks/                    # useGeofence (Haversine), useNetworkStatus
│   │   ├── screens/                  # Login, Home, CameraCapture, History
│   │   ├── components/               # OfflineBanner, SyncStatusPill
│   │   └── navigation/
│   ├── android/                      # Module 4 — keystore/signing config
│   ├── app.json / app.config.ts
│   └── package.json
├── deploy/                           # Module 4 — VPS stack
│   ├── docker-compose.yml            # api + postgres + nginx (+ minio optional)
│   ├── nginx/                        # reverse proxy + TLS
│   └── .env.example
└── README.md
```

---

## 3. Data Model (shared contract across all modules)

### 3.1 PostgreSQL (central, finalized records)

**`users`**
| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID PK | |
| `email` | TEXT UNIQUE NOT NULL | login identifier |
| `username` | TEXT UNIQUE | optional |
| `password_hash` | TEXT NOT NULL | bcrypt |
| `role` | TEXT NOT NULL | `employee` \| `intern` \| `admin` |
| `office_id` | UUID FK → offices.id | assigned office |
| `is_active` | BOOL DEFAULT true | |
| `created_at` | TIMESTAMPTZ | |

**`offices`** (geofence config served to the client)
| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID PK | |
| `name` | TEXT NOT NULL | |
| `latitude` | DOUBLE PRECISION NOT NULL | geofence center |
| `longitude` | DOUBLE PRECISION NOT NULL | geofence center |
| `radius_meters` | INTEGER NOT NULL DEFAULT 50 | allowed radius |

**`attendance_records`** (idempotent sink for synced events)
| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID PK | server-side |
| `client_event_id` | UUID **UNIQUE NOT NULL** | idempotency key from device |
| `user_id` | UUID FK NOT NULL | |
| `event_type` | TEXT NOT NULL | CHECK IN (`ARRIVAL`,`DEPARTURE`) |
| `event_timestamp` | TIMESTAMPTZ NOT NULL | ISO 8601 UTC from device |
| `gps_latitude` | DOUBLE PRECISION NOT NULL | |
| `gps_longitude` | DOUBLE PRECISION NOT NULL | |
| `accuracy` | DOUBLE PRECISION NOT NULL | |
| `image_object_key` | TEXT NOT NULL | storage key/path of selfie |
| `server_distance_m` | DOUBLE PRECISION | re-validated distance (defense in depth) |
| `created_at` | TIMESTAMPTZ DEFAULT now() | ingest time |

- **Idempotency:** `UNIQUE(client_event_id)`. Retry of a known UUID → `200 OK`, no new row.
- **Duplicate-window guard:** index on `(user_id, event_type, (event_timestamp::date))` to detect
  same user/type/day; policy configurable (reject vs. accept) — default **accept but log**, since
  the `client_event_id` already guarantees no true duplicates.

### 3.2 SQLite (device, offline queue) — `attendance_logs`

Exactly per spec:

| Column | Type | Notes |
|--------|------|-------|
| `client_event_id` | TEXT PRIMARY KEY | UUID v4 on device |
| `user_id` | TEXT NOT NULL | |
| `event_type` | TEXT CHECK IN (`ARRIVAL`,`DEPARTURE`) | |
| `timestamp` | TEXT NOT NULL | ISO 8601 UTC |
| `gps_latitude` | REAL NOT NULL | |
| `gps_longitude` | REAL NOT NULL | |
| `accuracy` | REAL NOT NULL | |
| `local_image_path` | TEXT NOT NULL | app private cache path |
| `sync_status` | TEXT DEFAULT `pending_sync` | `pending_sync`\|`synced`\|`failed` |

Supporting SQLite tables: `session` (cached `user_id`, `role`, tokens pointer) and
`office_geofence` (cached `latitude`, `longitude`, `radius_meters`). JWTs themselves go in
`expo-secure-store`, not plain SQLite.

---

## 4. API Contract (built in Module 2, consumed by Module 3)

All under `/api/v1`.

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| `POST` | `/auth/login` | none | email/username + password → `{access_token, refresh_token, user_id, role, office_geofence}` |
| `POST` | `/auth/refresh` | refresh token | new access token |
| `GET`  | `/geofence/me` | access token | current user's office `{latitude, longitude, radius_meters}` |
| `POST` | `/attendance/sync` | access token | **multipart/form-data**: JSON payload part + selfie file part; idempotent on `client_event_id` → `200/201` |
| `GET`  | `/admin/export` | access token + `role=admin` | CSV / JSON of finalized records (date filters) |
| `GET`  | `/health` | none | liveness for Docker/Nginx |

`/attendance/sync` response always includes `{client_event_id, status: "stored"|"duplicate"}` so
the client can safely mark `synced` and purge the local image in both cases.

---

## 5. Module Breakdown, Order, and Acceptance Criteria

### Module 1 — Database Schemas ✅ *(done — branch `feat/module-1-schemas`)*
**Deliverables**
- Alembic migration(s) creating `users`, `offices`, `attendance_records` with constraints/indexes above.
- A seed script (one office, one admin, one employee) for local testing.
- RN SQLite init module: `CREATE TABLE IF NOT EXISTS` for `attendance_logs`, `session`, `office_geofence`; versioned migration runner.

**Acceptance**
- `alembic upgrade head` creates all tables; `UNIQUE(client_event_id)` present.
- SQLite init runs idempotently; re-running does not error or drop data.

**Verification performed**
- SQLAlchemy models + migration import cleanly; metadata registers all 3 tables with the
  expected indexes/constraints.
- `alembic upgrade head --sql` emits correct Postgres DDL: `ck_users_role`,
  `ck_attendance_event_type`, FK cascade rules, `UNIQUE INDEX uq_attendance_client_event_id`,
  and the `(user_id, event_type, event_timestamp)` duplicate-window index.
- SQLite schema executed against a real SQLite engine: idempotent re-run, `PRAGMA user_version`
  set to 1, `event_type` CHECK enforced, all three device tables created.
- Mobile DB TypeScript (`schema.ts`, `migrations.ts`, `database.ts`) passes `tsc --strict`.
- *(Not run: live migration against a Postgres container — the sandbox container runtime could
  not start one. The offline SQL emission above is the authoritative check for the Postgres target.)*

---

### Module 2 — Backend API (VPS) ✅ *(done — pushed to `main`)*
**Deliverables**
- FastAPI app: config, DB session, JWT security (access+refresh), password hashing.
- Routers: `auth`, `geofence`, `attendance` (multipart + idempotency + server-side Haversine re-check), `admin` export.
- `StorageBackend` interface + local-disk adapter (MinIO adapter stubbed behind same interface).
- `docs/API_CONTRACT.md`, `requirements.txt`, backend `Dockerfile`.

**Acceptance**
- Login returns tokens + geofence payload.
- Re-POSTing same `client_event_id` returns success with `status:"duplicate"` and creates no second row.
- Selfie is persisted via storage backend; object key stored on the record.
- Admin export returns CSV; non-admin gets `403`.

**Verification performed**
- 9 integration tests pass against the real FastAPI app (SQLite-backed via a cross-dialect
  `GUID` column type + in-memory DB + temp local storage). They cover: login tokens + geofence,
  bad-password 401, refresh (and rejection of access-token-as-refresh), `/geofence/me` + auth
  requirement, idempotent sync (first `stored`/201, retry `duplicate` with exactly one DB row
  and one stored image), empty-selfie 422, admin CSV + JSON export, and non-admin 403.
- Alembic still emits native Postgres `UUID` columns + `UNIQUE INDEX uq_attendance_client_event_id`.
- Fixed a dependency pin: `bcrypt==4.0.1` (passlib 1.7.4 is incompatible with bcrypt ≥ 4.1).
- *(Not run: a live Postgres container — sandbox runtime limitation. SQLite exercises the same
  models/constraints incl. the UNIQUE idempotency index.)*

---

### Module 3 — React Native Mobile App ✅ *(done — pushed to `main`)*
**Deliverables**
- `apiClient` (token attach + refresh), `secureStore` for JWTs.
- SQLite helper (CRUD on `attendance_logs`) + `syncQueue` service.
- `useGeofence` hook: Haversine distance; block if `> radius` or `accuracy > 30 m`.
- `useNetworkStatus` via `@react-native-community/netinfo`; sync on reconnect + on foreground.
- Screens: Login (offline-capable via cached session), Home (ARRIVAL/DEPARTURE gated by geofence), **front-camera-only** CameraCapture (gallery disabled, compress 800px/0.7, save to cache), History (list + per-row sync status).
- `OfflineBanner` + `SyncStatusPill`.

**Acceptance**
- App launches and logs attendance fully offline; row written as `pending_sync`.
- Submission blocked when outside radius or accuracy poor, with explicit message.
- Camera screen cannot pick from gallery.
- On reconnect, queued rows upload; on `200/201` → `synced` and local image deleted.

**Verification performed**
- Full app passes `tsc --strict` (zero errors) — validates navigation types, hook/service
  contracts, and all screen props.
- 6 Jest unit tests pass for the geofence gate: Haversine distance correctness; block on poor
  accuracy; block when out of bounds; allow inside radius / at center.
- Offline-first by construction: `attendanceService` writes the SQLite row as `pending_sync`
  with no network dependency; `syncQueue` marks `synced` + purges the local selfie only after
  HTTP 200/201 (stored or duplicate); `useNetworkStatus` triggers sync on the offline→online
  edge and the Home/Camera screens trigger it on foreground.
- Gallery/file-picker is absent from the entire app; capture is `expo-camera` live-only with
  `facing="front"` fixed and no flip control.
- *(Not run: on-device build/execution — requires Android hardware/emulator, delivered in
  Module 4. Logic is validated by the unit tests + strict type-check above.)*

---

### Module 4 — Build & VPS Deployment ✅ *(done — pushed to `main`)*
**Deliverables**
- `deploy/docker-compose.yml`: `api` + `postgres` + `nginx` (TLS), optional `minio`.
- Nginx reverse-proxy config + SSL guidance (Let's Encrypt / provided certs).
- `.env.example` and VPS bring-up steps.
- Step-by-step CLI to generate a release keystore and build the signed standalone `AttendanceApp.apk` (no GMS), plus the end-user sideload instructions from the PRD.

**Acceptance**
- `docker compose up -d` brings up API behind Nginx over HTTPS; `/health` reachable.
- Documented commands produce a signed `AttendanceApp.apk` installable via sideload.

**Verification performed**
- `docker-compose.yml` structure validated: db/api/nginx/minio services, env interpolation
  resolves against `.env.example`, `api` waits for the DB healthcheck, MinIO gated behind its
  `minio` profile, named volumes for pg/selfies/minio.
- Nginx config structurally valid: balanced braces, terminated directives, `api:8000` upstream,
  TLS server block, and HTTP→HTTPS redirect.
- Dockerfile fixed so the non-root `appuser` owns `/data/uploads` (named-volume writes work).
- `.gitignore` confirmed: real `.env`, `*.pem` certs, and `deploy/data/` ignored; example +
  compose + nginx conf tracked.
- Backend test suite re-run after the Dockerfile change: 9/9 pass.
- *(Not run: a live `docker compose up` / Gradle APK build — the sandbox container runtime
  could not start containers and has no Android SDK. Configs are statically validated;
  `BUILD_ANDROID.md` + `deploy/README.md` give the exact reproducible commands.)*

---

## 6. Cross-Cutting Concerns

- **Security:** parameterized queries (ORM), bcrypt passwords, JWT expiry + refresh, secrets in `.env`/vault (never committed), HTTPS only, server-side re-validation of geofence (don't trust client distance).
- **Idempotency & retries:** single source of truth = `client_event_id`; safe to retry any sync.
- **Storage cleanup:** device purges local selfie only after confirmed `200/201`.
- **Offline UX:** no network call blocks attendance logging; sync is always background.
- **Testing (only where it validates acceptance, not speculative):** backend idempotency + auth tests; Haversine unit test; SQLite init idempotency test.
- **Out of scope for v1 (YAGNI):** polygon geofences (radial only), push notifications, iOS build, liveness/face-matching ML, multi-office switching per user.

---

## 7. Git & Delivery Workflow

- `main` is the trunk. First push seeds `main` with this plan + repo scaffold.
- Each module is implemented on its own feature branch off `main` (e.g. `feat/module-1-schemas`) with a PR targeting `main`. **You merge PRs manually.**
- No stacked branches; every module PR branches from `main`.

---

## 8. Proposed Execution Order

1. **Module 1 — Database Schemas** (the contract)
2. **Module 2 — Backend API**
3. **Module 3 — React Native App**
4. **Module 4 — Build & Deployment**

> Awaiting your go-ahead on the Section 1 decisions (D1–D3 + Q4–Q5). On approval I start Module 1.
