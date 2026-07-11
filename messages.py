from __future__ import annotations

from renaiss_domain import (
    CARD_NAME,
    COLLECTION_NAME,
    CREDIT_NAME,
    PACK_NAME,
    PROJECT_NAME,
    format_card_drop,
    format_collection_card,
    grade_for_tier,
    rarity_for_tier,
)

DRAW_TITLE = f"[{PROJECT_NAME}]"
BOARD_SIZE = 9
BOARD_COLUMNS = 3
BOARD_TOKEN = "[*]"
REVEALED_TOKEN = "[O]"


def render_board(selected_index: int | None = None) -> str:
    cells = [
        REVEALED_TOKEN if index == selected_index else BOARD_TOKEN
        for index in range(BOARD_SIZE)
    ]
    return "\n".join(
        " ".join(cells[start : start + BOARD_COLUMNS])
        for start in range(0, BOARD_SIZE, BOARD_COLUMNS)
    )


def format_stock_label(total: int | None, remaining: int | None) -> str:
    if total is None:
        return "unlimited"
    current = total if remaining is None else remaining
    return f"{current}/{total}"


def calculate_percentages(rows: list[dict]) -> dict[int, float]:
    weights = {
        int(row["prize_tier"]): max(0, int(row["prize_weight"]))
        for row in rows
    }
    total_weight = sum(weights.values())
    if total_weight <= 0:
        return {tier: 0.0 for tier in weights}
    return {
        tier: (weight / total_weight) * 100
        for tier, weight in weights.items()
    }


def format_percentage_pairs(pairs: list[tuple[int, int]]) -> str:
    return " / ".join(f"tier {tier}: {weight / 10:.1f}%" for tier, weight in pairs)


def build_start_message(bot_name: str) -> str:
    return (
        f"{DRAW_TITLE}\n\n"
        f"Welcome to {bot_name}.\n"
        f"Community activity earns {CREDIT_NAME}; Credits open {PACK_NAME}s; "
        f"packs drop fictional {CARD_NAME}s.\n\n"
        "Try:\n"
        "- renaiss\n"
        "- renaiss credits\n"
        "- renaiss open pack\n"
        "- renaiss collection\n"
        "- renaiss wallet 0x..."
    )


def build_help_message() -> str:
    return (
        f"{DRAW_TITLE}\n\n"
        "<b>Renaiss Collector Console</b>\n"
        f"- Community activity earns {CREDIT_NAME}.\n"
        f"- Collectors spend Credits to open a {PACK_NAME}.\n"
        f"- Packs drop fictional {CARD_NAME}s into an off-chain {COLLECTION_NAME}.\n"
        "- BNB Chain wallet linking is display-only.\n\n"
        "<b>Collector commands</b>\n"
        "- renaiss : open menu\n"
        "- renaiss credits : check your balance\n"
        "- renaiss open pack : open the pack board\n"
        "- renaiss collection : view your Slab Card drops\n"
        "- renaiss boosters : view active Pack Boosters\n"
        "- renaiss rank : current campaign ranking\n"
        "- renaiss drops : community drop history\n"
        "- renaiss wallet 0x... : link display-only wallet\n\n"
        "<b>Operator commands</b>\n"
        "- reply + renaiss credits 5 grant : grant Credits\n"
        "- reply + renaiss credits 5 deduct : deduct Credits\n"
        "- renaiss cards : view configured card drops\n"
        "- renaiss status : view runtime metrics\n\n"
        "<b>Demo limitation</b>\n"
        "- All cards are fictional Renaiss campaign cards. No real trading-card IP, physical custody, or NFT minting is included."
    )


def build_admin_help_message() -> str:
    return (
        f"{DRAW_TITLE}\n\n"
        "<b>Renaiss Operator Help</b>\n"
        "- Use `renaiss settings` to open the campaign control panel in DM.\n"
        "- Use `renaiss cards` to inspect configured card drops.\n"
        "- Reply to a collector with `renaiss credits 5 grant` to grant Credits.\n"
        "- Reply to a collector with `renaiss credits 5 deduct` to deduct Credits.\n"
        "- Use `renaiss status` to inspect runtime counters.\n"
        "- Use `renaiss Pack Booster...` commands for temporary Credit drop boosts.\n"
        "- Operator delegate access is still supported for demo communities.\n\n"
        "<b>Wallet scope</b>\n"
        "- `renaiss wallet 0x...` records a display-only BNB Chain address.\n"
        "- The MVP never requests private keys, signs messages, mints NFTs, or sends transactions."
    )


