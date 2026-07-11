from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values


ENV_PATH = Path(__file__).with_name(".env")
DOTENV_VALUES = {
    str(key).lstrip("\ufeff"): value
    for key, value in dotenv_values(ENV_PATH).items()
}


def _get_env(name: str, default: str = "") -> str:
    process_value = os.environ.get(name)
    if process_value is not None and process_value.strip():
        return process_value
    file_value = DOTENV_VALUES.get(name)
    if file_value is not None and str(file_value).strip():
        return str(file_value)
    return default


def _is_placeholder(value: str) -> bool:
    normalized = value.strip().lower()
    return (
        not normalized
        or normalized in {"placeholder", "change-this", "example"}
        or normalized.startswith("your-")
        or (normalized.startswith("<") and normalized.endswith(">"))
    )


def _parse_superadmin_ids(value: str) -> tuple[int, ...]:
    ids = []
    for raw_value in value.split(","):
        normalized = raw_value.strip()
        if not normalized or normalized == "123456789":
            continue
        if not normalized.isdigit():
            raise ValueError("BOT_SUPERADMIN_IDS must contain comma-separated numeric Telegram user IDs.")
        ids.append(int(normalized))
    return tuple(ids)


@dataclass(frozen=True)
class Settings:
    bot_token: str
    bot_name: str = "Renaiss Pack Bot"
    database_url: str = ""
    db_auto_init: bool = True
    db_pool_min_size: int = 1
    db_pool_max_size: int = 8
    draw_cost: int = 1
    top1_reward: int = 5
    top2_reward: int = 3
    top3_reward: int = 2
    top10_reward: int = 1
    timezone: str = "Asia/Seoul"
    settlement_hour: int = 0
    settlement_minute: int = 5
    message_cooldown_seconds: int = 30
    minimum_message_length: int = 3
    command_cooldown_seconds: int = 3
    button_cooldown_seconds: int = 2
    admin_cache_seconds: int = 30
    menu_draw_cooldown_seconds: int = 10
    default_message_ticket_chance: int = 5
    superadmin_ids: tuple[int, ...] = ()


def load_settings() -> Settings:
    token = _get_env("RENAISS_BOT_TOKEN").strip()
    database_url = _get_env("RENAISS_DATABASE_URL").strip()
    if _is_placeholder(token):
        raise ValueError("RENAISS_BOT_TOKEN is not set. Copy .env.example to .env and add a safe demo Telegram token.")
    if _is_placeholder(database_url):
        raise ValueError("RENAISS_DATABASE_URL is not set.")
    if not database_url.startswith(("postgresql://", "postgres://")):
        raise ValueError("RENAISS_DATABASE_URL must be a PostgreSQL connection URL.")

    return Settings(
        bot_token=token,
        bot_name=_get_env("RENAISS_BOT_NAME", "Renaiss Pack Bot").strip() or "Renaiss Pack Bot",
        database_url=database_url,
        db_auto_init=_get_env("DB_AUTO_INIT", "true").strip().lower() in {"1", "true", "yes", "on"},
        db_pool_min_size=int(_get_env("DB_POOL_MIN_SIZE", "1")),
        db_pool_max_size=int(_get_env("DB_POOL_MAX_SIZE", "8")),
        draw_cost=int(_get_env("DRAW_COST", "1")),
        top1_reward=int(_get_env("TOP1_REWARD", "5")),
        top2_reward=int(_get_env("TOP2_REWARD", "3")),
        top3_reward=int(_get_env("TOP3_REWARD", "2")),
        top10_reward=int(_get_env("TOP10_REWARD", "1")),
        timezone=_get_env("APP_TIMEZONE", "Asia/Seoul").strip() or "Asia/Seoul",
        settlement_hour=int(_get_env("SETTLEMENT_HOUR", "0")),
        settlement_minute=int(_get_env("SETTLEMENT_MINUTE", "5")),
        message_cooldown_seconds=int(_get_env("MESSAGE_COOLDOWN_SECONDS", "30")),
        minimum_message_length=int(_get_env("MINIMUM_MESSAGE_LENGTH", "3")),
        command_cooldown_seconds=int(_get_env("COMMAND_COOLDOWN_SECONDS", "3")),
        button_cooldown_seconds=int(_get_env("BUTTON_COOLDOWN_SECONDS", "2")),
        admin_cache_seconds=int(_get_env("ADMIN_CACHE_SECONDS", "30")),
        menu_draw_cooldown_seconds=int(_get_env("MENU_DRAW_COOLDOWN_SECONDS", "10")),
        default_message_ticket_chance=int(_get_env("DEFAULT_MESSAGE_TICKET_CHANCE", "5")),
        superadmin_ids=_parse_superadmin_ids(_get_env("BOT_SUPERADMIN_IDS")),
    )
