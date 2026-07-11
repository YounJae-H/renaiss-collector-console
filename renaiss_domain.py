from __future__ import annotations

import re

PROJECT_NAME = "Renaiss Collector Console"
BOT_NAME = "Renaiss Pack Bot"
CREDIT_NAME = "Renaiss Credits"
PACK_NAME = "Campaign Pack"
CARD_NAME = "Renaiss Slab Card"
COLLECTION_NAME = "Collection"
CAMPAIGN_NAME = "Campaign"
CALL_PREFIX = "renaiss"

RENAISS_TRIGGER_PATTERN = re.compile(r"^renaiss(?:\s+.*)?$", re.IGNORECASE)
BNB_WALLET_PATTERN = re.compile(r"^0x[a-fA-F0-9]{40}$")

CARD_CATALOG = [
    {"tier": 1, "name": "Origin Slab #099", "rarity": "Black Label", "grade": "10.0", "image": "origin_slab_099_v3.png"},
    {"tier": 2, "name": "Archive Key #021", "rarity": "Legendary", "grade": "9.8", "image": "archive_key_021_v3.png"},
    {"tier": 3, "name": "Collector Flame #014", "rarity": "Epic", "grade": "9.4", "image": "collector_flame_014_v3.png"},
    {"tier": 4, "name": "Vault Prism #007", "rarity": "Rare", "grade": "8.8", "image": "vault_prism_007_v3.png"},
    {"tier": 5, "name": "Genesis Signal #001", "rarity": "Common", "grade": "8.0", "image": "genesis_signal_001_v3.png"},
]


def _card_for_tier(tier: int) -> dict:
    for card in CARD_CATALOG:
        if int(card["tier"]) == int(tier):
            return card
    return {"tier": tier, "name": f"Campaign Slab #{tier:03d}", "rarity": "Common", "grade": "8.0"}


def rarity_for_tier(tier: int) -> str:
    return str(_card_for_tier(tier)["rarity"])


def grade_for_tier(tier: int) -> str:
    return str(_card_for_tier(tier)["grade"])


def image_filename_for_tier(tier: int) -> str | None:
    image_filename = _card_for_tier(tier).get("image")
    return str(image_filename) if image_filename else None


def is_valid_bnb_wallet(address: str) -> bool:
    return bool(BNB_WALLET_PATTERN.fullmatch(address.strip()))


def format_card_drop(
    name: str,
    tier: int,
    card_name: str,
    selected_index: int,
    remaining_credits: int,
) -> str:
    rarity = rarity_for_tier(tier)
    grade = grade_for_tier(tier)
    drop_slot = selected_index + 1
    return (
        f"[{PROJECT_NAME}]\n\n"
        f"{name} opened a {PACK_NAME}.\n"
        f"Drop slot: {drop_slot}\n\n"
        f"RENAISS GRADE {grade}\n"
        f"{rarity} {CARD_NAME}\n"
        f"{card_name}\n\n"
        f"Remaining balance: {remaining_credits} {CREDIT_NAME}\n"
        "This is a fictional off-chain collector record for the hackathon demo."
    )


def format_collection_card(tier: int, card_name: str, created_at: str) -> str:
    rarity = rarity_for_tier(tier)
    grade = grade_for_tier(tier)
    return f"{created_at} / {rarity} / RENAISS GRADE {grade} / {card_name}"
