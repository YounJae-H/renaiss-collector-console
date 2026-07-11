import "server-only";

import type {
  ChatLeaderboardRow,
  ChatOption,
  ComparisonReport,
  DailyPoint,
  LongTermBucketUnit,
  LongTermRange,
  LongTermReport,
  MetricTotals,
  OverviewData,
  SeasonReportRow,
  SeasonRow,
  TalkerRow
} from "./kpi";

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

const demoChats: ChatOption[] = [
  { chatId: "-1007001001", title: "Renaiss Launch Room", hasRecentMetrics: true },
  { chatId: "-1007001002", title: "Slab Hunters Guild", hasRecentMetrics: true },
  { chatId: "-1007001003", title: "Collector Sprint Lab", hasRecentMetrics: true }
];

const demoTalkers: Record<string, TalkerRow[]> = {
  "-1007001001": [
    { displayName: "Ada", username: "ada_collects", messageCount: 188 },
    { displayName: "Naroo", username: "naroo_cards", messageCount: 151 },
    { displayName: "YJ", username: "yj_slab", messageCount: 126 }
  ],
  "-1007001002": [
    { displayName: "Mina", username: "vault_mina", messageCount: 141 },
    { displayName: "Jun", username: "jun_index", messageCount: 119 },
    { displayName: "Rin", username: "rin_pack", messageCount: 104 }
  ],
  "-1007001003": [
    { displayName: "Sora", username: "sora_builder", messageCount: 132 },
    { displayName: "Kai", username: "kai_cards", messageCount: 116 },
    { displayName: "Lee", username: null, messageCount: 98 }
  ]
};

function formatDate(date: Date): string {
  return date.toISOString().slice(0, 10);
}

function addDays(base: Date, offset: number): Date {
  const next = new Date(base);
  next.setUTCDate(next.getUTCDate() + offset);
  return next;
}

function todayUtc(): Date {
  const now = new Date();
  return new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()));
}

function chatScale(chatId?: string | null): number {
  if (!chatId || chatId === "all") {
    return 1;
  }
  const index = demoChats.findIndex((chat) => chat.chatId === chatId);
  return index === -1 ? 0.7 : 1 - index * 0.18;
}

function pointForOffset(date: string, offset: number, scale: number): DailyPoint {
  const wave = (offset % 6) + 1;
  const messages = Math.round((72 + wave * 11 + offset * 2) * scale);
  const activeUsers = Math.max(4, Math.round((18 + wave * 2) * scale));
  const draws = Math.max(2, Math.round((9 + wave) * scale));
  const drawSuccess = Math.max(1, Math.round(draws * 0.82));
  const ticketRewards = Math.max(3, Math.round((28 + wave * 3) * scale));
  const manualTicketGrants = offset % 4 === 0 ? Math.round(6 * scale) : Math.round(2 * scale);
  const manualTicketDeducts = offset % 5 === 0 ? Math.round(2 * scale) : 0;
  return {
    date,
    messages,
    activeUsers,
    activeUserDays: activeUsers + Math.round(wave * scale),
    draws,
    drawSuccess,
    ticketRewards,
    manualTicketGrants,
    manualTicketDeducts,
    itemGrants: offset % 3 === 0 ? 1 : 0,
    itemRevokes: 0,
    itemExpirations: offset % 9 === 0 ? 1 : 0
  };
}

function buildSeries(days: number, chatId?: string | null): DailyPoint[] {
  const safeDays = Math.max(1, Math.min(365, Math.trunc(days)));
  const start = addDays(todayUtc(), -(safeDays - 1));
  const scale = chatScale(chatId);
  return Array.from({ length: safeDays }, (_, index) =>
    pointForOffset(formatDate(addDays(start, index)), index + 1, scale)
  );
}

function sumTotals(points: MetricTotals[]): MetricTotals {
  return points.reduce(
    (acc, point) => ({
      messages: acc.messages + point.messages,
      activeUsers: acc.activeUsers + point.activeUsers,
      activeUserDays: acc.activeUserDays + point.activeUserDays,
      draws: acc.draws + point.draws,
      drawSuccess: acc.drawSuccess + point.drawSuccess,
      ticketRewards: acc.ticketRewards + point.ticketRewards,
      manualTicketGrants: acc.manualTicketGrants + point.manualTicketGrants,
      manualTicketDeducts: acc.manualTicketDeducts + point.manualTicketDeducts,
      itemGrants: acc.itemGrants + point.itemGrants,
      itemRevokes: acc.itemRevokes + point.itemRevokes,
      itemExpirations: acc.itemExpirations + point.itemExpirations
    }),
    { ...emptyTotals }
  );
}

