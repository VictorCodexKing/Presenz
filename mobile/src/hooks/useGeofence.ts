/**
 * useGeofence — requests ACCESS_FINE_LOCATION, takes a high-accuracy fix, and evaluates it
 * against the cached office geofence using the Haversine validator.
 *
 * Returns a `check()` action the UI calls before unlocking the camera. The hook never
 * mutates state after unmount.
 */
import * as Location from 'expo-location';
import { useCallback, useEffect, useRef, useState } from 'react';

import { GEOFENCE } from '../config';
import {
  evaluateGeofence,
  type Fix,
  type GeofenceEvaluation,
} from '../services/geo';
import { getGeofence, type CachedGeofence } from '../services/sqliteHelper';

export interface GeofenceState {
  checking: boolean;
  evaluation: GeofenceEvaluation | null;
  fix: Fix | null;
  error: string | null;
}

export function useGeofence() {
  const [state, setState] = useState<GeofenceState>({
    checking: false,
    evaluation: null,
    fix: null,
    error: null,
  });
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  const check = useCallback(async (): Promise<{
    evaluation: GeofenceEvaluation;
    fix: Fix;
  } | null> => {
    setState((s) => ({ ...s, checking: true, error: null }));

    try {
      const { status } = await Location.requestForegroundPermissionsAsync();
      if (status !== 'granted') {
        const err = 'Location permission denied. Enable precise location to continue.';
        if (mounted.current) {
          setState((s) => ({ ...s, checking: false, error: err }));
        }
        return null;
      }

      const center: CachedGeofence | null = await getGeofence();
      if (!center) {
        const err = 'No office geofence available. Connect once to sync your office.';
        if (mounted.current) {
          setState((s) => ({ ...s, checking: false, error: err }));
        }
        return null;
      }

      const pos = await Location.getCurrentPositionAsync({
        accuracy: Location.Accuracy.Highest,
      });
      const fix: Fix = {
        latitude: pos.coords.latitude,
        longitude: pos.coords.longitude,
        // Fall back to a large value so a missing accuracy fails the gate, not passes it.
        accuracy: pos.coords.accuracy ?? Number.MAX_SAFE_INTEGER,
      };

      const evaluation = evaluateGeofence(fix, center, GEOFENCE.maxAccuracyMeters);
      if (mounted.current) {
        setState({ checking: false, evaluation, fix, error: null });
      }
      return { evaluation, fix };
    } catch (e) {
      const err = e instanceof Error ? e.message : 'Failed to read location.';
      if (mounted.current) {
        setState((s) => ({ ...s, checking: false, error: err }));
      }
      return null;
    }
  }, []);

  return { ...state, check };
}
