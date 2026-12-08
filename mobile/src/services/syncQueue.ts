/**
 * Background sync engine.
 *
 * Uploads every `pending_sync` attendance log to the VPS. On HTTP 200/201 (stored OR
 * duplicate) the row is marked `synced` and its local selfie is deleted to reclaim storage.
 * Transient/network failures leave the row `pending_sync` so it is retried on the next run;
 * a 4xx that is not idempotency-related marks the row `failed`.
 *
 * `runSync` is guarded by a module-level lock so overlapping triggers (reconnect +
 * foreground firing together) cannot double-upload.
 */
import * as FileSystem from 'expo-file-system';

import { ApiError, syncAttendance } from './apiClient';
import {
  getPendingLogs,
  updateSyncStatus,
  type AttendanceLog,
} from './sqliteHelper';

let syncing = false;

export interface SyncRunResult {
  attempted: number;
  synced: number;
  failed: number;
  skipped: boolean; // true if another run was already in progress
}

/** Delete a cached selfie; ignore if already gone. */
async function purgeImage(path: string): Promise<void> {
  try {
    const info = await FileSystem.getInfoAsync(path);
    if (info.exists) {
      await FileSystem.deleteAsync(path, { idempotent: true });
    }
  } catch {
    // Non-fatal: the row is already synced; a leftover file is harmless.
  }
}

function toPayload(log: AttendanceLog): Record<string, unknown> {
  return {
    client_event_id: log.client_event_id,
    event_type: log.event_type,
    timestamp: log.timestamp,
    gps_latitude: log.gps_latitude,
    gps_longitude: log.gps_longitude,
    accuracy: log.accuracy,
  };
}

/**
 * Process the pending queue once. Safe to call repeatedly / concurrently.
 */
export async function runSync(): Promise<SyncRunResult> {
  if (syncing) {
    return { attempted: 0, synced: 0, failed: 0, skipped: true };
  }
  syncing = true;
  const result: SyncRunResult = { attempted: 0, synced: 0, failed: 0, skipped: false };

  try {
    const pending = await getPendingLogs();
    for (const log of pending) {
      result.attempted += 1;
      try {
        await syncAttendance({
          payload: toPayload(log),
          imageUri: log.local_image_path,
        });
        // 200 (duplicate) or 201 (stored) both reach here.
        await updateSyncStatus(log.client_event_id, 'synced');
        await purgeImage(log.local_image_path);
        result.synced += 1;
      } catch (err) {
        if (err instanceof ApiError && err.status >= 400 && err.status < 500) {
          // Permanent client-side rejection (e.g. 422 bad payload): don't retry forever.
          await updateSyncStatus(log.client_event_id, 'failed');
          result.failed += 1;
        } else {
          // Network / 5xx: leave as pending for the next trigger.
          result.failed += 1;
        }
      }
    }
    return result;
  } finally {
    syncing = false;
  }
}
