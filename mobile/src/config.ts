/**
 * App-wide configuration.
 *
 * API_BASE_URL points at the VPS backend. Override per build via the
 * EXPO_PUBLIC_API_BASE_URL environment variable (read at bundle time).
 */
export const API_BASE_URL =
  process.env.EXPO_PUBLIC_API_BASE_URL ?? 'https://api.presenz.example.com';

export const API_V1 = `${API_BASE_URL}/api/v1`;

/**
 * Geofence gating thresholds. `radius_meters` normally comes from the server per office;
 * these are safety fallbacks / hard limits applied client-side.
 */
export const GEOFENCE = {
  /** Fallback radius if no office geofence is cached yet. */
  defaultRadiusMeters: 50,
  /** Reject a fix whose reported accuracy is worse (larger) than this, in metres. */
  maxAccuracyMeters: 30,
} as const;

/** Local selfie compression target (per spec: 800px wide, quality 0.7). */
export const IMAGE_COMPRESSION = {
  maxWidth: 800,
  quality: 0.7,
} as const;
