"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { startTransition } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";

import type { ChatOption, LongTermReport } from "@/lib/kpi";
import { downloadCsv, safeFilenamePart } from "@/lib/csv";
import { formatDateLabel, formatNumber, formatPercent } from "@/lib/format";

type Props = {
  chatOptions: ChatOption[];
  selectedChatId: string;
  report: LongTermReport;
};

const rangeOptions = [
  { value: "90d", label: "최근 90일" },
  { value: "180d", label: "최근 180일" },
  { value: "1y", label: "최근 1년" },
  { value: "all", label: "전체 기간" }
];

const tooltipStyle = {
  background: "rgba(54, 35, 20, 0.92)",
  border: "1px solid rgba(255, 229, 185, 0.18)",
  borderRadius: 16,
  color: "#fff5df"
};

export function LongTermDashboard({
  chatOptions,
  selectedChatId,
  report
}: Props) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const csvScope = safeFilenamePart(report.title);
  const periodText =
    report.startDate && report.endDate
      ? `${formatDateLabel(report.startDate)} - ${formatDateLabel(report.endDate)}`
      : "집계 데이터 없음";
  const creditsTotal = report.totals.ticketRewards + report.totals.manualTicketGrants;
  const drawSuccessRate =
    report.totals.draws > 0 ? (report.totals.drawSuccess / report.totals.draws) * 100 : 0;

  function updateFilter(key: "range" | "chat", value: string) {
    const params = new URLSearchParams(searchParams.toString());
    if ((key === "range" && value === "90d") || (key === "chat" && value === "all")) {
      params.delete(key);
    } else {
      params.set(key, value);
    }
    startTransition(() => {
      const queryString = params.toString();
      router.push(queryString ? `${pathname}?${queryString}` : pathname);
    });
  }

  function exportLongTermCsv() {
    const rows = report.buckets.map((bucket) => ({
      scope: report.title,
      range: report.rangeLabel,
      bucketUnit: report.bucketUnit,
      label: bucket.label,
      startDate: bucket.startDate,
      endDate: bucket.endDate,
      messages: bucket.messages,
      activeUsers: bucket.activeUsers,
      activeUserDays: bucket.activeUserDays,
      drawRequests: bucket.draws,
      drawSuccess: bucket.drawSuccess,
      ticketRewards: bucket.ticketRewards,
      manualTicketGrants: bucket.manualTicketGrants,
      manualTicketDeducts: bucket.manualTicketDeducts,
      itemGrants: bucket.itemGrants,
      itemRevokes: bucket.itemRevokes,
      itemExpirations: bucket.itemExpirations
    }));

    downloadCsv(
      `renaiss-long-term-${csvScope}-${report.range}.csv`,
      rows,
      [
        { header: "범위", value: "scope" },
        { header: "조회 기간", value: "range" },
        { header: "집계 단위", value: "bucketUnit" },
        { header: "라벨", value: "label" },
        { header: "시작일", value: "startDate" },
        { header: "종료일", value: "endDate" },
        { header: "유효 채팅", value: "messages" },
        { header: "활성 유저", value: "activeUsers" },
        { header: "활성일", value: "activeUserDays" },
        { header: "뽑기 요청", value: "drawRequests" },
        { header: "뽑기 성공", value: "drawSuccess" },
        { header: "Credits 자동 지급", value: "ticketRewards" },
        { header: "Credits 수동 지급", value: "manualTicketGrants" },
        { header: "Credits 수동 차감", value: "manualTicketDeducts" },
        { header: "아이템 지급", value: "itemGrants" },
        { header: "아이템 회수", value: "itemRevokes" },
        { header: "아이템 만료", value: "itemExpirations" }
      ]
    );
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
              ? "/seasons"
              : `/seasons?chat=${encodeURIComponent(selectedChatId)}`
          }
          className="backLink"
        >
          시즌 리포트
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
          <p className="eyebrow">장기 분석</p>
          <h1>운영 흐름을 주별·월별로 봅니다.</h1>
          <p className="heroCopy">
            최근 운영 체크와 분리해서 장기 메시지, 활성 유저, 뽑기, Credits 지급 흐름을
            확인합니다. 원본 일별 KPI는 그대로 두고 화면에서만 주별 또는 월별로 묶습니다.
          </p>
        </div>
        <div className="heroBadge">
          <span>{report.rangeLabel}</span>
          <strong>{report.bucketUnit === "week" ? "주" : "월"}</strong>
          <small>{report.title}</small>
        </div>
      </section>

      <section className="filterPanel panel">
        <div>
          <p className="eyebrow">필터</p>
          <h2>
            {report.title} · {periodText}
          </h2>
        </div>
        <div className="filterControls">
          <button type="button" className="secondaryLink" onClick={exportLongTermCsv}>
            장기 CSV
          </button>
          <label>
            기간
            <select
              value={report.range}
              onChange={(event) => updateFilter("range", event.target.value)}
            >
              {rangeOptions.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
          <label>
            방
            <select
              value={selectedChatId}
              onChange={(event) => updateFilter("chat", event.target.value)}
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
        <MetricCard label="유효 채팅" value={report.totals.messages} />
        <MetricCard label="활성 유저" value={report.totals.activeUsers} />
        <MetricCard label="활성일" value={report.totals.activeUserDays} />
        <MetricCard label="뽑기 성공률" value={drawSuccessRate} suffix="%" decimals={1} />
        <MetricCard label="Credits 지급/획득" value={creditsTotal} />
        <MetricCard label="수동 Credits 차감" value={report.totals.manualTicketDeducts} />
      </section>

      <section className="dashboardGrid">
        <article className="panel chartPanel wide">
          <div className="sectionHeader">
            <div>
              <p className="eyebrow">{report.bucketUnit === "week" ? "주별" : "월별"} 추이</p>
              <h2>채팅과 활성 유저</h2>
            </div>
            <span className="pill">{report.rangeLabel}</span>
          </div>
          <div className="chartBox">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={report.buckets}>
                <defs>
                  <linearGradient id="longMessagesGradient" x1="0" x2="0" y1="0" y2="1">
                    <stop offset="5%" stopColor="#c96d31" stopOpacity={0.42} />
                    <stop offset="95%" stopColor="#c96d31" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="rgba(80, 54, 34, 0.12)" vertical={false} />
                <XAxis dataKey="label" tickLine={false} axisLine={false} />
                <YAxis tickLine={false} axisLine={false} />
                <Tooltip
                  contentStyle={tooltipStyle}
                  formatter={(value, name) => [
                    formatNumber(Number(value)),
                    String(name)
                  ]}
                />
                <Legend />
                <Area
                  type="monotone"
                  dataKey="messages"
                  name="유효 채팅"
                  stroke="#c96d31"
                  strokeWidth={3}
                  fill="url(#longMessagesGradient)"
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
              <p className="eyebrow">참여 반응</p>
              <h2>뽑기와 Credits</h2>
            </div>
          </div>
          <div className="chartBox small">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={report.buckets}>
                <CartesianGrid stroke="rgba(80, 54, 34, 0.12)" vertical={false} />
                <XAxis dataKey="label" tickLine={false} axisLine={false} />
                <YAxis tickLine={false} axisLine={false} />
                <Tooltip
                  contentStyle={tooltipStyle}
                  formatter={(value, name) => [
                    formatNumber(Number(value)),
                    String(name)
                  ]}
                />
                <Legend />
                <Bar dataKey="drawSuccess" name="뽑기 성공" fill="#28756a" radius={[8, 8, 0, 0]} />
                <Bar dataKey="ticketRewards" name="Credits 자동 지급" fill="#d8a23a" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </article>
      </section>

      <section className="panel">
        <div className="sectionHeader">
          <div>
            <p className="eyebrow">상세 집계</p>
            <h2>{report.bucketUnit === "week" ? "주별" : "월별"} KPI</h2>
          </div>
          <span className="pill">원본 일별 KPI 기준</span>
        </div>
        <div className="tableWrap">
          <table>
            <thead>
              <tr>
                <th>기간</th>
                <th>시작일</th>
                <th>종료일</th>
                <th>채팅</th>
                <th>활성 유저</th>
                <th>활성일</th>
                <th>뽑기 성공</th>
                <th>Credits 지급</th>
                <th>수동 차감</th>
              </tr>
            </thead>
            <tbody>
              {report.buckets.map((bucket) => (
                <tr key={bucket.startDate}>
                  <td>{bucket.label}</td>
                  <td>{formatDateLabel(bucket.startDate)}</td>
                  <td>{formatDateLabel(bucket.endDate)}</td>
                  <td>{formatNumber(bucket.messages)}</td>
                  <td>{formatNumber(bucket.activeUsers)}</td>
                  <td>{formatNumber(bucket.activeUserDays)}</td>
                  <td>{formatNumber(bucket.drawSuccess)}</td>
                  <td>{formatNumber(bucket.ticketRewards + bucket.manualTicketGrants)}</td>
                  <td>{formatNumber(bucket.manualTicketDeducts)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <div className="sectionHeader">
          <div>
            <p className="eyebrow">누적 랭킹</p>
            <h2>채팅방별 장기 성과</h2>
          </div>
          <span className="pill">{report.rangeLabel}</span>
        </div>
        <div className="tableWrap">
          <table>
            <thead>
              <tr>
                <th>순위</th>
                <th>방</th>
                <th>채팅</th>
                <th>활성 유저</th>
                <th>1인 평균</th>
                <th>뽑기 성공</th>
                <th>Credits</th>
                <th>점수</th>
              </tr>
            </thead>
            <tbody>
              {report.leaderboard.map((row, index) => (
                <tr key={row.chatId}>
                  <td>{index + 1}</td>
                  <td>
                    <Link className="roomLink" href={`/chats/${encodeURIComponent(row.chatId)}`}>
                      {row.title}
                    </Link>
                  </td>
                  <td>{formatNumber(row.messages)}</td>
                  <td>{formatNumber(row.activeUsers)}</td>
                  <td>{row.avgMessagesPerUser.toFixed(1)}</td>
                  <td>{formatNumber(row.drawSuccess)}</td>
                  <td>{formatNumber(row.ticketRewards + row.manualTicketGrants)}</td>
                  <td>{formatNumber(row.score)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}

function MetricCard({
  label,
  value,
  suffix = "",
  decimals = 0
}: {
  label: string;
  value: number;
  suffix?: string;
  decimals?: number;
}) {
  const formattedValue = decimals ? value.toFixed(decimals) : formatNumber(value);
  return (
    <article className="metricCard">
      <span>{label}</span>
      <strong>
        {formattedValue}
        {suffix}
      </strong>
      <small className="flat">선택 기간 누적</small>
    </article>
  );
}
