# Renaiss Next Thread Handoff

## Project

Renaiss Collector Console is a Tool track prototype for Renaiss Tech Hackathon
S1. It turns Telegram community activity into Renaiss Credits, lets collectors
open Campaign Packs, records fictional Renaiss Slab Card drops, and shows
operator analytics in a dashboard.

## Current Workspace

Work only in the Renaiss Collector Console repository root. Keep unrelated
repositories and services outside the task boundary.

## Current Runtime

- Dashboard URL: `http://127.0.0.1:3001/`
- Production public guide: `https://renaiss-collector-console.vercel.app/guide`
  (no password)
- Local public guide: `http://127.0.0.1:3001/guide` (no password)
- Analytics dashboard: `http://127.0.0.1:3001/` (password protected)
- Operator dashboard authentication must be configured locally through
  `RENAISS_DASHBOARD_PASSWORD` and `RENAISS_DASHBOARD_SESSION_SECRET` in ignored
  environment storage. Never commit or document either value.
- Dashboard start script: `start_dashboard.ps1`
- Dashboard stop script: `stop_dashboard.ps1`
- Dashboard runs on port `3001`, not `3000`.
- Supabase setup script: `configure_supabase.ps1`
- Live bot start/status/stop scripts: `start_renaiss_bot.ps1`,
  `status_renaiss_bot.ps1`, `stop_renaiss_bot.ps1`
- Telegram bot: `@RenaissPackBot`
- The bot's default Telegram menu button is configured as the `Collector Guide`
  web app and points to the production public guide URL.
- Supabase is configured in ignored local env files.
- The Telegram bot and port `3001` dashboard were running at the last
  verification on 2026-07-11 KST.

The dashboard is designed to use built-in demo data when
`RENAISS_DATABASE_URL` is absent or set to the placeholder from the example env
file. It must not read a parent folder `.env`.

The current dashboard is in live Supabase mode. A fresh project has zero users,
rooms, and metrics until the Telegram demo flow creates records. Built-in
`Renaiss Launch Room` demo data should not appear in live mode.

## Important Safety Rules

- Do not print `.env` contents, tokens, database URLs, logs with secrets, or
private chat data.
- Public repository: `https://github.com/YounJae-H/renaiss-collector-console`.
- Do not push to any other remote unless the user explicitly asks.
- Do not use real trading-card IP, real grading marks, or real marketplace
assets in generated cards.
- Wallet support is display-only. No private keys, signatures, minting,
transfers, or transactions are part of the MVP.
- All card drops are fictional off-chain demo records.

## Product Language

Use these names consistently:

| Concept | Use |
| --- | --- |
| Product | Renaiss Collector Console |
| Bot | Renaiss Pack Bot |
| Points | Renaiss Credits |
| Pack | Campaign Pack |
| Card | Renaiss Slab Card |
| Collection | Collection |
| Season | Campaign |
| Booster item | Pack Booster |

Use only the Renaiss product names above in public UI and documentation.

## Implemented State

- `config.py` uses `RENAISS_BOT_TOKEN`, `RENAISS_DATABASE_URL`, and
  `RENAISS_BOT_NAME`, loads only the `.env` beside `config.py`, and normalizes
  a copied UTF-8 BOM before reading the first key.
- The example `BOT_SUPERADMIN_IDS=123456789` value in the example env is
  ignored so it cannot accidentally enable chat whitelist enforcement.
- Group text triggers bypass the unlisted-room guard when whitelist enforcement
  is disabled; this prevents `renaiss` from being silently consumed.
- `configure_supabase.ps1` accepts the Session pooler URL template and database
  password through separate hidden prompts, percent-encodes the password,
  validates the connection, and updates only ignored local env files.
- `live_bot_preflight.py` checks the dedicated database and Telegram identity
  without printing credentials.
- Runtime logs redact Telegram token shapes and PostgreSQL URLs.
- Renaiss runtime metadata binds the managed PID to this workspace and its
  process start time before any stop action is allowed.
- `dashboard/lib/db.ts` uses only `RENAISS_DATABASE_URL` and built-in demo data
  fallback.
- `dashboard/lib/demo-data.ts` provides judge-friendly demo metrics.
- `dashboard/lib/renaiss-index.ts` provides the Renaiss OS Index reference
  widget with safe fallback behavior.
- `demo_bot_flow.py` provides a no-token offline judge transcript for the
  bot-side collector loop.
- `renaiss_domain.py` owns product constants, fictional card catalog, rarity,
  grade, image mapping, wallet validation, and card-drop formatting.
- `messages.py` is Renaiss-specific and no longer keeps copied public copy.
- `assets/cards/` contains five original fictional Slab Card images plus the
  approved B2 Collector Close-up v3 assets. Single pack opening runs three
  message-edit reveal frames and sends the matching card image behind
  Telegram's tap-to-reveal spoiler. If media delivery fails, it falls back to
  text.
