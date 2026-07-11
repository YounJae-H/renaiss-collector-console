# Renaiss Guide Mini App Deployment Design

Date: 2026-07-12

## Decision

Deploy the existing public `/guide` experience as a read-only Telegram Mini App.
The first release provides collector and operator documentation, the fictional
Slab Card gallery, and Telegram-aware presentation. It does not read or trust
Telegram user identity, access private collector data, open packs, or change
community settings.

This is intentionally the smallest deployment that gives Renaiss Pack Bot a
useful Mini App surface without introducing a second authentication or
transaction path after the hackathon submission.

## Goals

- Publish the bilingual guide at a stable HTTPS URL.
- Open that URL from the Renaiss Pack Bot menu button.
- Preserve direct browser access for judges and community members.
- Keep `/guide` public while the analytics dashboard remains protected.
- Render all five canonical fictional Slab Card images in the hosted build.
- Adapt cleanly to Telegram's WebView viewport and color environment.
- Keep secrets, Telegram identity, database access, and write operations out of
  the public guide bundle.

## Non-Goals

- Telegram `initData` authentication or user-profile display.
- Personal Credit, collection, ranking, or wallet queries from the web UI.
- Campaign Pack opening from the web UI.
- Operator probability, card, stock, or eligibility changes from the web UI.
- NFT minting, wallet signing, custody, transfers, or marketplace actions.
- Replacing the existing Telegram command and DM settings workflows.
- Publishing the password-protected analytics dashboard as a public surface.

## Architecture

```text
GitHub repository
  -> Vercel project (Root Directory: dashboard)
    -> HTTPS /guide
      -> Browser visitors
      -> Telegram Mini App WebView

Telegram Mini App WebView
  -> Telegram WebApp SDK
  -> ready() and expand()
  -> theme and viewport presentation only
  -> no initData trust and no authenticated API calls

Protected dashboard routes
  -> existing proxy and session-cookie authentication
  -> unchanged by the public Mini App release
```

The deployment uses the existing Next.js application rather than creating a
second frontend. The guide remains isolated from database and dashboard data
modules. The exact Mini App URL is the deployed origin followed by `/guide`.

## Hosted Card Assets

The current guide card route reads from `../assets/cards` at runtime. That path
is outside the Vercel project root when `dashboard` is configured as the Root
Directory and is therefore not a reliable hosted asset source.

For deployment, copy the five canonical v3 PNG files into:

```text
dashboard/public/cards/
```

The guide gallery will build direct `/cards/` URLs from each allowed filename. A source test
will verify that the public copies and the root canonical files have matching
filenames and file hashes. This keeps the Telegram bot assets and hosted guide
assets visually identical while avoiding runtime filesystem reads.

The old dynamic `/guide/cards/[filename]` route and its filesystem response
helper will be removed after all guide references and tests use the static
paths.

## Telegram Integration

The guide route loads Telegram's official WebApp JavaScript SDK only for the
Mini App-compatible frontend. A small browser adapter owns all access to
`window.Telegram.WebApp`.

When the SDK is available, the adapter will:

1. call `ready()` after the guide can render;
2. call `expand()` to use the available WebView height;
3. report the Telegram color scheme and viewport environment to the guide;
4. keep all calls optional so ordinary browsers work without the SDK.

The guide will use Telegram theme variables when present and its existing dark
palette as the browser fallback. It will respect safe-area insets and avoid
fixed controls that conflict with Telegram's native chrome.

The adapter must not read, parse, log, persist, or send `initData` or
`initDataUnsafe`. If a later phase needs Telegram identity, it will add a
separate server-validated authentication design before exposing any personal or
operator data.

## Route And Authentication Boundaries

- `/guide` and static `/cards/*` assets are public.
- `/`, `/chats/*`, `/compare`, `/long-term`, and `/seasons` remain protected by
  the existing dashboard authentication proxy.
- `/login`, `/api/login`, and `/api/logout` retain their current behavior.
- The Mini App menu button points to `/guide`, never to the dashboard root.
- The public guide must not import database, KPI, authentication-secret, or
  operator-session modules.

