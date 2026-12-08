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

Under active development, built in four modules:

1. **Database schemas** (PostgreSQL migrations + SQLite init) ← in progress
2. Backend API (VPS)
3. React Native mobile app
4. Build & VPS deployment

See [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md) for the full plan.