- The public `/guide` route is English by default, supports persistent `EN | KO`
  selection, and exposes `Collector` and `Operator` tabs. The operator view is
  shareable with `?tab=operator`.
- Guide collector coverage is `renaiss`, `renaiss credits`, `renaiss open pack`,
  `renaiss collection`, `renaiss drops`, `renaiss rank`, `renaiss boosters`,
  and the display-only wallet command. Guide operator coverage is the grant and
  deduct commands, credit/card chance commands, Pack Booster commands,
  `renaiss settings`, `renaiss status`, and `renaiss cards`.
- Telegram group administrators can self-register their own group or supergroup
  with `/allowchat`, use `renaiss settings` to move into DM, select a community
  they currently administer, and use the complete DM settings panel. This path
  does not require a Renaiss superadmin. `/listchats` and manager/operator
  delegation remain superadmin-only.
- The public Operator guide includes a bilingual `DM Settings Panel` section
  covering registration, community selection, every panel button, scope, and
  community switching.
- The guide Card Gallery, Telegram pack reveal, and Telegram Grouped Album
  Collection all use the same canonical files: `genesis_signal_001_v3.png`,
  `vault_prism_007_v3.png`, `collector_flame_014_v3.png`,
  `archive_key_021_v3.png`, and `origin_slab_099_v3.png`.
- The guide is deployed as a read-only Telegram Mini App. It loads Telegram's
  presentation SDK for `ready()`, `expand()`, theme, and viewport handling but
  does not trust or validate `initData`, authenticate collectors, or read
  private bot/database data. Cards are fictional off-chain records and wallet
  display is non-custodial: no minting, signing, custody, transfer, or listing.
- `renaiss collection` is the personal Grouped Album Collection. It aggregates
  every owned unique card with quantities, sends one image as a single photo,
  two through ten as a media group, and chunks larger results at ten with any
  one-item remainder sent as a single photo.
- `renaiss drops` is the separate community-wide card drop history path.
- Public and operator Telegram UI is English throughout. Localized parser
  aliases remain only as hidden compatibility paths.
- Activity Credit chance and Campaign Pack card rarity chances are each scoped
  to the current community `chat_id`.
- The rarity hierarchy is Common silver, Rare cyan, Epic violet/prism,
  Legendary gold, and Black Label obsidian plus gold. The five v3 assets are
  documented in `docs/SLAB_CARD_VISUAL_GUIDE.md`.
- `Pack Booster` replaces the old booster item key in the Renaiss copy.
- Legacy operation docs and source-project Windows task scripts were removed
  from this workspace.

## Verification Commands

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

Runtime marker check:

```powershell
.\start_dashboard.ps1
```

Then log in at `http://127.0.0.1:3001/` and confirm the page contains:

- `Renaiss Collector Console`
- `Campaign Pack`

Last verified live checks:

- `105` Python tests passed on 2026-07-11 KST. Run the commands above again
  after future code changes.
- `live_bot_preflight.py` returned `database=ok`, `telegram=ok`, and
  `preflight=ok` for `@RenaissPackBot`.
- `npm.cmd run check:renaiss` successfully queried aggregate-only data from the
  fresh Supabase schema without printing community titles or user records.
- Dashboard `typecheck` and production `build` passed; port `3001` returned the
  expected login redirect.
- Browser QA completed at all required viewports. At `1440x1000`, document
  width was `1425 <= 1440`; at `390x844`, document width was `375 <= 390`; at
  `360x800`, document and body width were `345 <= 360`. No page overflow was
  observed.
- All five canonical v3 images loaded at `1024x1536` across the required
  viewport checks. The desktop check had no overlap signal, and the `360x800`
  screenshot was visually clean.
- English loaded by default. Switching to Korean set the document language to
  `ko` and persisted after reload. Switching to Operator produced
  `/guide?tab=operator` with the correct operator commands.
- Source scan found zero copies of the real bot token or database URL.
- The managed Telegram process was restarted with the current code and remained
  running with no recent runtime error markers.
- The public Operator guide documents Telegram administrator self-registration,
  selected-community DM scope, Credit and card probabilities, Pack Booster
  settings, message eligibility, card stock controls, verification, and
  community switching.

## Suggested Next Work

1. Open `@RenaissPackBot` on Telegram mobile and desktop and verify the
   `Collector Guide` menu button opens the Mini App.
2. Verify `/start` or `renaiss` in DM, then add the bot only to an isolated demo
   group. Disable BotFather privacy mode only if
   ordinary community messages should count, and run the collector demo flow.
3. Refresh the dashboard and verify the new live room, collector, Credits, and
   drop records.
4. Capture screenshots or a short demo video for submission.
