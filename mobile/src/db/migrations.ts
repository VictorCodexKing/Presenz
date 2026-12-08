/**
 * Versioned SQLite migration runner.
 *
 * Uses SQLite's built-in `PRAGMA user_version` to track the applied schema version, so
 * initialization is idempotent and forward-only. Each entry in `MIGRATIONS` upgrades the
 * database from `version - 1` to `version`. On every app start we run only the steps
 * whose target version is greater than the stored `user_version`.
 */
import type { SQLiteDatabase } from 'expo-sqlite';

import { SCHEMA_V1_STATEMENTS } from './schema';

interface Migration {
  /** Target schema version this migration produces. */
  version: number;
  /** Statements applied, in order, inside a single transaction. */
  statements: string[];
}

/**
 * Ordered list of migrations. To evolve the schema, append a new entry with the next
 * version number and its ALTER/CREATE statements — never edit a shipped migration.
 */
export const MIGRATIONS: Migration[] = [
  { version: 1, statements: SCHEMA_V1_STATEMENTS },
];

/** Read the current schema version stored in the database. */
async function getUserVersion(db: SQLiteDatabase): Promise<number> {
  const row = await db.getFirstAsync<{ user_version: number }>(
    'PRAGMA user_version;'
  );
  return row?.user_version ?? 0;
}

/**
 * Apply every migration whose target version is above the stored version.
 * Each migration runs in its own transaction and bumps `user_version` on success.
 */
export async function runMigrations(db: SQLiteDatabase): Promise<number> {
  await db.execAsync('PRAGMA foreign_keys = ON;');
  let current = await getUserVersion(db);

  for (const migration of MIGRATIONS) {
    if (migration.version <= current) continue;

    await db.withTransactionAsync(async () => {
      for (const statement of migration.statements) {
        await db.execAsync(statement);
      }
      // PRAGMA user_version does not accept bound params; the value is an integer
      // from our own controlled list, so interpolation is safe here.
      await db.execAsync(`PRAGMA user_version = ${migration.version};`);
    });

    current = migration.version;
  }

  return current;
}
