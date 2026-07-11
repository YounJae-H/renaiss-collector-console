# Renaiss Collector Console

Tool track prototype for **Renaiss Tech Hackathon S1: AI, Game & Tool Sprint**.

**[Open Telegram Bot](https://t.me/RenaissPackBot)** ·
**[Open Collector Guide](https://renaiss-collector-console.vercel.app/guide)** ·
**[Operator Guide](https://github.com/YounJae-H/renaiss-collector-console/blob/main/docs/COMMAND_REFERENCE.md#dm-settings-panel)** ·
**[Mini App Deployment](https://github.com/YounJae-H/renaiss-collector-console/blob/main/docs/MINI_APP_DEPLOYMENT.md)** ·
**[Demo Runbook](https://github.com/YounJae-H/renaiss-collector-console/blob/main/docs/DEMO_RUNBOOK.md)** ·
**[Architecture](https://github.com/YounJae-H/renaiss-collector-console/blob/main/docs/ARCHITECTURE.md)** ·
**[Submission Pitch](https://github.com/YounJae-H/renaiss-collector-console/blob/main/docs/hackathon/submission-pitch.md)**

> Community activity in. Collector records out.

Renaiss Collector Console turns Telegram community activity into a collector campaign operations loop:

1. Members participate in a Telegram community.
2. The bot issues **Renaiss Credits**.
3. Collectors spend Credits to open **Campaign Packs**.
4. Packs drop fictional **Renaiss Slab Cards**.
5. Operators review activity, drops, rankings, and campaign metrics in a dashboard.

## What This Builds

- **Renaiss Pack Bot**: Telegram interface for Credits, Campaign Pack openings, personal Collections, community drop history, rankings, and display-only BNB Chain wallet links.
- **Collector Console Dashboard**: Next.js operations dashboard for active collectors, Credits issued/deducted, pack opens, Slab Card drops, community rankings, campaign reports, and a Renaiss OS Index reference widget.
- **Fictional Slab Card System**: Original demo cards such as `Origin Slab #099`, `Archive Key #021`, and `Genesis Signal #001`.

## Documentation

Start with:

- `docs/NEXT_THREAD_HANDOFF.md`: current context for a new Codex thread or developer.
- `docs/DEMO_RUNBOOK.md`: judge demo sequence.
- `docs/SUBMISSION_CHECKLIST.md`: final submission checks.
- `docs/ARCHITECTURE.md`: bot, dashboard, data, and runtime boundaries.
- `docs/COMMAND_REFERENCE.md`: collector and operator commands.
- `docs/MINI_APP_DEPLOYMENT.md`: Vercel deployment and Telegram menu-button setup.
- `docs/SECURITY_AND_SCOPE.md`: secrets, wallet, database, and IP safety rules.

Full documentation index:

```text
docs/README.md
```

## Public Collector Guide

The deployed bilingual Collector and Operator guide is available at:

```text
https://renaiss-collector-console.vercel.app/guide
```

The judge-readable command reference is also available on GitHub:

```text
https://github.com/YounJae-H/renaiss-collector-console/blob/main/docs/COMMAND_REFERENCE.md#dm-settings-panel
```

For local development, the same guide runs at:

```text
http://127.0.0.1:3001/guide
```

The interactive guide requires no password. It defaults to English and its `EN | KO`
selection persists in the browser. The `Collector` tab covers the collector
flow and the `Operator` tab covers community settings and runtime commands.
The analytics dashboard at `http://127.0.0.1:3001/` remains password protected.
The Telegram bot is live at `https://t.me/RenaissPackBot`. The Vercel guide is
the stable public documentation and Telegram Mini App URL.

The guide loads Telegram's WebApp SDK only for presentation integration such
as `ready()`, `expand()`, theme, and viewport handling. It does not trust or
process Telegram `initData`, authenticate collectors, or access private bot or
database data. The cards are fictional, off-chain, display-only records: the
prototype does not mint, sign, take custody of, transfer, or list cards.

## Demo Commands

Collector commands:

```text
renaiss
renaiss help
renaiss credits
renaiss open pack
renaiss collection
renaiss boosters
renaiss rank
renaiss rank all
renaiss drops
renaiss cards
renaiss wallet 0x1234567890abcdef1234567890abcdef12345678
```

Operator commands:

```text
reply + renaiss credits 5 grant
reply + renaiss credits 5 deduct
renaiss credit chance 5
renaiss card chances 5 10 20 25 40
renaiss card 1 chance 0.5
renaiss pack booster chance 5
renaiss pack booster duration 7 days
renaiss cooldown 30
renaiss minimum length 3
renaiss status
renaiss settings
renaiss cards
```

Before using operator controls, a Telegram group administrator registers that
community once with `/allowchat`. The administrator can then send `renaiss
settings` in the group, open the bot DM, send `renaiss settings` again, and
select that community. This self-service path does not require a Renaiss
superadmin. Global community listing and operator delegation remain restricted
to the configured Renaiss superadmin.

Other hidden slash commands remain available for compatibility, but the demo
help surfaces the Renaiss commands above.

### DM probability settings

After choosing a community in DM:

- `renaiss credit chance 5` sets the chance that an eligible message awards a
  Credit.
- `renaiss card chances 5 10 20 25 40` sets all active card-tier chances in
  tier order.
- `Cards -> Tier -> Edit Chance` or `renaiss card 1 chance 0.5` changes one
  tier and automatically rebalances the remaining tiers.
- `renaiss pack booster chance 5` adds percentage points to Credit chance; it
  does not change card rarity.
- `renaiss cooldown 30` and `renaiss minimum length 3` define which messages
  reach the Credit probability check.

See the **[complete DM settings guide](https://github.com/YounJae-H/renaiss-collector-console/blob/main/docs/COMMAND_REFERENCE.md#dm-settings-panel)**
for ranges, stock controls, verification, and community switching.

For a single Campaign Pack, the collector selects one of nine sealed slots. The
bot then runs a three-stage reveal sequence and sends the original fictional
Slab Card artwork behind Telegram's tap-to-reveal spoiler effect. `renaiss
collection` is the collector's personal Grouped Album Collection: every owned
unique card appears once with its quantity. One image is sent as a single photo,
two through ten images as a media group, and more than ten images as chunks of
up to ten, with any one-item remainder sent as a single photo. `renaiss drops`
is community-wide card drop history, not the personal Collection.

## Current Telegram Product Rules

- A Telegram group administrator can add or remove their own community with
  `/allowchat` or `/blockchat` and can use that community's DM settings panel.
- `/listchats`, `/allowmanager`, `/blockmanager`, `/allowoperator`, and
  `/blockoperator` remain global or delegation controls reserved for the
  configured Renaiss superadmin.
- Public and operator Telegram menus, buttons, labels, and responses are being
  standardized to English. Localized parser aliases may remain only as hidden
  compatibility paths.
- Activity Credit chance is stored per community `chat_id`.
- Campaign Pack card rarity chances are also stored per community `chat_id`.
- The rarity hierarchy is Common (silver), Rare (cyan), Epic (violet/prism),
  Legendary (gold), and Black Label (obsidian plus gold). See
  `docs/SLAB_CARD_VISUAL_GUIDE.md` for the B2 Collector Close-up v3 asset guide.
- The Telegram Campaign Pack reveal, Telegram Grouped Album Collection, and
  web Card Gallery use the same canonical v3 files:
  `genesis_signal_001_v3.png`, `vault_prism_007_v3.png`,
  `collector_flame_014_v3.png`, `archive_key_021_v3.png`, and
  `origin_slab_099_v3.png`.

## No-token Offline Bot Demo

Use this path for judging when no safe Telegram token or isolated demo chat is available:

```powershell
$env:PYTHONPATH='.venv\Lib\site-packages'
python .\demo_bot_flow.py
```

The transcript shows the full collector loop: `renaiss` menu, operator Credit grant, Credit balance, Campaign Pack opening, fictional Renaiss Slab Card drop, Collection view, display-only BNB Chain wallet link, and the dashboard handoff.

## Dashboard

```powershell
cd dashboard
npm install
npm.cmd run dev
```

Open:

```text
http://127.0.0.1:3001/guide
```

Open `http://127.0.0.1:3001/` separately for the password-protected analytics
dashboard.

Configure operator dashboard authentication locally with
`RENAISS_DASHBOARD_PASSWORD` and `RENAISS_DASHBOARD_SESSION_SECRET` in ignored
environment storage. Never commit either value or include it in documentation.

Live database connection is optional. Configure `RENAISS_DATABASE_URL` only in
ignored local environment storage. If it is absent, the dashboard uses built-in
Renaiss demo data and never falls back to the parent `.env`.

Do not commit real `.env`, bot tokens, API keys, Supabase URLs, Postgres URLs, logs, or private chat data.

## Bot Setup

Create a separate bot with BotFather and put its token only in the ignored root
`.env` as `RENAISS_BOT_TOKEN`. Never paste the token into chat, docs, or logs.

Create a new Supabase project only for this submission. In the Supabase project
dashboard, open `Connect`, select the **Session pooler** connection, and use the
URL on port `5432`. Do not use the source bot's Supabase project or credentials.
The configuration script asks for the copied URL and database password through
separate hidden prompts and safely percent-encodes the password.

Configure the copied Session pooler URL through the hidden local prompt:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\configure_supabase.ps1
```

The script verifies the connection, initializes the Renaiss schema, and writes
the URL only to the ignored bot `.env` and dashboard `.env.local`. The URL is
not printed. Supabase connections use SSL.

Start, check, and stop the live bot with the Renaiss-only runtime scripts:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start_renaiss_bot.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\status_renaiss_bot.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\stop_renaiss_bot.ps1
```

The start script validates the dedicated database and Telegram token before it
creates a process. Runtime metadata includes the workspace and process start
time, so the stop script refuses to stop an unverified or reused PID.

For activity-based Credits in a Telegram group, disable privacy mode for this
demo bot in BotFather and add it only to an isolated hackathon test group.

## Renaiss OS Index Reference

The dashboard includes a small **Renaiss Index Reference** widget using the public Renaiss OS Index API:

```text
https://api.renaissos.com/v1/cards/featured?limit=3
```

Attribution:

```text
Source: Renaiss OS Index
```

The widget is only market context for judges. The prototype's fictional Slab Card drops are separate from real Renaiss marketplace cards.

Index data is beta and may be incomplete, delayed, unavailable, or changed. The app falls back safely if the public API cannot be reached.

## MVP Limitations

- No NFT minting.
- No wallet signing.
- No token transfer.
- No physical card custody.
- No real marketplace listing.
- BNB Chain wallet support is display-only.
- The default dashboard mode uses fictional local demo data, not the original community database.
- The hosted public guide uses Telegram presentation APIs only and does not
  provide identity or `initData` validation for authenticated collector data.

## IP Safety

All cards in this demo are fictional Renaiss campaign cards. The MVP does not use real trading card IP, does not represent physical card custody, and does not mint real NFTs.

Do not use Pokemon, One Piece, PSA, BGS, or other third-party card art, layouts, logos, or grading marks in this demo.

## Verification

Python:

```powershell
$env:PYTHONPATH='.venv\Lib\site-packages'
python -m unittest discover -s tests
python -m py_compile bot.py config.py database.py messages.py renaiss_domain.py demo_bot_flow.py live_bot_preflight.py
```

Dashboard:

```powershell
cd dashboard
npm.cmd run test:guide
npm.cmd run typecheck
npm.cmd run build
```
