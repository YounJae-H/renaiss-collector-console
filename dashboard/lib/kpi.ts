import "server-only";

import { queryRows, shouldUseDemoData } from "./db";
import {
  getDemoChatActiveUserCount,
  getDemoChatLeaderboard,
  getDemoChatOptions,
  getDemoChatSeasons,
  getDemoChatTitle,
  getDemoComparisonReport,
  getDemoDailySeries,
  getDemoLongTermReport,
  getDemoOverviewData,
  getDemoSeasonReports,
  getDemoTopTalkers
} from "./demo-data";

export type MetricTotals = {
  messages: number;
  activeUsers: number;
  activeUserDays: number;
  draws: number;
  drawSuccess: number;
  ticketRewards: number;
  manualTicketGrants: number;
  manualTicketDeducts: number;
  itemGrants: number;
  itemRevokes: number;
  itemExpirations: number;
};

export type OverviewData = {
  activeChats: number;
  registeredUsers: number;
  openSeasons: number;
  current: MetricTotals;
  previous: MetricTotals;
  growth: {
    messages: number;
    activeUsers: number;
    activeUserDays: number;
    draws: number;
    ticketRewards: number;
  };
};

export type DailyPoint = MetricTotals & {
  date: string;
};

export type ChatLeaderboardRow = MetricTotals & {
  chatId: string;
  title: string;
  avgMessagesPerUser: number;
  score: number;
};

export type ChatOption = {
  chatId: string;
  title: string;
  hasRecentMetrics: boolean;
};

export type SeasonRow = {
  mode: string;
  startAt: string;
  endAt: string;
};

export type SeasonReportRow = MetricTotals & {
  chatId: string;
  title: string;
  mode: string;
  startAt: string;
  endAt: string;
  startDate: string;
  endDate: string;
  isCurrent: boolean;
  avgMessagesPerUser: number;
  previousMessages: number;
  previousActiveUsers: number;
  messageGrowth: number;
  activeUserGrowth: number;
};

export type ComparisonWindow = MetricTotals & {
  startDate: string;
  endDate: string;
};

export type ComparisonDailyPoint = {
  dayIndex: number;
  label: string;
  beforeDate: string;
  afterDate: string;
  beforeMessages: number;
  afterMessages: number;
  beforeActiveUsers: number;
  afterActiveUsers: number;
  beforeDrawSuccess: number;
  afterDrawSuccess: number;
  beforeTicketRewards: number;
  afterTicketRewards: number;
};

export type ComparisonReport = {
  chatId: string | null;
  title: string;
  baselineDate: string;
  days: number;
  before: ComparisonWindow;
  after: ComparisonWindow;
  growth: {
    messages: number;
    activeUsers: number;
    drawSuccess: number;
    ticketRewards: number;
  };
  daily: ComparisonDailyPoint[];
};

export type LongTermRange = "90d" | "180d" | "1y" | "all";

export type LongTermBucketUnit = "week" | "month";

export type LongTermBucket = MetricTotals & {
  label: string;
  startDate: string;
  endDate: string;
};

export type LongTermReport = {
  chatId: string | null;
  title: string;
  range: LongTermRange;
  rangeLabel: string;
  bucketUnit: LongTermBucketUnit;
  startDate: string | null;
  endDate: string | null;
  totals: MetricTotals;
  buckets: LongTermBucket[];
  leaderboard: ChatLeaderboardRow[];
};

export type TalkerRow = {
  displayName: string;
  username: string | null;
  messageCount: number;
};

const emptyTotals: MetricTotals = {
  messages: 0,
  activeUsers: 0,
  activeUserDays: 0,
  draws: 0,
  drawSuccess: 0,
  ticketRewards: 0,
  manualTicketGrants: 0,
  manualTicketDeducts: 0,
  itemGrants: 0,
  itemRevokes: 0,
  itemExpirations: 0
};

function toNumber(value: unknown): number {
  if (typeof value === "number") {
    return value;
  }
  if (typeof value === "bigint") {
    return Number(value);
  }
  if (typeof value === "string") {
    return Number(value);
  }
  return 0;
}

function growthRate(current: number, previous: number): number {
  if (previous <= 0) {
    return current > 0 ? 100 : 0;
  }
  return ((current - previous) / previous) * 100;
}

function normalizeChatId(chatId?: string | null): string | null {
  if (!chatId || chatId === "all") {
    return null;
  }
  return chatId;
}

const longTermRangeConfigs: Record<
  LongTermRange,
  { days: number | null; label: string; bucketUnit: LongTermBucketUnit }
> = {
  "90d": { days: 90, label: "최근 90일", bucketUnit: "week" },
  "180d": { days: 180, label: "최근 180일", bucketUnit: "week" },
  "1y": { days: 365, label: "최근 1년", bucketUnit: "month" },
  all: { days: null, label: "전체 기간", bucketUnit: "month" }
};

function normalizeLongTermRange(value?: string | null): LongTermRange {
  if (value === "180d" || value === "1y" || value === "all") {
    return value;
  }
  return "90d";
}

function formatLongTermBucketLabel(
  bucketUnit: LongTermBucketUnit,
  startDate: string,
  endDate: string
): string {
  if (bucketUnit === "month") {
    return startDate.slice(0, 7);
  }
  return `${startDate.slice(5)}~${endDate.slice(5)}`;
}