def build_ticket_message(name: str, count: int) -> str:
    return f"{name}'s balance in this community is {count} {CREDIT_NAME}."


def build_no_ticket_message() -> str:
    return f"You need more {CREDIT_NAME} to open a {PACK_NAME}."


def build_no_available_prize_message() -> str:
    return f"No {CARD_NAME} drops are currently available for this campaign."


def build_grant_message(actor_name: str, target_name: str, amount: int, total: int) -> str:
    return (
        f"{actor_name} granted {amount} {CREDIT_NAME} to {target_name}. "
        f"Current balance: {total}."
    )


def build_grant_usage_message() -> str:
    return "Usage: reply to a collector message with `renaiss credits 5 grant`."


def build_status_message(
    chat_title: str,
    runtime_metrics: dict,
    chat_totals: dict,
    global_totals: dict,
    active_chat_count: int,
) -> str:
    lines = [DRAW_TITLE, f"{chat_title} Operator Status", ""]
    lines.append(f"Bot started: {runtime_metrics.get('started_at', '-')}")
    lines.append(f"Active communities: {active_chat_count}")
    lines.append("")
    lines.append("Current runtime")
    lines.append(f"Messages counted: {runtime_metrics.get('messages_counted', 0)}")
    lines.append(f"Commands handled: {runtime_metrics.get('command_requests', 0)}")
    lines.append(f"Button clicks: {runtime_metrics.get('button_requests', 0)}")
    lines.append(f"Pack opens requested: {runtime_metrics.get('draw_requests', 0)}")
    lines.append(f"Pack opens completed: {runtime_metrics.get('draw_success', 0)}")
    lines.append(f"Permission denials: {runtime_metrics.get('admin_denied', 0)}")
    lines.append(f"Rate limited events: {runtime_metrics.get('rate_limited', 0)}")
    lines.append("")
    lines.append("This community total")
    lines.append(f"Messages counted: {chat_totals.get('messages_counted', 0)}")
    lines.append(f"Commands handled: {chat_totals.get('command_requests', 0)}")
    lines.append(f"Button clicks: {chat_totals.get('button_requests', 0)}")
    lines.append(f"Pack opens requested: {chat_totals.get('draw_requests', 0)}")
    lines.append(f"Pack opens completed: {chat_totals.get('draw_success', 0)}")
    lines.append("")
    lines.append("Global total")
    lines.append(f"Messages counted: {global_totals.get('messages_counted', 0)}")
    lines.append(f"Commands handled: {global_totals.get('command_requests', 0)}")
    lines.append(f"Button clicks: {global_totals.get('button_requests', 0)}")
    lines.append(f"Pack opens requested: {global_totals.get('draw_requests', 0)}")
    lines.append(f"Pack opens completed: {global_totals.get('draw_success', 0)}")
    return "\n".join(lines)


def build_inventory_message(name: str, credit_count: int, items: list[dict]) -> str:
    lines = [DRAW_TITLE, f"{name}'s Pack Boosters", ""]
    lines.append(f"Current balance: {credit_count} {CREDIT_NAME}")
    lines.append("")
    if not items:
        lines.append("No active Pack Boosters are applied.")
        lines.append(f"Use `renaiss drops` to review {CARD_NAME} history.")
        return "\n".join(lines)
    lines.append("Active Pack Boosters")
    lines.append("")
    for item in items:
        bullet = f"- {item['display_name']}"
        if item.get("item_type_text"):
            bullet += f" ({item['item_type_text']})"
        lines.append(bullet)
    return "\n".join(lines)


