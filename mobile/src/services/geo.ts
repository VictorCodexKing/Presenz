/**
 * Geospatial helpers (client mirror of the backend's Haversine).
 *
 * Kept as pure functions so the gating logic is unit-testable without React/native modules.
 */
const EARTH_RADIUS_M = 6_371_000;

const toRad = (deg: number): number => (deg * Math.PI) / 180;

/** Great-circle distance between two WGS-84 coordinates, in metres. */
export function haversineMeters(
  lat1: number,
  lon1: number,
  lat2: number,
  lon2: number
): number {
  const dPhi = toRad(lat2 - lat1);
  const dLambda = toRad(lon2 - lon1);
  const phi1 = toRad(lat1);
  const phi2 = toRad(lat2);

  const a =
    Math.sin(dPhi / 2) ** 2 +
    Math.cos(phi1) * Math.cos(phi2) * Math.sin(dLambda / 2) ** 2;
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  return EARTH_RADIUS_M * c;
}

export interface Fix {
  latitude: number;
  longitude: number;
  accuracy: number;
}

export interface GeofenceCenter {
  latitude: number;
  longitude: number;
  radius_meters: number;
}

export interface GeofenceEvaluation {
  allowed: boolean;
  distanceMeters: number;
  reason: 'ok' | 'poor_accuracy' | 'out_of_bounds';
  message: string;
}

/**
 * Decide whether a GPS fix passes the geofence gate.
 * Blocks when accuracy is worse than `maxAccuracyMeters` or the fix is outside the radius.
 */
export function evaluateGeofence(
  fix: Fix,
  center: GeofenceCenter,
  maxAccuracyMeters: number
): GeofenceEvaluation {
  const distanceMeters = haversineMeters(
    fix.latitude,
    fix.longitude,
    center.latitude,
    center.longitude
  );

  if (fix.accuracy > maxAccuracyMeters) {
    return {
      allowed: false,
      distanceMeters,
      reason: 'poor_accuracy',
      message: `GPS accuracy too low (±${Math.round(fix.accuracy)}m). Move to open sky and retry.`,
    };
  }

  if (distanceMeters > center.radius_meters) {
    return {
      allowed: false,
      distanceMeters,
      reason: 'out_of_bounds',
      message: `You are ${Math.round(distanceMeters)}m from the office (allowed: ${center.radius_meters}m). Move closer to check in.`,
    };
  }

  return {
    allowed: true,
    distanceMeters,
    reason: 'ok',
    message: `Inside office geofence (${Math.round(distanceMeters)}m from center).`,
  };
}