function mapMetricTotals(row: Record<string, unknown> | undefined): MetricTotals {
  if (!row) {
    return { ...emptyTotals };
  }
  const activeUsers = toNumber(row.active_users);
  return {
    messages: toNumber(row.messages),
    activeUsers,
    activeUserDays:
      row.active_user_days === undefined ? activeUsers : toNumber(row.active_user_days),
    draws: toNumber(row.draws),
    drawSuccess: toNumber(row.draw_success),
    ticketRewards: toNumber(row.ticket_rewards),
    manualTicketGrants: toNumber(row.manual_ticket_grants),
    manualTicketDeducts: toNumber(row.manual_ticket_deducts),
    itemGrants: toNumber(row.item_grants),
    itemRevokes: toNumber(row.item_revokes),
    itemExpirations: toNumber(row.item_expirations)
  };
}

function mapComparisonWindow(
  row: Record<string, unknown> | undefined,
  startDate: string,
  endDate: string
): ComparisonWindow {
  return {
    startDate,
    endDate,
    ...mapMetricTotals(row)
  };
}

const metricPivotSql = `
  COALESCE(SUM(metric_value) FILTER (WHERE metric_name = 'messages_counted'), 0) AS messages,
  COALESCE(SUM(metric_value) FILTER (WHERE metric_name = 'active_users'), 0) AS active_users,
  COALESCE(SUM(metric_value) FILTER (WHERE metric_name = 'draw_requests'), 0) AS draws,
  COALESCE(SUM(metric_value) FILTER (WHERE metric_name = 'draw_success'), 0) AS draw_success,
  COALESCE(SUM(metric_value) FILTER (WHERE metric_name = 'ticket_rewards'), 0) AS ticket_rewards,
  COALESCE(SUM(metric_value) FILTER (WHERE metric_name = 'manual_ticket_grants'), 0) AS manual_ticket_grants,
  COALESCE(SUM(metric_value) FILTER (WHERE metric_name = 'manual_ticket_deducts'), 0) AS manual_ticket_deducts,
  COALESCE(SUM(metric_value) FILTER (WHERE metric_name = 'item_grants'), 0) AS item_grants,
  COALESCE(SUM(metric_value) FILTER (WHERE metric_name = 'item_revokes'), 0) AS item_revokes,
  COALESCE(SUM(metric_value) FILTER (WHERE metric_name = 'item_expirations'), 0) AS item_expirations
`;

const kstTodaySql = "timezone('Asia/Seoul', now())::date";

export async function getOverviewData(
  days = 7,
  chatId?: string | null
): Promise<OverviewData> {
  if (shouldUseDemoData()) {
    return getDemoOverviewData(days, chatId);
  }

  const safeDays = Math.max(1, Math.min(90, Math.trunc(days)));
  const selectedChatId = normalizeChatId(chatId);
  const [counts] = await queryRows<{
    active_chats: string;
    registered_users: string;
    open_seasons: string;
  }>(
    `
    SELECT
      (
        SELECT COUNT(*)
        FROM active_chats
        WHERE chat_id < 0
          AND ($1::bigint IS NULL OR chat_id = $1::bigint)
      ) AS active_chats,
      CASE
        WHEN $1::bigint IS NULL THEN (SELECT COUNT(*) FROM users)
        ELSE (
          SELECT COUNT(DISTINCT user_id)
          FROM tickets
          WHERE chat_id = $1::bigint
        )
      END AS registered_users,
      (
        SELECT COUNT(*)
        FROM chat_season_history
        WHERE end_at > NOW()
          AND ($1::bigint IS NULL OR chat_id = $1::bigint)
      ) AS open_seasons
    `,
    [selectedChatId]
  );

  const rows = await queryRows<Record<string, unknown>>(
    `
    WITH period_metrics AS (
      SELECT
        CASE
          WHEN metric_date >= ${kstTodaySql} - ($1::int - 1) THEN 'current'
          ELSE 'previous'
        END AS period,
        metric_name,
        metric_value
      FROM chat_daily_metrics
      WHERE metric_date >= ${kstTodaySql} - (($1::int * 2) - 1)
        AND metric_date <= ${kstTodaySql}
        AND ($2::bigint IS NULL OR chat_id = $2::bigint)
    )
    SELECT
      period,
      ${metricPivotSql}
    FROM period_metrics
    GROUP BY period
    `,
    [safeDays, selectedChatId]
  );
  const activeRows = await queryRows<Record<string, unknown>>(
    `
    WITH period_active AS (
      SELECT
        CASE
          WHEN metric_date >= ${kstTodaySql} - ($1::int - 1) THEN 'current'
          ELSE 'previous'
        END AS period,
        user_id
      FROM chat_daily_active_users
      WHERE metric_date >= ${kstTodaySql} - (($1::int * 2) - 1)
        AND metric_date <= ${kstTodaySql}
        AND ($2::bigint IS NULL OR chat_id = $2::bigint)
    )
    SELECT
      period,
      COUNT(DISTINCT user_id) AS active_users
    FROM period_active
    GROUP BY period
    `,
    [safeDays, selectedChatId]
  );

  const byPeriod = new Map(rows.map((row) => [String(row.period), row]));
  const activeByPeriod = new Map(activeRows.map((row) => [String(row.period), row]));
  const current = {
    ...mapMetricTotals(byPeriod.get("current")),
    activeUsers: toNumber(activeByPeriod.get("current")?.active_users)
  };
  const previous = {
    ...mapMetricTotals(byPeriod.get("previous")),
    activeUsers: toNumber(activeByPeriod.get("previous")?.active_users)
  };

  return {
    activeChats: toNumber(counts?.active_chats),
    registeredUsers: toNumber(counts?.registered_users),
    openSeasons: toNumber(counts?.open_seasons),
    current,
    previous,
    growth: {
      messages: growthRate(current.messages, previous.messages),
      activeUsers: growthRate(current.activeUsers, previous.activeUsers),
      activeUserDays: growthRate(current.activeUserDays, previous.activeUserDays),
      draws: growthRate(current.draws, previous.draws),
      ticketRewards: growthRate(current.ticketRewards, previous.ticketRewards)
    }
  };
}