def build_item_detail_message(owner_name: str, item: dict) -> str:
    lines = [DRAW_TITLE, f"{owner_name}'s Pack Booster", ""]
    lines.append(item["display_name"])
    if item.get("item_type_text"):
        lines.append(f"Type: {item['item_type_text']}")
    lines.append(f"Effect: {item['effect_text']}")
    lines.append(f"Expires: {item['expires_at_text']}")
    return "\n".join(lines)


def build_prize_settings_message(rows: list[dict], season_label: str | None = None) -> str:
    lines = [DRAW_TITLE, "Campaign Card Drop Table", ""]
    lines.append(f"Configured drops: {len(rows)}")
    lines.append("")
    for row in rows:
        tier = int(row["prize_tier"])
        rarity = rarity_for_tier(tier)
        stock_label = format_stock_label(
            row.get("prize_stock_total"),
            row.get("prize_stock_remaining"),
        )
        lines.append(f"Tier {tier} / {rarity}: {row['prize_name']} / stock {stock_label}")
    if season_label:
        lines.append("")
        lines.append(f"Current campaign: {season_label}")
    return "\n".join(lines)


def build_admin_settings_message(
    chat_title: str,
    rows: list[dict],
    message_ticket_chance: int | None = None,
    pack_booster_bonus_chance: int | None = None,
    pack_booster_duration_text: str | None = None,
    message_cooldown_seconds: int | None = None,
    minimum_message_length: int | None = None,
    season_mode_label: str | None = None,
    current_season_start_label: str | None = None,
    next_settlement_label: str | None = None,
) -> str:
    percentages = calculate_percentages(rows)
    lines = [DRAW_TITLE, f"{chat_title} Campaign Settings", ""]
    for row in rows:
        tier = int(row["prize_tier"])
        rarity = rarity_for_tier(tier)
        percent_label = f"{percentages.get(tier, 0):.1f}%"
        stock_label = format_stock_label(
            row.get("prize_stock_total"),
            row.get("prize_stock_remaining"),
        )
        unique_label = " / unique per campaign" if row.get("duplicate_win_blocked") else ""
        lines.append(
            f"Tier {tier} / {rarity}: {row['prize_name']} / {percent_label} / stock {stock_label}{unique_label}"
        )
    lines.append("")
    if message_ticket_chance is not None:
        lines.append(f"Chat Credit drop chance: {message_ticket_chance}%")
    if pack_booster_bonus_chance is not None:
        lines.append(f"Pack Booster bonus chance: +{pack_booster_bonus_chance}%")
    if pack_booster_duration_text is not None:
        lines.append(f"Pack Booster duration: {pack_booster_duration_text}")
    if message_cooldown_seconds is not None:
        lines.append(f"Message cooldown: {message_cooldown_seconds}s")
    if minimum_message_length is not None:
        lines.append(f"Minimum message length: {minimum_message_length}")
    if season_mode_label is not None:
        lines.append(f"Campaign mode: {season_mode_label}")
    if current_season_start_label is not None:
        lines.append(f"Current campaign start: {current_season_start_label}")
    if next_settlement_label is not None:
        lines.append(f"Next settlement: {next_settlement_label}")
    lines.append("")
    lines.append("Use the control panel buttons or Renaiss operator commands to update settings.")
    return "\n".join(lines)


def build_setprize_usage_message() -> str:
    return "Usage: renaiss card 1 name Origin Slab #099 or /setprize 1 Origin Slab #099"


def build_setweight_usage_message() -> str:
    return "Usage: renaiss card 1 chance 12.5 or /setweight 1 12.5"


def build_setpercent_usage_message() -> str:
    return "Usage: renaiss card chances 5 10 20 25 40"


def build_setstock_usage_message() -> str:
    return "Usage: renaiss card 1 stock 10 or /setstock 1 10"


def build_setticketchance_usage_message() -> str:
    return "Usage: renaiss credit chance 5 or /setticketchance 5"


def build_setticketchance_success_message(chat_title: str, chance: int) -> str:
    return f"{chat_title} Credit Drop Chance: {chance}%."


def build_settiercount_usage_message() -> str:
    return "Usage: renaiss card tiers 7 or /settiercount 7"


def build_addtier_usage_message() -> str:
    return "Usage: renaiss card 6 add or /addtier 6"


