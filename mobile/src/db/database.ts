/**
 * SQLite database bootstrap for the Presenz app.
 *
 * Opens (or creates) the local database once and runs pending migrations. All other
 * services obtain the shared handle via `getDatabase()`. The DB helper CRUD operations
 * for the sync queue are added in Module 3 on top of this foundation.
 */
import * as SQLite from 'expo-sqlite';
import type { SQLiteDatabase } from 'expo-sqlite';

import { runMigrations } from './migrations';
import { SCHEMA_VERSION } from './schema';

export const DATABASE_NAME = 'presenz.db';

let dbInstance: SQLiteDatabase | null = null;

/**
 * Initialize the database: open the file and apply migrations. Idempotent — safe to call
 * on every app start. Returns the applied schema version for logging/diagnostics.
 */
export async function initDatabase(): Promise<SQLiteDatabase> {
  if (dbInstance) return dbInstance;

  const db = await SQLite.openDatabaseAsync(DATABASE_NAME);
  const applied = await runMigrations(db);

  if (applied !== SCHEMA_VERSION) {
    // Non-fatal: surfaces a mismatch between code and the DB during development.
    console.warn(
      `[db] applied schema version ${applied} != expected ${SCHEMA_VERSION}`
    );
  }

  dbInstance = db;
  return dbInstance;
}

/** Get the shared database handle. Throws if `initDatabase()` has not run yet. */
export function getDatabase(): SQLiteDatabase {
  if (!dbInstance) {
    throw new Error('Database not initialized — call initDatabase() first.');
  }
  return dbInstance;
}

/** Close and reset the handle (used in tests / logout teardown). */
export async function closeDatabase(): Promise<void> {
  if (dbInstance) {
    await dbInstance.closeAsync();
    dbInstance = null;
  }
}
