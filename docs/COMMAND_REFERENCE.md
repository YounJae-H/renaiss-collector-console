# Renaiss Command Reference

## Collector Commands

```text
renaiss
```

Opens the main menu.

```text
renaiss help
```

Shows collector and operator help.

```text
renaiss credits
```

Shows the collector's Renaiss Credits balance in the current community.

```text
renaiss open pack
```

Opens the Campaign Pack board. Each pack open spends Credits and records a
fictional Renaiss Slab Card drop. After the collector selects a sealed slot,
the bot shows seal release, slab scan, and rarity resolution frames before
sending the matching original card image behind a tap-to-reveal spoiler.

```text
renaiss collection
```

Shows the requesting collector's full personal Grouped Album Collection. Each
owned unique card appears once with its quantity. One image is sent as a single
photo, two through ten as a media group, and larger collections as chunks of up
to ten; a one-item remainder is sent as a single photo.

```text
renaiss boosters
```

Shows the collector's active Pack Boosters. Boosters affect activity Credit
chance; they are not Slab Cards.

```text
renaiss rank
renaiss rank all
```

Shows campaign or all-time collector ranking.

```text
renaiss drops
renaiss drops campaign
renaiss drops weekly
renaiss drops monthly
```

Shows community-wide Slab Card drop history. Optional campaign, weekly, and
monthly filters apply to the community history and do not replace the personal
Collection.

```text
renaiss cards
```

Shows configured card drop tiers.

```text
renaiss wallet 0x1234567890abcdef1234567890abcdef12345678
```

Links a display-only BNB Chain wallet address to the collector record.

## Operator Commands

Use these in a controlled demo community.

```text
reply + renaiss credits 5 grant
```

Grants Credits to the collector whose message is being replied to.

```text
reply + renaiss credits 5 deduct
```

Deducts Credits from the collector whose message is being replied to.

```text
renaiss credit chance 5
```

Sets the activity Credit drop chance for the current community `chat_id`.

```text
renaiss card chances 5 10 20 25 40
renaiss card 1 chance 0.5
```

Sets the Campaign Pack card rarity distribution or one tier's chance for the
current community `chat_id`. The five values map to the configured card tiers.

```text
renaiss pack booster chance 5
renaiss pack booster duration 7 days
reply + renaiss pack booster grant
reply + renaiss campaign pack booster grant
```

Configures or grants Pack Boosters for the current community. Pack Boosters
temporarily increase activity Credit chance. Controls are also available from
the English `renaiss settings` panel. Localized aliases may remain registered
for compatibility, but they are not part of the public command reference.

```text
renaiss status
```

Shows runtime counters.

```text
renaiss settings
```

In a registered group, directs a Telegram group administrator to the bot DM.
In DM, shows only communities where the user is currently a Telegram
administrator or an explicitly delegated operator. Selecting a community opens
its settings panel.

## Community Registration And Permission Commands

```text
/allowchat
/blockchat
```

A Telegram group administrator can run these commands inside their own group
or supergroup to register or remove that community. This self-service action
does not require a Renaiss superadmin. Broadcast channels should use their
linked discussion group because the community workflow requires a group or
supergroup chat.

```text
/listchats
/allowmanager
/blockmanager
/allowoperator
/blockoperator
```

These are global listing or delegation controls and remain restricted to the
configured Renaiss superadmin. A normal Telegram group administrator does not
need them to register or manage their own community.

### DM Settings Panel

1. Run `/allowchat` in the community as a Telegram administrator.
2. Send `renaiss settings` in the community and open the bot's private chat.
3. Send `renaiss settings` in DM and choose a manageable community.
4. Use `Cards`, `Ranking`, `Winners`, `Collect Winners`, `Item Holders`, `Item
   Log`, tier controls, `Card Setup Guide`, `Operator Help`, or `Refresh
   Settings`.
5. Send `renaiss settings` in DM again to switch communities.

Every panel action is scoped to the selected community.

#### Probability And Eligibility Settings

| Setting | DM command or button path | Accepted value | Effect |
| --- | --- | --- | --- |
| Activity Credit chance | `renaiss credit chance 5` | Integer `0` to `100` | An eligible message has a 5% chance to award one Renaiss Credit. |
| All card-tier chances | `renaiss card chances 5 10 20 25 40` | Values in active tier order; use one per tier totaling 100% for a complete predictable distribution | Campaign Packs use the new rarity distribution. |
| One card-tier chance | `Cards -> Tier 1 -> Edit Chance` or `renaiss card 1 chance 0.5` | Decimal percentage `0.0` to `100.0` | The selected tier changes and the remaining tiers are rebalanced automatically. |
| Pack Booster bonus | `renaiss pack booster chance 5` | Integer `0` to `100` | Adds percentage points to Activity Credit chance only; it does not change card-tier chances. |
| Pack Booster duration | `renaiss pack booster duration 7 days` | `1 minute` to `365 days` | Sets the standard expiry duration for newly granted Pack Boosters. |
| Message cooldown | `renaiss cooldown 30` | `0` to `3600` seconds | Limits how frequently one collector's messages can qualify. |
| Minimum message length | `renaiss minimum length 3` | `1` to `100` characters | Shorter messages are rejected before the Credit chance is evaluated. |

#### Card Tier Editor

1. Press `Cards` in the DM panel.
2. Choose the target `Tier`.
3. Use `Edit Card Name`, `Edit Chance`, `Edit Total Stock`, `Add Stock`,
   `Remove Stock`, `Reset Stock`, or `Block Duplicate Wins`.
4. Follow the bot's DM prompt and send the requested value.
5. Press `Card List` or `Settings` to review the result.

`Edit Chance` automatically rebalances the other active tiers. Stock changes
affect only the selected community and tier. The current DM panel does not
upload or replace card artwork; the demo uses the repository's canonical
fictional Slab Card assets.

#### Verify And Switch Communities

- Press `Refresh Settings` to reload the latest settings summary.
- Send `renaiss cards` to review tier names, chances, and stock.
- Send `renaiss settings` in DM again to choose another community you
  administer.
- Check the community title before every change. DM commands always apply to
  the currently selected community.

## Hidden Slash Commands

Some legacy-compatible slash aliases remain registered. They should not be
presented as the primary demo surface. Use the Renaiss text commands above
during judging.
