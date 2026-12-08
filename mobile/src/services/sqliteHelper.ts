/**
 * SQLite data-access helper.
 *
 * Thin, typed CRUD over the three device tables defined in Module 1. The sync queue and UI
 * use these functions rather than touching SQL directly.
 */
import { getDatabase } from '../db/database';
import type { EventType, SyncStatus } from '../db/schema';

export interface AttendanceLog {
  client_event_id: string;
  user_id: string;
  event_type: EventType;
  timestamp: string; // ISO 8601 UTC
  gps_latitude: number;
  gps_longitude: number;
  accuracy: number;
  local_image_path: string;
  sync_status: SyncStatus;
}

export interface CachedSession {
  user_id: string;
  role: string;
  email: string | null;
}

export interface CachedGeofence {
  latitude: number;
  longitude: number;
  radius_meters: number;
}

/* ----------------------------- attendance_logs ----------------------------- */

/** Insert a new attendance event. Defaults sync_status to 'pending_sync'. */
export async function insertAttendanceLog(
  log: Omit<AttendanceLog, 'sync_status'> & { sync_status?: SyncStatus }
): Promise<void> {
  const db = getDatabase();
  await db.runAsync(
    `INSERT INTO attendance_logs
       (client_event_id, user_id, event_type, timestamp,
        gps_latitude, gps_longitude, accuracy, local_image_path, sync_status)
     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`,
    [
      log.client_event_id,
      log.user_id,
      log.event_type,
      log.timestamp,
      log.gps_latitude,
      log.gps_longitude,
      log.accuracy,
      log.local_image_path,
      log.sync_status ?? 'pending_sync',
    ]
  );
}

/** All logs still awaiting upload, oldest first. */
export async function getPendingLogs(): Promise<AttendanceLog[]> {
  const db = getDatabase();
  return db.getAllAsync<AttendanceLog>(
    `SELECT * FROM attendance_logs
      WHERE sync_status = 'pending_sync'
      ORDER BY timestamp ASC`
  );
}

/** All logs for history display, newest first. */
export async function getAllLogs(): Promise<AttendanceLog[]> {
  const db = getDatabase();
  return db.getAllAsync<AttendanceLog>(
    `SELECT * FROM attendance_logs ORDER BY timestamp DESC`
  );
}

export async function updateSyncStatus(
  clientEventId: string,
  status: SyncStatus
): Promise<void> {
  const db = getDatabase();
  await db.runAsync(
    `UPDATE attendance_logs SET sync_status = ? WHERE client_event_id = ?`,
    [status, clientEventId]
  );
}

/** Count of rows not yet synced — drives the offline/pending badge. */
export async function getPendingCount(): Promise<number> {
  const db = getDatabase();
  const row = await db.getFirstAsync<{ n: number }>(
    `SELECT COUNT(*) AS n FROM attendance_logs WHERE sync_status = 'pending_sync'`
  );
  return row?.n ?? 0;
}

/* --------------------------------- session --------------------------------- */

export async function saveSession(s: CachedSession): Promise<void> {
  const db = getDatabase();
  await db.runAsync(
    `INSERT INTO session (id, user_id, role, email, updated_at)
     VALUES (1, ?, ?, ?, ?)
     ON CONFLICT(id) DO UPDATE SET
       user_id = excluded.user_id,
       role = excluded.role,
       email = excluded.email,
       updated_at = excluded.updated_at`,
    [s.user_id, s.role, s.email, new Date().toISOString()]
  );
}

export async function getSession(): Promise<CachedSession | null> {
  const db = getDatabase();
  const row = await db.getFirstAsync<CachedSession>(
    `SELECT user_id, role, email FROM session WHERE id = 1`
  );
  return row ?? null;
}

export async function clearSession(): Promise<void> {
  const db = getDatabase();
  await db.runAsync(`DELETE FROM session WHERE id = 1`);
}

/* ----------------------------- office_geofence ----------------------------- */

export async function saveGeofence(g: CachedGeofence): Promise<void> {
  const db = getDatabase();
  await db.runAsync(
    `INSERT INTO office_geofence (id, latitude, longitude, radius_meters, updated_at)
     VALUES (1, ?, ?, ?, ?)
     ON CONFLICT(id) DO UPDATE SET
       latitude = excluded.latitude,
       longitude = excluded.longitude,
       radius_meters = excluded.radius_meters,
       updated_at = excluded.updated_at`,
    [g.latitude, g.longitude, g.radius_meters, new Date().toISOString()]
  );
}

export async function getGeofence(): Promise<CachedGeofence | null> {
  const db = getDatabase();
  const row = await db.getFirstAsync<CachedGeofence>(
    `SELECT latitude, longitude, radius_meters FROM office_geofence WHERE id = 1`
  );
  return row ?? null;
}
