/**
 * SQLite schema definitions for the Presenz mobile app.
 *
 * `attendance_logs` matches the implementation-plan spec exactly. `session` and
 * `office_geofence` cache the data needed for fully offline launch + geofence checks.
 * JWTs themselves are NOT stored here — they live in expo-secure-store (see Module 3).
 */

/** Current schema version. Bump when adding a migration step in `migrations.ts`. */
export const SCHEMA_VERSION = 1;

export type SyncStatus = 'pending_sync' | 'synced' | 'failed';
export type EventType = 'ARRIVAL' | 'DEPARTURE';

/**
 * Offline attendance queue. One row per captured ARRIVAL/DEPARTURE event.
 * `client_event_id` is a device-generated UUID v4 and the idempotency key used by sync.
 */
export const CREATE_ATTENDANCE_LOGS = `
CREATE TABLE IF NOT EXISTS attendance_logs (
  client_event_id   TEXT PRIMARY KEY NOT NULL,
  user_id           TEXT NOT NULL,
  event_type        TEXT NOT NULL CHECK (event_type IN ('ARRIVAL', 'DEPARTURE')),
  timestamp         TEXT NOT NULL,
  gps_latitude      REAL NOT NULL,
  gps_longitude     REAL NOT NULL,
  accuracy          REAL NOT NULL,
  local_image_path  TEXT NOT NULL,
  sync_status       TEXT NOT NULL DEFAULT 'pending_sync'
                      CHECK (sync_status IN ('pending_sync', 'synced', 'failed'))
);
`;

/** Index to let the sync worker quickly find everything still pending. */
export const CREATE_ATTENDANCE_SYNC_INDEX = `
CREATE INDEX IF NOT EXISTS ix_attendance_logs_sync_status
  ON attendance_logs (sync_status);
`;

/**
 * Cached session for offline launch. Single-row table (id = 1). Holds non-secret
 * session metadata; access/refresh tokens are kept in expo-secure-store.
 */
export const CREATE_SESSION = `
CREATE TABLE IF NOT EXISTS session (
  id           INTEGER PRIMARY KEY CHECK (id = 1),
  user_id      TEXT NOT NULL,
  role         TEXT NOT NULL,
  email        TEXT,
  updated_at   TEXT NOT NULL
);
`;

/**
 * Cached office geofence, refreshed on each successful login / profile sync.
 * Single-row table (id = 1). Enables geofence validation while fully offline.
 */
export const CREATE_OFFICE_GEOFENCE = `
CREATE TABLE IF NOT EXISTS office_geofence (
  id             INTEGER PRIMARY KEY CHECK (id = 1),
  latitude       REAL NOT NULL,
  longitude      REAL NOT NULL,
  radius_meters  INTEGER NOT NULL,
  updated_at     TEXT NOT NULL
);
`;

/** All statements that compose schema version 1, in creation order. */
export const SCHEMA_V1_STATEMENTS: string[] = [
  CREATE_ATTENDANCE_LOGS,
  CREATE_ATTENDANCE_SYNC_INDEX,
  CREATE_SESSION,
  CREATE_OFFICE_GEOFENCE,
];
