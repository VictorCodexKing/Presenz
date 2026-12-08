/**
 * API client for the Presenz backend.
 *
 * Attaches the bearer access token, and on a 401 transparently tries one refresh using the
 * stored refresh token, then retries the original request once. All network errors bubble
 * up so callers (notably the sync queue) can keep records queued rather than losing them.
 */
import { API_V1 } from '../config';
import {
  getAccessToken,
  getRefreshToken,
  setAccessToken,
} from './secureStore';

export interface GeofencePayload {
  latitude: number;
  longitude: number;
  radius_meters: number;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user_id: string;
  role: string;
  office_geofence: GeofencePayload | null;
}

export interface SyncResponse {
  client_event_id: string;
  status: 'stored' | 'duplicate';
  server_distance_m: number | null;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = 'ApiError';
  }
}

/** POST /auth/login — no auth header. */
export async function login(
  identifier: string,
  password: string
): Promise<LoginResponse> {
  const res = await fetch(`${API_V1}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ identifier, password }),
  });
  if (!res.ok) {
    throw new ApiError(res.status, await safeText(res));
  }
  return (await res.json()) as LoginResponse;
}

/** Attempt to refresh the access token. Returns true on success. */
async function tryRefresh(): Promise<boolean> {
  const refresh = await getRefreshToken();
  if (!refresh) return false;
  const res = await fetch(`${API_V1}/auth/refresh`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh_token: refresh }),
  });
  if (!res.ok) return false;
  const data = (await res.json()) as { access_token: string };
  await setAccessToken(data.access_token);
  return true;
}

/**
 * Perform an authenticated request, refreshing + retrying once on 401.
 * `buildInit` is a factory so the body (e.g. FormData) can be freshly rebuilt for the retry.
 */
async function authedFetch(
  url: string,
  buildInit: (token: string) => RequestInit
): Promise<Response> {
  let token = await getAccessToken();
  if (!token) throw new ApiError(401, 'No access token');

  let res = await fetch(url, buildInit(token));
  if (res.status === 401 && (await tryRefresh())) {
    token = await getAccessToken();
    if (token) res = await fetch(url, buildInit(token));
  }
  return res;
}

/** GET /geofence/me */
export async function fetchGeofence(): Promise<GeofencePayload> {
  const res = await authedFetch(`${API_V1}/geofence/me`, (t) => ({
    method: 'GET',
    headers: { Authorization: `Bearer ${t}` },
  }));
  if (!res.ok) throw new ApiError(res.status, await safeText(res));
  return (await res.json()) as GeofencePayload;
}

export interface SyncUpload {
  payload: Record<string, unknown>;
  imageUri: string;
}

/**
 * POST /attendance/sync — multipart/form-data with a JSON `payload` part and `selfie` file.
 * Treats both 200 and 201 as success (duplicate vs stored).
 */
export async function syncAttendance(upload: SyncUpload): Promise<SyncResponse> {
  const res = await authedFetch(`${API_V1}/attendance/sync`, (t) => {
    const form = new FormData();
    form.append('payload', JSON.stringify(upload.payload));
    // React Native FormData file shape.
    form.append('selfie', {
      uri: upload.imageUri,
      name: 'selfie.jpg',
      type: 'image/jpeg',
    } as unknown as Blob);
    return {
      method: 'POST',
      headers: { Authorization: `Bearer ${t}` },
      body: form,
    };
  });

  if (res.status !== 200 && res.status !== 201) {
    throw new ApiError(res.status, await safeText(res));
  }
  return (await res.json()) as SyncResponse;
}

async function safeText(res: Response): Promise<string> {
  try {
    return await res.text();
  } catch {
    return `HTTP ${res.status}`;
  }
}