def build_removetier_usage_message() -> str:
    return "Usage: renaiss card 6 remove or /removetier 6"


def build_setprize_success_message(tier: int, name: str) -> str:
    return f"Tier {tier} card drop name is now {name}."


def build_setweight_success_message(chat_title: str, tier: int, weight: int) -> str:
    return f"{chat_title} Tier {tier} Card Drop Chance: {weight / 10:.1f}%."


def build_setpercent_success_message(chat_title: str, pairs: list[tuple[int, int]]) -> str:
    return f"{chat_title} Card Drop Chances updated: {format_percentage_pairs(pairs)}."


def build_setstock_success_message(tier: int, stock: int | None) -> str:
    if stock is None:
        return f"Tier {tier} stock is now unlimited."
    return f"Tier {tier} stock is now {stock}."


def build_setduplicate_usage_message() -> str:
    return "Usage: renaiss card 1 unique on or /setduplicateblock 1 on"


def build_setduplicate_success_message(tier: int, blocked: bool) -> str:
    if blocked:
        return f"Tier {tier} now blocks duplicate drops for the same collector in one campaign."
    return f"Tier {tier} now allows duplicate drops in one campaign."


def build_settiercount_success_message(count: int) -> str:
    return f"Card drop tiers now run from tier 1 through tier {count}."


def build_addtier_success_message(tier: int) -> str:
    return f"Tier {tier} was added. Set its card name, chance, and stock next."


def build_removetier_success_message(tier: int) -> str:
    return f"Tier {tier} was removed and remaining drop chances were rebalanced."


def build_draw_board_message(name: str, ticket_count: int) -> str:
    return (
        f"{DRAW_TITLE}\n\n"
        f"{name}, choose a sealed slot to open a {PACK_NAME}.\n"
        f"Available balance: {ticket_count} {CREDIT_NAME}\n\n"
        f"{render_board()}\n\n"
        "Each slot reveals one fictional Renaiss Slab Card drop."
    )


def build_pack_opening_frames(name: str, selected_index: int) -> list[str]:
    slot = selected_index + 1
    return [
        (
            f"{DRAW_TITLE}\n\n"
            f"{name} selected sealed slot {slot}.\n\n"
            "[■□□] Releasing Campaign Pack seal..."
        ),
        (
            f"{DRAW_TITLE}\n\n"
            f"{name} selected sealed slot {slot}.\n\n"
            "[■■□] Scanning slab signature..."
        ),
        (
            f"{DRAW_TITLE}\n\n"
            f"{name} selected sealed slot {slot}.\n\n"
            "[■■■] Resolving rarity spectrum..."
        ),
    ]


def build_card_reveal_header(prize_tier: int, prize_name: str) -> str:
    return (
        f"{DRAW_TITLE}\n\n"
        "DROP CONFIRMED\n"
        f"{rarity_for_tier(prize_tier)} signal locked\n"
        f"RENAISS GRADE {grade_for_tier(prize_tier)}\n"
        f"{prize_name}\n\n"
        "Slab image revealed below."
    )


def build_collection_preview_caption(drawn_at: str, prize_tier: int, prize_name: str) -> str:
    return (
        f"LATEST SLAB IN COLLECTION\n\n"
        f"{rarity_for_tier(prize_tier)} / RENAISS GRADE {grade_for_tier(prize_tier)}\n"
        f"{prize_name}\n"
        f"Acquired: {drawn_at}"
    )


def build_draw_message(
    name: str,
    remaining_tickets: int,
    prize_tier: int,
    prize_name: str,
    selected_index: int,
) -> str:
    return format_card_drop(name, prize_tier, prize_name, selected_index, remaining_tickets)


def build_bulk_draw_message(
    name: str,
    used_tickets: int,
    remaining_tickets: int,
    prize_counter: list[tuple[int, str, int]],
) -> str:
    lines = [DRAW_TITLE, "", f"{name} opened {used_tickets} {PACK_NAME}s.", ""]
    if prize_counter:
        lines.append("Drop summary")
        for prize_tier, prize_name, count in prize_counter:
            lines.append(f"- {rarity_for_tier(prize_tier)} / {prize_name}: {count}")
    else:
        lines.append("No drops were recorded.")
    lines.extend(["", f"Remaining balance: {remaining_tickets} {CREDIT_NAME}"])
    return "\n".join(lines)


