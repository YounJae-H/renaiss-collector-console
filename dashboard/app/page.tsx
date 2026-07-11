import {
  getChatOptions,
  getChatLeaderboard,
  getDailySeries,
  getOverviewData
} from "@/lib/kpi";
import { getRenaissIndexReference } from "@/lib/renaiss-index";
import { OverviewDashboard } from "@/components/OverviewDashboard";

export const dynamic = "force-dynamic";

type DashboardPageProps = {
  searchParams?: Promise<Record<string, string | string[] | undefined>>;
};

const allowedPeriods = new Set([1, 7, 14, 30, 60, 90]);

function firstParam(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

function normalizePeriod(value: string | undefined): number {
  const parsed = Number(value);
  return allowedPeriods.has(parsed) ? parsed : 7;
}

function normalizeChatId(value: string | undefined): string {
  if (!value || value === "all") {
    return "all";
  }
  return /^-?\d+$/.test(value) ? value : "all";
}

export default async function DashboardPage({ searchParams }: DashboardPageProps) {
  const resolvedSearchParams = await searchParams;
  const days = normalizePeriod(firstParam(resolvedSearchParams?.period));
  const selectedChatId = normalizeChatId(firstParam(resolvedSearchParams?.chat));

  const [overview, dailySeries, leaderboard, chatOptions, indexReference] = await Promise.all([
    getOverviewData(days, selectedChatId),
    getDailySeries(days, selectedChatId),
    getChatLeaderboard(days, selectedChatId),
    getChatOptions(),
    getRenaissIndexReference()
  ]);

  return (
    <OverviewDashboard
      overview={overview}
      dailySeries={dailySeries}
      leaderboard={leaderboard}
      indexReference={indexReference}
      filters={{
        days,
        selectedChatId,
        chatOptions
      }}
    />
  );
}
