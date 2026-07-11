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

import type {
  ChatLeaderboardRow,
  ChatOption,
  DailyPoint,
  OverviewData
} from "@/lib/kpi";
import type { RenaissIndexReference } from "@/lib/renaiss-index";
import { downloadCsv, safeFilenamePart } from "@/lib/csv";
import { formatDateLabel, formatNumber, formatPercent } from "@/lib/format";

type DashboardFilters = {
  days: number;
  selectedChatId: string;
  chatOptions: ChatOption[];
};

type Props = {
  overview: OverviewData;
  dailySeries: DailyPoint[];
  leaderboard: ChatLeaderboardRow[];
  filters: DashboardFilters;
  indexReference: RenaissIndexReference;
};

const periodOptions = [
  { value: "1", label: "Today" },
  { value: "7", label: "Last 7 days" },
  { value: "14", label: "Last 14 days" },
  { value: "30", label: "Last 30 days" },
  { value: "60", label: "Last 60 days" },
  { value: "90", label: "Last 90 days" }
];

const slabCards = [
  {
    name: "Genesis Signal #001",
    rarity: "Common",
    grade: "8.0",
    tone: "common",
    symbol: "GS",
    drops: 118
  },
  {
    name: "Vault Prism #007",
    rarity: "Rare",
    grade: "8.8",
    tone: "rare",
    symbol: "VP",
    drops: 42
  },
  {
    name: "Collector Flame #014",
    rarity: "Epic",
    grade: "9.4",
    tone: "epic",
    symbol: "CF",
    drops: 18
  },
  {
    name: "Archive Key #021",
    rarity: "Legendary",
    grade: "9.8",
    tone: "legendary",
    symbol: "AK",
    drops: 7
  },
  {
    name: "Origin Slab #099",
    rarity: "Black Label",
    grade: "10.0",
    tone: "blackLabel",
    symbol: "OS",
    drops: 1
  }
] as const;

const tooltipStyle = {
  background: "rgba(11, 16, 28, 0.94)",
  border: "1px solid rgba(148, 163, 184, 0.26)",
  borderRadius: 10,
  color: "#f8fafc"
};

