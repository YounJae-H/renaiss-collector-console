import { ComparisonDashboard } from "@/components/ComparisonDashboard";
import { getChatOptions, getComparisonReport } from "@/lib/kpi";

export const dynamic = "force-dynamic";

type ComparePageProps = {
  searchParams?: Promise<Record<string, string | string[] | undefined>>;
};

const allowedWindows = new Set([7, 14, 30]);

function firstParam(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

function koreaToday(): string {
  const parts = new Intl.DateTimeFormat("en", {
    timeZone: "Asia/Seoul",
    year: "numeric",
    month: "2-digit",
    day: "2-digit"
  }).formatToParts(new Date());
  const year = parts.find((part) => part.type === "year")?.value || "2026";
  const month = parts.find((part) => part.type === "month")?.value || "01";
  const day = parts.find((part) => part.type === "day")?.value || "01";
  return `${year}-${month}-${day}`;
}

function normalizeDate(value: string | undefined): string {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return koreaToday();
  }
  return value;
}

function normalizeWindow(value: string | undefined): number {
  const parsed = Number(value);
  return allowedWindows.has(parsed) ? parsed : 7;
}

function normalizeChatId(value: string | undefined): string {
  if (!value || value === "all") {
    return "all";
  }
  return /^-?\d+$/.test(value) ? value : "all";
}

export default async function ComparePage({ searchParams }: ComparePageProps) {
  const resolvedSearchParams = await searchParams;
  const baselineDate = normalizeDate(firstParam(resolvedSearchParams?.date));
  const days = normalizeWindow(firstParam(resolvedSearchParams?.window));
  const selectedChatId = normalizeChatId(firstParam(resolvedSearchParams?.chat));
  const [chatOptions, report] = await Promise.all([
    getChatOptions(),
    getComparisonReport(baselineDate, days, selectedChatId)
  ]);

  return (
    <ComparisonDashboard
      chatOptions={chatOptions}
      selectedChatId={selectedChatId}
      report={report}
    />
  );
}
