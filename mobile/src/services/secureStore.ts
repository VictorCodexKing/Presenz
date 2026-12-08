/**
 * Secure token storage.
 *
 * JWT access/refresh tokens are kept in the OS keystore via expo-secure-store — never in
 * plain SQLite. Non-secret session metadata (user_id, role) lives in the `session` table.
 */
import * as SecureStore from 'expo-secure-store';

const ACCESS_KEY = 'presenz_access_token';
const REFRESH_KEY = 'presenz_refresh_token';

export async function setTokens(access: string, refresh: string): Promise<void> {
  await SecureStore.setItemAsync(ACCESS_KEY, access);
  await SecureStore.setItemAsync(REFRESH_KEY, refresh);
}

export async function setAccessToken(access: string): Promise<void> {
  await SecureStore.setItemAsync(ACCESS_KEY, access);
}

export async function getAccessToken(): Promise<string | null> {
  return SecureStore.getItemAsync(ACCESS_KEY);
}

export async function getRefreshToken(): Promise<string | null> {
  return SecureStore.getItemAsync(REFRESH_KEY);
}

export async function clearTokens(): Promise<void> {
  await SecureStore.deleteItemAsync(ACCESS_KEY);
  await SecureStore.deleteItemAsync(REFRESH_KEY);
}
