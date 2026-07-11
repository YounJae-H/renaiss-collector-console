import "server-only";

import fs from "node:fs";
import path from "node:path";
import { Pool } from "pg";
import type { QueryResultRow } from "pg";

type GlobalWithPool = typeof globalThis & {
  renaissKpiPool?: Pool;
};

const RENAISS_DATABASE_URL = "RENAISS_DATABASE_URL";

function isPlaceholderDatabaseUrl(value: string): boolean {
  return value.startsWith("<") || value.toLowerCase() === "demo";
}

function cleanDatabaseUrl(value: string | undefined): string | null {
  const trimmed = value?.trim();
  if (!trimmed || isPlaceholderDatabaseUrl(trimmed)) {
    return null;
  }
  return trimmed;
}

function parseEnvFile(filePath: string): Record<string, string> {
  if (!fs.existsSync(filePath)) {
    return {};
  }

  const result: Record<string, string> = {};
  const content = fs.readFileSync(filePath, "utf8");
  for (const rawLine of content.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) {
      continue;
    }
    const separatorIndex = line.indexOf("=");
    if (separatorIndex === -1) {
      continue;
    }
    const key = line.slice(0, separatorIndex).trim();
    let value = line.slice(separatorIndex + 1).trim();
    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }
    result[key] = value;
  }
  return result;
}

function resolveDatabaseUrlOptional(): string | null {
  const fromEnv = cleanDatabaseUrl(process.env[RENAISS_DATABASE_URL]);
  if (fromEnv) {
    return fromEnv;
  }

  const localEnv = parseEnvFile(path.join(process.cwd(), ".env.local"));
  const fromLocalEnv = cleanDatabaseUrl(localEnv[RENAISS_DATABASE_URL]);
  if (fromLocalEnv) {
    return fromLocalEnv;
  }

  return null;
}

function resolveDatabaseUrl(): string {
  const connectionString = resolveDatabaseUrlOptional();
  if (!connectionString) {
    throw new Error("RENAISS_DATABASE_URL is required for live Renaiss dashboard data.");
  }
  return connectionString;
}

export function shouldUseDemoData(): boolean {
  return !resolveDatabaseUrlOptional();
}

function createPool(): Pool {
  const connectionString = resolveDatabaseUrl();
  const usesSupabase = /supabase\.(co|com)|pooler\.supabase\.com/i.test(
    connectionString
  );
  return new Pool({
    connectionString,
    max: 5,
    idleTimeoutMillis: 30_000,
    ssl: usesSupabase ? { rejectUnauthorized: false } : undefined
  });
}

export function getPool(): Pool {
  const globalForPool = globalThis as GlobalWithPool;
  if (!globalForPool.renaissKpiPool) {
    globalForPool.renaissKpiPool = createPool();
  }
  return globalForPool.renaissKpiPool;
}

export async function queryRows<T extends QueryResultRow>(
  sql: string,
  params: unknown[] = []
): Promise<T[]> {
  const result = await getPool().query<T>(sql, params);
  return result.rows;
}
