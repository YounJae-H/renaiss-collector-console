import { getChatOptions, getLongTermReport } from "@/lib/kpi";
import { LongTermDashboard } from "@/components/LongTermDashboard";

export const dynamic = "force-dynamic";

type LongTermPageProps = {
  searchParams?: Promise<Record<string, string | string[] | undefined>>;
};

const allowedRanges = new Set(["90d", "180d", "1y", "all"]);

function firstParam(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

function normalizeRange(value: string | undefined): string {
  return value && allowedRanges.has(value) ? value : "90d";
}

function normalizeChatId(value: string | undefined): string {
  if (!value || value === "all") {
    return "all";
  }
  return /^-?\d+$/.test(value) ? value : "all";
}

export default async function LongTermPage({ searchParams }: LongTermPageProps) {
  const resolvedSearchParams = await searchParams;
  const range = normalizeRange(firstParam(resolvedSearchParams?.range));
  const selectedChatId = normalizeChatId(firstParam(resolvedSearchParams?.chat));

  const [chatOptions, report] = await Promise.all([
    getChatOptions(),
    getLongTermReport(range, selectedChatId)
  ]);

  return (
    <LongTermDashboard
      chatOptions={chatOptions}
      selectedChatId={selectedChatId}
      report={report}
    />
  );
}
