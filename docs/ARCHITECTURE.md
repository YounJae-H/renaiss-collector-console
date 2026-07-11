# Renaiss Architecture

## Overview

Renaiss Collector Console has two user-facing surfaces:

- Telegram bot: collector interaction and operator commands.
- Next.js dashboard: campaign analytics and judge-friendly demo view.

The MVP is off-chain. It records collector activity, Credits, pack opens, card
drops, and display-only wallet addresses without minting or moving assets.

## Main Components

### Python Bot

Key files:

- `bot.py`: command routing, pack opening, Credits, Pack Booster, rankings.
- `messages.py`: public Telegram copy.
- `database.py`: Postgres access and schema initialization.
- `config.py`: environment configuration.
- `live_bot_preflight.py`: secret-safe database and Telegram readiness check.
- `renaiss_domain.py`: product vocabulary, fictional card catalog, wallet
  validation, card-drop formatting.
- `configure_supabase.ps1`: hidden-input Supabase validation and configuration.
- `start_renaiss_bot.ps1`, `status_renaiss_bot.ps1`, and
  `stop_renaiss_bot.ps1`: workspace-bound runtime management.

The bot keeps some internal table and metric names from the copied codebase for
speed, but public copy must stay Renaiss-specific.

### Dashboard

Key files:

- `dashboard/app/page.tsx`: overview page data assembly.
- `dashboard/lib/kpi.ts`: dashboard data queries and demo-data fallback.
- `dashboard/lib/db.ts`: database URL resolution and Postgres pool.
- `dashboard/lib/demo-data.ts`: built-in Renaiss demo data.
- `dashboard/lib/renaiss-index.ts`: Renaiss OS Index reference fetcher.
- `dashboard/components/*Dashboard.tsx`: visible analytics screens.

The dashboard runs on port `3001`. Port `3000` should not be used as proof that
this prototype is running.

## Data Flow

1. A collector sends community messages or bot commands in Telegram.
2. The bot records eligible activity.
3. Activity can award Renaiss Credits.
4. Credits are spent to open a Campaign Pack.
5. A fictional Renaiss Slab Card drop is recorded.
6. Dashboard pages summarize activity, Credits, pack opens, drops, rankings,
   and campaign reports.

## Dashboard Data Modes

### Demo Mode

Default mode. Used when `RENAISS_DATABASE_URL` is absent or still contains the
example placeholder.

Demo mode reads from `dashboard/lib/demo-data.ts` and is safe for hackathon
judging without any private database.

### Live Database Mode

Used only when `RENAISS_DATABASE_URL` is set to a real Postgres connection
string in `dashboard/.env.local` or process env.

Live mode uses a dedicated Renaiss Supabase project, not a production or
private community database. Persistent local processes use the Supabase
Session pooler on port `5432`.

The Supabase configuration script writes the same verified connection to the
bot's ignored `.env` and the dashboard's ignored `.env.local`, while preserving
the existing dashboard login and session settings.

## Environment Variables

Bot:

```text
RENAISS_BOT_TOKEN
RENAISS_BOT_NAME
RENAISS_DATABASE_URL
```

Dashboard:

```text
RENAISS_DATABASE_URL
RENAISS_DASHBOARD_PASSWORD
RENAISS_DASHBOARD_SESSION_SECRET
```

Never commit real values.

## Safety Boundaries

- The MVP does not mint NFTs.
- The MVP does not sign wallet messages.
- The MVP does not transfer tokens.
- The MVP does not claim physical card custody.
- The MVP does not use real trading-card images or protected card layouts.
- Renaiss OS Index data is reference context only, not the source of fictional
  demo card drops.
