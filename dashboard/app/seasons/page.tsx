import { getChatOptions, getSeasonReports } from "@/lib/kpi";
import { SeasonReportDashboard } from "@/components/SeasonReportDashboard";

export const dynamic = "force-dynamic";

type SeasonReportPageProps = {
  searchParams?: Promise<Record<string, string | string[] | undefined>>;
};

function firstParam(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

function normalizeChatId(value: string | undefined): string {
  if (!value || value === "all") {
    return "all";
  }
  return /^-?\d+$/.test(value) ? value : "all";
}

export default async function SeasonReportPage({
  searchParams
}: SeasonReportPageProps) {
  const resolvedSearchParams = await searchParams;
  const selectedChatId = normalizeChatId(firstParam(resolvedSearchParams?.chat));
  const [chatOptions, reports] = await Promise.all([
    getChatOptions(),
    getSeasonReports(selectedChatId)
  ]);

  return (
    <SeasonReportDashboard
      selectedChatId={selectedChatId}
      chatOptions={chatOptions}
      reports={reports}
    />
  );
}
