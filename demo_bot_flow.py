from __future__ import annotations

from renaiss_domain import (
    BOT_NAME,
    CARD_CATALOG,
    COLLECTION_NAME,
    CREDIT_NAME,
    PACK_NAME,
    PROJECT_NAME,
    format_card_drop,
    is_valid_bnb_wallet,
)

DEMO_COLLECTOR = "Ada"
DEMO_OPERATOR = "Renaiss Operator"
DEMO_WALLET = "0x1234567890abcdef1234567890abcdef12345678"
DEMO_DASHBOARD_URL = "http://127.0.0.1:3001/"


def _command(actor: str, command: str) -> str:
    return f"> {actor}: {command}"


def _mask_wallet(address: str) -> str:
    return f"{address[:6]}...{address[-4:]}"


def build_demo_transcript(wallet_address: str = DEMO_WALLET) -> list[str]:
    """Build a no-token judge demo transcript for the bot-side collector loop."""

    card = CARD_CATALOG[3]
    granted_credits = 5
    remaining_credits = granted_credits - 1
    selected_index = 2
    wallet_block = (
        f"Wallet linked for display-only collector context: {_mask_wallet(wallet_address)}"
        if is_valid_bnb_wallet(wallet_address)
        else "Wallet link skipped: invalid BNB Chain address format."
    )

    return [
        (
            f"{BOT_NAME} offline judge demo\n"
            "Runs without Telegram credentials, a live chat, or a database connection."
        ),
        _command(DEMO_COLLECTOR, "renaiss"),
        (
            f"[{PROJECT_NAME}]\n"
            f"Community activity earns {CREDIT_NAME}. Credits open {PACK_NAME}s. "
            "Packs drop fictional Renaiss Slab Cards into each collector's Collection."
        ),
        _command(DEMO_OPERATOR, f"reply + renaiss credits {granted_credits} grant"),
        (
            f"{DEMO_OPERATOR} granted {granted_credits} {CREDIT_NAME} to {DEMO_COLLECTOR}.\n"
            f"Current balance: {granted_credits}."
        ),
        _command(DEMO_COLLECTOR, "renaiss credits"),
        f"{DEMO_COLLECTOR}'s balance in this community is {granted_credits} {CREDIT_NAME}.",
        _command(DEMO_COLLECTOR, "renaiss open pack"),
        (
            f"[{PROJECT_NAME}]\n"
            f"{DEMO_COLLECTOR}, choose a sealed slot to open a {PACK_NAME}.\n"
            f"Available balance: {granted_credits} {CREDIT_NAME}\n"
            "[*] [*] [*]\n"
            "[*] [*] [*]\n"
            "[*] [*] [*]"
        ),
        f"> {DEMO_COLLECTOR} taps sealed slot {selected_index + 1}",
        format_card_drop(
            DEMO_COLLECTOR,
            int(card["tier"]),
            str(card["name"]),
            selected_index,
            remaining_credits,
        ),
        _command(DEMO_COLLECTOR, "renaiss collection"),
        (
            f"{DEMO_COLLECTOR}'s {COLLECTION_NAME}\n"
            f"Unique cards: 1/{len(CARD_CATALOG)}\n"
            "Total cards owned: 1\n\n"
            f"1. {card['rarity']} / RENAISS GRADE {card['grade']}\n"
            f"{card['name']} x1\n\n"
            "Album delivery: one unspoiled Slab Card image."
        ),
        _command(DEMO_COLLECTOR, f"renaiss wallet {wallet_address}"),
        wallet_block,
        "> Judge: open dashboard",
        (
            f"{PROJECT_NAME} dashboard\n"
            f"URL: {DEMO_DASHBOARD_URL}\n"
            "Operator setup: configure the password locally in RENAISS_DASHBOARD_PASSWORD; "
            "never commit or share the configured value.\n"
            "Visible markers: Renaiss Launch Room, Campaign Pack, rarity distribution, top collectors."
        ),
    ]


def main() -> None:
    print("\n\n".join(build_demo_transcript()))


if __name__ == "__main__":
    main()