def build_rank_message(
    rows: list[tuple[int, str, int]],
    title: str = "Current Campaign Ranking",
    season_label: str | None = None,
) -> str:
    if not rows:
        return "No collector activity ranking data is available yet."
    lines = [DRAW_TITLE, title, ""]
    if season_label:
        lines.append(f"Current campaign: {season_label}")
        lines.append("")
    for position, (_, display_name, message_count) in enumerate(rows, start=1):
        lines.append(f"{position}. {display_name} - {message_count} activity points")
    return "\n".join(lines)


def build_settlement_message(
    season_label_text: str,
    rewards: list[tuple[str, int]],
    source: str,
) -> str:
    mode = "Automatic campaign settlement" if source == "auto" else "Operator campaign settlement"
    if not rewards:
        return f"{DRAW_TITLE}\n\n{mode}: no {CREDIT_NAME} rewards for {season_label_text}."
    lines = [DRAW_TITLE, f"{mode} - {season_label_text}", ""]
    for index, (display_name, tickets) in enumerate(rewards, start=1):
        lines.append(f"{index}. {display_name} - {tickets} {CREDIT_NAME}")
    return "\n".join(lines)


def build_history_message(name: str, rows: list[tuple[str, int, str]]) -> str:
    if not rows:
        return f"{name} has no {CARD_NAME} drops yet."
    lines = [f"{name}'s Slab Card Collection", ""]
    for drawn_at, prize_tier, prize_name in rows:
        lines.append(f"- {format_collection_card(prize_tier, prize_name, drawn_at)}")
    return "\n".join(lines)


def build_collection_summary_message(name: str, rows: list[dict], catalog_size: int) -> str:
    if not rows:
        return f"{name} has no Slab Cards yet."

    total_quantity = sum(int(row["quantity"]) for row in rows)
    rarity_totals: dict[str, int] = {}
    for row in rows:
        rarity = rarity_for_tier(int(row["prize_tier"]))
        rarity_totals[rarity] = rarity_totals.get(rarity, 0) + int(row["quantity"])

    collected_types = len(rows)
    missing_types = max(0, int(catalog_size) - collected_types)
    lines = [f"{name}'s Slab Card Collection", ""]
    lines.append(f"Collected types: {collected_types}/{catalog_size}")
    lines.append(f"Total Slab Cards: {total_quantity}")
    lines.append(f"Missing types: {missing_types}")
    lines.extend(["", "Rarity totals"])
    for rarity, quantity in rarity_totals.items():
        lines.append(f"- {rarity}: {quantity}")
    lines.extend(["", "Owned cards"])
    for row in rows:
        lines.append(f"- {row['prize_name']} x{int(row['quantity'])}")
    return "\n".join(lines)


def build_collection_media_caption(row: dict) -> str:
    tier = int(row["prize_tier"])
    details = (
        f"\n{rarity_for_tier(tier)} / RENAISS GRADE {grade_for_tier(tier)}\n"
        f"Owned: {int(row['quantity'])}\n"
        f"Latest: {row['latest_acquired_at']}"
    )
    maximum_name_length = max(0, 1_024 - len(details))
    prize_name = str(row["prize_name"])
    if len(prize_name) > maximum_name_length:
        ellipsis = "..." if maximum_name_length >= 3 else ""
        prize_name = prize_name[: maximum_name_length - len(ellipsis)] + ellipsis
    return f"{prize_name}{details}"


def build_winners_message(chat_title: str, rows: list[tuple[str, str, int, str]]) -> str:
    if not rows:
        return f"{DRAW_TITLE}\n\n{chat_title} has no card drops yet."
    lines = [DRAW_TITLE, f"{chat_title} Recent Card Drops", ""]
    for drawn_at, display_name, prize_tier, prize_name in rows:
        lines.append(
            f"- {drawn_at} / {display_name} / {rarity_for_tier(prize_tier)} / {prize_name}"
        )
    return "\n".join(lines)