export function OverviewDashboard({
  overview,
  dailySeries,
  leaderboard,
  filters,
  indexReference
}: Props) {
  const creditsIssued = overview.current.ticketRewards + overview.current.manualTicketGrants;
  const topCommunity = leaderboard[0];
  const selectedChat = filters.chatOptions.find(
    (chat) => chat.chatId === filters.selectedChatId
  );
  const isSingleChat = filters.selectedChatId !== "all";
  const periodLabel =
    periodOptions.find((option) => option.value === String(filters.days))?.label ||
    `Last ${filters.days} days`;
  const scopeLabel = selectedChat
    ? selectedChat.title
    : isSingleChat
      ? filters.selectedChatId
      : "All communities";
  const csvScope = safeFilenamePart(scopeLabel);

  function exportDailyCsv() {
    downloadCsv(
      `renaiss-daily-${csvScope}-${filters.days}d.csv`,
      dailySeries,
      [
        { header: "date", value: "date" },
        { header: "activity_points", value: "messages" },
        { header: "active_collectors", value: "activeUsers" },
        { header: "collector_days", value: "activeUserDays" },
        { header: "pack_requests", value: "draws" },
        { header: "slab_card_drops", value: "drawSuccess" },
        { header: "credits_auto_issued", value: "ticketRewards" },
        { header: "credits_manual_grants", value: "manualTicketGrants" },
        { header: "credits_manual_deducts", value: "manualTicketDeducts" },
        { header: "booster_grants", value: "itemGrants" },
        { header: "booster_revokes", value: "itemRevokes" },
        { header: "booster_expirations", value: "itemExpirations" }
      ]
    );
  }

  function exportLeaderboardCsv() {
    const rows = leaderboard.map((row, index) => ({
      rank: index + 1,
      chatId: row.chatId,
      title: row.title,
      activityPoints: row.messages,
      activeCollectors: row.activeUsers,
      collectorDays: row.activeUserDays,
      avgActivityPerCollector: row.avgMessagesPerUser.toFixed(1),
      slabCardDrops: row.drawSuccess,
      creditsIssued: row.ticketRewards + row.manualTicketGrants,
      creditsDeducted: row.manualTicketDeducts,
      score: row.score
    }));

    downloadCsv(
      `renaiss-leaderboard-${csvScope}-${filters.days}d.csv`,
      rows,
      [
        { header: "rank", value: "rank" },
        { header: "chat_id", value: "chatId" },
        { header: "community", value: "title" },
        { header: "activity_points", value: "activityPoints" },
        { header: "active_collectors", value: "activeCollectors" },
        { header: "collector_days", value: "collectorDays" },
        { header: "avg_activity_per_collector", value: "avgActivityPerCollector" },
        { header: "slab_card_drops", value: "slabCardDrops" },
        { header: "credits_issued", value: "creditsIssued" },
        { header: "credits_deducted", value: "creditsDeducted" },
        { header: "score", value: "score" }
      ]
    );
  }

  return (
    <main className="shell">
      <section className="hero panel">
        <div>
          <p className="eyebrow">Renaiss Collector Console</p>
          <h1>Campaign operations for collector communities.</h1>
          <p className="heroCopy">
            Track activity, issue Renaiss Credits, monitor Campaign Pack opens,
            review fictional Slab Card drops, and keep a display-only wallet record
            for each collector.
          </p>
        </div>
        <div className="heroBadge">
          <span>Scope</span>
          <strong>{isSingleChat ? "1" : formatNumber(overview.activeChats)}</strong>
          <small>{scopeLabel}</small>
        </div>
      </section>

      <FilterBar filters={filters} periodLabel={periodLabel} scopeLabel={scopeLabel} />

      <section className="metricGrid">
        <MetricCard
          label={`${periodLabel} Activity Points`}
          value={overview.current.messages}
          delta={overview.growth.messages}
          days={filters.days}
        />
        <MetricCard
          label={`${periodLabel} Active Collectors`}
          value={overview.current.activeUsers}
          delta={overview.growth.activeUsers}
          days={filters.days}
        />
        <MetricCard
          label={`${periodLabel} Collector Days`}
          value={overview.current.activeUserDays}
          delta={overview.growth.activeUserDays}
          days={filters.days}
        />
        <MetricCard
          label={`${periodLabel} Campaign Pack Opens`}
          value={overview.current.draws}
          delta={overview.growth.draws}
          days={filters.days}
        />
        <MetricCard
          label="Renaiss Credits Issued"
          value={creditsIssued}
          delta={overview.growth.ticketRewards}
          days={filters.days}
        />
        <MetricCard
          label="Manual Credit Deducts"
          value={overview.current.manualTicketDeducts}
          days={filters.days}
        />
        <MetricCard
          label={isSingleChat ? "Selected Collectors" : "Registered Collectors"}
          value={overview.registeredUsers}
        />
        <MetricCard label="Open Campaigns" value={overview.openSeasons} />
      </section>

      <section className="slabGallery">
        <div className="sectionHeader">
          <div>
            <p className="eyebrow">Campaign Cards</p>
            <h2>Renaiss Slab Card Preview</h2>
          </div>
          <span className="pill">Fictional off-chain demo records</span>
        </div>
        <div className="slabGrid">
          {slabCards.map((card) => (
            <SlabPreviewCard key={card.name} card={card} />
          ))}
        </div>
      </section>

      <section className="dashboardGrid">
        <article className="panel chartPanel wide">
          <div className="sectionHeader">
            <div>
              <p className="eyebrow">{periodLabel}</p>
              <h2>Collector Activity</h2>
            </div>
            <div className="sectionActions">
              <span className="pill">{scopeLabel}</span>
              <button type="button" className="reportLink" onClick={exportDailyCsv}>
                Export CSV
              </button>
            </div>
          </div>
          <div className="chartBox">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={dailySeries}>
                <defs>
                  <linearGradient id="activityGradient" x1="0" x2="0" y1="0" y2="1">
                    <stop offset="5%" stopColor="#22c55e" stopOpacity={0.36} />
                    <stop offset="95%" stopColor="#22c55e" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="rgba(100, 116, 139, 0.18)" vertical={false} />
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
                <Legend />
                <Area
                  type="monotone"
                  dataKey="messages"
                  name="Activity Points"
                  stroke="#22c55e"
                  strokeWidth={3}
                  fill="url(#activityGradient)"
                />
                <Area
                  type="monotone"
                  dataKey="activeUsers"
                  name="Active Collectors"
                  stroke="#38bdf8"
                  strokeWidth={3}
                  fill="rgba(56, 189, 248, 0.14)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </article>

        <article className="panel chartPanel">
          <div className="sectionHeader">
            <div>
              <p className="eyebrow">Collector Loop</p>
              <h2>Packs and Credits</h2>
            </div>
          </div>
          <div className="chartBox small">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dailySeries}>
                <CartesianGrid stroke="rgba(100, 116, 139, 0.18)" vertical={false} />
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
                <Bar dataKey="drawSuccess" name="Slab Card Drops" fill="#8b5cf6" radius={[8, 8, 0, 0]} />
                <Bar dataKey="ticketRewards" name="Credits Auto-issued" fill="#22c55e" radius={[8, 8, 0, 0]} />
                <Bar dataKey="manualTicketDeducts" name="Manual Credit Deducts" fill="#f97316" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </article>
      </section>

      <section className="dashboardGrid">
        <article className="panel chartPanel">
          <div className="sectionHeader">
            <div>
              <p className="eyebrow">Market Context</p>
              <h2>Renaiss Index Reference</h2>
            </div>
          </div>
          <div className="indexList">
            {indexReference.cards.map((card) => (
              <div key={`${card.title}-${card.subtitle}`} className="indexRow">
                <div>
                  <strong>{card.title}</strong>
                  <span>{card.subtitle}</span>
                </div>
                <em>{card.fmv ?? "reference only"}</em>
              </div>
            ))}
          </div>
          <p className="muted sourceLine">
            Source: Renaiss OS Index. Beta data may be incomplete, delayed, or unavailable.
          </p>
          {indexReference.error ? <p className="muted">{indexReference.error}</p> : null}
        </article>

        <article className="panel chartPanel">
          <div className="sectionHeader">
            <div>
              <p className="eyebrow">{periodLabel}</p>
              <h2>Top Communities</h2>
            </div>
            <button type="button" className="reportLink" onClick={exportLeaderboardCsv}>
              Export CSV
            </button>
          </div>
          <div className="tableWrap compactTable">
            <table>
              <thead>
                <tr>
                  <th>Rank</th>
                  <th>Community</th>
                  <th>Drops</th>
                  <th>Credits</th>
                  <th>Score</th>
                </tr>
              </thead>
              <tbody>
                {leaderboard.slice(0, 8).map((row, index) => (
                  <tr key={row.chatId}>
                    <td>{index + 1}</td>
                    <td>
                      <Link href={`/chats/${encodeURIComponent(row.chatId)}`} className="roomLink">
                        {row.title}
                      </Link>
                    </td>
                    <td>{formatNumber(row.drawSuccess)}</td>
                    <td>{formatNumber(row.ticketRewards + row.manualTicketGrants)}</td>
                    <td>{formatNumber(row.score)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {topCommunity ? <p className="muted">Current leader: {topCommunity.title}</p> : null}
        </article>
      </section>
    </main>
  );
}

function SlabPreviewCard({ card }: { card: (typeof slabCards)[number] }) {
  return (
    <article className={`slabPreview slabPreview-${card.tone}`}>
      <div className="slabFrame">
        <div className="slabLabel">
          <span>RENAISS GRADE</span>
          <strong>{card.grade}</strong>
        </div>
        <div className="slabArt">
          <span>{card.symbol}</span>
        </div>
        <div className="slabFooter">
          <strong>{card.name}</strong>
          <span>
            {card.rarity} / {formatNumber(card.drops)} drops
          </span>
        </div>
      </div>
    </article>
  );
}

function FilterBar({
  filters,
  periodLabel,
  scopeLabel
}: {
  filters: DashboardFilters;
  periodLabel: string;
  scopeLabel: string;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  function updateFilter(key: "period" | "chat", value: string) {
    const params = new URLSearchParams(searchParams.toString());
    if ((key === "period" && value === "7") || (key === "chat" && value === "all")) {
      params.delete(key);
    } else {
      params.set(key, value);
    }
    startTransition(() => {
      const queryString = params.toString();
      router.push(queryString ? `${pathname}?${queryString}` : pathname);
    });
  }

  return (
    <section className="filterPanel panel">
      <div>
        <p className="eyebrow">Filters</p>
        <h2>
          {periodLabel} / {scopeLabel}
        </h2>
      </div>
      <div className="filterControls">
        <Link href="/long-term" className="secondaryLink">
          Long-Term
        </Link>
        <Link
          href={
            filters.selectedChatId === "all"
              ? "/seasons"
              : `/seasons?chat=${encodeURIComponent(filters.selectedChatId)}`
          }
          className="secondaryLink"
        >
          Campaign Reports
        </Link>
        <Link
          href={
            filters.selectedChatId === "all"
              ? "/compare"
              : `/compare?chat=${encodeURIComponent(filters.selectedChatId)}`
          }
          className="secondaryLink"
        >
          Before/After
        </Link>
        <label>
          Period
          <select
            value={String(filters.days)}
            onChange={(event) => updateFilter("period", event.target.value)}
          >
            {periodOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Community
          <select
            value={filters.selectedChatId}
            onChange={(event) => updateFilter("chat", event.target.value)}
          >
            <option value="all">All communities</option>
            {filters.chatOptions.map((chat) => (
              <option key={chat.chatId} value={chat.chatId}>
                {chat.hasRecentMetrics ? "" : "[no recent data] "}
                {chat.title}
              </option>
            ))}
          </select>
        </label>
      </div>
    </section>
  );
}

function MetricCard({
  label,
  value,
  delta,
  days
}: {
  label: string;
  value: number;
  delta?: number;
  days?: number;
}) {
  const direction = delta === undefined ? "flat" : delta >= 0 ? "up" : "down";
  return (
    <article className="metricCard">
      <span>{label}</span>
      <strong>{formatNumber(value)}</strong>
      {delta !== undefined ? (
        <small className={direction}>
          {formatPercent(delta)} vs previous {days ?? 7} days
        </small>
      ) : (
        <small className="flat">Current scope</small>
      )}
    </article>
  );
}