export async function getDailySeries(
  days = 14,
  chatId?: string | null
): Promise<DailyPoint[]> {
  if (shouldUseDemoData()) {
    return getDemoDailySeries(days, chatId);
  }

  const safeDays = Math.max(1, Math.min(90, Math.trunc(days)));
  const selectedChatId = normalizeChatId(chatId);
  const rows = await queryRows<Record<string, unknown>>(
    `
    WITH dates AS (
      SELECT generate_series(${kstTodaySql} - ($1::int - 1), ${kstTodaySql}, INTERVAL '1 day')::date AS metric_date
    ),
    metric_totals AS (
      SELECT
        metric_date,
        ${metricPivotSql}
      FROM chat_daily_metrics
      WHERE metric_date >= ${kstTodaySql} - ($1::int - 1)
        AND metric_date <= ${kstTodaySql}
        AND ($2::bigint IS NULL OR chat_id = $2::bigint)
      GROUP BY metric_date
    ),
    active_totals AS (
      SELECT
        metric_date,
        COUNT(DISTINCT user_id) AS active_users
      FROM chat_daily_active_users
      WHERE metric_date >= ${kstTodaySql} - ($1::int - 1)
        AND metric_date <= ${kstTodaySql}
        AND ($2::bigint IS NULL OR chat_id = $2::bigint)
      GROUP BY metric_date
    )
    SELECT
      d.metric_date::text AS date,
      COALESCE(mt.messages, 0) AS messages,
      COALESCE(at.active_users, 0) AS active_users,
      COALESCE(mt.active_users, 0) AS active_user_days,
      COALESCE(mt.draws, 0) AS draws,
      COALESCE(mt.draw_success, 0) AS draw_success,
      COALESCE(mt.ticket_rewards, 0) AS ticket_rewards,
      COALESCE(mt.manual_ticket_grants, 0) AS manual_ticket_grants,
      COALESCE(mt.manual_ticket_deducts, 0) AS manual_ticket_deducts,
      COALESCE(mt.item_grants, 0) AS item_grants,
      COALESCE(mt.item_revokes, 0) AS item_revokes,
      COALESCE(mt.item_expirations, 0) AS item_expirations
    FROM dates d
    LEFT JOIN metric_totals mt ON mt.metric_date = d.metric_date
    LEFT JOIN active_totals at ON at.metric_date = d.metric_date
    ORDER BY d.metric_date ASC
    `,
    [safeDays, selectedChatId]
  );

  return rows.map((row) => ({
    date: String(row.date),
    ...mapMetricTotals(row)
  }));
}

export async function getChatLeaderboard(
  days = 7,
  chatId?: string | null
): Promise<ChatLeaderboardRow[]> {
  if (shouldUseDemoData()) {
    return getDemoChatLeaderboard(days, chatId);
  }

  const safeDays = Math.max(1, Math.min(90, Math.trunc(days)));
  const selectedChatId = normalizeChatId(chatId);
  const rows = await queryRows<Record<string, unknown>>(
    `
    WITH metric_totals AS (
      SELECT
        m.chat_id,
        ${metricPivotSql}
      FROM chat_daily_metrics m
      WHERE m.metric_date >= ${kstTodaySql} - ($1::int - 1)
        AND m.metric_date <= ${kstTodaySql}
        AND ($2::bigint IS NULL OR m.chat_id = $2::bigint)
      GROUP BY m.chat_id
    ),
    active_totals AS (
      SELECT
        chat_id,
        COUNT(DISTINCT user_id) AS active_users
      FROM chat_daily_active_users
      WHERE metric_date >= ${kstTodaySql} - ($1::int - 1)
        AND metric_date <= ${kstTodaySql}
        AND ($2::bigint IS NULL OR chat_id = $2::bigint)
      GROUP BY chat_id
    )
    SELECT
      mt.chat_id::text AS chat_id,
      COALESCE(ac.title, mt.chat_id::text) AS title,
      mt.messages,
      COALESCE(at.active_users, 0) AS active_users,
      mt.active_users AS active_user_days,
      mt.draws,
      mt.draw_success,
      mt.ticket_rewards,
      mt.manual_ticket_grants,
      mt.manual_ticket_deducts,
      mt.item_grants,
      mt.item_revokes,
      mt.item_expirations
    FROM metric_totals mt
    LEFT JOIN active_totals at ON at.chat_id = mt.chat_id
    LEFT JOIN active_chats ac ON ac.chat_id = mt.chat_id
    ORDER BY
      mt.messages DESC,
      COALESCE(at.active_users, 0) DESC
    LIMIT 30
    `,
    [safeDays, selectedChatId]
  );

  return rows.map((row) => {
    const totals = mapMetricTotals(row);
    const avgMessagesPerUser =
      totals.activeUsers > 0 ? totals.messages / totals.activeUsers : 0;
    const score =
      totals.messages +
      totals.activeUsers * 5 +
      totals.activeUserDays +
      totals.drawSuccess * 2 +
      totals.ticketRewards;
    return {
      chatId: String(row.chat_id),
      title: String(row.title),
      avgMessagesPerUser,
      score,
      ...totals
    };
  });
}

