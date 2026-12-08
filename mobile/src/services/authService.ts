/**
 * Auth orchestration for the client.
 *
 * On successful login: persist tokens (secure store), cache session + office geofence
 * (SQLite) so the app launches and gates attendance fully offline next time.
 */
import { login as apiLogin } from './apiClient';
import { clearTokens, setTokens } from './secureStore';
import {
  clearSession,
  getSession,
  saveGeofence,
  saveSession,
  type CachedSession,
} from './sqliteHelper';

export interface AuthResult {
  session: CachedSession;
}

/** Online login: hits the API then persists everything needed for offline use. */
export async function signIn(identifier: string, password: string): Promise<AuthResult> {
  const res = await apiLogin(identifier, password);

  await setTokens(res.access_token, res.refresh_token);

  const session: CachedSession = {
    user_id: res.user_id,
    role: res.role,
    email: identifier.includes('@') ? identifier : null,
  };
  await saveSession(session);

  if (res.office_geofence) {
    await saveGeofence({
      latitude: res.office_geofence.latitude,
      longitude: res.office_geofence.longitude,
      radius_meters: res.office_geofence.radius_meters,
    });
  }

  return { session };
}

/** Offline launch: return the cached session if a prior login exists. */
export async function restoreSession(): Promise<CachedSession | null> {
  return getSession();
}

export async function signOut(): Promise<void> {
  await clearTokens();
  await clearSession();
}
