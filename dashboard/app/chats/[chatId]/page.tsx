import Link from "next/link";

import {
  getChatActiveUserCount,
  getChatDailySeries,
  getChatSeasons,
  getChatTitle,
  getTopTalkers
} from "@/lib/kpi";
import { RoomDetailDashboard } from "@/components/RoomDetailDashboard";

export const dynamic = "force-dynamic";

export default async function ChatDetailPage({
  params
}: {
  params: Promise<{ chatId: string }>;
}) {
  const resolvedParams = await params;
  const chatId = decodeURIComponent(resolvedParams.chatId);
  const [title, dailySeries, uniqueActiveUsers, seasons, talkers] = await Promise.all([
    getChatTitle(chatId),
    getChatDailySeries(chatId, 30),
    getChatActiveUserCount(chatId, 30),
    getChatSeasons(chatId),
    getTopTalkers(chatId)
  ]);

  return (
    <main className="shell">
      <div className="topbar">
        <Link href="/" className="backLink">
          전체 대시보드
        </Link>
        <Link
          href={`/seasons?chat=${encodeURIComponent(chatId)}`}
          className="backLink"
        >
          시즌 리포트
        </Link>
        <Link
          href={`/compare?chat=${encodeURIComponent(chatId)}`}
          className="backLink"
        >
          전후 비교
        </Link>
      </div>
      <RoomDetailDashboard
        chatId={chatId}
        title={title}
        dailySeries={dailySeries}
        uniqueActiveUsers={uniqueActiveUsers}
        seasons={seasons}
        talkers={talkers}
      />
    </main>
  );
}