export async function getChatOptions(): Promise<ChatOption[]> {
  if (shouldUseDemoData()) {
    return getDemoChatOptions();
  }

  const rows = await queryRows<{
    chat_id: string;
    title: string;
    has_recent_metrics: boolean;
  }>(`
    SELECT
      ac.chat_id::text AS chat_id,
      ac.title,
      EXISTS (
        SELECT 1
        FROM chat_daily_metrics m
        WHERE m.chat_id = ac.chat_id
      ) AS has_recent_metrics
    FROM active_chats ac
    WHERE ac.chat_id < 0
    ORDER BY has_recent_metrics DESC, ac.title ASC
  `);

  return rows.map((row) => ({
    chatId: row.chat_id,
    title: row.title,
    hasRecentMetrics: row.has_recent_metrics
  }));
}

export async function getSeasonReports(
  chatId?: string | null,
  limit = 80
): Promise<SeasonReportRow[]> {
  if (shouldUseDemoData()) {
    return getDemoSeasonReports(chatId);
  }

  const selectedChatId = normalizeChatId(chatId);
  const safeLimit = Math.max(1, Math.min(200, Math.trunc(limit)));
  const rows = await queryRows<Record<string, unknown>>(
    `
    WITH base_seasons AS (
      SELECT
        sh.id,
        sh.chat_id,
        sh.chat_id::text AS chat_id_text,
        COALESCE(ac.title, sh.chat_id::text) AS title,
        sh.season_mode,
        sh.start_at,
        sh.end_at,
        timezone('Asia/Seoul', sh.start_at)::date AS start_date,
        timezone('Asia/Seoul', sh.end_at - INTERVAL '1 second')::date AS end_date,
        sh.end_at > NOW() AS is_current
      FROM chat_season_history sh
      LEFT JOIN active_chats ac ON ac.chat_id = sh.chat_id
      WHERE $1::bigint IS NULL OR sh.chat_id = $1::bigint
    ),
    metric_totals AS (
      SELECT
        s.id,
        COALESCE(SUM(m.metric_value) FILTER (WHERE m.metric_name = 'messages_counted'), 0) AS messages,
        COALESCE(SUM(m.metric_value) FILTER (WHERE m.metric_name = 'draw_requests'), 0) AS draws,
        COALESCE(SUM(m.metric_value) FILTER (WHERE m.metric_name = 'draw_success'), 0) AS draw_success,
        COALESCE(SUM(m.metric_value) FILTER (WHERE m.metric_name = 'ticket_rewards'), 0) AS ticket_rewards,
        COALESCE(SUM(m.metric_value) FILTER (WHERE m.metric_name = 'manual_ticket_grants'), 0) AS manual_ticket_grants,
        COALESCE(SUM(m.metric_value) FILTER (WHERE m.metric_name = 'manual_ticket_deducts'), 0) AS manual_ticket_deducts,
        COALESCE(SUM(m.metric_value) FILTER (WHERE m.metric_name = 'item_grants'), 0) AS item_grants,
        COALESCE(SUM(m.metric_value) FILTER (WHERE m.metric_name = 'item_revokes'), 0) AS item_revokes,
        COALESCE(SUM(m.metric_value) FILTER (WHERE m.metric_name = 'item_expirations'), 0) AS item_expirations
      FROM base_seasons s
      LEFT JOIN chat_daily_metrics m
        ON m.chat_id = s.chat_id
       AND m.metric_date >= s.start_date
       AND m.metric_date <= s.end_date
      GROUP BY s.id
    ),
    active_totals AS (
      SELECT
        s.id,
        COUNT(DISTINCT dau.user_id) AS active_users
      FROM base_seasons s
      LEFT JOIN chat_daily_active_users dau
        ON dau.chat_id = s.chat_id
       AND dau.metric_date >= s.start_date
       AND dau.metric_date <= s.end_date
      GROUP BY s.id
    ),
    season_metrics AS (
      SELECT
        s.*,
        mt.messages,
        at.active_users,
        mt.draws,
        mt.draw_success,
        mt.ticket_rewards,
        mt.manual_ticket_grants,
        mt.manual_ticket_deducts,
        mt.item_grants,
        mt.item_revokes,
        mt.item_expirations
      FROM base_seasons s
      JOIN metric_totals mt ON mt.id = s.id
      JOIN active_totals at ON at.id = s.id
    ),
    compared AS (
      SELECT
        *,
        COALESCE(LAG(messages) OVER (PARTITION BY chat_id ORDER BY start_at ASC), 0) AS previous_messages,
        COALESCE(LAG(active_users) OVER (PARTITION BY chat_id ORDER BY start_at ASC), 0) AS previous_active_users
      FROM season_metrics
    )
    SELECT
      chat_id_text,
      title,
      season_mode,
      start_at,
      end_at,
      start_date::text AS start_date,
      end_date::text AS end_date,
      is_current,
      messages,
      active_users,
      draws,
      draw_success,
      ticket_rewards,
      manual_ticket_grants,
      manual_ticket_deducts,
      item_grants,
      item_revokes,
      item_expirations,
      previous_messages,
      previous_active_users
    FROM compared
    ORDER BY is_current DESC, start_at DESC, title ASC
    LIMIT $2
    `,
    [selectedChatId, safeLimit]
  );

  return rows.map((row) => {
    const totals = mapMetricTotals(row);
    const previousMessages = toNumber(row.previous_messages);
    const previousActiveUsers = toNumber(row.previous_active_users);
    return {
      chatId: String(row.chat_id_text),
      title: String(row.title),
      mode: String(row.season_mode),
      startAt: String(row.start_at),
      endAt: String(row.end_at),
      startDate: String(row.start_date),
      endDate: String(row.end_date),
      isCurrent: Boolean(row.is_current),
      avgMessagesPerUser:
        totals.activeUsers > 0 ? totals.messages / totals.activeUsers : 0,
      previousMessages,
      previousActiveUsers,
      messageGrowth: growthRate(totals.messages, previousMessages),
      activeUserGrowth: growthRate(totals.activeUsers, previousActiveUsers),
      ...totals
    };
  });
}

