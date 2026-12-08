/**
 * Attendance recording orchestration.
 *
 * Given a geofence-validated fix and a captured selfie, this:
 *   1. generates a client_event_id (UUID v4),
 *   2. compresses + stores the selfie in cache,
 *   3. writes the attendance_logs row as 'pending_sync' (offline-first — no network needed),
 *   4. kicks a best-effort sync (fire-and-forget; failure just leaves it queued).
 */
import { v4 as uuidv4 } from 'uuid';

import type { EventType } from '../db/schema';
import { processSelfie } from './imageService';
import { insertAttendanceLog } from './sqliteHelper';
import { runSync } from './syncQueue';

export interface RecordAttendanceInput {
  userId: string;
  eventType: EventType;
  latitude: number;
  longitude: number;
  accuracy: number;
  selfieUri: string;
}

export async function recordAttendance(
  input: RecordAttendanceInput
): Promise<string> {
  const clientEventId = uuidv4();
  const localImagePath = await processSelfie(input.selfieUri, clientEventId);

  await insertAttendanceLog({
    client_event_id: clientEventId,
    user_id: input.userId,
    event_type: input.eventType,
    timestamp: new Date().toISOString(), // ISO 8601 UTC
    gps_latitude: input.latitude,
    gps_longitude: input.longitude,
    accuracy: input.accuracy,
    local_image_path: localImagePath,
  });

  // Best-effort immediate sync; offline failures stay queued for the network listener.
  void runSync();

  return clientEventId;
}
