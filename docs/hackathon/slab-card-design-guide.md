# Renaiss Slab Card Design Guide

## Design Position

Renaiss Slab Cards are fictional campaign cards displayed inside a premium digital slab. The goal is not to imitate Pokemon, One Piece, PSA, BGS, or any real card brand. The goal is to create a Renaiss-native collector object that feels valuable, graded, and ready for a Web3 collector dashboard.

## Core Visual Idea

Each card should look like a collectible artifact sealed in a transparent acrylic case.

Key visual cues:

- Dark gallery background
- Transparent slab case
- Sharp glass edges
- Small light flares on the corners
- Metallic label area
- Rarity color glow
- Renaiss-style vault or record label
- Clean collector metadata

## Card Anatomy

### Top Label

The top label should look like our own grading label, not a real grading company label.

Example fields:

- RENAISS GRADE 10
- CAMPAIGN CARD
- GENESIS SERIES
- DROP ID #0007

### Art Window

The center art should be fictional and abstract.

Good subjects:

- digital prism
- vault key
- archive fragment
- signal flare
- collector badge
- sealed relic
- luminous shard
- orbital token

Avoid:

- existing cartoon characters
- real trading card screenshots
- Pokemon-like creatures
- One Piece-like characters
- official grading logos
- card layouts that are too close to real TCG templates

### Bottom Label

The bottom should make it feel like a collector record.

Example fields:

- Vault Record
- Wallet Linked
- Campaign Drop
- Off-chain Demo Record

## Rarity System

| Rarity | Visual Treatment |
| --- | --- |
| Common | Silver edge, low glow |
| Rare | Blue edge, clean sparkle |
| Epic | Violet edge, stronger glass shine |
| Legendary | Gold edge, bright reflection |
| Black Label | Black slab label, gold accents, premium shine |

## Example Cards

### Genesis Signal #001

- Rarity: Common
- Theme: first participation proof
- Visual: small silver signal mark in a dark slab

### Vault Prism #007

- Rarity: Rare
- Theme: prism shard from a collector vault
- Visual: blue glass prism and light refraction

### Collector Flame #014

- Rarity: Epic
- Theme: active community streak
- Visual: violet flame inside a sealed capsule

### Archive Key #021

- Rarity: Legendary
- Theme: unlocks campaign archive
- Visual: gold key floating over a black archive plate

### Origin Slab #099

- Rarity: Black Label
- Theme: top campaign collector record
- Visual: black and gold slab with luminous Renaiss mark

## Bot Presentation

Telegram should show the card as a single image plus short result text.

The implemented single-pack reveal uses this sequence:

1. Collector selects one of nine sealed slots.
2. The bot releases the seal.
3. The bot scans the slab.
4. The bot resolves rarity.
5. The bot sends the matching card image behind Telegram's tap-to-reveal
   spoiler effect with a collector record caption.

Implemented original assets:

| Card | Asset |
| --- | --- |
| Origin Slab #099 | `assets/cards/origin_slab_099.png` |
| Archive Key #021 | `assets/cards/archive_key_021.png` |
| Collector Flame #014 | `assets/cards/collector_flame_014.png` |
| Vault Prism #007 | `assets/cards/vault_prism_007.png` |
| Genesis Signal #001 | `assets/cards/genesis_signal_001.png` |

Example:

```text
Campaign Pack opened.

Pulled: Vault Prism #007
Rarity: Rare
Grade: RENAISS 9
Campaign: Genesis Series
Wallet: 0x12ab...90ef

This is a fictional off-chain demo collector record.
```

## Dashboard Presentation

Dashboard cards should appear in a grid with compact metadata.

Show:

- card image
- card name
- rarity
- grade
- drop count
- latest collector
- wallet-linked count
- campaign name

## Legal and Safety Notes

The visual language can reference premium collectible display, but it must not copy protected IP or imply real custody.

Required wording in README or submission:

```text
All cards in this demo are fictional Renaiss campaign cards. The MVP does not use real trading card IP, does not represent physical card custody, and does not mint real NFTs.
```
