# Renaiss Collector Console Dashboard

Next.js operator dashboard for the Renaiss Pack Bot prototype.

## What It Shows

- Active communities
- Active collectors
- Renaiss Credits issued and deducted
- Campaign Pack opens
- Fictional Slab Card drops
- Community ranking
- Campaign reports
- Renaiss OS Index public API reference widget

## Run Locally

```powershell
npm install
npm.cmd run dev
```

Open:

```text
http://localhost:3001
```

## Environment

Use placeholders only in committed files.

```text
RENAISS_DATABASE_URL=postgresql://user:password@host:5432/dbname
RENAISS_DASHBOARD_PASSWORD=change-this-password
RENAISS_DASHBOARD_SESSION_SECRET=change-this-random-secret
```

`RENAISS_DATABASE_URL` is optional. Without it, the dashboard serves built-in Renaiss demo data and does not read the parent `.env`.

Never commit real database URLs, Supabase credentials, bot tokens, API keys, logs, or private chat data.

## Renaiss Index Attribution

The overview page fetches public market reference data from:

```text
https://api.renaissos.com/v1/cards/featured?limit=3
```

Displayed attribution:

```text
Source: Renaiss OS Index
```

Index data is beta and may be incomplete, delayed, unavailable, or changed. The widget is separate from this prototype's fictional card drops.

## Verification

```powershell
npm.cmd run typecheck
npm.cmd run build
```
