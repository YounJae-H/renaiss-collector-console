"use client";

import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";

import type { DailyPoint, SeasonRow, TalkerRow } from "@/lib/kpi";
import { downloadCsv, safeFilenamePart } from "@/lib/csv";
import { formatDateLabel, formatNumber } from "@/lib/format";

type Props = {
  chatId: string;
  title: string;
  dailySeries: DailyPoint[];
  uniqueActiveUsers: number;
  seasons: SeasonRow[];
  talkers: TalkerRow[];
};

const tooltipStyle = {
  background: "rgba(54, 35, 20, 0.92)",
  border: "1px solid rgba(255, 229, 185, 0.18)",
  borderRadius: 16,
  color: "#fff5df"
};

export function RoomDetailDashboard({
  chatId,
  title,
  dailySeries,
  uniqueActiveUsers,
  seasons,
  talkers
}: Props) {
  const totals = dailySeries.reduce(
    (acc, point) => {
      acc.messages += point.messages;
      acc.activeUsers += point.activeUsers;
      acc.drawSuccess += point.drawSuccess;
      acc.ticketRewards += point.ticketRewards;
      acc.manualTicketGrants += point.manualTicketGrants;
      acc.manualTicketDeducts += point.manualTicketDeducts;
      return acc;
    },
    {
      messages: 0,
      activeUsers: 0,
      drawSuccess: 0,
      ticketRewards: 0,
      manualTicketGrants: 0,
      manualTicketDeducts: 0
    }
  );
  const csvScope = safeFilenamePart(title || chatId);

  function exportDailyCsv() {
    downloadCsv(`renaiss-room-daily-${csvScope}.csv`, dailySeries, [
      { header: "날짜", value: "date" },
      { header: "유효 채팅", value: "messages" },
      { header: "활성 유저", value: "activeUsers" },
      { header: "활성일", value: "activeUserDays" },
      { header: "뽑기 요청", value: "draws" },
      { header: "뽑기 성공", value: "drawSuccess" },
      { header: "Credits 획득", value: "ticketRewards" },
      { header: "수동 Credits 지급", value: "manualTicketGrants" },
      { header: "수동 Credits 차감", value: "manualTicketDeducts" },
      { header: "아이템 지급", value: "itemGrants" },
      { header: "아이템 회수", value: "itemRevokes" },
      { header: "아이템 만료", value: "itemExpirations" }
    ]);
  }

  function exportTalkersCsv() {
    const rows = talkers.map((talker, index) => ({
      rank: index + 1,
      displayName: talker.displayName,
      username: talker.username ? `@${talker.username}` : "",
      messageCount: talker.messageCount
    }));

    downloadCsv(`renaiss-room-talkers-${csvScope}.csv`, rows, [
      { header: "순위", value: "rank" },
      { header: "표시 이름", value: "displayName" },
      { header: "핸들", value: "username" },
      { header: "누적 채팅", value: "messageCount" }
    ]);
  }

  function exportSeasonsCsv() {
    downloadCsv(`renaiss-room-seasons-${csvScope}.csv`, seasons, [
      { header: "시즌 기준", value: "mode" },
      { header: "시작 시각", value: "startAt" },
      { header: "종료 시각", value: "endAt" }
    ]);
  }

  return (
    <>
      <section className="hero panel compactHero">
        <div>
          <p className="eyebrow">방 상세 장부</p>
          <h1>{title}</h1>
          <p className="heroCopy">chat_id: {chatId}</p>
        </div>
        <div className="heroBadge">
          <span>최근 30일 유효 채팅</span>
          <strong>{formatNumber(totals.messages)}</strong>
        </div>
      </section>

      <section className="metricGrid">
        <MetricCard label="최근 30일 활성 유저" value={uniqueActiveUsers} />
        <MetricCard label="최근 30일 활성일" value={totals.activeUsers} />
        <MetricCard label="뽑기 성공" value={totals.drawSuccess} />
        <MetricCard
          label="Credits 획득/지급"
          value={totals.ticketRewards + totals.manualTicketGrants}
        />
        <MetricCard label="수동 Credits 차감" value={totals.manualTicketDeducts} />
      </section>

      <section className="dashboardGrid">
        <article className="panel chartPanel wide">
          <div className="sectionHeader">
            <div>
              <p className="eyebrow">30일 추이</p>
              <h2>방 활성도</h2>
            </div>
            <button type="button" className="reportLink" onClick={exportDailyCsv}>
              추이 CSV
            </button>
          </div>
          <div className="chartBox">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={dailySeries}>
                <CartesianGrid stroke="rgba(80, 54, 34, 0.12)" vertical={false} />
                <XAxis
                  dataKey="date"
                  tickFormatter={formatDateLabel}
                  tickLine={false}
                  axisLine={false}
                />
                <YAxis tickLine={false} axisLine={false} />
                <Tooltip
                  contentStyle={tooltipStyle}
                  labelFormatter={(value) => formatDateLabel(String(value))}
                  formatter={(value, name) => [
                    formatNumber(Number(value)),
                    String(name)
                  ]}
                />
                <Area
                  type="monotone"
                  dataKey="messages"
                  name="유효 채팅"
                  stroke="#c96d31"
                  strokeWidth={3}
                  fill="rgba(201, 109, 49, 0.22)"
                />
                <Area
                  type="monotone"
                  dataKey="activeUsers"
                  name="활성 유저"
                  stroke="#28756a"
                  strokeWidth={3}
                  fill="rgba(40, 117, 106, 0.14)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </article>

        <article className="panel chartPanel">
          <div className="sectionHeader">
            <div>
              <p className="eyebrow">보상 반응</p>
              <h2>뽑기와 Credits</h2>
            </div>
          </div>
          <div className="chartBox small">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dailySeries}>
                <CartesianGrid stroke="rgba(80, 54, 34, 0.12)" vertical={false} />
                <XAxis
                  dataKey="date"
                  tickFormatter={formatDateLabel}
                  tickLine={false}
                  axisLine={false}
                />
                <YAxis tickLine={false} axisLine={false} />
                <Tooltip
                  contentStyle={tooltipStyle}
                  labelFormatter={(value) => formatDateLabel(String(value))}
                  formatter={(value, name) => [
                    formatNumber(Number(value)),
                    String(name)
                  ]}
                />
                <Bar dataKey="drawSuccess" name="뽑기 성공" fill="#8b5a2b" radius={[8, 8, 0, 0]} />
                <Bar dataKey="ticketRewards" name="Credits 획득" fill="#d8a23a" radius={[8, 8, 0, 0]} />
                <Bar dataKey="manualTicketDeducts" name="수동 Credits 차감" fill="#b85c50" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </article>
      </section>

      <section className="splitGrid">
        <article className="panel">
          <div className="sectionHeader">
            <div>
              <p className="eyebrow">누적 채팅</p>
              <h2>상위 참여자</h2>
            </div>
            <button type="button" className="reportLink" onClick={exportTalkersCsv}>
              참여자 CSV
            </button>
          </div>
          <ol className="rankList">
            {talkers.map((talker) => (
              <li key={`${talker.displayName}-${talker.username ?? "none"}`}>
                <span>
                  {talker.displayName}
                  {talker.username ? <em>@{talker.username}</em> : null}
                </span>
                <strong>{formatNumber(talker.messageCount)}</strong>
              </li>
            ))}
          </ol>
        </article>

        <article className="panel">
          <div className="sectionHeader">
            <div>
              <p className="eyebrow">최근 시즌</p>
              <h2>시즌 이력</h2>
            </div>
            <button type="button" className="reportLink" onClick={exportSeasonsCsv}>
              시즌 CSV
            </button>
          </div>
          <div className="seasonList">
            {seasons.map((season) => (
              <div key={`${season.startAt}-${season.endAt}`} className="seasonRow">
                <span>{season.mode}</span>
                <strong>
                  {formatDateTime(season.startAt)} - {formatDateTime(season.endAt)}
                </strong>
              </div>
            ))}
          </div>
        </article>
      </section>
    </>
  );
}

function MetricCard({ label, value }: { label: string; value: number }) {
  return (
    <article className="metricCard">
      <span>{label}</span>
      <strong>{formatNumber(value)}</strong>
      <small className="flat">방 상세</small>
    </article>
  );
}

function formatDateTime(value: string): string {
  return new Intl.DateTimeFormat("ko-KR", {
    month: "numeric",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit"
  }).format(new Date(value));
}
