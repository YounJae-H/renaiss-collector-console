const fs = require("node:fs");
const path = require("node:path");
const { Pool } = require("pg");

function parseEnvFile(filePath) {
  if (!fs.existsSync(filePath)) {
    return {};
  }
  const result = {};
  for (const rawLine of fs.readFileSync(filePath, "utf8").split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#") || !line.includes("=")) {
      continue;
    }
    const separatorIndex = line.indexOf("=");
    let value = line.slice(separatorIndex + 1).trim();
    if (
      (value.startsWith("\"") && value.endsWith("\"")) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }
    result[line.slice(0, separatorIndex).trim()] = value;
  }
  return result;
}

async function main() {
  const dashboardDir = path.resolve(__dirname, "..");
  const localEnv = parseEnvFile(path.join(dashboardDir, ".env.local"));
  const processDatabaseUrl = process.env.RENAISS_DATABASE_URL?.trim();
  const connectionString = processDatabaseUrl || localEnv.RENAISS_DATABASE_URL;
  if (!connectionString) {
    throw new Error("RENAISS_DATABASE_URL is required for live database checks.");
  }
  const usesSupabase = /supabase\.(co|com)|pooler\.supabase\.com/i.test(connectionString);
  const pool = new Pool({
    connectionString,
    max: 1,
    ssl: usesSupabase ? { rejectUnauthorized: false } : undefined
  });

  try {
    const [today, counts, metrics] = await Promise.all([
      pool.query(`
        SELECT
          timezone('Asia/Seoul', now())::date::text AS kst_today,
          current_date::text AS db_today
      `),
      pool.query(`
        SELECT
          (SELECT COUNT(*) FROM active_chats WHERE chat_id < 0) AS chats,
          (SELECT COUNT(*) FROM users) AS users,
          (SELECT COUNT(*) FROM chat_daily_metrics) AS daily_metric_rows,
          (SELECT COUNT(*) FROM chat_daily_active_users) AS daily_active_rows,
          (SELECT MIN(metric_date)::text FROM chat_daily_metrics) AS first_metric_date,
          (SELECT MAX(metric_date)::text FROM chat_daily_metrics) AS last_metric_date
      `),
      pool.query(`
        SELECT metric_name, SUM(metric_value)::bigint AS total
        FROM chat_daily_metrics
        GROUP BY metric_name
        ORDER BY total DESC, metric_name ASC
      `)
    ]);

    console.log(JSON.stringify({
      today: today.rows[0],
      counts: counts.rows[0],
      metrics: metrics.rows
    }, null, 2));
  } finally {
    await pool.end();
  }
}

main().catch((error) => {
  console.error(error.stack || error.message);
  process.exit(1);
});
