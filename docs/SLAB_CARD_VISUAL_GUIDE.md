# Renaiss Slab Card Visual Guide

## Approved Direction

Use the B2 Collector Close-up v3 direction for the five fictional Renaiss Slab
Cards. Keep the complete portrait acrylic slab visible and make the central
artifact the primary visual. The v3 treatment should reduce unused gallery margin
while preserving every slab edge and corner.

Do not add text inside the generated images. Telegram captions remain the source
of truth for card name, rarity, grade, and fictional off-chain collector record
details.

## Rarity Hierarchy

Each tier must be visibly distinct at Telegram message size. The outer border is
the primary rarity key: increase border material response, light intensity, and
controlled particle density as the tier rises; color alone is not enough.

| Rarity | Visual treatment | Card |
| --- | --- | --- |
| Common | Clean silver outer keyline, acrylic slab, minimal ambient glow | `Genesis Signal #001` |
| Rare | Cyan outer keyline, restrained halo, precise corner glints | `Vault Prism #007` |
| Epic | Violet/prism outer keyline, visible spectral reflections, sparse prism glints | `Collector Flame #014` |
| Legendary | Gold outer keyline, bright corner accents, richer controlled reflections | `Archive Key #021` |
| Black Label | Obsidian outer frame, gold inner edge, white-gold crown halo, strongest premium reflections and particles | `Origin Slab #099` |

Rarity effects stay outside the central art window. Black Label may be dramatic,
but it must not obscure the slab or artifact.

## Versioned Assets

The canonical v3 assets used by Telegram and the public web Card Gallery are:

| Card | Asset |
| --- | --- |
| Genesis Signal #001 | `assets/cards/genesis_signal_001_v3.png` |
| Vault Prism #007 | `assets/cards/vault_prism_007_v3.png` |
| Collector Flame #014 | `assets/cards/collector_flame_014_v3.png` |
| Archive Key #021 | `assets/cards/archive_key_021_v3.png` |
| Origin Slab #099 | `assets/cards/origin_slab_099_v3.png` |

The v1 and v2 images remain source references. Keep the five-card family
consistent in camera angle, slab dimensions, background, and rendering style.
The Python `CARD_CATALOG`, Telegram pack reveal, Telegram Grouped Album
Collection, and guide Card Gallery must resolve these exact v3 filenames.

## Telegram Presentation

- A newly opened card keeps the existing tap-to-reveal spoiler.
- Personal Collection previews are unspoiled.
- Captions carry the card name, rarity, grade, owned quantity, latest
  acquisition time, and fictional off-chain record wording as applicable.
- Missing artwork or media delivery failure must fall back to useful English
  text without exposing credentials or private chat data.

## Web And Mini App Boundary

The public guide at `http://127.0.0.1:3001/guide` is public and does not require
the password used by the analytics dashboard. It is browser-ready UI for a
future Telegram Mini App, not a Telegram SDK integration: no SDK loading and no
init-data validation are included. Card records are fictional and off-chain;
wallet display is non-custodial and there is no minting, signing, custody,
transfer, or marketplace listing.

## IP And Scope Safety

All cards are fictional Renaiss campaign cards. Do not use real trading-card
characters, layouts, grading marks, logos, marketplace assets, or watermarks.
The MVP does not imply physical custody, verified grading, marketplace
ownership, on-chain minting, wallet signing, transfers, or transactions.
