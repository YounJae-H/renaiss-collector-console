# Renaiss Submission Checklist

## Required Files

- `README.md` explains the project, setup, demo flow, limitations, and safety.
- `docs/NEXT_THREAD_HANDOFF.md` lets a new thread continue work safely.
- `docs/DEMO_RUNBOOK.md` gives the judge demo path.
- `docs/hackathon/submission-pitch.md` contains short submission copy.
- `docs/hackathon/slab-card-design-guide.md` explains fictional card design.

## Public Submission Links

- Repository: `https://github.com/YounJae-H/renaiss-collector-console`
- Telegram bot: `https://t.me/RenaissPackBot`
- Operator guide: `https://github.com/YounJae-H/renaiss-collector-console/blob/main/docs/COMMAND_REFERENCE.md#dm-settings-panel`
- Demo runbook: `https://github.com/YounJae-H/renaiss-collector-console/blob/main/docs/DEMO_RUNBOOK.md`

The interactive web guide currently runs locally. Do not submit a localhost URL
as a public deployment URL.

## Safety Review

- No real `.env` values are committed.
- No tokens, database URLs, or dashboard secrets are printed in docs.
- No private community logs or chat data are included.
- No real trading-card IP is used.
- No physical custody, minting, wallet signing, or transaction claim is made.
- Wallet support is described as display-only.
- Renaiss OS Index is attributed and described as reference data.

## Runtime Review

No-token offline bot flow:

```powershell
python demo_bot_flow.py
```

Expected transcript markers:

- Renaiss Collector Console
- Renaiss Pack Bot
- Renaiss Credits
- Campaign Pack
- Renaiss Slab Card
- Collection
- display-only wallet
- `http://127.0.0.1:3001/`

Dashboard:

```powershell
.\start_dashboard.ps1
```

Expected:

```text
http://127.0.0.1:3001/
```

Operator authentication:

Configure `RENAISS_DASHBOARD_PASSWORD` in ignored local environment storage.
Never commit or share the configured value.

Expected visible markers:

- Renaiss Collector Console
- Renaiss Launch Room
- Campaign Pack

Optional live Telegram path:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\configure_supabase.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start_renaiss_bot.ps1
```

Expected safe preflight markers:

- `database=ok`
- `telegram=ok`
- `preflight=ok`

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
npm.cmd run typecheck
npm.cmd run build
```

Guide tests:

```powershell
cd dashboard
npm.cmd run test:guide
```

String scan:

```powershell
rg -n "forbidden-brand-or-secret-string" README.md docs bot.py messages.py config.py dashboard
```

Use a more specific scan before submission based on the exact sensitive values
that must never appear.

## Submission Copy

Short description:

```text
Renaiss Collector Console is a community operations tool for collector
campaigns. It turns Telegram activity into Renaiss Credits, lets members open
fictional Campaign Packs, records Renaiss Slab Card drops, and gives operators
a dashboard for participation, pack opens, rarity distribution, rankings, and
wallet-linked collector records.
```

Tagline:

```text
Community activity in. Collector records out.
```

Before submitting the Google form, confirm any required personal, team, BNB
Chain wallet, demo-video, and public-deployment fields directly in the signed-in
form. Do not infer or publish those values from local configuration.