export async function getComparisonReport(
  baselineDate: string,
  days = 7,
  chatId?: string | null
): Promise<ComparisonReport> {
  if (shouldUseDemoData()) {
    return getDemoComparisonReport(baselineDate, days, chatId);
  }

  const safeDays = Math.max(1, Math.min(30, Math.trunc(days)));
  const selectedChatId = normalizeChatId(chatId);
  const [bounds] = await queryRows<{
    before_start: string;
    before_end: string;
    after_start: string;
    after_end: string;
  }>(
    `
    SELECT
      ($1::date - $2::int)::text AS before_start,
      ($1::date - 1)::text AS before_end,
      $1::date::text AS after_start,
      ($1::date + ($2::int - 1))::text AS after_end
    `,
    [baselineDate, safeDays]
  );

  const [titleRow] = await queryRows<{ title: string }>(
    `
    SELECT
      CASE
        WHEN $1::bigint IS NULL THEN '전체 방'
        ELSE COALESCE((SELECT title FROM active_chats WHERE chat_id = $1::bigint), $1::text)
      END AS title
    `,
    [selectedChatId]
  );

  const totalRows = await queryRows<Record<string, unknown>>(
    `
    WITH bounds AS (
      SELECT
        $1::date AS baseline_date,
        $2::int AS days,
        ($1::date - $2::int) AS before_start,
        ($1::date - 1) AS before_end,
        $1::date AS after_start,
        ($1::date + ($2::int - 1)) AS after_end
    ),
    period_metrics AS (
      SELECT
        CASE
          WHEN m.metric_date BETWEEN b.before_start AND b.before_end THEN 'before'
          WHEN m.metric_date BETWEEN b.after_start AND b.after_end THEN 'after'
        END AS period,
        m.metric_name,
        m.metric_value
      FROM chat_daily_metrics m
      CROSS JOIN bounds b
      WHERE m.metric_date BETWEEN b.before_start AND b.after_end
        AND ($3::bigint IS NULL OR m.chat_id = $3::bigint)
    ),
    metric_totals AS (
      SELECT
        period,
        ${metricPivotSql}
      FROM period_metrics
      WHERE period IS NOT NULL
      GROUP BY period
    ),
    active_totals AS (
      SELECT
        CASE
          WHEN dau.metric_date BETWEEN b.before_start AND b.before_end THEN 'before'
          WHEN dau.metric_date BETWEEN b.after_start AND b.after_end THEN 'after'
        END AS period,
        COUNT(DISTINCT dau.user_id) AS active_users
      FROM chat_daily_active_users dau
      CROSS JOIN bounds b
      WHERE dau.metric_date BETWEEN b.before_start AND b.after_end
        AND ($3::bigint IS NULL OR dau.chat_id = $3::bigint)
      GROUP BY period
    )
    SELECT
      mt.period,
      mt.messages,
      mt.active_users AS active_user_days,
      COALESCE(at.active_users, 0) AS active_users,
      mt.draws,
      mt.draw_success,
      mt.ticket_rewards,
      mt.manual_ticket_grants,
      mt.manual_ticket_deducts,
      mt.item_grants,
      mt.item_revokes,
      mt.item_expirations
    FROM metric_totals mt
    LEFT JOIN active_totals at ON at.period = mt.period
    `,
    [baselineDate, safeDays, selectedChatId]
  );

  const byPeriod = new Map(totalRows.map((row) => [String(row.period), row]));
  const before = mapComparisonWindow(
    byPeriod.get("before"),
    bounds.before_start,
    bounds.before_end
  );
  const after = mapComparisonWindow(
    byPeriod.get("after"),
    bounds.after_start,
    bounds.after_end
  );

  const dailyRows = await queryRows<Record<string, unknown>>(
    `
    WITH bounds AS (
      SELECT
        $1::date AS baseline_date,
        $2::int AS days
    ),
    offsets AS (
      SELECT generate_series(0, (SELECT days - 1 FROM bounds)) AS day_index
    ),
    paired_dates AS (
      SELECT
        o.day_index,
        (b.baseline_date - b.days + o.day_index)::date AS before_date,
        (b.baseline_date + o.day_index)::date AS after_date
      FROM offsets o
      CROSS JOIN bounds b
    ),
    daily AS (
      SELECT
        metric_date,
        COALESCE(SUM(metric_value) FILTER (WHERE metric_name = 'messages_counted'), 0) AS messages,
        COALESCE(SUM(metric_value) FILTER (WHERE metric_name = 'draw_success'), 0) AS draw_success,
        COALESCE(SUM(metric_value) FILTER (WHERE metric_name = 'ticket_rewards'), 0) AS ticket_rewards
      FROM chat_daily_metrics
      WHERE metric_date BETWEEN ($1::date - $2::int) AND ($1::date + ($2::int - 1))
        AND ($3::bigint IS NULL OR chat_id = $3::bigint)
      GROUP BY metric_date
    ),
    active_daily AS (
      SELECT
        metric_date,
        COUNT(DISTINCT user_id) AS active_users
      FROM chat_daily_active_users
      WHERE metric_date BETWEEN ($1::date - $2::int) AND ($1::date + ($2::int - 1))
        AND ($3::bigint IS NULL OR chat_id = $3::bigint)
      GROUP BY metric_date
    )
    SELECT
      p.day_index,
      p.before_date::text AS before_date,
      p.after_date::text AS after_date,
      COALESCE(before_day.messages, 0) AS before_messages,
      COALESCE(after_day.messages, 0) AS after_messages,
      COALESCE(before_active.active_users, 0) AS before_active_users,
      COALESCE(after_active.active_users, 0) AS after_active_users,
      COALESCE(before_day.draw_success, 0) AS before_draw_success,
      COALESCE(after_day.draw_success, 0) AS after_draw_success,
      COALESCE(before_day.ticket_rewards, 0) AS before_ticket_rewards,
      COALESCE(after_day.ticket_rewards, 0) AS after_ticket_rewards
    FROM paired_dates p
    LEFT JOIN daily before_day ON before_day.metric_date = p.before_date
    LEFT JOIN daily after_day ON after_day.metric_date = p.after_date
    LEFT JOIN active_daily before_active ON before_active.metric_date = p.before_date
    LEFT JOIN active_daily after_active ON after_active.metric_date = p.after_date
    ORDER BY p.day_index ASC
    `,
    [baselineDate, safeDays, selectedChatId]
  );

  return {
    chatId: selectedChatId,
    title: titleRow?.title || "전체 방",
    baselineDate,
    days: safeDays,
    before,
    after,
    growth: {
      messages: growthRate(after.messages, before.messages),
      activeUsers: growthRate(after.activeUsers, before.activeUsers),
      drawSuccess: growthRate(after.drawSuccess, before.drawSuccess),
      ticketRewards: growthRate(after.ticketRewards, before.ticketRewards)
    },
    daily: dailyRows.map((row) => {
      const dayIndex = toNumber(row.day_index);
      return {
        dayIndex,
        label: `${dayIndex + 1}일차`,
        beforeDate: String(row.before_date),
        afterDate: String(row.after_date),
        beforeMessages: toNumber(row.before_messages),
        afterMessages: toNumber(row.after_messages),
        beforeActiveUsers: toNumber(row.before_active_users),
        afterActiveUsers: toNumber(row.after_active_users),
        beforeDrawSuccess: toNumber(row.before_draw_success),
        afterDrawSuccess: toNumber(row.after_draw_success),
        beforeTicketRewards: toNumber(row.before_ticket_rewards),
        afterTicketRewards: toNumber(row.after_ticket_rewards)
      };
    })
  };
}

