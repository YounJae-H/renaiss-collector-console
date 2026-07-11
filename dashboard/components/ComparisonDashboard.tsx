"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { startTransition } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";

import type { ChatOption, ComparisonReport } from "@/lib/kpi";
import { downloadCsv, safeFilenamePart } from "@/lib/csv";
import { formatDateLabel, formatNumber, formatPercent } from "@/lib/format";

type Props = {
  chatOptions: ChatOption[];
  selectedChatId: string;
  report: ComparisonReport;
};

const windowOptions = [
  { value: "7", label: "7일" },
  { value: "14", label: "14일" },
  { value: "30", label: "30일" }
];

const tooltipStyle = {
  background: "rgba(54, 35, 20, 0.92)",
  border: "1px solid rgba(255, 229, 185, 0.18)",
  borderRadius: 16,
  color: "#fff5df"
};

export function ComparisonDashboard({
  chatOptions,
  selectedChatId,
  report
}: Props) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const csvScope = safeFilenamePart(report.title);

  function updateFilter(key: "chat" | "date" | "window", value: string) {
    const params = new URLSearchParams(searchParams.toString());
    if ((key === "chat" && value === "all") || (key === "window" && value === "7")) {
      params.delete(key);
    } else {
      params.set(key, value);
    }
    startTransition(() => {
      const queryString = params.toString();
      router.push(queryString ? `${pathname}?${queryString}` : pathname);
    });
  }

  function exportComparisonCsv() {
    const rows = report.daily.map((row) => ({
      scope: report.title,
      baselineDate: report.baselineDate,
      days: report.days,
      beforePeriod: `${report.before.startDate}~${report.before.endDate}`,
      afterPeriod: `${report.after.startDate}~${report.after.endDate}`,
      dayIndex: row.dayIndex + 1,
      beforeDate: row.beforeDate,
      afterDate: row.afterDate,
      beforeMessages: row.beforeMessages,
      afterMessages: row.afterMessages,
      beforeActiveUsers: row.beforeActiveUsers,
      afterActiveUsers: row.afterActiveUsers,
      beforeDrawSuccess: row.beforeDrawSuccess,
      afterDrawSuccess: row.afterDrawSuccess,
      beforeTicketRewards: row.beforeTicketRewards,
      afterTicketRewards: row.afterTicketRewards
    }));

    downloadCsv(
      `renaiss-compare-${csvScope}-${report.baselineDate}-${report.days}d.csv`,
      rows,
      [
        { header: "범위", value: "scope" },
        { header: "기준일", value: "baselineDate" },
        { header: "비교 기간", value: "days" },
        { header: "기준일 이전 기간", value: "beforePeriod" },
        { header: "기준일 이후 기간", value: "afterPeriod" },
        { header: "일차", value: "dayIndex" },
        { header: "이전 날짜", value: "beforeDate" },
        { header: "이후 날짜", value: "afterDate" },
        { header: "이전 유효 채팅", value: "beforeMessages" },
        { header: "이후 유효 채팅", value: "afterMessages" },
        { header: "기준일 이전 활성 유저", value: "beforeActiveUsers" },
        { header: "기준일 이후 활성 유저", value: "afterActiveUsers" },
        { header: "이전 뽑기 성공", value: "beforeDrawSuccess" },
        { header: "이후 뽑기 성공", value: "afterDrawSuccess" },
        { header: "이전 Credits 획득", value: "beforeTicketRewards" },
        { header: "이후 Credits 획득", value: "afterTicketRewards" }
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
      </div>

      <section className="hero panel compactHero">
        <div>
          <p className="eyebrow">전후 비교 리포트</p>
          <h1>기준일 전후로 활성화가 달라졌는지 봅니다.</h1>
          <p className="heroCopy">
            이벤트 시작일, 봇 도입일, Pack Booster 지급일 같은 기준일을 넣고 전후
            동일 기간의 유효 채팅과 참여 지표를 비교합니다.
          </p>
        </div>
        <div className="heroBadge">
          <span>비교 범위</span>
          <strong>{report.days}</strong>
          <small>일 단위</small>
        </div>
      </section>

      <section className="filterPanel panel">
        <div>
          <p className="eyebrow">필터</p>
          <h2>
            {report.title} · 기준일 {report.baselineDate}
          </h2>
        </div>
        <div className="filterControls">
          <button type="button" className="secondaryLink" onClick={exportComparisonCsv}>
            비교 CSV
          </button>
          <label>
            기준일
            <input
              type="date"
              value={report.baselineDate}
              onChange={(event) => updateFilter("date", event.target.value)}
            />
          </label>
          <label>
            기간
            <select
              value={String(report.days)}
              onChange={(event) => updateFilter("window", event.target.value)}
            >
              {windowOptions.map((option) => (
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

      <section className="comparisonCards">
        <ComparisonCard
          label="유효 채팅"
          before={report.before.messages}
          after={report.after.messages}
          growth={report.growth.messages}
        />
        <ComparisonCard
          label="활성 유저"
          before={report.before.activeUsers}
          after={report.after.activeUsers}
          growth={report.growth.activeUsers}
        />
        <ComparisonCard
          label="뽑기 성공"
          before={report.before.drawSuccess}
          after={report.after.drawSuccess}
          growth={report.growth.drawSuccess}
        />
        <ComparisonCard
          label="Credits 획득"
          before={report.before.ticketRewards}
          after={report.after.ticketRewards}
          growth={report.growth.ticketRewards}
        />
      </section>

      <section className="dashboardGrid">
        <article className="panel chartPanel wide">
          <div className="sectionHeader">
            <div>
              <p className="eyebrow">기준일 전후 일차 비교</p>
              <h2>유효 채팅</h2>
            </div>
            <span className="pill">
              {formatDate(report.before.startDate)} - {formatDate(report.after.endDate)}
            </span>
          </div>
          <div className="chartBox">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={report.daily}>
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
                <Bar dataKey="beforeMessages" name="기준일 이전" fill="#8b5a2b" radius={[8, 8, 0, 0]} />
                <Bar dataKey="afterMessages" name="기준일 이후" fill="#28756a" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </article>

        <article className="panel chartPanel">
          <div className="sectionHeader">
            <div>
              <p className="eyebrow">참여 반응</p>
              <h2>뽑기 성공</h2>
            </div>
          </div>
          <div className="chartBox small">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={report.daily}>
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
                <Bar dataKey="beforeDrawSuccess" name="기준일 이전" fill="#8b5a2b" radius={[8, 8, 0, 0]} />
                <Bar dataKey="afterDrawSuccess" name="기준일 이후" fill="#d8a23a" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </article>
      </section>

      <section className="panel">
        <div className="sectionHeader">
          <div>
            <p className="eyebrow">일별 원장</p>
            <h2>비교 상세</h2>
          </div>
          <span className="pill">
            기준일 이전 {report.days}일 vs 기준일 이후 {report.days}일
          </span>
        </div>
        <div className="tableWrap">
          <table>
            <thead>
              <tr>
                <th>일차</th>
                <th>이전 날짜</th>
                <th>이후 날짜</th>
                <th>이전 채팅</th>
                <th>이후 채팅</th>
                <th>이전 활성</th>
                <th>이후 활성</th>
                <th>이전 뽑기</th>
                <th>이후 뽑기</th>
              </tr>
            </thead>
            <tbody>
              {report.daily.map((row) => (
                <tr key={row.dayIndex}>
                  <td>{row.label}</td>
                  <td>{formatDateLabel(row.beforeDate)}</td>
                  <td>{formatDateLabel(row.afterDate)}</td>
                  <td>{formatNumber(row.beforeMessages)}</td>
                  <td>{formatNumber(row.afterMessages)}</td>
                  <td>{formatNumber(row.beforeActiveUsers)}</td>
                  <td>{formatNumber(row.afterActiveUsers)}</td>
                  <td>{formatNumber(row.beforeDrawSuccess)}</td>
                  <td>{formatNumber(row.afterDrawSuccess)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}

function ComparisonCard({
  label,
  before,
  after,
  growth
}: {
  label: string;
  before: number;
  after: number;
  growth: number;
}) {
  const direction = growth >= 0 ? "up" : "down";
  return (
    <article className="comparisonCard panel">
      <p className="eyebrow">{label}</p>
      <div className="comparisonValues">
        <span>
          이전
          <strong>{formatNumber(before)}</strong>
        </span>
        <span>
          이후
          <strong>{formatNumber(after)}</strong>
        </span>
      </div>
      <small className={direction}>{formatPercent(growth)}</small>
    </article>
  );
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat("ko-KR", {
    month: "numeric",
    day: "numeric"
  }).format(new Date(`${value}T00:00:00+09:00`));
}
