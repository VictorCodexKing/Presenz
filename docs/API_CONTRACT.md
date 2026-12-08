# API Contract — Presenz Backend

Base path: `/api/v1`. All timestamps are ISO 8601 UTC. Auth is Bearer JWT unless noted.

---

## `GET /health`
Liveness probe. No auth.
```json
{ "status": "ok" }
```

---

## `POST /api/v1/auth/login`
No auth. Logs in with email **or** username.

**Request**
```json
{ "identifier": "employee@trinitytech.local", "password": "Employee#12345" }
```

**200 Response**
```json
{
  "access_token": "<jwt>",
  "refresh_token": "<jwt>",
  "token_type": "bearer",
  "user_id": "uuid",
  "role": "employee",
  "office_geofence": { "latitude": 3.157764, "longitude": 101.711861, "radius_meters": 50 }
}
```
`office_geofence` is `null` if the user has no assigned office.

**401** — invalid credentials.

---

## `POST /api/v1/auth/refresh`
No auth header; body carries the refresh token.

**Request**
```json
{ "refresh_token": "<jwt>" }
```

**200 Response**
```json
{ "access_token": "<jwt>", "token_type": "bearer" }
```
**401** — invalid/expired refresh token (or an access token used as a refresh token).

---

## `GET /api/v1/geofence/me`
Bearer access token. Returns the current user's office geofence.

**200 Response**
```json
{ "latitude": 3.157764, "longitude": 101.711861, "radius_meters": 50 }
```
**404** — no office assigned. **401** — missing/invalid token.

---

## `POST /api/v1/attendance/sync`
Bearer access token. **`multipart/form-data`**, idempotent on `client_event_id`.

**Form parts**
| Part | Type | Notes |
|------|------|-------|
| `payload` | text (JSON) | `AttendanceSyncPayload` (below) |
| `selfie` | file | live selfie JPEG (≤ 5 MB) |

**`payload` JSON**
```json
{
  "client_event_id": "uuid-v4",
  "event_type": "ARRIVAL",
  "timestamp": "2026-12-08T01:23:45Z",
  "gps_latitude": 3.157764,
  "gps_longitude": 101.711861,
  "accuracy": 8.0
}
```

**201 (stored) / 200-equivalent (duplicate) Response**
```json
{ "client_event_id": "uuid-v4", "status": "stored", "server_distance_m": 4.2 }
```
- `status: "stored"` — new record created (HTTP 201).
- `status: "duplicate"` — `client_event_id` already ingested; no new row or image written.
  **Either status is success**; the client marks the row `synced` and purges the local image.
- `server_distance_m` — server-recomputed Haversine distance from office center (defense in depth; informational).

**422** — invalid payload / empty selfie. **413** — selfie too large. **401** — bad token.

> Idempotency is enforced by `UNIQUE(client_event_id)` in PostgreSQL. Concurrent syncs of the
> same id resolve to a single stored row (first writer wins); the loser gets `duplicate`.

---

## `GET /api/v1/admin/export`
Bearer access token **and** `role = admin` (else **403**).

**Query params**
| Param | Default | Notes |
|-------|---------|-------|
| `fmt` | `csv` | `csv` or `json` |
| `date_from` | — | inclusive, `YYYY-MM-DD` (UTC day start) |
| `date_to` | — | inclusive, `YYYY-MM-DD` (UTC day end) |

- `fmt=csv` → `text/csv` attachment with columns: `client_event_id, user_id, event_type,
  event_timestamp, gps_latitude, gps_longitude, accuracy, server_distance_m, created_at`.
- `fmt=json` → JSON array of the same fields.