export async function getLongTermReport(
  rangeValue: string | undefined = "90d",
  chatId?: string | null
): Promise<LongTermReport> {
  const range = normalizeLongTermRange(rangeValue);
  if (shouldUseDemoData()) {
    return getDemoLongTermReport(range, chatId);
  }

  const config = longTermRangeConfigs[range];
  const selectedChatId = normalizeChatId(chatId);
  const title = selectedChatId ? await getChatTitle(selectedChatId) : "전체 방";

  const dateFilterSql = `
    ($1::int IS NULL OR metric_date >= ${kstTodaySql} - ($1::int - 1))
    AND metric_date <= ${kstTodaySql}
  `;

  const [bounds] = await queryRows<Record<string, unknown>>(
    `
    SELECT
      MIN(metric_date)::text AS start_date,
      MAX(metric_date)::text AS end_date
    FROM chat_daily_metrics
    WHERE ${dateFilterSql}
      AND ($2::bigint IS NULL OR chat_id = $2::bigint)
    `,
    [config.days, selectedChatId]
  );

  const [totalMetricRow] = await queryRows<Record<string, unknown>>(
    `
    SELECT ${metricPivotSql}
    FROM chat_daily_metrics
    WHERE ${dateFilterSql}
      AND ($2::bigint IS NULL OR chat_id = $2::bigint)
    `,
    [config.days, selectedChatId]
  );

  const [totalActiveRow] = await queryRows<Record<string, unknown>>(
    `
    SELECT COUNT(DISTINCT user_id) AS active_users
    FROM chat_daily_active_users
    WHERE ${dateFilterSql}
      AND ($2::bigint IS NULL OR chat_id = $2::bigint)
    `,
    [config.days, selectedChatId]
  );

  const bucketRows = await queryRows<Record<string, unknown>>(
    `
    WITH metric_totals AS (
      SELECT
        date_trunc($3::text, metric_date::timestamp)::date AS bucket_start,
        ${metricPivotSql}
      FROM chat_daily_metrics
      WHERE ${dateFilterSql}
        AND ($2::bigint IS NULL OR chat_id = $2::bigint)
      GROUP BY bucket_start
    ),
    active_totals AS (
      SELECT
        date_trunc($3::text, metric_date::timestamp)::date AS bucket_start,
        COUNT(DISTINCT user_id) AS active_users
      FROM chat_daily_active_users
      WHERE ${dateFilterSql}
        AND ($2::bigint IS NULL OR chat_id = $2::bigint)
      GROUP BY bucket_start
    )
    SELECT
      mt.bucket_start::text AS start_date,
      CASE
        WHEN $3::text = 'week'
          THEN LEAST((mt.bucket_start + INTERVAL '6 days')::date, ${kstTodaySql})::text
        ELSE LEAST((mt.bucket_start + INTERVAL '1 month' - INTERVAL '1 day')::date, ${kstTodaySql})::text
      END AS end_date,
      mt.messages,
      COALESCE(at.active_users, 0) AS active_users,
      mt.active_users AS active_user_days,
      mt.draws,
      mt.draw_success,
      mt.ticket_rewards,
      mt.manual_ticket_grants,
      mt.manual_ticket_deducts,
      mt.item_grants,
      mt.item_revokes,
      mt.item_expirations
    FROM metric_totals mt
    LEFT JOIN active_totals at ON at.bucket_start = mt.bucket_start
    ORDER BY mt.bucket_start ASC
    `,
    [config.days, selectedChatId, config.bucketUnit]
  );

  const leaderboardRows = await queryRows<Record<string, unknown>>(
    `
    WITH metric_totals AS (
      SELECT
        m.chat_id,
        ${metricPivotSql}
      FROM chat_daily_metrics m
      WHERE
        ($1::int IS NULL OR m.metric_date >= ${kstTodaySql} - ($1::int - 1))
        AND m.metric_date <= ${kstTodaySql}
        AND ($2::bigint IS NULL OR m.chat_id = $2::bigint)
      GROUP BY m.chat_id
    ),
    active_totals AS (
      SELECT
        chat_id,
        COUNT(DISTINCT user_id) AS active_users
      FROM chat_daily_active_users
      WHERE ${dateFilterSql}
        AND ($2::bigint IS NULL OR chat_id = $2::bigint)
      GROUP BY chat_id
    )
    SELECT
      mt.chat_id::text AS chat_id,
      COALESCE(ac.title, mt.chat_id::text) AS title,
      mt.messages,
      COALESCE(at.active_users, 0) AS active_users,
      mt.active_users AS active_user_days,
      mt.draws,
      mt.draw_success,
      mt.ticket_rewards,
      mt.manual_ticket_grants,
      mt.manual_ticket_deducts,
      mt.item_grants,
      mt.item_revokes,
      mt.item_expirations
    FROM metric_totals mt
    LEFT JOIN active_totals at ON at.chat_id = mt.chat_id
    LEFT JOIN active_chats ac ON ac.chat_id = mt.chat_id
    ORDER BY
      mt.messages DESC,
      COALESCE(at.active_users, 0) DESC
    LIMIT 30
    `,
    [config.days, selectedChatId]
  );

  const totals = {
    ...mapMetricTotals(totalMetricRow),
    activeUsers: toNumber(totalActiveRow?.active_users)
  };

  const leaderboard = leaderboardRows.map((row) => {
    const rowTotals = mapMetricTotals(row);
    const avgMessagesPerUser =
      rowTotals.activeUsers > 0 ? rowTotals.messages / rowTotals.activeUsers : 0;
    const score =
      rowTotals.messages +
      rowTotals.drawSuccess * 5 +
      rowTotals.ticketRewards * 2 +
      rowTotals.manualTicketGrants;

    return {
      chatId: String(row.chat_id),
      title: String(row.title),
      ...rowTotals,
      avgMessagesPerUser,
      score
    };
  });

  return {
    chatId: selectedChatId,
    title,
    range,
    rangeLabel: config.label,
    bucketUnit: config.bucketUnit,
    startDate: bounds?.start_date ? String(bounds.start_date) : null,
    endDate: bounds?.end_date ? String(bounds.end_date) : null,
    totals,
    buckets: bucketRows.map((row) => {
      const startDate = String(row.start_date);
      const endDate = String(row.end_date);
      return {
        label: formatLongTermBucketLabel(config.bucketUnit, startDate, endDate),
        startDate,
        endDate,
        ...mapMetricTotals(row)
      };
    }),
    leaderboard
  };
}