No Vercel database variable is needed for the guide. Dashboard password and
session-secret variables are optional for the deployment; if the hosted
analytics dashboard is enabled, they must be configured only in Vercel's secret
environment settings.

## Vercel Deployment

Production deployment:

```text
https://renaiss-collector-console.vercel.app/guide
```

Create one Vercel project from the public GitHub repository with:

| Setting | Value |
| --- | --- |
| Repository | `YounJae-H/renaiss-collector-console` |
| Framework | Next.js |
| Root Directory | `dashboard` |
| Production Branch | `main` |
| Build Command | default Next.js build |
| Output Directory | default |

The deployment passed without a database URL. The production `/guide` URL was
verified directly in an ordinary browser before connecting it to Telegram.

Preview deployments are for browser QA only. BotFather must receive the stable
production URL so the menu button does not change on every commit.

## BotFather Configuration

Configure the existing Renaiss Pack Bot manually in BotFather:

1. open the bot's menu-button settings;
2. set the button text to `Collector Guide`;
3. paste `https://renaiss-collector-console.vercel.app/guide`;
4. save the setting and reopen the bot DM;
5. confirm the menu button opens the guide inside Telegram.

This phase uses a menu-button Mini App. Registering a Main Mini App with store
previews, profile media, or additional launch parameters is deferred.

No bot token is required in Vercel and no token will be pasted into deployment
commands, source files, documentation, or browser forms.

## User Experience

- Direct browser visits keep the current English-first `EN | KO` behavior.
- The Collector and Operator tabs remain shareable through the existing query
  parameter.
- Telegram opening expands the guide and uses Telegram-compatible theme and
  safe-area values.
- The UI does not claim that a visitor is authenticated.
- Existing commands remain copyable and the card gallery remains fully visible.
- Failure to load the Telegram SDK does not block the guide.

## Error Handling

- If the Telegram SDK is unavailable, render the normal browser guide.
- If a Telegram method is missing on an older client, skip that method without
  failing the page.
- If an image is missing, the build or source test fails before deployment.
- If Vercel deployment fails, do not change the BotFather menu URL.
- If production QA fails after connection, restore the previous menu-button
  behavior in BotFather and keep the browser guide URL available for diagnosis.

## Verification

Automated checks:

```powershell
cd dashboard
npm.cmd run test:guide
npm.cmd run typecheck
npm.cmd run build
```

The tests will cover:

- public guide and private dashboard route boundaries;
- canonical card filename and hash parity;
- static `/cards/*` references;
- browser-safe Telegram adapter behavior;
- `ready()` and `expand()` calls when a WebApp object exists;
- no access to `initData`, database modules, or secret environment values;
- direct browser fallback when Telegram is absent.

Manual browser QA:

- desktop and 375 px mobile layouts;
- English and Korean content;
- Collector and Operator tab links;
- all five card images loaded;
- no horizontal overflow;
- deployed `/guide` returns HTTPS 200.

Manual Telegram QA:

- menu button is visible in the bot DM;
- guide opens inside Telegram on mobile and desktop;
- initial viewport expands without hiding content;
- both language options and both tabs work;
- external browser access still works;
- no personal or community data appears.

## Rollout Order

1. Implement static card hosting and Telegram adapter tests.
2. Update the guide to initialize the WebApp environment.
3. Run the full guide test, typecheck, and production build suite.
4. Verify the local guide in desktop and mobile viewports.
5. Commit and push the reviewed implementation.
6. Import the GitHub repository into Vercel and deploy `dashboard`. Complete.
7. Verify the production URL in an ordinary browser. Complete.
8. Configure the bot menu button with the production `/guide` URL. Complete.
9. Verify Telegram mobile and desktop behavior.
10. Update README and operator documentation with the production Mini App URL. Complete.

## Future Phase

A later collector Mini App may show authenticated Credits and collections.
That phase requires server-side Telegram `initData` validation, replay-age
checks, Telegram-user-to-database authorization, read-only APIs, rate limits,
and privacy documentation. Pack opening and operator mutations require an
additional transactional and permission design and are not implied by this
deployment.
