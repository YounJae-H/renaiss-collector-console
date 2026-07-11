# Hackathon Submission Pitch Draft

## Project Name

Renaiss Collector Console

## Track

Tool

## Public Links

- Repository: `https://github.com/YounJae-H/renaiss-collector-console`
- Telegram bot: `https://t.me/RenaissPackBot`
- Operator guide: `https://github.com/YounJae-H/renaiss-collector-console/blob/main/docs/COMMAND_REFERENCE.md#dm-settings-panel`
- Demo runbook: `https://github.com/YounJae-H/renaiss-collector-console/blob/main/docs/DEMO_RUNBOOK.md`

## Short Description

Renaiss Collector Console is a community operations tool for collector campaigns. It turns Telegram activity into Renaiss Credits, lets members open fictional Campaign Packs, records Renaiss Slab Card drops, and gives operators a dashboard for participation, pack opens, rarity distribution, rankings, and wallet-linked collector records.

## Problem

Collector communities often create valuable engagement in chats, events, and campaigns, but operators lack a simple way to connect that participation to collector-style rewards and measurable campaign outcomes.

## Solution

Renaiss Collector Console adds a collector loop on top of community activity:

1. Members participate in Telegram.
2. The bot tracks eligible activity and issues Renaiss Credits.
3. Members spend Credits to open Campaign Packs.
4. Packs drop fictional Renaiss Slab Cards.
5. Members view their collection and rank.
6. Telegram group administrators configure community-specific Credit, card,
   booster, cooldown, and eligibility rules from the bot DM.
7. Operators view campaign analytics in a dashboard.

## What It Demonstrates

- Bot-driven collector engagement
- Pack-opening flow for campaign participation
- Fictional slab card drops with rarity tiers
- Dashboard analytics for operator review
- Self-service, community-scoped DM settings for Telegram administrators
- BNB Chain wallet address display for collector records
- Renaiss OS Index public API reference widget for experimental market context
- A safe off-chain MVP that can later connect to minting or marketplace flows

## Demo Flow

Default no-token path:

1. Run `python demo_bot_flow.py`.
2. Review the transcript from `renaiss` menu to Credit grant, Campaign Pack
   opening, Renaiss Slab Card drop, Collection view, display-only wallet link,
   and dashboard handoff.
3. Open the dashboard and review activity, pack opens, drops, rarity
   distribution, top collectors, and wallet-linked collector records.
4. Review the Renaiss Index Reference widget for public market context.

Optional live Telegram path:

1. Open an isolated demo Telegram chat and send `renaiss`.
2. Check current Renaiss Credits.
3. Open a Campaign Pack.
4. Receive a Renaiss Slab Card result.
5. Check collection and ranking.
6. Open `renaiss settings` in DM, choose the community, and demonstrate Credit
   chance, card-tier chance, Pack Booster, cooldown, and minimum-length rules.

## Safety and Scope

This MVP uses fictional demo cards only.

- No real Pokemon, One Piece, or third-party IP card art
- No real card custody
- No claim of physical asset ownership
- No production secrets or private chat data
- No real on-chain minting in MVP
- Wallet address support is display-only
- Renaiss OS Index data is beta and may be incomplete, delayed, unavailable, or changed

## Renaiss Index Usage

The dashboard uses the public Renaiss OS Index API as a small market reference widget:

```text
https://api.renaissos.com/v1/cards/featured?limit=3
```

Displayed attribution:

```text
Source: Renaiss OS Index
```

This reference is separate from the fictional Slab Card drops created by the prototype.

## Why It Fits Renaiss

Renaiss is focused on the collector economy. This project takes the collector experience and turns it into an operational tool for communities: participation becomes Credits, Credits become pack opens, pack opens become collector records, and operators get clear analytics.

## Suggested Tagline

Community activity in. Collector records out.