export async function getChatDailySeries(
  chatId: string,
  days = 30
): Promise<DailyPoint[]> {
  if (shouldUseDemoData()) {
    return getDemoDailySeries(days, chatId);
  }

  const rows = await queryRows<Record<string, unknown>>(
    `
    WITH dates AS (
      SELECT generate_series(${kstTodaySql} - ($2::int - 1), ${kstTodaySql}, INTERVAL '1 day')::date AS metric_date
    ),
    metric_totals AS (
      SELECT
        metric_date,
        ${metricPivotSql}
      FROM chat_daily_metrics
      WHERE chat_id = $1::bigint
        AND metric_date >= ${kstTodaySql} - ($2::int - 1)
        AND metric_date <= ${kstTodaySql}
      GROUP BY metric_date
    ),
    active_totals AS (
      SELECT
        metric_date,
        COUNT(DISTINCT user_id) AS active_users
      FROM chat_daily_active_users
      WHERE chat_id = $1::bigint
        AND metric_date >= ${kstTodaySql} - ($2::int - 1)
        AND metric_date <= ${kstTodaySql}
      GROUP BY metric_date
    )
    SELECT
      d.metric_date::text AS date,
      COALESCE(mt.messages, 0) AS messages,
      COALESCE(at.active_users, 0) AS active_users,
      COALESCE(mt.active_users, 0) AS active_user_days,
      COALESCE(mt.draws, 0) AS draws,
      COALESCE(mt.draw_success, 0) AS draw_success,
      COALESCE(mt.ticket_rewards, 0) AS ticket_rewards,
      COALESCE(mt.manual_ticket_grants, 0) AS manual_ticket_grants,
      COALESCE(mt.manual_ticket_deducts, 0) AS manual_ticket_deducts,
      COALESCE(mt.item_grants, 0) AS item_grants,
      COALESCE(mt.item_revokes, 0) AS item_revokes,
      COALESCE(mt.item_expirations, 0) AS item_expirations
    FROM dates d
    LEFT JOIN metric_totals mt ON mt.metric_date = d.metric_date
    LEFT JOIN active_totals at ON at.metric_date = d.metric_date
    ORDER BY d.metric_date ASC
    `,
    [chatId, days]
  );

  return rows.map((row) => ({
    date: String(row.date),
    ...mapMetricTotals(row)
  }));
}

