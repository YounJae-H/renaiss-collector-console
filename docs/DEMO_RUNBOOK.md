# Renaiss Demo Runbook

## Goal

Show the collector economy loop in under five minutes:

```text
community activity -> Renaiss Credits -> Campaign Pack -> Renaiss Slab Card -> Collection -> dashboard analytics
```

## Before The Demo

1. Confirm no real secrets are shown on screen.
2. Start the local dashboard:

```powershell
.\start_dashboard.ps1
```

3. Open the public guide first. It does not require a password:

```text
http://127.0.0.1:3001/guide
```

4. Open the analytics dashboard separately:

```text
http://127.0.0.1:3001/
```

The analytics dashboard remains password protected. Do not document or display
any real password, token, database URL, log, chat data, or wallet data.

## Public Guide Demo Path

The public guide is English by default. Confirm the `Collector` and `Operator`
tabs are visible, then use the `EN | KO` control. Korean changes the guide copy
and persists after reload; switching back to English persists as well. The
Operator tab is shareable as:

```text
http://127.0.0.1:3001/guide?tab=operator
```

Collector command coverage:

```text
renaiss
renaiss credits
renaiss open pack
renaiss collection
renaiss drops
renaiss rank
renaiss boosters
renaiss wallet 0x1234567890abcdef1234567890abcdef12345678
```

Operator command coverage:

```text
renaiss credits 5 grant
renaiss credits 5 deduct
renaiss credit chance 5
renaiss card chances 5 10 20 25 40
renaiss card 1 chance 0.5
renaiss pack booster chance 5
renaiss pack booster duration 7 days
renaiss pack booster grant
renaiss campaign pack booster grant
renaiss settings
renaiss status
renaiss cards
```

The guide's Card Gallery uses the same canonical v3 files as Telegram pack
reveals and the Grouped Album Collection. The hierarchy is Common silver, Rare
cyan, Epic violet/prism, Legendary gold, and Black Label obsidian plus gold.
There is no hosted production URL claim.

The guide is a browser-ready future Mini App surface only. It does not load a
Telegram SDK or validate init data. Cards are fictional off-chain records and
the wallet display is non-custodial: no minting, signing, custody, transfer, or
marketplace listing is implemented.

## No-token Offline Bot Demo Path

Use this first if the judge does not have access to a safe Telegram demo token
or an isolated demo chat:

```powershell
$env:PYTHONPATH='.venv\Lib\site-packages'
python .\demo_bot_flow.py
```

Expected transcript markers:

- Renaiss Collector Console
- Renaiss Pack Bot
- Renaiss Credits
- Campaign Pack
- Renaiss Slab Card
- Collection
- display-only wallet
- `http://127.0.0.1:3001/guide`

This path proves the bot-side product loop without connecting to Telegram,
loading production data, or using external credentials.

## Dashboard Demo Path

1. Open the overview page.
2. Point out:
   - Active Collectors
   - Renaiss Credits issued and deducted
   - Campaign Pack opens
   - Renaiss Slab Card drops
   - Rarity or drop distribution
   - Top collectors and communities
3. Open the room detail page for `Renaiss Launch Room`.
4. Open campaign reports.
5. Open comparison or long-term analysis if time allows.
6. Mention that the Renaiss OS Index widget is public market context, while
   demo drops are fictional off-chain collector records.

## Telegram Bot Demo Path

Use a bot created only for this project and an isolated demo group. Before the
first live run:

1. In BotFather, disable privacy mode for the demo bot if community messages
   should count as activity.
2. Add the bot to the demo group. Grant only the group permissions needed for
   member lookup and message cleanup.
3. Create a Supabase project only for Renaiss. From `Connect`, copy the
   **Session pooler** URL on port `5432`. The script requests the URL and
   database password through separate hidden prompts and handles password
   encoding:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\configure_supabase.ps1
```

4. Start the bot:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start_renaiss_bot.ps1
```

5. In the demo group, a Telegram group administrator registers the community:

```text
/allowchat
```

No separate Renaiss superadmin approval is required for this community-scoped
registration. `/listchats` and delegation commands remain superadmin-only.

Then run the demo:

1. Send:

```text
renaiss
```

2. Check Credits:

```text
renaiss credits
```

3. Open a pack:

```text
renaiss open pack
```

Select one of the nine sealed slots. Confirm the bot shows the three reveal
frames and then sends the pulled Slab Card image with rarity, grade, and
off-chain record wording. Tap the spoiler-covered image to reveal the card.

4. Check collection:

```text
renaiss collection
```

Confirm the personal Collection summary reports every owned unique card once
with its quantity. Confirm the gallery uses one single photo for one image,
one media group for two through ten images, and chunks for larger collections;
any one-item remainder is a single photo.

5. Check community drop history:

```text
renaiss drops
```

Confirm this is the community-wide history path, separate from the personal
Collection.

6. Check ranking:

```text
renaiss rank
```

7. Link a display-only wallet:

```text
renaiss wallet 0x1234567890abcdef1234567890abcdef12345678
```

8. Open the operator panel as the Telegram group administrator:

```text
renaiss settings
```

Open the bot DM, send `renaiss settings` again, choose the demo community, and
show the `Cards`, rankings, winners, item history, tier controls, setup guide,
help, and refresh buttons. Every action is scoped to the selected community.

Demonstrate the difference between the probability controls:

```text
renaiss credit chance 5
renaiss card chances 5 10 20 25 40
renaiss card 1 chance 0.5
renaiss pack booster chance 5
renaiss pack booster duration 7 days
renaiss cooldown 30
renaiss minimum length 3
```

- Credit chance applies to eligible community messages.
- Card chances apply to Campaign Pack contents.
- Changing one card tier automatically rebalances the other tiers.
- Pack Booster chance adds to Credit chance, not card rarity.
- Cooldown and minimum length determine whether a message is eligible before
  the Credit chance is evaluated.

Then press `Cards`, choose a tier, and show `Edit Card Name`, `Edit Chance`,
stock controls, and duplicate-win control. The DM panel does not upload card
artwork; it uses the project's canonical fictional Slab Card assets.

After the demo, stop only the verified Renaiss process:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\stop_renaiss_bot.ps1
```

## Operator Demo Commands

Use these only in an isolated demo chat:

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

Credit chance and card rarity chances are scoped to the current community
`chat_id`. The visible operator settings surface is being standardized to
English; localized aliases are compatibility-only.

Normal Telegram group administrators can register and manage their own
community without a Renaiss superadmin. The superadmin is retained only for
global community listing and manager/operator delegation.

## Talk Track

Short version:

```text
Renaiss Collector Console is a Tool track prototype for collector communities.
It turns Telegram participation into Renaiss Credits, lets members open
Campaign Packs, records fictional Slab Card drops, groups each collector's
personal Collection with quantities, and gives operators a dashboard for
activity, pack opens, community drop distribution, rankings, and display-only
wallet-linked collector records.
```

## Scope To State Clearly

- Fictional cards only.
- Off-chain demo records only.
- Display-only BNB Chain wallet address.
- No real card custody.
- No minting or transactions in the MVP.
- No hosted production URL is claimed.
- Public repository: `https://github.com/YounJae-H/renaiss-collector-console`
- Live Telegram bot: `https://t.me/RenaissPackBot`
- No private production data in the default demo dashboard.
