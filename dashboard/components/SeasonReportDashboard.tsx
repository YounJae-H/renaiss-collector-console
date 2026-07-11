"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { startTransition } from "react";

import type { ChatOption, SeasonReportRow } from "@/lib/kpi";
import { downloadCsv, safeFilenamePart } from "@/lib/csv";
import { formatNumber, formatPercent } from "@/lib/format";

type Props = {
  selectedChatId: string;
  chatOptions: ChatOption[];
  reports: SeasonReportRow[];
};

export function SeasonReportDashboard({
  selectedChatId,
  chatOptions,
  reports
}: Props) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const selectedChat = chatOptions.find((chat) => chat.chatId === selectedChatId);
  const scopeLabel = selectedChat ? selectedChat.title : "전체 방";
  const currentReports = reports.filter((report) => report.isCurrent);
  const totalMessages = reports.reduce((sum, report) => sum + report.messages, 0);
  const totalDraws = reports.reduce((sum, report) => sum + report.drawSuccess, 0);
  const csvScope = safeFilenamePart(scopeLabel);

  function updateChatFilter(value: string) {
    const params = new URLSearchParams(searchParams.toString());
    if (value === "all") {
      params.delete("chat");
    } else {
      params.set("chat", value);
    }
    startTransition(() => {
      const queryString = params.toString();
      router.push(queryString ? `${pathname}?${queryString}` : pathname);
    });
  }

  function exportSeasonCsv() {
    const rows = reports.map((report) => ({
      chatId: report.chatId,
      title: report.title,
      status: report.isCurrent ? "진행 중" : "종료",
      mode: formatMode(report.mode),
      startDate: report.startDate,
      endDate: report.endDate,
      messages: report.messages,
      activeUsers: report.activeUsers,
      avgMessagesPerUser: report.avgMessagesPerUser.toFixed(1),
      drawSuccess: report.drawSuccess,
      credits: report.ticketRewards + report.manualTicketGrants,
      manualTicketDeducts: report.manualTicketDeducts,
      previousMessages: report.previousMessages,
      previousActiveUsers: report.previousActiveUsers,
      messageGrowth: report.messageGrowth.toFixed(1),
      activeUserGrowth: report.activeUserGrowth.toFixed(1)
    }));

    downloadCsv(`renaiss-seasons-${csvScope}.csv`, rows, [
      { header: "chat_id", value: "chatId" },
      { header: "방", value: "title" },
      { header: "상태", value: "status" },
      { header: "시즌 기준", value: "mode" },
      { header: "시작일", value: "startDate" },
      { header: "종료일", value: "endDate" },
      { header: "유효 채팅", value: "messages" },
      { header: "활성 유저", value: "activeUsers" },
      { header: "1인 평균", value: "avgMessagesPerUser" },
      { header: "뽑기 성공", value: "drawSuccess" },
      { header: "Credits 획득/지급", value: "credits" },
      { header: "수동 Credits 차감", value: "manualTicketDeducts" },
      { header: "이전 시즌 유효 채팅", value: "previousMessages" },
      { header: "이전 시즌 활성 유저", value: "previousActiveUsers" },
      { header: "채팅 증감률", value: "messageGrowth" },
      { header: "활성 유저 증감률", value: "activeUserGrowth" }
    ]);
  }

  return (
    <main className="shell">
      <div className="topbar">
        <Link href="/" className="backLink">
          전체 대시보드
        </Link>
        <Link
          href={
            selectedChatId === "all"
              ? "/compare"
              : `/compare?chat=${encodeURIComponent(selectedChatId)}`
          }
          className="backLink"
        >
          전후 비교
        </Link>
      </div>

      <section className="hero panel compactHero">
        <div>
          <p className="eyebrow">시즌 리포트</p>
          <h1>이벤트 시즌 성과를 한 번에 봅니다.</h1>
          <p className="heroCopy">
            시즌 기간 기준으로 유효 채팅, 활성 유저, 뽑기, Credits 보상을
            취합합니다. 날짜 단위 KPI를 시즌 구간에 맞춰 계산합니다.
          </p>
        </div>
        <div className="heroBadge">
          <span>진행 중 시즌</span>
          <strong>{formatNumber(currentReports.length)}</strong>
          <small>{scopeLabel}</small>
        </div>
      </section>

      <section className="filterPanel panel">
        <div>
          <p className="eyebrow">필터</p>
          <h2>{scopeLabel}</h2>
        </div>
        <div className="filterControls">
          <button type="button" className="secondaryLink" onClick={exportSeasonCsv}>
            시즌 CSV
          </button>
          <label>
            방
            <select
              value={selectedChatId}
              onChange={(event) => updateChatFilter(event.target.value)}
            >
              <option value="all">전체 방</option>
              {chatOptions.map((chat) => (
                <option key={chat.chatId} value={chat.chatId}>
                  {chat.hasRecentMetrics ? "" : "[데이터 없음] "}
                  {chat.title}
                </option>
              ))}
            </select>
          </label>
        </div>
      </section>

      <section className="metricGrid">
        <MetricCard label="표시 시즌" value={reports.length} />
        <MetricCard label="진행 중 시즌" value={currentReports.length} />
        <MetricCard label="시즌 유효 채팅 합" value={totalMessages} />
        <MetricCard label="시즌 뽑기 성공 합" value={totalDraws} />
      </section>

      <section className="seasonReportGrid">
        {reports.map((report) => (
          <article
            className={`panel seasonReportCard ${report.isCurrent ? "current" : ""}`}
            key={`${report.chatId}-${report.startAt}`}
          >
            <div className="seasonReportHeader">
              <div>
                <p className="eyebrow">{report.isCurrent ? "진행 중" : "종료"}</p>
                <h2>{report.title}</h2>
                <p className="seasonRange">
                  {formatDate(report.startDate)} - {formatDate(report.endDate)} ·{" "}
                  {formatMode(report.mode)}
                </p>
              </div>
              <Link
                className="reportLink"
                href={`/chats/${encodeURIComponent(report.chatId)}`}
              >
                방 상세
              </Link>
            </div>

            <div className="seasonMetricStrip">
              <SeasonMetric label="유효 채팅" value={report.messages} />
              <SeasonMetric label="활성 유저" value={report.activeUsers} />
              <SeasonMetric label="1인 평균" value={report.avgMessagesPerUser} decimals={1} />
              <SeasonMetric label="뽑기 성공" value={report.drawSuccess} />
              <SeasonMetric
                label="Credits"
                value={report.ticketRewards + report.manualTicketGrants}
              />
              <SeasonMetric label="수동 Credits 차감" value={report.manualTicketDeducts} />
            </div>

            <div className="seasonCompare">
              <span>
                채팅 증감{" "}
                <strong className={report.messageGrowth >= 0 ? "up" : "down"}>
                  {formatPercent(report.messageGrowth)}
                </strong>
              </span>
              <span>
                활성 유저 증감{" "}
                <strong className={report.activeUserGrowth >= 0 ? "up" : "down"}>
                  {formatPercent(report.activeUserGrowth)}
                </strong>
              </span>
            </div>
          </article>
        ))}
      </section>
    </main>
  );
}

function MetricCard({ label, value }: { label: string; value: number }) {
  return (
    <article className="metricCard">
      <span>{label}</span>
      <strong>{formatNumber(value)}</strong>
      <small className="flat">시즌 기준</small>
    </article>
  );
}

function SeasonMetric({
  label,
  value,
  decimals = 0
}: {
  label: string;
  value: number;
  decimals?: number;
}) {
  return (
    <div>
      <span>{label}</span>
      <strong>{decimals ? value.toFixed(decimals) : formatNumber(value)}</strong>
    </div>
  );
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat("ko-KR", {
    month: "numeric",
    day: "numeric"
  }).format(new Date(`${value}T00:00:00+09:00`));
}

function formatMode(value: string): string {
  if (value === "weekly") {
    return "주간";
  }
  if (value === "monthly") {
    return "월간";
  }
  if (value === "custom") {
    return "직접 설정";
  }
  return value;
}