export async function getChatActiveUserCount(
  chatId: string,
  days = 30
): Promise<number> {
  if (shouldUseDemoData()) {
    return getDemoChatActiveUserCount(chatId, days);
  }

  const safeDays = Math.max(1, Math.min(90, Math.trunc(days)));
  const [row] = await queryRows<Record<string, unknown>>(
    `
    SELECT COUNT(DISTINCT user_id) AS active_users
    FROM chat_daily_active_users
    WHERE chat_id = $1::bigint
      AND metric_date >= ${kstTodaySql} - ($2::int - 1)
      AND metric_date <= ${kstTodaySql}
    `,
    [chatId, safeDays]
  );

  return toNumber(row?.active_users);
}

export async function getChatTitle(chatId: string): Promise<string> {
  if (shouldUseDemoData()) {
    return getDemoChatTitle(chatId);
  }

  const [row] = await queryRows<{ title: string }>(
    "SELECT COALESCE(title, $1::text) AS title FROM active_chats WHERE chat_id = $1::bigint",
    [chatId]
  );
  return row?.title || chatId;
}

export async function getChatSeasons(chatId: string): Promise<SeasonRow[]> {
  if (shouldUseDemoData()) {
    return getDemoChatSeasons(chatId);
  }

  const rows = await queryRows<{
    season_mode: string;
    start_at: string;
    end_at: string;
  }>(
    `
    SELECT season_mode, start_at, end_at
    FROM chat_season_history
    WHERE chat_id = $1::bigint
    ORDER BY start_at DESC
    LIMIT 8
    `,
    [chatId]
  );

  return rows.map((row) => ({
    mode: row.season_mode,
    startAt: row.start_at,
    endAt: row.end_at
  }));
}

export async function getTopTalkers(chatId: string): Promise<TalkerRow[]> {
  if (shouldUseDemoData()) {
    return getDemoTopTalkers(chatId);
  }

  const rows = await queryRows<{
    display_name: string;
    username: string | null;
    message_count: string;
  }>(
    `
    SELECT
      u.display_name,
      u.username,
      SUM(ms.message_count) AS message_count
    FROM message_stats ms
    JOIN users u ON u.user_id = ms.user_id
    WHERE ms.chat_id = $1::bigint
    GROUP BY u.user_id, u.display_name, u.username
    ORDER BY SUM(ms.message_count) DESC, u.display_name ASC
    LIMIT 10
    `,
    [chatId]
  );

  return rows.map((row) => ({
    displayName: row.display_name,
    username: row.username,
    messageCount: toNumber(row.message_count)
  }));
}
