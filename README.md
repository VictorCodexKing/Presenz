# Presenz — Offline-First Mobile Attendance System

Internal on-site presence verification and offline-resilient attendance tracking for
**Trinity Technologies Sdn Bhd** employees and interns.

## What it does

- **Dual-factor physical verification** — high-accuracy GPS geofence check (Haversine) + mandatory
  live front-camera selfie (gallery/file-picker disabled) for every `ARRIVAL` / `DEPARTURE` event.
- **Offline-first** — attendance is written to local SQLite immediately (`pending_sync`); a
  background worker syncs to the VPS when connectivity returns.
- **Idempotent sync** — each event carries a device-generated `client_event_id` (UUID v4); the
  backend enforces uniqueness so retries never create duplicates.

## Architecture

| Layer | Technology |
|-------|-----------|
| Mobile client | React Native (Expo bare) → signed `AttendanceApp.apk`, no GMS |
| Local DB | SQLite + `expo-secure-store` for JWTs |
| Backend API | Python / FastAPI on a VPS |
| Central DB | PostgreSQL |
| File storage | Local disk volume (MinIO-ready interface) |
| Infra | Docker Compose + Nginx + TLS |

## Repository layout

```
docs/      Plans and API contract
backend/   FastAPI service + Alembic migrations
mobile/    Expo bare React Native app
deploy/    docker-compose stack, Nginx, env
```

## Status

All four modules implemented:

1. ✅ **Database schemas** — PostgreSQL migrations (Alembic) + RN SQLite init
2. ✅ **Backend API** — auth, geofence config, idempotent multipart sync, admin export
3. ✅ **React Native app** — offline capture, geofence gate, background sync queue
4. ✅ **Build & deployment** — Docker Compose + Nginx/TLS stack, signed APK build guide

See [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md) for the full plan,
[`docs/API_CONTRACT.md`](docs/API_CONTRACT.md) for the API, and
[`docs/BUILD_ANDROID.md`](docs/BUILD_ANDROID.md) + [`deploy/README.md`](deploy/README.md)
for building and deploying.

## Quick start

**Backend (VPS):**
```bash
cd deploy && cp .env.example .env   # set POSTGRES_PASSWORD + JWT_SECRET_KEY
docker compose --env-file .env up -d --build
```

**Mobile (signed APK):**
```bash
cd mobile && npm install
npx expo prebuild --platform android --clean
export EXPO_PUBLIC_API_BASE_URL=https://api.your-domain.com
cd android && ./gradlew assembleRelease
```