function growthRate(current: number, previous: number): number {
  if (previous <= 0) {
    return current > 0 ? 100 : 0;
  }
  return ((current - previous) / previous) * 100;
}

function previousTotals(current: MetricTotals): MetricTotals {
  return {
    messages: Math.round(current.messages * 0.72),
    activeUsers: Math.round(current.activeUsers * 0.78),
    activeUserDays: Math.round(current.activeUserDays * 0.76),
    draws: Math.round(current.draws * 0.7),
    drawSuccess: Math.round(current.drawSuccess * 0.68),
    ticketRewards: Math.round(current.ticketRewards * 0.74),
    manualTicketGrants: Math.round(current.manualTicketGrants * 0.66),
    manualTicketDeducts: Math.round(current.manualTicketDeducts * 0.6),
    itemGrants: Math.round(current.itemGrants * 0.55),
    itemRevokes: 0,
    itemExpirations: Math.round(current.itemExpirations * 0.5)
  };
}

export function getDemoDailySeries(days = 7, chatId?: string | null): DailyPoint[] {
  return buildSeries(days, chatId);
}

export function getDemoOverviewData(days = 7, chatId?: string | null): OverviewData {
  const current = sumTotals(buildSeries(days, chatId));
  const previous = previousTotals(current);
  return {
    activeChats: demoChats.length,
    registeredUsers: 128,
    openSeasons: 2,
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

export function getDemoChatOptions(): ChatOption[] {
  return demoChats;
}

export function getDemoChatTitle(chatId: string): string {
  return demoChats.find((chat) => chat.chatId === chatId)?.title || "Renaiss Demo Community";
}

export function getDemoChatLeaderboard(days = 7, chatId?: string | null): ChatLeaderboardRow[] {
  const chats = chatId && chatId !== "all" ? demoChats.filter((chat) => chat.chatId === chatId) : demoChats;
  return chats.map((chat) => {
    const totals = sumTotals(buildSeries(days, chat.chatId));
    const avgMessagesPerUser = totals.activeUsers > 0 ? totals.messages / totals.activeUsers : 0;
    return {
      chatId: chat.chatId,
      title: chat.title,
      ...totals,
      avgMessagesPerUser,
      score: totals.messages + totals.drawSuccess * 8 + totals.ticketRewards * 2
    };
  });
}

export function getDemoSeasonReports(chatId?: string | null): SeasonReportRow[] {
  const chats = chatId && chatId !== "all" ? demoChats.filter((chat) => chat.chatId === chatId) : demoChats;
  const today = todayUtc();
  return chats.flatMap((chat, chatIndex) => {
    const currentStart = formatDate(addDays(today, -13));
    const currentEnd = formatDate(addDays(today, 1));
    const previousStart = formatDate(addDays(today, -27));
    const previousEnd = formatDate(addDays(today, -14));
    const current = sumTotals(buildSeries(14, chat.chatId));
    const previous = previousTotals(current);
    return [
      {
        chatId: chat.chatId,
        title: chat.title,
        mode: "campaign",
        startAt: `${currentStart} 00:00`,
        endAt: `${currentEnd} 23:59`,
        startDate: currentStart,
        endDate: currentEnd,
        isCurrent: true,
        avgMessagesPerUser: current.activeUsers > 0 ? current.messages / current.activeUsers : 0,
        previousMessages: previous.messages,
        previousActiveUsers: previous.activeUsers,
        messageGrowth: growthRate(current.messages, previous.messages),
        activeUserGrowth: growthRate(current.activeUsers, previous.activeUsers),
        ...current
      },
      {
        chatId: chat.chatId,
        title: `${chat.title} Archive ${chatIndex + 1}`,
        mode: "campaign",
        startAt: `${previousStart} 00:00`,
        endAt: `${previousEnd} 23:59`,
        startDate: previousStart,
        endDate: previousEnd,
        isCurrent: false,
        avgMessagesPerUser: previous.activeUsers > 0 ? previous.messages / previous.activeUsers : 0,
        previousMessages: Math.round(previous.messages * 0.86),
        previousActiveUsers: Math.round(previous.activeUsers * 0.9),
        messageGrowth: 12,
        activeUserGrowth: 9,
        ...previous
      }
    ];
  });
}

export function getDemoChatSeasons(chatId: string): SeasonRow[] {
  const reports = getDemoSeasonReports(chatId).slice(0, 2);
  return reports.map((report) => ({
    mode: report.mode,
    startAt: report.startAt,
    endAt: report.endAt
  }));
}

export function getDemoChatActiveUserCount(chatId: string, days = 30): number {
  return Math.max(...buildSeries(days, chatId).map((point) => point.activeUsers));
}

export function getDemoTopTalkers(chatId: string): TalkerRow[] {
  return demoTalkers[chatId] || [
    { displayName: "Demo Collector", username: "renaiss_demo", messageCount: 88 }
  ];
}

export function getDemoComparisonReport(
  baselineDate: string,
  days: number,
  chatId?: string | null
): ComparisonReport {
  const safeDays = Math.max(1, Math.min(30, Math.trunc(days)));
  const beforePoints = buildSeries(safeDays, chatId).map((point) => ({
    ...point,
    messages: Math.round(point.messages * 0.76),
    activeUsers: Math.round(point.activeUsers * 0.82),
    drawSuccess: Math.round(point.drawSuccess * 0.7),
    ticketRewards: Math.round(point.ticketRewards * 0.72)
  }));
  const afterPoints = buildSeries(safeDays, chatId);
  const before = sumTotals(beforePoints);
  const after = sumTotals(afterPoints);
  return {
    chatId: chatId && chatId !== "all" ? chatId : null,
    title: chatId && chatId !== "all" ? getDemoChatTitle(chatId) : "All Renaiss Demo Communities",
    baselineDate,
    days: safeDays,
    before: {
      startDate: beforePoints[0]?.date || baselineDate,
      endDate: beforePoints.at(-1)?.date || baselineDate,
      ...before
    },
    after: {
      startDate: afterPoints[0]?.date || baselineDate,
      endDate: afterPoints.at(-1)?.date || baselineDate,
      ...after
    },
    growth: {
      messages: growthRate(after.messages, before.messages),
      activeUsers: growthRate(after.activeUsers, before.activeUsers),
      drawSuccess: growthRate(after.drawSuccess, before.drawSuccess),
      ticketRewards: growthRate(after.ticketRewards, before.ticketRewards)
    },
    daily: afterPoints.map((afterPoint, index) => {
      const beforePoint = beforePoints[index] || afterPoint;
      return {
        dayIndex: index,
        label: `D+${index + 1}`,
        beforeDate: beforePoint.date,
        afterDate: afterPoint.date,
        beforeMessages: beforePoint.messages,
        afterMessages: afterPoint.messages,
        beforeActiveUsers: beforePoint.activeUsers,
        afterActiveUsers: afterPoint.activeUsers,
        beforeDrawSuccess: beforePoint.drawSuccess,
        afterDrawSuccess: afterPoint.drawSuccess,
        beforeTicketRewards: beforePoint.ticketRewards,
        afterTicketRewards: afterPoint.ticketRewards
      };
    })
  };
}

const rangeConfig: Record<LongTermRange, { days: number; label: string; bucketUnit: LongTermBucketUnit }> = {
  "90d": { days: 90, label: "Last 90 days", bucketUnit: "week" },
  "180d": { days: 180, label: "Last 180 days", bucketUnit: "week" },
  "1y": { days: 365, label: "Last 1 year", bucketUnit: "month" },
  all: { days: 365, label: "Full demo range", bucketUnit: "month" }
};

export function getDemoLongTermReport(range: LongTermRange, chatId?: string | null): LongTermReport {
  const config = rangeConfig[range];
  const series = buildSeries(config.days, chatId);
  const bucketSize = config.bucketUnit === "week" ? 7 : 30;
  const buckets = [];
  for (let index = 0; index < series.length; index += bucketSize) {
    const points = series.slice(index, index + bucketSize);
    if (!points.length) {
      continue;
    }
    buckets.push({
      label:
        config.bucketUnit === "week"
          ? `${points[0].date.slice(5)}~${points.at(-1)?.date.slice(5)}`
          : points[0].date.slice(0, 7),
      startDate: points[0].date,
      endDate: points.at(-1)?.date || points[0].date,
      ...sumTotals(points)
    });
  }
  return {
    chatId: chatId && chatId !== "all" ? chatId : null,
    title: chatId && chatId !== "all" ? getDemoChatTitle(chatId) : "All Renaiss Demo Communities",
    range,
    rangeLabel: config.label,
    bucketUnit: config.bucketUnit,
    startDate: series[0]?.date || null,
    endDate: series.at(-1)?.date || null,
    totals: sumTotals(series),
    buckets,
    leaderboard: getDemoChatLeaderboard(30, chatId)
  };
}
