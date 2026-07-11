from __future__ import annotations

import atexit
import asyncio
from collections import Counter
from contextlib import ExitStack
import logging
import msvcrt
import os
import random
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from datetime import datetime, timedelta
from logging.handlers import RotatingFileHandler
from pathlib import Path
from zoneinfo import ZoneInfo

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto, Update
from telegram.constants import ChatType, ParseMode
from telegram.error import BadRequest, NetworkError
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

from config import Settings, load_settings
from database import Database, previous_season_key, season_label, season_start_datetime, season_start_key
from renaiss_domain import (
    CALL_PREFIX as RENAISS_CALL_PREFIX,
    CREDIT_NAME,
    CARD_CATALOG,
    PACK_NAME,
    image_filename_for_tier,
    is_valid_bnb_wallet,
)
from messages import (
    BOARD_COLUMNS,
    BOARD_SIZE,
    build_addtier_success_message,
    build_addtier_usage_message,
    build_admin_settings_message,
    build_bulk_draw_message,
    build_draw_board_message,
    build_draw_message,
    build_card_reveal_header,
    build_collection_media_caption,
    build_collection_summary_message,
    build_pack_opening_frames,
    build_grant_message,
    build_grant_usage_message,
    build_admin_help_message,
    build_help_message,
    build_history_message,
    build_inventory_message,
    build_item_detail_message,
    build_no_available_prize_message,
    build_no_ticket_message,
    build_prize_settings_message,
    build_rank_message,
    build_removetier_success_message,
    build_removetier_usage_message,
    build_setpercent_success_message,
    build_setpercent_usage_message,
    build_setduplicate_success_message,
    build_setduplicate_usage_message,
    build_setprize_success_message,
    build_setprize_usage_message,
    build_setstock_success_message,
    build_setstock_usage_message,
    build_setticketchance_success_message,
    build_setticketchance_usage_message,
    build_settlement_message,
    build_settiercount_success_message,
    build_settiercount_usage_message,
    build_setweight_success_message,
    build_setweight_usage_message,
    build_start_message,
    build_status_message,
    build_ticket_message,
    build_winners_message,
)

LOG_PATH = Path(__file__).with_name("bot_stderr.log")
LOG_FORMAT = "%(asctime)s | %(name)s | %(levelname)s | %(message)s"
TELEGRAM_TOKEN_PATTERN = re.compile(r"(?<![A-Za-z0-9_-])\d{6,12}:[A-Za-z0-9_-]{30,}(?![A-Za-z0-9_-])")
POSTGRES_URL_PATTERN = re.compile(r"postgres(?:ql)?://[^\s]+", re.IGNORECASE)


def redact_sensitive_text(value: object) -> str:
    text = str(value)
    text = TELEGRAM_TOKEN_PATTERN.sub("<redacted-telegram-token>", text)
    return POSTGRES_URL_PATTERN.sub("postgresql://<redacted>", text)


class RedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return redact_sensitive_text(super().format(record))


def configure_logging() -> None:
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.handlers.clear()

    file_handler = RotatingFileHandler(
        LOG_PATH,
        maxBytes=1_000_000,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(RedactingFormatter(LOG_FORMAT))
    root_logger.addHandler(file_handler)


configure_logging()
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("telegram").setLevel(logging.WARNING)
logging.getLogger("telegram.ext").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)
LOCK_PATH = Path(__file__).with_name("bot.lock")
LOCK_HANDLE = None
MAX_PRIZE_TIERS = 20
WINNERS_PAGE_SIZE = 12
WINNER_COLLECTION_PAGE_SIZE = 15
ITEM_EVENT_PAGE_SIZE = 10
CALL_PREFIX = RENAISS_CALL_PREFIX
DISPLAY_TIMEZONE = ZoneInfo("Asia/Seoul")
DAILY_OPERATIONAL_METRICS = {
    "admin_denied",
    "button_requests",
    "command_requests",
    "draw_requests",
    "draw_success",
    "messages_counted",
    "rate_limited",
}
SUPPORTED_UPDATE_TYPES = [Update.MESSAGE, Update.CALLBACK_QUERY]
PACK_BOOSTER_ITEM_NAME = "pack_booster"
SEASON_PACK_BOOSTER_ITEM_NAME = "season_pack_booster"
PACK_BOOSTER_DEFAULT_BONUS_CHANCE = 5
PACK_BOOSTER_DEFAULT_DURATION_MINUTES = 7 * 24 * 60
PRIZE_NAME_PATTERN = re.compile(r"^renaiss\s+card\s+(\d+)\s+name\s+(.+)$", re.IGNORECASE)
PRIZE_WEIGHT_PATTERN = re.compile(r"^renaiss\s+card\s+(\d+)\s+chance\s+(\d+(?:\.\d+)?)$", re.IGNORECASE)
PRIZE_STOCK_PATTERN = re.compile(r"^renaiss\s+card\s+(\d+)\s+stock\s+(\d+)$", re.IGNORECASE)
PRIZE_DUPLICATE_PATTERN = re.compile(r"^renaiss\s+card\s+(\d+)\s+unique\s+(on|off)$", re.IGNORECASE)
TIER_COUNT_PATTERN = re.compile(r"^renaiss\s+card\s+tiers\s+(\d+)$", re.IGNORECASE)
TIER_ADD_PATTERN = re.compile(r"^renaiss\s+card\s+(\d+)\s+add$", re.IGNORECASE)
TIER_REMOVE_PATTERN = re.compile(r"^renaiss\s+card\s+(\d+)\s+remove$", re.IGNORECASE)
PERCENT_SET_PATTERN = re.compile(r"^renaiss\s+card\s+chances\s+((?:\d+(?:\.\d+)?\s*)+)$", re.IGNORECASE)
GRANT_PATTERN = re.compile(r"^renaiss\s+credits\s+(\d+)\s+grant$", re.IGNORECASE)
DEDUCT_PATTERN = re.compile(r"^renaiss\s+credits\s+(\d+)\s+deduct$", re.IGNORECASE)
TICKET_CHANCE_PATTERN = re.compile(r"^renaiss\s+credit\s*chance\s+(\d+)$", re.IGNORECASE)
WALLET_PATTERN = re.compile(r"^renaiss\s+wallet\s+(\S+)$", re.IGNORECASE)
PACK_BOOSTER_BONUS_PATTERN = re.compile(
    r"^(?:renaiss\s+pack\s+booster\s+chance|Renaiss\s+Pack Booster확률)\s+(\d+)$",
    re.IGNORECASE,
)
PACK_BOOSTER_DURATION_PATTERN = re.compile(
    r"^(?:renaiss\s+pack\s+booster\s+duration|Renaiss\s+Pack Booster기간)\s+"
    r"(\d+\s*(?:minutes?|hours?|days?|mins?|hrs?|m|h|d|분|시간|일))$",
    re.IGNORECASE,
)
PACK_BOOSTER_GRANT_PATTERN = re.compile(
    r"^(?:renaiss\s+pack\s+booster\s+grant|Renaiss\s+Pack Booster지급)(?:\s+.+)?$",
    re.IGNORECASE,
)
SEASON_PACK_BOOSTER_GRANT_PATTERN = re.compile(
    r"^(?:renaiss\s+campaign\s+pack\s+booster\s+grant|Renaiss\s+시즌Pack Booster지급)(?:\s+.+)?$",
    re.IGNORECASE,
)
MESSAGE_COOLDOWN_PATTERN = re.compile(r"^Renaiss\s+쿨타임\s+(\d+)$")
MIN_LENGTH_PATTERN = re.compile(r"^Renaiss\s+최소(?:글자|글자수)\s+(\d+)$")
SEASON_PATTERN = re.compile(r"^renaiss\s+campaign\s+(.+)$", re.IGNORECASE)
SEASON_END_PATTERN = re.compile(r"^renaiss\s+campaign\s+end$", re.IGNORECASE)
WINNERS_PERIOD_PATTERN = re.compile(r"^renaiss\s+drops(?:\s+(all|campaign|weekly|monthly))?$", re.IGNORECASE)
WINNER_COLLECTION_PATTERN = re.compile(r"^renaiss\s+drop\s+collect$", re.IGNORECASE)
WHITELIST_ALLOW_PATTERN = re.compile(r"^Renaiss\s+채널허용$")
WHITELIST_BLOCK_PATTERN = re.compile(r"^Renaiss\s+채널차단$")
WHITELIST_STATUS_PATTERN = re.compile(r"^Renaiss\s+채널상태$")
WHITELIST_LIST_PATTERN = re.compile(r"^Renaiss\s+채널목록$")
MANAGER_ALLOW_PATTERN = re.compile(r"^Renaiss\s+관리자허용$")
MANAGER_BLOCK_PATTERN = re.compile(r"^Renaiss\s+관리자차단$")
DELEGATE_ALLOW_PATTERN = re.compile(r"^Renaiss\s+운영권허용(?:\s+.+)?$")
DELEGATE_BLOCK_PATTERN = re.compile(r"^Renaiss\s+운영권차단(?:\s+.+)?$")
DELEGATE_LIST_PATTERN = re.compile(r"^Renaiss\s+운영권목록$")
SENDER_GRANT_PROFILE_ALLOW_PATTERN = re.compile(r"^Renaiss\s+지급프로필허용$")
SENDER_GRANT_PROFILE_BLOCK_PATTERN = re.compile(r"^Renaiss\s+지급프로필차단$")
SENDER_GRANT_PROFILE_LIST_PATTERN = re.compile(r"^Renaiss\s+지급프로필목록$")
MANAGER_LIST_PATTERN = re.compile(r"^Renaiss\s+관리자목록$")
ITEM_HOLDERS_PATTERN = re.compile(r"^Renaiss\s+아이템보유자$")
RANK_MODE_PATTERN = re.compile(r"^renaiss\s+rank(?:\s+(all|campaign))?$", re.IGNORECASE)
PROBABILITY_SCALE = 10
PROBABILITY_TOTAL_UNITS = 100 * PROBABILITY_SCALE
ASSETS_DIR = Path(__file__).with_name("assets")
CARD_ASSETS_DIR = ASSETS_DIR / "cards"
ITEM_ASSET_PATHS = {
    PACK_BOOSTER_ITEM_NAME: ASSETS_DIR / "items" / "pack_booster.png",
    SEASON_PACK_BOOSTER_ITEM_NAME: ASSETS_DIR / "items" / "pack_booster.png",
}


def card_asset_path(prize_tier: int) -> Path | None:
    image_filename = image_filename_for_tier(prize_tier)
    if not image_filename:
        return None
    path = CARD_ASSETS_DIR / image_filename
    return path if path.is_file() else None


def chunk_collection_rows(rows: list[dict], size: int = 10) -> list[list[dict]]:
    if size < 1:
        raise ValueError("Collection gallery chunk size must be positive")
    return [rows[index : index + size] for index in range(0, len(rows), size)]


async def send_collection_gallery(context: ContextTypes.DEFAULT_TYPE, message, rows: list[dict]) -> None:
    available_rows: list[dict] = []
    for row in rows:
        image_path = card_asset_path(int(row["prize_tier"]))
        if image_path is not None:
            available_rows.append({**row, "_collection_image_path": image_path})

    for chunk in chunk_collection_rows(available_rows):
        try:
            if len(chunk) == 1:
                row = chunk[0]
                await reply_photo_with_cleanup(
                    context,
                    message,
                    row["_collection_image_path"],
                    build_collection_media_caption(row),
                    delay_seconds=600,
                )
                continue

            with ExitStack() as stack:
                media = [
                    InputMediaPhoto(
                        media=stack.enter_context(row["_collection_image_path"].open("rb")),
                        caption=build_collection_media_caption(row),
                    )
                    for row in chunk
                ]
                sent_messages = await context.bot.send_media_group(
                    chat_id=message.chat.id,
                    media=media,
                    reply_to_message_id=message.message_id,
                )
            for sent_message in sent_messages:
                schedule_message_deletion(
                    context,
                    message.chat.id,
                    sent_message.message_id,
                    delay_seconds=600,
                )
        except Exception:
            logger.warning("Failed to send Collection gallery media")


def release_single_instance_lock() -> None:
    global LOCK_HANDLE
    if LOCK_HANDLE is None:
        return
    try:
        LOCK_HANDLE.seek(0)
        msvcrt.locking(LOCK_HANDLE.fileno(), msvcrt.LK_UNLCK, 1)
    except OSError:
        pass
    try:
        LOCK_HANDLE.close()
    finally:
        LOCK_HANDLE = None


def acquire_single_instance_lock() -> None:
    global LOCK_HANDLE
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    handle = LOCK_PATH.open("a+b")
    try:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        handle.close()
        logger.error("Another bot instance is already running.")
        raise SystemExit(1)
    handle.seek(0)
    handle.truncate()
    handle.write(f"{os.getpid()}\n".encode("utf-8"))
    handle.flush()
    LOCK_HANDLE = handle
    atexit.register(release_single_instance_lock)


def display_name_from_update(update: Update) -> str:
    user = update.effective_user
    if not user:
        return "Guest"
    return user.full_name or user.username or "Guest"


def display_name_from_user(user) -> str:
    return user.full_name or user.username or "Guest"


def display_name_from_sender_chat(sender_chat) -> str:
    if sender_chat is None:
        return "Channel profile"
    return sender_chat.title or sender_chat.full_name or str(sender_chat.id)


def chat_title_from_update(update: Update) -> str:
    chat = update.effective_chat
    if not chat:
        return "Untitled Chat"
    return chat.title or chat.full_name or "Untitled Chat"


def is_new_message_update(update: Update) -> bool:
    return getattr(update, "message", None) is not None


def message_event_key(update: Update, action: str) -> str | None:
    message = update.effective_message
    chat = update.effective_chat
    if message and chat:
        return f"{action}:message:{chat.id}:{message.message_id}"
    if update.update_id is not None:
        return f"{action}:update:{update.update_id}"
    return None


def callback_message_event_key(action: str, chat_id: int, message_id: int, *parts: object) -> str:
    suffix = ":".join(str(part) for part in parts)
    if suffix:
        return f"{action}:callback-message:{chat_id}:{message_id}:{suffix}"
    return f"{action}:callback-message:{chat_id}:{message_id}"


def normalize_message_text(text: str) -> str:
    return "".join(character for character in text if not character.isspace())


def choose_prize_for_chat(prize_rows: list[dict]) -> tuple[int, str] | None:
    valid_rows = [
        row
        for row in prize_rows
        if int(row["prize_weight"]) > 0
        and (row.get("prize_stock_remaining") is None or int(row["prize_stock_remaining"]) > 0)
    ]
    if not valid_rows:
        return None
    prizes = [(int(row["prize_tier"]), row["prize_name"]) for row in valid_rows]
    weights = [int(row["prize_weight"]) for row in valid_rows]
    return random.choices(prizes, weights=weights, k=1)[0]


def distribute_remaining(current_weights: dict[int, int], target_tiers: list[int], remaining_percent: int) -> dict[int, int]:
    allocations: dict[int, int] = {}
    if not target_tiers:
        return allocations
    if remaining_percent <= 0:
        for tier in target_tiers:
            allocations[tier] = 0
        return allocations

    other_total = sum(current_weights.get(tier, 0) for tier in target_tiers)
    if other_total <= 0:
        base = remaining_percent // len(target_tiers)
        remainder = remaining_percent % len(target_tiers)
        for index, tier in enumerate(sorted(target_tiers)):
            allocations[tier] = base + (1 if index < remainder else 0)
        return allocations

    fractional: list[tuple[float, int]] = []
    distributed = 0
    for tier in target_tiers:
        exact_value = current_weights.get(tier, 0) / other_total * remaining_percent
        floor_value = int(exact_value)
        allocations[tier] = floor_value
        distributed += floor_value
        fractional.append((exact_value - floor_value, tier))

    for _fraction, tier in sorted(fractional, reverse=True):
        if distributed >= remaining_percent:
            break
        allocations[tier] += 1
        distributed += 1

    return allocations


def parse_percentage_text(value: str) -> int | None:
    try:
        decimal_value = Decimal(value)
    except InvalidOperation:
        return None
    if decimal_value < 0 or decimal_value > 100:
        return None
    scaled = (decimal_value * PROBABILITY_SCALE).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(scaled)


def format_percentage_value(value: int) -> str:
    return f"{value / PROBABILITY_SCALE:.1f}%"


def parse_duration_text(value: str) -> int | None:
    text = value.strip().lower().replace(" ", "")
    match = re.fullmatch(r"(\d+)(minutes?|hours?|days?|mins?|hrs?|m|h|d|분|시간|일)", text)
    if not match:
        return None
    amount = int(match.group(1))
    unit = match.group(2)
    if amount <= 0:
        return None
    if unit in {"m", "min", "mins", "minute", "minutes", "분"}:
        return amount
    if unit in {"h", "hr", "hrs", "hour", "hours", "시간"}:
        return amount * 60
    if unit in {"d", "day", "days", "일"}:
        return amount * 24 * 60
    return None


def format_duration_text(minutes: int) -> str:
    if minutes % (24 * 60) == 0:
        return f"{minutes // (24 * 60)} days"
    if minutes % 60 == 0:
        return f"{minutes // 60} hours"
    return f"{minutes} minutes"


def get_scaled_prize_weights(rows: list[dict]) -> dict[int, int]:
    weights = {int(row["prize_tier"]): max(0, int(row["prize_weight"])) for row in rows}
    total_weight = sum(weights.values())
    if 0 < total_weight <= 100:
        return {tier: weight * PROBABILITY_SCALE for tier, weight in weights.items()}
    return weights


def get_prize_tiers(rows: list[dict]) -> list[int]:
    return sorted(int(row["prize_tier"]) for row in rows)


def normalize_existing_percentages(rows: list[dict]) -> list[int]:
    tiers = get_prize_tiers(rows)
    current_weights = get_scaled_prize_weights(rows)
    allocations = distribute_remaining(current_weights, tiers, PROBABILITY_TOTAL_UNITS)
    return [allocations.get(tier, 0) for tier in tiers]


def rebalance_percentages(rows: list[dict], target_tier: int, target_percent: int) -> list[int] | None:
    tiers = get_prize_tiers(rows)
    if target_tier not in tiers or target_percent < 0 or target_percent > PROBABILITY_TOTAL_UNITS:
        return None

    current_weights = get_scaled_prize_weights(rows)
    explicit_percentages: list[int] = []
    for tier in tiers:
        if tier < target_tier:
            explicit_percentages.append(current_weights.get(tier, 0))
        elif tier == target_tier:
            explicit_percentages.append(target_percent)
            break

    return expand_partial_percentages(rows, explicit_percentages)


def expand_partial_percentages(rows: list[dict], explicit_percentages: list[int]) -> list[int] | None:
    tiers = get_prize_tiers(rows)
    if not explicit_percentages or len(explicit_percentages) > len(tiers):
        return None
    if any(value < 0 for value in explicit_percentages):
        return None
    explicit_total = sum(explicit_percentages)
    if explicit_total > PROBABILITY_TOTAL_UNITS:
        return None

    current_weights = get_scaled_prize_weights(rows)
    allocations: dict[int, int] = {}
    for tier, value in zip(tiers, explicit_percentages):
        allocations[tier] = value

    remaining_tiers = tiers[len(explicit_percentages):]
    allocations.update(distribute_remaining(current_weights, remaining_tiers, PROBABILITY_TOTAL_UNITS - explicit_total))
    return [allocations.get(tier, 0) for tier in tiers]


def get_db(context: ContextTypes.DEFAULT_TYPE) -> Database:
    return context.application.bot_data["db"]


def get_pending_setup_bucket(context: ContextTypes.DEFAULT_TYPE) -> dict:
    return get_runtime_state(context)["pending_quick_setup"]


def get_cached_message_ticket_chance(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> int:
    state = get_runtime_state(context)
    cache = state.setdefault("message_ticket_chance_cache", {})
    cached = cache.get(chat_id)
    if cached is not None:
        return int(cached)
    settings = get_settings(context)
    chance = get_db(context).get_message_ticket_chance(chat_id, settings.default_message_ticket_chance)
    cache[chat_id] = chance
    return int(chance)


def set_cached_message_ticket_chance(context: ContextTypes.DEFAULT_TYPE, chat_id: int, chance: int) -> None:
    get_runtime_state(context).setdefault("message_ticket_chance_cache", {})[chat_id] = int(chance)


def get_cached_pack_booster_bonus_chance(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> int:
    state = get_runtime_state(context)
    cache = state.setdefault("pack_booster_bonus_cache", {})
    cached = cache.get(chat_id)
    if cached is not None:
        return int(cached)
    bonus = get_db(context).get_chat_setting_int(chat_id, "pack_booster_bonus_chance", PACK_BOOSTER_DEFAULT_BONUS_CHANCE)
    cache[chat_id] = bonus
    return int(bonus)


def set_cached_pack_booster_bonus_chance(context: ContextTypes.DEFAULT_TYPE, chat_id: int, bonus: int) -> None:
    get_runtime_state(context).setdefault("pack_booster_bonus_cache", {})[chat_id] = int(bonus)


def get_cached_pack_booster_duration_minutes(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> int:
    state = get_runtime_state(context)
    cache = state.setdefault("pack_booster_duration_cache", {})
    cached = cache.get(chat_id)
    if cached is not None:
        return int(cached)
    db = get_db(context)
    duration_minutes = db.get_chat_setting_int(chat_id, "pack_booster_duration_minutes", -1)
    if duration_minutes < 0:
        legacy_days = db.get_chat_setting_int(chat_id, "pack_booster_duration_days", PACK_BOOSTER_DEFAULT_DURATION_MINUTES // (24 * 60))
        duration_minutes = legacy_days * 24 * 60
    cache[chat_id] = duration_minutes
    return int(duration_minutes)


def set_cached_pack_booster_duration_minutes(context: ContextTypes.DEFAULT_TYPE, chat_id: int, duration_minutes: int) -> None:
    get_runtime_state(context).setdefault("pack_booster_duration_cache", {})[chat_id] = int(duration_minutes)


def get_cached_pack_booster_items(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int) -> list[dict]:
    state = get_runtime_state(context)
    cache = state.setdefault("pack_booster_item_cache", {})
    key = (chat_id, user_id)
    if key in cache:
        cached = cache[key]
        now = datetime.now(get_timezone(context))
        valid_items = []
        for item in cached:
            expiry = item["expires_at"]
            if expiry > now:
                valid_items.append(item)
        cache[key] = valid_items
        return valid_items
    now = datetime.now(get_timezone(context))
    rows = get_db(context).get_active_user_items(chat_id, user_id)
    items: list[dict] = []
    for row in rows:
        if not is_pack_booster_item(str(row["item_name"])):
            continue
        expiry = row["expires_at"]
        if isinstance(expiry, str):
            expiry = datetime.fromisoformat(expiry)
        if expiry <= now:
            continue
        items.append(
            {
                "id": int(row["id"]),
                "item_name": row["item_name"],
                "bonus_chance": int(row["bonus_chance"]) if row.get("bonus_chance") is not None else get_cached_pack_booster_bonus_chance(context, chat_id),
                "expires_at": expiry,
            }
        )
    cache[key] = items
    return items


def set_cached_pack_booster_item(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    user_id: int,
    item_name: str,
    expiry: datetime | None,
    bonus_chance: int | None = None,
) -> None:
    cache = get_runtime_state(context).setdefault("pack_booster_item_cache", {})
    key = (chat_id, user_id)
    if expiry is None:
        cache.pop(key, None)
        return
    current_items = cache.get(key, [])
    current_items.append(
        {
            "item_name": item_name,
            "bonus_chance": int(bonus_chance) if bonus_chance is not None else get_cached_pack_booster_bonus_chance(context, chat_id),
            "expires_at": expiry,
        }
    )
    cache[key] = current_items


def is_superadmin_user(context: ContextTypes.DEFAULT_TYPE, user_id: int) -> bool:
    return int(user_id) in set(get_settings(context).superadmin_ids)


def is_whitelist_enforced(context: ContextTypes.DEFAULT_TYPE) -> bool:
    return len(get_settings(context).superadmin_ids) > 0


def get_cached_chat_whitelist_enabled(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> bool:
    state = get_runtime_state(context)
    cache = state.setdefault("chat_whitelist_cache", {})
    cached = cache.get(chat_id)
    if cached is not None:
        return bool(cached)
    allowed = get_db(context).is_chat_whitelisted(chat_id, default_value=False)
    cache[chat_id] = bool(allowed)
    return bool(allowed)


def set_cached_chat_whitelist_enabled(context: ContextTypes.DEFAULT_TYPE, chat_id: int, enabled: bool) -> None:
    get_runtime_state(context).setdefault("chat_whitelist_cache", {})[chat_id] = bool(enabled)


def get_cached_manager_whitelist_enabled(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int) -> bool:
    state = get_runtime_state(context)
    cache = state.setdefault("manager_whitelist_cache", {})
    key = (chat_id, user_id)
    cached = cache.get(key)
    if cached is not None:
        return bool(cached)
    allowed = get_db(context).is_manager_whitelisted(chat_id, user_id, default_value=False)
    cache[key] = bool(allowed)
    return bool(allowed)


def set_cached_manager_whitelist_enabled(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int, enabled: bool) -> None:
    get_runtime_state(context).setdefault("manager_whitelist_cache", {})[(chat_id, user_id)] = bool(enabled)


def get_cached_operator_delegate_enabled(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int) -> bool:
    state = get_runtime_state(context)
    cache = state.setdefault("operator_delegate_cache", {})
    key = (chat_id, user_id)
    cached = cache.get(key)
    if cached is not None:
        return bool(cached)
    allowed = get_db(context).is_operator_delegate(chat_id, user_id, default_value=False)
    cache[key] = bool(allowed)
    return bool(allowed)


def set_cached_operator_delegate_enabled(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int, enabled: bool) -> None:
    get_runtime_state(context).setdefault("operator_delegate_cache", {})[(chat_id, user_id)] = bool(enabled)


def get_cached_sender_grant_profile_enabled(context: ContextTypes.DEFAULT_TYPE, chat_id: int, sender_chat_id: int) -> bool:
    state = get_runtime_state(context)
    cache = state.setdefault("sender_grant_profile_cache", {})
    key = (chat_id, sender_chat_id)
    cached = cache.get(key)
    if cached is not None:
        return bool(cached)
    allowed = get_db(context).is_sender_grant_profile_allowed(chat_id, sender_chat_id, default_value=False)
    cache[key] = bool(allowed)
    return bool(allowed)


def set_cached_sender_grant_profile_enabled(context: ContextTypes.DEFAULT_TYPE, chat_id: int, sender_chat_id: int, enabled: bool) -> None:
    get_runtime_state(context).setdefault("sender_grant_profile_cache", {})[(chat_id, sender_chat_id)] = bool(enabled)


def get_cached_message_cooldown_seconds(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> int:
    state = get_runtime_state(context)
    cache = state.setdefault("message_cooldown_override_cache", {})
    cached = cache.get(chat_id)
    if cached is not None:
        return int(cached)
    settings = get_settings(context)
    value = get_db(context).get_chat_setting_int(chat_id, "message_cooldown_seconds", settings.message_cooldown_seconds)
    cache[chat_id] = value
    return int(value)


def set_cached_message_cooldown_seconds(context: ContextTypes.DEFAULT_TYPE, chat_id: int, value: int) -> None:
    get_runtime_state(context).setdefault("message_cooldown_override_cache", {})[chat_id] = int(value)


def get_cached_minimum_message_length(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> int:
    state = get_runtime_state(context)
    cache = state.setdefault("minimum_message_length_override_cache", {})
    cached = cache.get(chat_id)
    if cached is not None:
        return int(cached)
    settings = get_settings(context)
    value = get_db(context).get_chat_setting_int(chat_id, "minimum_message_length", settings.minimum_message_length)
    cache[chat_id] = value
    return int(value)


def set_cached_minimum_message_length(context: ContextTypes.DEFAULT_TYPE, chat_id: int, value: int) -> None:
    get_runtime_state(context).setdefault("minimum_message_length_override_cache", {})[chat_id] = int(value)


def build_admin_settings_text(context: ContextTypes.DEFAULT_TYPE, chat_id: int, chat_title: str) -> str:
    db = get_db(context)
    settings = get_settings(context)
    tz = get_timezone(context)
    now = datetime.now(tz)
    rows = db.get_prize_settings(chat_id)
    chance = get_cached_message_ticket_chance(context, chat_id)
    pack_booster_bonus = get_cached_pack_booster_bonus_chance(context, chat_id)
    pack_booster_duration = format_duration_text(get_cached_pack_booster_duration_minutes(context, chat_id))
    cooldown = get_cached_message_cooldown_seconds(context, chat_id)
    min_length = get_cached_minimum_message_length(context, chat_id)
    season_mode, season_length_days, season_anchor = get_chat_season_config(context, chat_id)
    season_mode_text = season_mode_label(season_mode, season_length_days, season_anchor)
    active_season = db.get_active_chat_season(chat_id, now.isoformat())
    season_history_rows = db.get_chat_season_history(chat_id, limit=20)
    current_config_start = current_season_start_datetime(now, season_mode, season_length_days, season_anchor)
    current_config_end = season_end_datetime(now, season_mode, season_length_days, season_anchor)
    matching_season = None
    for row in season_history_rows:
        row_start_at = row.get("start_at")
        row_start_dt = coerce_display_datetime(row_start_at) if row_start_at else None
        if row_start_dt == current_config_start:
            matching_season = row
            break
    if active_season is None and matching_season is not None:
        latest_end_at = matching_season.get("end_at")
        latest_end_dt = coerce_display_datetime(latest_end_at) if latest_end_at else None
        if (
            latest_end_dt is not None
            and latest_end_dt <= current_config_end
            and latest_end_dt <= now
        ):
            season_mode_text = f"{season_mode_text} (ended)"
    season_start = format_admin_date_label(current_season_start_datetime(now, season_mode, season_length_days, season_anchor))
    next_settlement = format_admin_date_label(next_settlement_datetime(now, season_mode, season_length_days, season_anchor, settings))
    return build_admin_settings_message(
        chat_title,
        rows,
        chance,
        pack_booster_bonus,
        pack_booster_duration,
        cooldown,
        min_length,
        season_mode_text,
        season_start,
        next_settlement,
    )


def coerce_display_datetime(value: datetime | str) -> datetime:
    if isinstance(value, str):
        parsed = datetime.fromisoformat(value)
    else:
        parsed = value
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=DISPLAY_TIMEZONE)
    return parsed.astimezone(DISPLAY_TIMEZONE)


def format_winner_timestamp(timestamp_value: datetime | str) -> str:
    return coerce_display_datetime(timestamp_value).strftime("%Y-%m-%d %H:%M")


def item_display_name(item_name: str) -> str:
    if item_name == PACK_BOOSTER_ITEM_NAME:
        return "Pack Booster"
    if item_name == SEASON_PACK_BOOSTER_ITEM_NAME:
        return "Season Pack Booster"
    return item_name


def is_pack_booster_item(item_name: str) -> bool:
    return item_name in {PACK_BOOSTER_ITEM_NAME, SEASON_PACK_BOOSTER_ITEM_NAME}


def parse_item_grant_command(text: str, command_name: str) -> tuple[str | None, int | None, int | None] | None:
    parts = text.strip().split()
    command_parts = command_name.split()
    command_end = 1 + len(command_parts)
    if len(parts) < command_end or parts[0].lower() != CALL_PREFIX:
        return None
    if [part.lower() for part in parts[1:command_end]] != [part.lower() for part in command_parts]:
        return None
    mention_username: str | None = None
    bonus_override: int | None = None
    duration_minutes: int | None = None
    remaining = parts[command_end:]
    if remaining and remaining[-1].startswith("@"):
        mention_username = remaining[-1]
        remaining = remaining[:-1]
    token_index = 0
    while token_index < len(remaining):
        token = remaining[token_index]
        if token.startswith("@"):
            return None
        parsed_duration = parse_duration_text(token)
        if parsed_duration is None and token_index + 1 < len(remaining):
            parsed_duration = parse_duration_text(f"{token} {remaining[token_index + 1]}")
            if parsed_duration is not None:
                token_index += 1
        if parsed_duration is not None:
            if duration_minutes is not None:
                return None
            duration_minutes = parsed_duration
            token_index += 1
            continue
        if token.isdigit():
            if bonus_override is not None:
                return None
            bonus_override = int(token)
            token_index += 1
            continue
        return None
    return mention_username, bonus_override, duration_minutes


def parse_pack_booster_grant_command(text: str) -> tuple[str | None, int | None, int | None] | None:
    parsed = parse_item_grant_command(text, "pack booster grant")
    if parsed is not None:
        return parsed
    return parse_item_grant_command(text, "Pack Booster지급")


def parse_season_pack_booster_grant_command(text: str) -> tuple[str | None, int | None, int | None] | None:
    parsed = parse_item_grant_command(text, "campaign pack booster grant")
    if parsed is None:
        parsed = parse_item_grant_command(text, "시즌Pack Booster지급")
    if parsed is None:
        return None
    mention_username, bonus_override, duration_minutes = parsed
    if duration_minutes is not None:
        return None
    return mention_username, bonus_override, None


def parse_operator_delegate_command(text: str, action: str) -> tuple[int, str] | None:
    parts = text.strip().split()
    if len(parts) != 4 or parts[0] != CALL_PREFIX or parts[1] != action:
        return None
    try:
        chat_id = int(parts[2])
    except ValueError:
        return None
    username = parts[3]
    if not username.startswith("@"):
        return None
    return chat_id, username


def normalize_winners_period(period_text: str | None) -> str:
    mapping = {
        None: "all",
        "": "all",
        "전체": "all",
        "시즌": "season",
        "주간": "weekly",
        "월간": "monthly",
        "all": "all",
        "campaign": "season",
        "season": "season",
        "weekly": "weekly",
        "monthly": "monthly",
    }
    return mapping.get(period_text, "all")


def winners_period_label(period: str) -> str:
    labels = {"all": "all", "season": "campaign", "weekly": "weekly", "monthly": "monthly"}
    return labels.get(period, "all")


def format_season_period_label(start_at: datetime, end_at: datetime) -> str:
    inclusive_end = end_at - timedelta(minutes=1)
    return f"{start_at.month}/{start_at.day} 00:00 ~ {inclusive_end.month}/{inclusive_end.day} 23:59"


def upsert_current_season_history(context: ContextTypes.DEFAULT_TYPE, chat_id: int, now: datetime | None = None) -> None:
    db = get_db(context)
    current = now or datetime.now(get_timezone(context))
    season_mode, season_length_days, season_anchor = get_chat_season_config(context, chat_id)
    start_at = current_season_start_datetime(current, season_mode, season_length_days, season_anchor)
    end_at = season_end_datetime(current, season_mode, season_length_days, season_anchor)
    db.upsert_chat_season_history(
        chat_id,
        season_mode,
        season_length_days,
        start_at.isoformat(),
        end_at.isoformat(),
    )


def build_winner_collection_options(context: ContextTypes.DEFAULT_TYPE, chat_id: int, count: int = 10) -> list[dict]:
    tz = get_timezone(context)
    now = datetime.now(tz)
    db = get_db(context)
    season_mode, season_length_days, season_anchor = get_chat_season_config(context, chat_id)
    current_start = current_season_start_datetime(now, season_mode, season_length_days, season_anchor)
    current_end = season_end_datetime(now, season_mode, season_length_days, season_anchor)
    history_rows = db.get_chat_winner_collection_seasons(
        chat_id,
        current_start.isoformat(),
        current_end.isoformat(),
        limit=max(1, count),
    )
    options: list[dict] = []
    for offset, row in enumerate(history_rows):
        start_at = coerce_display_datetime(row["start_at"])
        end_at = coerce_display_datetime(row["end_at"])
        if offset == 0:
            title = "Current Campaign"
        elif offset == 1:
            title = "Previous Campaign"
        else:
            title = f"{offset} Campaigns Ago"
        options.append(
            {
                "offset": offset,
                "title": title,
                "start_at": start_at,
                "end_at": end_at,
                "period_label": format_season_period_label(start_at, end_at),
            }
        )
    if not any(item["start_at"] == current_start and item["end_at"] == current_end for item in options):
        current_draw_count = db.get_chat_draw_history_count(
            chat_id,
            period="all",
            start_at=current_start.isoformat(),
            end_at=current_end.isoformat(),
        )
        if current_draw_count > 0:
            options.insert(
                0,
                {
                    "offset": 0,
                    "title": "Current Campaign",
                    "start_at": current_start,
                    "end_at": current_end,
                    "period_label": format_season_period_label(current_start, current_end),
                },
            )
    for index, option in enumerate(options):
        option["offset"] = index
        if index == 0:
            option["title"] = "Current Campaign"
        elif index == 1:
            option["title"] = "Previous Campaign"
        else:
            option["title"] = f"{index} Campaigns Ago"
    return options


def resolve_winner_collection_option(context: ContextTypes.DEFAULT_TYPE, chat_id: int, offset: int) -> dict | None:
    options = build_winner_collection_options(context, chat_id, count=max(10, offset + 1))
    for option in options:
        if int(option["offset"]) == int(offset):
            return option
    return options[0] if options else None


def build_winner_collection_picker_message(chat_title: str, options: list[dict]) -> str:
    if not options:
        return (
            "[Renaiss]\n\n"
            f"{chat_title} Winner Collection\n\n"
            "There is no campaign history to collect yet.\n"
            "This list will appear after this community records campaign data."
        )
    lines = ["[Renaiss]", f"{chat_title} Winner Collection", "", "Choose a campaign to collect.", ""]
    for option in options:
        lines.append(f"- {option['title']} : {option['period_label']}")
    return "\n".join(lines)


def build_winner_collection_picker_keyboard(chat_id: int, options: list[dict]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for option in options:
        rows.append(
            [
                InlineKeyboardButton(
                    f"{option['title']} ({option['period_label']})",
                    callback_data=f"panel:winnercollectseason:{chat_id}:{option['offset']}:1",
                )
            ]
        )
    rows.append([InlineKeyboardButton("Settings", callback_data=f"panel:settings:{chat_id}")])
    return InlineKeyboardMarkup(rows)


def build_winner_collection_message(chat_title: str, rows: list[tuple[str, str, int, str]], page: int, option: dict) -> str:
    if not rows:
        return (
            "[Renaiss]\n\n"
            f"{chat_title} Winner Collection\n"
            f"Campaign: {option['title']} ({option['period_label']})\n\n"
            "This campaign has no winner records."
        )
    safe_page = max(1, page)
    lines = [
        "[Renaiss]",
        f"{chat_title} Winner Collection",
        f"Campaign: {option['title']} ({option['period_label']})",
        f"Page {safe_page}",
        "",
    ]
    grouped: dict[int, dict[str, object]] = {}
    for drawn_at, display_name, prize_tier, prize_name in rows:
        bucket = grouped.setdefault(prize_tier, {"prize_name": prize_name, "entries": []})
        entries = bucket["entries"]
        assert isinstance(entries, list)
        entries.append((display_name, format_winner_timestamp(drawn_at)))

    for prize_tier in sorted(grouped):
        prize_name = str(grouped[prize_tier]["prize_name"])
        entries = list(grouped[prize_tier]["entries"])
        lines.append(f"Tier {prize_tier} winners - {prize_name}")
        for display_name, drawn_at in entries:
            lines.append(f"{display_name} - {drawn_at}")
        lines.append("")
    if lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def build_winner_collection_keyboard(chat_id: int, page: int, has_next: bool, offset: int) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    nav_row: list[InlineKeyboardButton] = []
    if page > 1:
        nav_row.append(InlineKeyboardButton("Previous", callback_data=f"panel:winnercollectseason:{chat_id}:{offset}:{page - 1}"))
    if has_next:
        nav_row.append(InlineKeyboardButton("Next", callback_data=f"panel:winnercollectseason:{chat_id}:{offset}:{page + 1}"))
    if nav_row:
        rows.append(nav_row)
    rows.append([InlineKeyboardButton("Campaigns", callback_data=f"panel:winnercollect:{chat_id}")])
    rows.append([InlineKeyboardButton("Settings", callback_data=f"panel:settings:{chat_id}")])
    return InlineKeyboardMarkup(rows)


def resolve_winners_window(context: ContextTypes.DEFAULT_TYPE, chat_id: int, period: str) -> tuple[str | None, str | None]:
    if period != "season":
        return None, None
    tz = get_timezone(context)
    now = datetime.now(tz)
    season_mode, season_length_days, season_anchor = get_chat_season_config(context, chat_id)
    start_at = current_season_start_datetime(now, season_mode, season_length_days, season_anchor)
    end_at = season_end_datetime(now, season_mode, season_length_days, season_anchor)
    return start_at.isoformat(), end_at.isoformat()


def build_winners_page_message(chat_title: str, rows: list[tuple[str, str, int, str]], page: int, period: str) -> str:
    period_label = winners_period_label(period)
    if not rows:
        return f"[Renaiss Collector Console]\n\n{chat_title} has no {period_label} card drops yet."
    safe_page = max(1, page)
    lines = ["[Renaiss Collector Console]", f"{chat_title} Community Drops", f"Period: {period_label} / Page {safe_page}", ""]
    grouped: dict[int, dict[str, object]] = {}
    for drawn_at, display_name, prize_tier, prize_name in rows:
        bucket = grouped.setdefault(prize_tier, {"prize_name": prize_name, "entries": []})
        entries = bucket["entries"]
        assert isinstance(entries, list)
        entries.append((display_name, format_winner_timestamp(drawn_at)))

    for prize_tier in sorted(grouped):
        prize_name = str(grouped[prize_tier]["prize_name"])
        entries = list(grouped[prize_tier]["entries"])
        lines.append(f"Tier {prize_tier} winners - {prize_name}")
        for display_name, drawn_at in entries:
            lines.append(f"{display_name} - {drawn_at}")
        lines.append("")
    if lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def build_public_season_label(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> str:
    tz = get_timezone(context)
    now = datetime.now(tz)
    season_mode, season_length_days, season_anchor = get_chat_season_config(context, chat_id)
    start_at = current_season_start_datetime(now, season_mode, season_length_days, season_anchor)
    end_at = season_end_datetime(now, season_mode, season_length_days, season_anchor)
    inclusive_end = end_at - timedelta(minutes=1)
    return f"{start_at.month}/{start_at.day} 00:00 ~ {inclusive_end.month}/{inclusive_end.day} 23:59"


def build_winners_keyboard(chat_id: int, page: int, has_next: bool, period: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    rows.append([
        InlineKeyboardButton("All", callback_data=f"panel:winners:{chat_id}:all:1"),
        InlineKeyboardButton("Campaign", callback_data=f"panel:winners:{chat_id}:season:1"),
        InlineKeyboardButton("Weekly", callback_data=f"panel:winners:{chat_id}:weekly:1"),
        InlineKeyboardButton("Monthly", callback_data=f"panel:winners:{chat_id}:monthly:1"),
    ])
    nav_row: list[InlineKeyboardButton] = []
    if page > 1:
        nav_row.append(InlineKeyboardButton("Previous", callback_data=f"panel:winners:{chat_id}:{period}:{page - 1}"))
    if has_next:
        nav_row.append(InlineKeyboardButton("Next", callback_data=f"panel:winners:{chat_id}:{period}:{page + 1}"))
    if nav_row:
        rows.append(nav_row)
    rows.append([InlineKeyboardButton("Settings", callback_data=f"panel:settings:{chat_id}")])
    return InlineKeyboardMarkup(rows)


def build_public_winners_keyboard(chat_id: int, owner_id: int, page: int, has_next: bool, period: str, is_admin: bool) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    rows.append([
        InlineKeyboardButton("All", callback_data=f"menu:winners:{chat_id}:{owner_id}:all:1"),
        InlineKeyboardButton("Campaign", callback_data=f"menu:winners:{chat_id}:{owner_id}:season:1"),
        InlineKeyboardButton("Weekly", callback_data=f"menu:winners:{chat_id}:{owner_id}:weekly:1"),
        InlineKeyboardButton("Monthly", callback_data=f"menu:winners:{chat_id}:{owner_id}:monthly:1"),
    ])
    nav_row: list[InlineKeyboardButton] = []
    if page > 1:
        nav_row.append(InlineKeyboardButton("Previous", callback_data=f"menu:winners:{chat_id}:{owner_id}:{period}:{page - 1}"))
    if has_next:
        nav_row.append(InlineKeyboardButton("Next", callback_data=f"menu:winners:{chat_id}:{owner_id}:{period}:{page + 1}"))
    if nav_row:
        rows.append(nav_row)
    rows.append([InlineKeyboardButton("Menu", callback_data=f"menu:home:{chat_id}:{owner_id}")])
    if is_admin:
        rows.append([InlineKeyboardButton("Settings", callback_data=f"menu:settings:{chat_id}:{owner_id}")])
    return InlineKeyboardMarkup(rows)


def get_pending_prize_edit_bucket(context: ContextTypes.DEFAULT_TYPE) -> dict:
    return get_runtime_state(context)["pending_prize_edit"]


def is_missing_message_error(exc: BadRequest) -> bool:
    message = str(exc).lower()
    return "message to delete not found" in message or "message_id_invalid" in message


async def archive_old_panel(context: ContextTypes.DEFAULT_TYPE, chat_id: int, message_id: int | None) -> None:
    if message_id is None:
        return
    try:
        await context.bot.delete_message(chat_id=chat_id, message_id=message_id)
        return
    except BadRequest as exc:
        if is_missing_message_error(exc):
            logger.debug("Old panel message already gone: chat_id=%s message_id=%s", chat_id, message_id)
            return
        logger.debug("Could not delete old panel message, trying archive edit: %s", exc)
    except Exception:
        logger.exception("Failed to delete old panel message")
    try:
        await context.bot.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text="[Renaiss Collector Console]\n\nThis settings panel is outdated. Open the latest settings panel below.",
        )
    except BadRequest as exc:
        if is_missing_message_error(exc):
            logger.debug("Old panel message could not be archived because it is gone: chat_id=%s message_id=%s", chat_id, message_id)
            return
        logger.exception("Failed to archive old panel message")
    except Exception:
        logger.exception("Failed to archive old panel message")


async def delete_message_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    job = context.job
    if job is None or not job.data:
        return
    chat_id = job.data.get("chat_id")
    message_id = job.data.get("message_id")
    if chat_id is None or message_id is None:
        return
    try:
        await context.bot.delete_message(chat_id=chat_id, message_id=message_id)
    except BadRequest as exc:
        error_text = str(exc).lower()
        if is_missing_message_error(exc) or "message can't be deleted" in error_text:
            logger.debug("Auto-delete skipped for chat_id=%s message_id=%s: %s", chat_id, message_id, exc)
            return
        logger.exception("Failed to auto-delete message %s in chat %s", message_id, chat_id)
    except Exception:
        logger.exception("Failed to auto-delete message %s in chat %s", message_id, chat_id)


def schedule_message_deletion(context: ContextTypes.DEFAULT_TYPE, chat_id: int, message_id: int, delay_seconds: int = 60) -> None:
    if context.job_queue is None:
        return
    context.job_queue.run_once(
        delete_message_job,
        when=delay_seconds,
        data={"chat_id": chat_id, "message_id": message_id},
        name=f"delete_message:{chat_id}:{message_id}",
    )


async def reply_text_with_cleanup(
    context: ContextTypes.DEFAULT_TYPE,
    message,
    text: str,
    *,
    reply_markup=None,
    parse_mode=None,
    delay_seconds: int = 120,
):
    sent_message = await message.reply_text(text, reply_markup=reply_markup, parse_mode=parse_mode)
    chat = getattr(message, "chat", None)
    if chat is not None:
        schedule_message_deletion(context, chat.id, sent_message.message_id, delay_seconds=delay_seconds)
    return sent_message


async def reply_photo_with_cleanup(
    context: ContextTypes.DEFAULT_TYPE,
    message,
    photo_path: Path,
    caption: str,
    *,
    reply_markup=None,
    parse_mode=None,
    has_spoiler: bool = False,
    delay_seconds: int = 120,
):
    with photo_path.open("rb") as image_file:
        sent_message = await message.reply_photo(
            image_file,
            caption=caption,
            reply_markup=reply_markup,
            parse_mode=parse_mode,
            has_spoiler=has_spoiler,
        )
    chat = getattr(message, "chat", None)
    if chat is not None:
        schedule_message_deletion(context, chat.id, sent_message.message_id, delay_seconds=delay_seconds)
    return sent_message


def build_item_view(
    chat_id: int,
    item_name: str,
    expires_at: datetime,
    context: ContextTypes.DEFAULT_TYPE,
    bonus_chance: int | None = None,
    item_id: int | None = None,
) -> dict:
    if item_name == PACK_BOOSTER_ITEM_NAME:
        bonus = int(bonus_chance) if bonus_chance is not None else get_cached_pack_booster_bonus_chance(context, chat_id)
        return {
            "id": item_id,
            "item_name": item_name,
            "display_name": "Pack Booster",
            "item_type_text": "Temporary boost item",
            "effect_text": f"+{bonus}% Credit drop chance from chat activity",
            "expires_at_text": format_admin_date_label(expires_at),
            "photo_path": ITEM_ASSET_PATHS.get(item_name),
        }
    if item_name == SEASON_PACK_BOOSTER_ITEM_NAME:
        bonus = int(bonus_chance) if bonus_chance is not None else get_cached_pack_booster_bonus_chance(context, chat_id)
        return {
            "id": item_id,
            "item_name": item_name,
            "display_name": "Campaign Pack Booster",
            "item_type_text": "Campaign boost item",
            "effect_text": f"+{bonus}% Credit drop chance from chat activity",
            "expires_at_text": f"Expires at campaign end ({format_admin_date_label(expires_at)})",
            "photo_path": ITEM_ASSET_PATHS.get(item_name),
        }
    return {
        "id": item_id,
        "item_name": item_name,
        "display_name": item_display_name(item_name),
        "item_type_text": "Item",
        "effect_text": "No effect information available",
        "expires_at_text": format_admin_date_label(expires_at),
        "photo_path": ITEM_ASSET_PATHS.get(item_name),
    }


async def restore_prize_edit_panel(context: ContextTypes.DEFAULT_TYPE, chat_id: int, message_id: int | None, tier: int, chat_title: str) -> None:
    if message_id is None:
        return
    db = get_db(context)
    rows = db.get_prize_settings(chat_id)
    row = next((item for item in rows if int(item["prize_tier"]) == tier), None)
    if row is None:
        await context.bot.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text="[Renaiss Collector Console]\n\nThe selected tier no longer exists.",
            reply_markup=build_prize_selection_keyboard(chat_id, rows),
        )
        return
    await context.bot.edit_message_text(
        chat_id=chat_id,
        message_id=message_id,
        text=build_prize_edit_message(chat_title, row, rows),
        reply_markup=build_prize_edit_keyboard(chat_id, tier),
    )


async def process_pending_prize_edit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    message = update.effective_message
    user = update.effective_user
    chat = update.effective_chat
    if not message or not user or not chat or not message.text:
        return False
    key = (chat.id, user.id)
    bucket = get_pending_prize_edit_bucket(context)
    pending = bucket.get(key)
    if not pending:
        return False

    text = message.text.strip()
    if text.startswith(CALL_PREFIX) and text not in {"\ucde8\uc18c", "\ubb38\ubc29\uad6c \ucde8\uc18c", "Renaiss \ucde8\uc18c"}:
        bucket.pop(key, None)
        return False
    tier = int(pending["tier"])
    field = pending["field"]
    panel_message_id = pending.get("message_id")
    target_chat_id = int(pending.get("target_chat_id", chat.id))
    db = get_db(context)
    chat_title = resolve_chat_title(db, target_chat_id)

    if text in {"\ucde8\uc18c", "\ubb38\ubc29\uad6c \ucde8\uc18c"}:
        bucket.pop(key, None)
        await message.reply_text(f"Tier {tier} edit canceled.")
        await archive_old_panel(context, chat.id, panel_message_id)
        rows = db.get_prize_settings(target_chat_id)
        row = next((item for item in rows if int(item["prize_tier"]) == tier), None)
        if row is None:
            await message.reply_text(
                "[Renaiss Collector Console]\n\nThe selected tier no longer exists.",
                reply_markup=build_prize_selection_keyboard(target_chat_id, rows),
            )
        else:
            await message.reply_text(
                build_prize_edit_message(chat_title, row, rows),
                reply_markup=build_prize_edit_keyboard(target_chat_id, tier),
            )
        return True

    if field == "name":
        db.set_prize_name(target_chat_id, tier, text)
        bucket.pop(key, None)
        await message.reply_text(f"Tier {tier} card name changed to '{text}'.")
    elif field == "weight":
        try:
            parsed_weight = parse_percentage_text(text)
        except Exception:
            parsed_weight = None
        if parsed_weight is None:
            await message.reply_text("Enter the chance as a number, for example 0.5.")
            return True
        weight = parsed_weight
        rows = db.get_prize_settings(target_chat_id)
        rebalanced = rebalance_percentages(rows, tier, weight)
        if rebalanced is None:
            await message.reply_text("Automatic chance rebalancing failed. Try again.")
            return True
        tiers = get_prize_tiers(rows)
        for current_tier, current_weight in zip(tiers, rebalanced):
            db.set_prize_weight(target_chat_id, current_tier, current_weight)
        bucket.pop(key, None)
        await message.reply_text(
            f"Tier {tier} Card Drop Chance is now {format_percentage_value(weight)}; "
            "the remaining tiers were rebalanced automatically."
        )
    elif field == "stock":
        if text == "\ubb34\uc81c\ud55c":
            stock = None
        else:
            try:
                stock = int(text)
            except ValueError:
                await message.reply_text("Enter stock as a number or 'unlimited'.")
                return True
            if stock < 0:
                await message.reply_text("Stock must be at least 0.")
                return True
        db.set_prize_stock(target_chat_id, tier, stock)
        bucket.pop(key, None)
        stock_text = "unlimited" if stock is None else str(stock)
        await message.reply_text(f"Tier {tier} total stock changed to {stock_text}.")
    elif field == "stock_add":
        try:
            stock = int(text)
        except ValueError:
            await message.reply_text("Enter the stock amount to add as a number.")
            return True
        if stock < 0:
            await message.reply_text("The stock amount to add must be at least 0.")
            return True
        db.add_prize_stock(target_chat_id, tier, stock)
        bucket.pop(key, None)
        await message.reply_text(f"Added {stock} units to Tier {tier} remaining stock.")
    elif field == "stock_remove":
        try:
            stock = int(text)
        except ValueError:
            await message.reply_text("Enter the stock amount to remove as a number.")
            return True
        if stock < 0:
            await message.reply_text("The stock amount to remove must be at least 0.")
            return True
        db.remove_prize_stock(target_chat_id, tier, stock)
        bucket.pop(key, None)
        await message.reply_text(f"Removed {stock} units from Tier {tier} remaining stock.")
    else:
        bucket.pop(key, None)
        return False

    rows = db.get_prize_settings(target_chat_id)
    row = next((item for item in rows if int(item["prize_tier"]) == tier), None)
    if row is None:
        await message.reply_text(
            "[Renaiss Collector Console]\n\nThe selected tier no longer exists.",
            reply_markup=build_prize_selection_keyboard(target_chat_id, rows),
        )
    else:
        await message.reply_text(
            build_prize_edit_message(chat_title, row, rows),
            reply_markup=build_prize_edit_keyboard(target_chat_id, tier),
        )
    return True


async def process_pending_quick_setup(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    message = update.effective_message
    user = update.effective_user
    chat = update.effective_chat
    if not message or not user or not chat or not message.text:
        return False
    key = (chat.id, user.id)
    bucket = get_pending_setup_bucket(context)
    pending = bucket.get(key)
    if not pending:
        return False

    text = message.text.strip()
    if text.startswith(CALL_PREFIX) and text not in {"\ucde8\uc18c", "\ubb38\ubc29\uad6c \ucde8\uc18c", "Renaiss \ucde8\uc18c"}:
        bucket.pop(key, None)
        return False
    if text in {"취소", "Renaiss 취소"}:
        bucket.pop(key, None)
        await message.reply_text("Quick tier setup canceled.")
        return True

    if pending["stage"] == "name":
        pending["name"] = text
        pending["stage"] = "weight"
        await message.reply_text(
            f"Tier {pending['tier']} card name saved as '{text}'.\nNow enter the chance as a number, for example 0.5."
        )
        return True

    if pending["stage"] == "weight":
        weight = parse_percentage_text(text)
        if weight is None:
            await message.reply_text("Enter a chance from 0.0 to 100.0, for example 0.5.")
            return True
        pending["weight"] = weight
        pending["stage"] = "stock"
        await message.reply_text("Now enter stock as a number or 'unlimited'.")
        return True

    if pending["stage"] == "stock":
        if text == "무제한":
            stock = None
        else:
            try:
                stock = int(text)
            except ValueError:
                await message.reply_text("Enter stock as a number or 'unlimited'.")
                return True
            if stock < 0:
                await message.reply_text("Stock must be at least 0.")
                return True
        db = get_db(context)
        tier = int(pending["tier"])
        name = pending["name"]
        weight = int(pending["weight"])
        target_chat_id = int(pending.get("target_chat_id", chat.id))
        db.add_prize_tier(target_chat_id, tier)
        db.set_prize_name(target_chat_id, tier, name)
        db.set_prize_stock(target_chat_id, tier, stock)
        rows = db.get_prize_settings(target_chat_id)
        rebalanced = rebalance_percentages(rows, tier, weight)
        if rebalanced is None:
            bucket.pop(key, None)
            await message.reply_text("Quick tier setup could not finish because chance rebalancing failed.")
            return True
        tiers = get_prize_tiers(rows)
        for current_tier, current_weight in zip(tiers, rebalanced):
            db.set_prize_weight(target_chat_id, current_tier, current_weight)
        bucket.pop(key, None)
        stock_text = "unlimited" if stock is None else str(stock)
        await message.reply_text(
            f"Tier {tier} quick setup is complete.\n"
            f"- Card name: {name}\n"
            f"- Chance: {format_percentage_value(weight)}\n"
            f"- Stock: {stock_text}"
        )
        await message.reply_text(
            build_admin_settings_text(context, target_chat_id, resolve_chat_title(db, target_chat_id)),
            reply_markup=build_settings_keyboard(target_chat_id),
        )
        return True

    bucket.pop(key, None)
    return False


def get_settings(context: ContextTypes.DEFAULT_TYPE) -> Settings:
    return context.application.bot_data["settings"]


def get_timezone(context: ContextTypes.DEFAULT_TYPE) -> ZoneInfo:
    return context.application.bot_data["tz"]


def get_runtime_state(context: ContextTypes.DEFAULT_TYPE) -> dict:
    state = context.application.bot_data.setdefault(
        "runtime_state",
        {
            "message_cooldowns": {},
            "command_cooldowns": {},
            "button_cooldowns": {},
            "admin_cache": {},
            "menu_draw_cooldowns": {},
            "pending_quick_setup": {},
            "pending_prize_edit": {},
            "message_ticket_chance_cache": {},
            "pack_booster_bonus_cache": {},
            "pack_booster_duration_cache": {},
            "pack_booster_item_cache": {},
            "message_cooldown_override_cache": {},
            "minimum_message_length_override_cache": {},
            "manager_whitelist_cache": {},
            "operator_delegate_cache": {},
            "sender_grant_profile_cache": {},
            "selected_admin_chat": {},
            "locked_draw_messages": set(),
            "metric_buffer": {"global": {}, "chat": {}},
            "daily_metric_buffer": {"metrics": {}, "active_users": {}},
            "metrics": {
                "started_at": datetime.now(get_timezone(context)).isoformat(timespec="seconds"),
                "messages_counted": 0,
                "command_requests": 0,
                "button_requests": 0,
                "draw_requests": 0,
                "draw_success": 0,
                "admin_denied": 0,
                "rate_limited": 0,
            },
        },
    )
    state.setdefault("message_cooldowns", {})
    state.setdefault("command_cooldowns", {})
    state.setdefault("button_cooldowns", {})
    state.setdefault("admin_cache", {})
    state.setdefault("menu_draw_cooldowns", {})
    state.setdefault("pending_quick_setup", {})
    state.setdefault("pending_prize_edit", {})
    state.setdefault("season_length_days_cache", {})
    state.setdefault("chat_whitelist_cache", {})
    state.setdefault("manager_whitelist_cache", {})
    state.setdefault("operator_delegate_cache", {})
    state.setdefault("sender_grant_profile_cache", {})
    state.setdefault("selected_admin_chat", {})
    state.setdefault("pack_booster_bonus_cache", {})
    state.setdefault("pack_booster_duration_cache", {})
    state.setdefault("pack_booster_item_cache", {})
    state.setdefault("locked_draw_messages", set())
    state.setdefault("metric_buffer", {"global": {}, "chat": {}})
    state.setdefault("daily_metric_buffer", {"metrics": {}, "active_users": {}})
    state.setdefault(
        "metrics",
        {
            "started_at": datetime.now(get_timezone(context)).isoformat(timespec="seconds"),
            "messages_counted": 0,
            "command_requests": 0,
            "button_requests": 0,
            "draw_requests": 0,
            "draw_success": 0,
            "admin_denied": 0,
            "rate_limited": 0,
        },
    )
    return state


def daily_metric_date(context: ContextTypes.DEFAULT_TYPE, occurred_at: datetime | None = None) -> str:
    event_time = occurred_at or datetime.now(get_timezone(context))
    return event_time.astimezone(get_timezone(context)).date().isoformat()


def increment_daily_metric(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    metric: str,
    amount: int = 1,
    occurred_at: datetime | None = None,
) -> None:
    if amount == 0:
        return
    state = get_runtime_state(context)
    metric_date = daily_metric_date(context, occurred_at)
    buffer = state.setdefault("daily_metric_buffer", {"metrics": {}, "active_users": {}})
    chat_bucket = buffer.setdefault("metrics", {}).setdefault(chat_id, {})
    date_bucket = chat_bucket.setdefault(metric_date, {})
    date_bucket[metric] = date_bucket.get(metric, 0) + amount


def mark_daily_active_user(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    user_id: int,
    occurred_at: datetime | None = None,
) -> None:
    state = get_runtime_state(context)
    metric_date = daily_metric_date(context, occurred_at)
    buffer = state.setdefault("daily_metric_buffer", {"metrics": {}, "active_users": {}})
    chat_bucket = buffer.setdefault("active_users", {}).setdefault(chat_id, {})
    date_bucket = chat_bucket.setdefault(metric_date, set())
    date_bucket.add(user_id)


def is_rate_limited(bucket: dict, key: tuple, now: datetime, cooldown_seconds: int) -> bool:
    last_seen = bucket.get(key)
    return last_seen is not None and now - last_seen < timedelta(seconds=cooldown_seconds)


def touch_rate_limit(bucket: dict, key: tuple, now: datetime) -> None:
    bucket[key] = now


def increment_metric(
    context: ContextTypes.DEFAULT_TYPE,
    metric: str,
    amount: int = 1,
    chat_id: int | None = None,
    persist: bool = True,
) -> None:
    state = get_runtime_state(context)
    metrics = state["metrics"]
    metrics[metric] = metrics.get(metric, 0) + amount
    if not persist:
        return
    buffer = state["metric_buffer"]
    global_buffer = buffer.setdefault("global", {})
    global_buffer[metric] = global_buffer.get(metric, 0) + amount
    if chat_id is not None:
        chat_buffer = buffer.setdefault("chat", {}).setdefault(chat_id, {})
        chat_buffer[metric] = chat_buffer.get(metric, 0) + amount
        if metric in DAILY_OPERATIONAL_METRICS:
            increment_daily_metric(context, chat_id, metric, amount)


def flush_metric_buffer(context: ContextTypes.DEFAULT_TYPE) -> None:
    state = get_runtime_state(context)
    buffer = state["metric_buffer"]
    global_metrics = dict(buffer.get("global", {}))
    chat_metrics = {chat_id: dict(metrics) for chat_id, metrics in buffer.get("chat", {}).items()}
    if not global_metrics and not chat_metrics:
        return
    state["metric_buffer"] = {"global": {}, "chat": {}}
    payload = {"global": global_metrics, "chat": chat_metrics}
    try:
        get_db(context).flush_metric_buffer(payload)
    except Exception:
        pending = state["metric_buffer"]
        for metric_name, amount in payload["global"].items():
            pending["global"][metric_name] = pending["global"].get(metric_name, 0) + amount
        for buffered_chat_id, metrics in payload["chat"].items():
            chat_bucket = pending["chat"].setdefault(buffered_chat_id, {})
            for metric_name, amount in metrics.items():
                chat_bucket[metric_name] = chat_bucket.get(metric_name, 0) + amount
        logger.exception("Failed to flush metric buffer")


def flush_daily_metric_buffer(context: ContextTypes.DEFAULT_TYPE) -> None:
    state = get_runtime_state(context)
    buffer = state.setdefault("daily_metric_buffer", {"metrics": {}, "active_users": {}})
    daily_metrics = {
        chat_id: {metric_date: dict(metrics) for metric_date, metrics in dates.items()}
        for chat_id, dates in buffer.get("metrics", {}).items()
    }
    active_users = {
        chat_id: {metric_date: set(user_ids) for metric_date, user_ids in dates.items()}
        for chat_id, dates in buffer.get("active_users", {}).items()
    }
    if not daily_metrics and not active_users:
        return
    state["daily_metric_buffer"] = {"metrics": {}, "active_users": {}}
    payload = {"metrics": daily_metrics, "active_users": active_users}
    try:
        get_db(context).flush_daily_metric_buffer(payload)
    except Exception:
        pending = state["daily_metric_buffer"]
        for chat_id, dates in payload["metrics"].items():
            pending_chat = pending["metrics"].setdefault(chat_id, {})
            for metric_date, metrics in dates.items():
                pending_date = pending_chat.setdefault(metric_date, {})
                for metric_name, amount in metrics.items():
                    pending_date[metric_name] = pending_date.get(metric_name, 0) + amount
        for chat_id, dates in payload["active_users"].items():
            pending_chat = pending["active_users"].setdefault(chat_id, {})
            for metric_date, user_ids in dates.items():
                pending_date = pending_chat.setdefault(metric_date, set())
                pending_date.update(user_ids)
        logger.exception("Failed to flush daily metric buffer")

def should_count_message(context: ContextTypes.DEFAULT_TYPE, db: Database, settings: Settings, chat_id: int, user_id: int, message_text: str, now: datetime) -> bool:
    normalized = normalize_message_text(message_text)
    minimum_length = get_cached_minimum_message_length(context, chat_id)
    if len(normalized) < minimum_length:
        return False
    state = get_runtime_state(context)
    key = (chat_id, user_id)
    message_cooldowns = state["message_cooldowns"]
    cooldown_seconds = get_cached_message_cooldown_seconds(context, chat_id)
    if is_rate_limited(message_cooldowns, key, now, cooldown_seconds):
        return False
    last_counted_at_text = db.get_last_counted_at(chat_id, user_id)
    if not last_counted_at_text:
        return True
    last_counted_at = datetime.fromisoformat(last_counted_at_text)
    touch_rate_limit(message_cooldowns, key, last_counted_at)
    return now - last_counted_at >= timedelta(seconds=cooldown_seconds)


def mark_message_counted(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int, now: datetime) -> None:
    state = get_runtime_state(context)
    touch_rate_limit(state["message_cooldowns"], (chat_id, user_id), now)


def allow_command_action(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int, action: str) -> bool:
    settings = get_settings(context)
    now = datetime.now(get_timezone(context))
    state = get_runtime_state(context)
    key = (chat_id, user_id, action)
    if is_rate_limited(state["command_cooldowns"], key, now, settings.command_cooldown_seconds):
        increment_metric(context, "rate_limited", chat_id=chat_id)
        return False
    touch_rate_limit(state["command_cooldowns"], key, now)
    increment_metric(context, "command_requests", chat_id=chat_id)
    return True


def allow_button_action(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int, action: str) -> bool:
    settings = get_settings(context)
    now = datetime.now(get_timezone(context))
    state = get_runtime_state(context)
    key = (chat_id, user_id, action)
    if is_rate_limited(state["button_cooldowns"], key, now, settings.button_cooldown_seconds):
        increment_metric(context, "rate_limited", chat_id=chat_id)
        return False
    touch_rate_limit(state["button_cooldowns"], key, now)
    increment_metric(context, "button_requests", chat_id=chat_id)
    return True


async def is_admin_user(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int) -> bool:
    state = get_runtime_state(context)
    settings = get_settings(context)
    now = datetime.now(get_timezone(context))
    key = (chat_id, user_id)
    cached = state["admin_cache"].get(key)
    if cached and now - cached[1] < timedelta(seconds=settings.admin_cache_seconds):
        return cached[0]
    try:
        member = await context.bot.get_chat_member(chat_id, user_id)
    except (BadRequest, NetworkError) as exc:
        if "chat_admin_required" in str(exc).lower():
            state["admin_cache"][key] = (False, now)
            logger.debug("Could not verify admin status for chat %s user %s: %s", chat_id, user_id, exc)
            return False
        raise
    allowed = member.status in {"administrator", "creator"}
    state["admin_cache"][key] = (allowed, now)
    return allowed


async def ensure_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return False
    if not await is_admin_user(context, chat.id, user.id):
        increment_metric(context, "admin_denied", chat_id=chat.id)
        await message.reply_text("Only admins can use this feature.")
        return False
    return True


def is_manager_whitelist_enforced(context: ContextTypes.DEFAULT_TYPE) -> bool:
    return len(get_settings(context).superadmin_ids) > 0


async def is_config_manager(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int) -> bool:
    if is_superadmin_user(context, user_id):
        return True
    if not is_manager_whitelist_enforced(context):
        return True
    return get_cached_manager_whitelist_enabled(context, chat_id, user_id)


async def has_chat_settings_access(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int) -> bool:
    if is_superadmin_user(context, user_id):
        return True
    if get_cached_operator_delegate_enabled(context, chat_id, user_id):
        return True
    return await is_admin_user(context, chat_id, user_id)


async def has_dm_settings_access(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int) -> bool:
    if is_superadmin_user(context, user_id):
        return True
    if get_cached_manager_whitelist_enabled(context, chat_id, user_id):
        return True
    if get_cached_operator_delegate_enabled(context, chat_id, user_id):
        return True
    return await is_admin_user(context, chat_id, user_id)


def set_selected_admin_chat(context: ContextTypes.DEFAULT_TYPE, user_id: int, chat_id: int) -> None:
    get_runtime_state(context).setdefault("selected_admin_chat", {})[int(user_id)] = int(chat_id)


def get_selected_admin_chat(context: ContextTypes.DEFAULT_TYPE, user_id: int) -> int | None:
    return get_runtime_state(context).setdefault("selected_admin_chat", {}).get(int(user_id))


def chat_scope_label(update: Update, chat_title: str) -> str:
    chat = update.effective_chat
    if chat and chat.type == ChatType.PRIVATE:
        return f"{chat_title} community"
    return "This community"


async def resolve_admin_target_chat(update: Update, context: ContextTypes.DEFAULT_TYPE, require_message: bool = True) -> tuple[int, str] | None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user:
        return None
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP}:
        return chat.id, chat_title_from_update(update)
    if chat.type != ChatType.PRIVATE:
        if require_message and message:
            await message.reply_text("This feature is available in group chats or private chats.")
        return None
    selected_chat_id = get_selected_admin_chat(context, user.id)
    if selected_chat_id is None:
        if require_message and message:
            await message.reply_text("In DM, send renaiss settings first and choose a community to manage.")
        return None
    if not await has_dm_settings_access(context, selected_chat_id, user.id):
        if require_message and message:
            await message.reply_text("You do not have settings access for the selected community.")
        return None
    return selected_chat_id, resolve_chat_title(db, selected_chat_id)


async def ensure_config_manager(update: Update, context: ContextTypes.DEFAULT_TYPE, chat_id: int | None = None) -> bool:
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    target_chat_id = chat_id if chat_id is not None else (chat.id if chat else None)
    if target_chat_id is None or not user:
        return False
    if await is_config_manager(context, target_chat_id, user.id):
        return True
    increment_metric(context, "admin_denied", chat_id=target_chat_id)
    if message:
        title = resolve_chat_title(get_db(context), target_chat_id)
        await message.reply_text(f"Only a Renaiss manager allowlisted for {chat_scope_label(update, title)} can use this feature.")
    return False


async def ensure_chat_allowed(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    allow_superadmin_override: bool = False,
    reply_when_blocked: bool = True,
) -> bool:
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user:
        return False
    if not is_whitelist_enforced(context):
        return True
    if chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP}:
        return True
    if get_cached_chat_whitelist_enabled(context, chat.id):
        return True
    if allow_superadmin_override and is_superadmin_user(context, user.id):
        return True
    if reply_when_blocked and message:
        await message.reply_text("This community is not enabled for the Renaiss demo yet.")
    return False


def build_draw_keyboard(chat_id: int, user_id: int) -> InlineKeyboardMarkup:
    rows = []
    for start in range(0, BOARD_SIZE, BOARD_COLUMNS):
        row = []
        for index in range(start, start + BOARD_COLUMNS):
            row.append(InlineKeyboardButton(f"Slot {index + 1}", callback_data=f"draw:{chat_id}:{user_id}:{index}"))
        rows.append(row)
    rows.append(
        [
            InlineKeyboardButton("Open 5", callback_data=f"drawmulti:{chat_id}:{user_id}:5"),
            InlineKeyboardButton("Open 10", callback_data=f"drawmulti:{chat_id}:{user_id}:10"),
        ]
    )
    return InlineKeyboardMarkup(rows)


def build_settings_keyboard(chat_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Cards", callback_data=f"panel:prizes:{chat_id}"), InlineKeyboardButton("Ranking", callback_data=f"panel:rankmenu:{chat_id}")],
        [InlineKeyboardButton("Winners", callback_data=f"panel:winners:{chat_id}")],
        [InlineKeyboardButton("Collect Winners", callback_data=f"panel:winnercollect:{chat_id}")],
        [InlineKeyboardButton("Item Holders", callback_data=f"panel:itemholders:{chat_id}"), InlineKeyboardButton("Item Log", callback_data=f"panel:itemlogs:{chat_id}:1")],
        [InlineKeyboardButton("Add Tier", callback_data=f"panel:tierup:{chat_id}"), InlineKeyboardButton("Remove Tier", callback_data=f"panel:tierdown:{chat_id}")],
        [InlineKeyboardButton("Quick Add Tier", callback_data=f"panel:tierquick:{chat_id}")],
        [InlineKeyboardButton("Card Setup Guide", callback_data=f"panel:prizeguide:{chat_id}")],
        [InlineKeyboardButton("Operator Help", callback_data=f"panel:adminhelp:{chat_id}"), InlineKeyboardButton("Refresh Settings", callback_data=f"panel:settings:{chat_id}")],
    ])


def build_admin_chat_picker_keyboard(rows: list[tuple[int, str]]) -> InlineKeyboardMarkup:
    keyboard_rows: list[list[InlineKeyboardButton]] = []
    for chat_id, title in rows:
        keyboard_rows.append([InlineKeyboardButton(title, callback_data=f"panel:open:{chat_id}")])
    return InlineKeyboardMarkup(keyboard_rows)


def build_admin_chat_picker_message(rows: list[tuple[int, str]]) -> str:
    if not rows:
        return "[Renaiss Collector Console]\n\nNo communities are available to manage.\nUse the bot in a community first and confirm that you have admin access."
    lines = ["[Renaiss Collector Console]", "", "Choose a community to manage.", ""]
    for index, (_chat_id, title) in enumerate(rows, start=1):
        lines.append(f"{index}. {title}")
    return "\n".join(lines)


def build_panel_rank_keyboard(chat_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Campaign Ranking", callback_data=f"panel:rankseason:{chat_id}"), InlineKeyboardButton("All-time Ranking", callback_data=f"panel:rankall:{chat_id}")],
        [InlineKeyboardButton("Settings", callback_data=f"panel:settings:{chat_id}")],
    ])


def calculate_prize_percentages(rows: list[dict]) -> dict[int, float]:
    weights = {int(row["prize_tier"]): max(0, int(row.get("prize_weight", 0))) for row in rows}
    total = sum(weights.values())
    if total <= 0:
        return {tier: 0.0 for tier in weights}
    return {tier: (weight / total) * 100 for tier, weight in weights.items()}


def format_prize_stock(total: int | None, remaining: int | None) -> str:
    if total is None:
        return "unlimited"
    if remaining is None:
        remaining = total
    return f"{remaining}/{total}"


def format_duplicate_win_blocked(blocked: bool) -> str:
    return "Enabled" if blocked else "Disabled"


def current_season_started_at(tz: ZoneInfo) -> str:
    now = datetime.now(tz)
    start = now - timedelta(days=now.weekday())
    start = start.replace(hour=0, minute=0, second=0, microsecond=0)
    return start.isoformat()


def season_mode_label(season_mode: str, season_length_days: int, season_anchor: datetime | None = None) -> str:
    if season_mode == "monthly":
        return "Monthly"
    if season_mode == "custom":
        if season_anchor is not None:
            inclusive_end = season_anchor + timedelta(days=max(1, season_length_days)) - timedelta(days=1)
            return f"Custom ({season_anchor.month}/{season_anchor.day}~{inclusive_end.month}/{inclusive_end.day})"
        return f"Custom ({season_length_days} days)"
    return "Weekly"


def parse_season_text(text: str, custom_days: int | None = None) -> tuple[str, int] | None:
    if text == "\uc8fc\uac04":
        return "weekly", 7
    if text == "\uc6d4\uac04":
        return "monthly", 30
    if text == "\uc9c1\uc811" and custom_days is not None and 1 <= int(custom_days) <= 365:
        return "custom", int(custom_days)
    return None


def parse_custom_season_range(text: str, tz: ZoneInfo, now: datetime | None = None) -> tuple[datetime, int] | None:
    current = now or datetime.now(tz)
    normalized = text.strip().replace(" ", "")
    patterns = [
        re.compile(r"^(\d{1,2})월(\d{1,2})일~(\d{1,2})월(\d{1,2})일$"),
        re.compile(r"^(\d{1,2})/(\d{1,2})~(\d{1,2})/(\d{1,2})$"),
        re.compile(r"^(\d{1,2})-(\d{1,2})~(\d{1,2})-(\d{1,2})$"),
    ]
    match = None
    for pattern in patterns:
        match = pattern.fullmatch(normalized)
        if match:
            break
    if not match:
        return None
    try:
        start_month, start_day, end_month, end_day = [int(value) for value in match.groups()]
        start = datetime(current.year, start_month, start_day, tzinfo=tz)
        end = datetime(current.year, end_month, end_day, tzinfo=tz)
    except ValueError:
        return None
    if end <= start:
        end = end.replace(year=end.year + 1)
    season_length_days = (end.date() - start.date()).days + 1
    if season_length_days < 1 or season_length_days > 366:
        return None
    return start.replace(hour=0, minute=0, second=0, microsecond=0), season_length_days


def get_cached_season_mode(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> str:
    state = get_runtime_state(context)
    cache = state.setdefault("season_mode_cache", {})
    cached = cache.get(chat_id)
    if cached is not None:
        return str(cached)
    db = get_db(context)
    raw_mode = db.get_chat_setting_int(chat_id, "season_mode_type", -1)
    if raw_mode == 1:
        mode = "monthly"
    elif raw_mode == 2:
        mode = "custom"
    elif raw_mode == 0:
        mode = "weekly"
    else:
        legacy_days = db.get_chat_setting_int(chat_id, "season_length_days", 7)
        mode = "monthly" if int(legacy_days) == 30 else "weekly"
    cache[chat_id] = mode
    return mode


def set_cached_season_mode(context: ContextTypes.DEFAULT_TYPE, chat_id: int, season_mode: str) -> None:
    get_runtime_state(context).setdefault("season_mode_cache", {})[chat_id] = str(season_mode)


def get_cached_season_length_days(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> int:
    state = get_runtime_state(context)
    cache = state.setdefault("season_length_days_cache", {})
    cached = cache.get(chat_id)
    if cached is not None:
        return int(cached)
    db = get_db(context)
    season_mode = get_cached_season_mode(context, chat_id)
    if season_mode == "monthly":
        value = 30
    elif season_mode == "weekly":
        value = 7
    else:
        value = db.get_chat_setting_int(chat_id, "season_length_days", 14)
    cache[chat_id] = value
    return int(value)


def set_cached_season_length_days(context: ContextTypes.DEFAULT_TYPE, chat_id: int, value: int) -> None:
    get_runtime_state(context).setdefault("season_length_days_cache", {})[chat_id] = int(value)


def get_cached_season_anchor_datetime(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> datetime | None:
    state = get_runtime_state(context)
    cache = state.setdefault("season_anchor_cache", {})
    if chat_id in cache:
        return cache[chat_id]
    anchor_ymd = get_db(context).get_chat_setting_int(chat_id, "season_anchor_ymd", 0)
    if anchor_ymd <= 0:
        cache[chat_id] = None
        return None
    tz = get_timezone(context)
    anchor = datetime.strptime(str(anchor_ymd), "%Y%m%d").replace(tzinfo=tz)
    cache[chat_id] = anchor
    return anchor


def set_cached_season_anchor_datetime(context: ContextTypes.DEFAULT_TYPE, chat_id: int, anchor: datetime | None) -> None:
    get_runtime_state(context).setdefault("season_anchor_cache", {})[chat_id] = anchor


def get_chat_season_config(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> tuple[str, int, datetime | None]:
    return (
        get_cached_season_mode(context, chat_id),
        get_cached_season_length_days(context, chat_id),
        get_cached_season_anchor_datetime(context, chat_id),
    )


def current_season_started_at_for_chat(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> str:
    tz = get_timezone(context)
    season_mode, season_length_days, season_anchor = get_chat_season_config(context, chat_id)
    season_start = season_start_datetime(datetime.now(tz), season_length_days, season_mode, season_anchor)
    return season_start.isoformat()


def is_settlement_day(now: datetime, season_mode: str, season_length_days: int, season_anchor: datetime | None = None) -> bool:
    if season_mode == "monthly":
        return now.day == 1
    if season_mode == "weekly":
        return now.weekday() == 0
    current_start = season_start_datetime(now, season_length_days, season_mode, season_anchor)
    return current_start.date() == now.date()


def format_admin_date_label(value: datetime | str) -> str:
    return coerce_display_datetime(value).strftime("%Y-%m-%d %H:%M")


def current_season_start_datetime(now: datetime, season_mode: str, season_length_days: int, season_anchor: datetime | None = None) -> datetime:
    return season_start_datetime(now, season_length_days, season_mode, season_anchor)


def next_settlement_datetime(now: datetime, season_mode: str, season_length_days: int, season_anchor: datetime | None, settings: Settings) -> datetime:
    if season_mode == "monthly":
        if now.month == 12:
            year = now.year + 1
            month = 1
        else:
            year = now.year
            month = now.month + 1
        return now.replace(year=year, month=month, day=1, hour=settings.settlement_hour, minute=settings.settlement_minute, second=0, microsecond=0)

    if season_mode == "weekly":
        days_until_monday = (7 - now.weekday()) % 7
        candidate = now + timedelta(days=days_until_monday)
        candidate = candidate.replace(hour=settings.settlement_hour, minute=settings.settlement_minute, second=0, microsecond=0)
        if candidate <= now:
            candidate = candidate + timedelta(days=7)
        return candidate

    candidate = season_start_datetime(now, season_length_days, season_mode, season_anchor) + timedelta(days=max(1, season_length_days))
    candidate = candidate.replace(hour=settings.settlement_hour, minute=settings.settlement_minute, second=0, microsecond=0)
    if candidate <= now:
        candidate = candidate + timedelta(days=max(1, season_length_days))
    return candidate


def season_end_datetime(now: datetime, season_mode: str, season_length_days: int, season_anchor: datetime | None = None) -> datetime:
    if season_mode == "monthly":
        if now.month == 12:
            return now.replace(year=now.year + 1, month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        return now.replace(month=now.month + 1, day=1, hour=0, minute=0, second=0, microsecond=0)
    if season_mode == "weekly":
        start = season_start_datetime(now, season_length_days, season_mode, season_anchor)
        return start + timedelta(days=7)
    return season_start_datetime(now, season_length_days, season_mode, season_anchor) + timedelta(days=max(1, season_length_days))


def build_prize_selection_keyboard(chat_id: int, rows: list[dict]) -> InlineKeyboardMarkup:
    tiers = get_prize_tiers(rows)
    keyboard_rows: list[list[InlineKeyboardButton]] = []
    current_row: list[InlineKeyboardButton] = []
    for tier in tiers:
        current_row.append(InlineKeyboardButton(f"Tier {tier}", callback_data=f"panel:prizepick:{chat_id}:{tier}"))
        if len(current_row) == 3:
            keyboard_rows.append(current_row)
            current_row = []
    if current_row:
        keyboard_rows.append(current_row)
    keyboard_rows.append([InlineKeyboardButton("Settings", callback_data=f"panel:settings:{chat_id}")])
    return InlineKeyboardMarkup(keyboard_rows)


def build_prize_edit_keyboard(chat_id: int, tier: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Edit Card Name", callback_data=f"panel:editname:{chat_id}:{tier}"), InlineKeyboardButton("Edit Chance", callback_data=f"panel:editweight:{chat_id}:{tier}")],
        [InlineKeyboardButton("Edit Total Stock", callback_data=f"panel:editstock:{chat_id}:{tier}")],
        [InlineKeyboardButton("Add Stock", callback_data=f"panel:editstockadd:{chat_id}:{tier}"), InlineKeyboardButton("Remove Stock", callback_data=f"panel:editstockremove:{chat_id}:{tier}")],
        [InlineKeyboardButton("Reset Stock", callback_data=f"panel:editstockresetask:{chat_id}:{tier}")],
        [InlineKeyboardButton("Block Duplicate Wins", callback_data=f"panel:editduplicate:{chat_id}:{tier}")],
        [InlineKeyboardButton("Card List", callback_data=f"panel:prizes:{chat_id}")],
        [InlineKeyboardButton("Settings", callback_data=f"panel:settings:{chat_id}")],
    ])


def build_prize_stock_reset_confirm_message(chat_title: str, row: dict, rows: list[dict]) -> str:
    tier = int(row["prize_tier"])
    stock_text = format_prize_stock(row.get("prize_stock_total"), row.get("prize_stock_remaining"))
    return (
        f"[Renaiss Collector Console]\n\n"
        f"{chat_title} Tier {tier} Stock Reset\n\n"
        f"Current stock: {stock_text}\n"
        f"Card name: {row['prize_name']}\n\n"
        f"Reset tier {tier} stock to its initial state?\n"
        "Resetting makes remaining stock equal to total stock."
    )


def build_prize_stock_reset_confirm_keyboard(chat_id: int, tier: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Confirm Reset", callback_data=f"panel:editstockresetconfirm:{chat_id}:{tier}"), InlineKeyboardButton("Cancel", callback_data=f"panel:editstockresetcancel:{chat_id}:{tier}")],
        [InlineKeyboardButton("Go to Settings", callback_data=f"panel:settings:{chat_id}")],
    ])


def build_prize_picker_message(rows: list[dict]) -> str:
    if not rows:
        return "[Renaiss Collector Console]\n\nNo cards are configured yet."
    percentages = calculate_prize_percentages(rows)
    lines = ["[Renaiss Collector Console]", "", "Choose a tier to edit.", ""]
    for row in rows:
        tier = int(row["prize_tier"])
        stock_text = format_prize_stock(row.get("prize_stock_total"), row.get("prize_stock_remaining"))
        duplicate_text = " / duplicate wins blocked" if row.get("duplicate_win_blocked") else ""
        lines.append(f"Tier {tier}: {row['prize_name']} / {percentages.get(tier, 0):.1f}% / stock {stock_text}{duplicate_text}")
    return "\n".join(lines)


def build_prize_edit_message(chat_title: str, row: dict, rows: list[dict]) -> str:
    tier = int(row["prize_tier"])
    percentages = calculate_prize_percentages(rows)
    stock_text = format_prize_stock(row.get("prize_stock_total"), row.get("prize_stock_remaining"))
    return (
        f"[Renaiss Collector Console]\n\n"
        f"{chat_title} Tier {tier} Edit\n\n"
        f"Card name: {row['prize_name']}\n"
        f"Chance: {percentages.get(tier, 0):.1f}%\n"
        f"Current stock: {stock_text}\n\n"
        f"Duplicate wins blocked (campaign): {format_duplicate_win_blocked(bool(row.get('duplicate_win_blocked')))}\n\n"
        "Choose a field to edit below."
    )


def build_menu_keyboard(chat_id: int, owner_id: int, is_admin: bool) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("Credits", callback_data=f"menu:ticket:{chat_id}:{owner_id}"), InlineKeyboardButton("Open Pack", callback_data=f"menu:draw:{chat_id}:{owner_id}")],
        [InlineKeyboardButton("Ranking", callback_data=f"menu:rankmenu:{chat_id}:{owner_id}"), InlineKeyboardButton("Collection", callback_data=f"menu:history:{chat_id}:{owner_id}")],
        [InlineKeyboardButton("Pack Boosters", callback_data=f"menu:inventory:{chat_id}:{owner_id}"), InlineKeyboardButton("Cards", callback_data=f"menu:prizes:{chat_id}:{owner_id}")],
        [InlineKeyboardButton("Community Drops", callback_data=f"menu:winners:{chat_id}:{owner_id}")],
        [InlineKeyboardButton("Help", callback_data=f"menu:help:{chat_id}:{owner_id}")],
    ]
    if is_admin:
        rows.append([InlineKeyboardButton("Settings", callback_data=f"menu:settings:{chat_id}:{owner_id}"), InlineKeyboardButton("Status", callback_data=f"menu:status:{chat_id}:{owner_id}")])
    return InlineKeyboardMarkup(rows)


def build_menu_rank_keyboard(chat_id: int, owner_id: int, is_admin: bool) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("Campaign Ranking", callback_data=f"menu:rankseason:{chat_id}:{owner_id}"), InlineKeyboardButton("All-time Ranking", callback_data=f"menu:rankall:{chat_id}:{owner_id}")],
        [InlineKeyboardButton("Menu", callback_data=f"menu:home:{chat_id}:{owner_id}")],
    ]
    if is_admin:
        rows.append([InlineKeyboardButton("Settings", callback_data=f"menu:settings:{chat_id}:{owner_id}")])
    return InlineKeyboardMarkup(rows)


def build_inventory_keyboard(chat_id: int, owner_id: int, items: list[dict], is_admin: bool) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for item in items:
        item_id = item.get("id")
        if item_id is None:
            continue
        label = item["display_name"]
        short_label = format_item_short_label(item)
        if short_label:
            label = f"{label} ({short_label})"
        rows.append([InlineKeyboardButton(label, callback_data=f"menu:inventoryitem:{chat_id}:{owner_id}:{int(item_id)}")])
    rows.append([InlineKeyboardButton("Menu", callback_data=f"menu:home:{chat_id}:{owner_id}")])
    if is_admin:
        rows.append([InlineKeyboardButton("Settings", callback_data=f"menu:settings:{chat_id}:{owner_id}")])
    return InlineKeyboardMarkup(rows)


def format_item_short_label(item: dict) -> str:
    bonus = item.get("bonus_chance")
    expires = item.get("expires_at_text", "")
    parts = []
    if bonus is not None:
        parts.append(f"+{bonus}%")
    if expires:
        if str(expires).startswith("Expires at campaign end"):
            parts.append("Campaign end")
        else:
            parts.append(str(expires)[:16])
    return " / ".join(parts)


def build_item_holders_message(chat_title: str, rows: list[dict]) -> str:
    lines = ["[Renaiss Collector Console]", f"{chat_title} Item Holders", ""]
    if not rows:
        lines.append("There are no active items.")
        return "\n".join(lines)
    current_user = None
    for row in rows:
        if current_user != row["user_id"]:
            if current_user is not None:
                lines.append("")
            current_user = row["user_id"]
            lines.append(f"{row['display_name']}")
        bonus = f"+{int(row['bonus_chance'])}%" if row.get("bonus_chance") is not None else "-"
        expires_at = row["expires_at"]
        expires_text = format_admin_date_label(expires_at)
        lines.append(f"- {item_display_name(str(row['item_name']))} / {bonus} / {expires_text}")
    return "\n".join(lines)


def build_item_holders_keyboard(chat_id: int, rows: list[dict]) -> InlineKeyboardMarkup:
    keyboard_rows: list[list[InlineKeyboardButton]] = []
    seen_users: set[int] = set()
    for row in rows:
        user_id = int(row["user_id"])
        if user_id in seen_users:
            continue
        seen_users.add(user_id)
        keyboard_rows.append([InlineKeyboardButton(str(row["display_name"]), callback_data=f"panel:itemholder:{chat_id}:{user_id}")])
    keyboard_rows.append([InlineKeyboardButton("Settings", callback_data=f"panel:settings:{chat_id}")])
    return InlineKeyboardMarkup(keyboard_rows)


def build_item_holder_detail_message(chat_title: str, display_name: str, rows: list[dict]) -> str:
    lines = ["[Renaiss Collector Console]", f"{chat_title} {display_name} Items", ""]
    if not rows:
        lines.append("There are no active items.")
        return "\n".join(lines)
    for row in rows:
        bonus = f"+{int(row['bonus_chance'])}%" if row.get("bonus_chance") is not None else "-"
        expires_at = row["expires_at"]
        expires_text = format_admin_date_label(expires_at)
        lines.append(f"- {item_display_name(str(row['item_name']))} / {bonus} / expires {expires_text}")
    lines.append("")
    lines.append("Choose an item to revoke below.")
    return "\n".join(lines)


def build_item_holder_detail_keyboard(chat_id: int, user_id: int, rows: list[dict]) -> InlineKeyboardMarkup:
    keyboard_rows: list[list[InlineKeyboardButton]] = []
    for row in rows:
        label = f"Revoke: {item_display_name(str(row['item_name']))} (+{int(row['bonus_chance']) if row.get('bonus_chance') is not None else 0}%)"
        keyboard_rows.append([InlineKeyboardButton(label, callback_data=f"panel:itemrevokeask:{chat_id}:{user_id}:{int(row['id'])}")])
    keyboard_rows.append([InlineKeyboardButton("Back to Holders", callback_data=f"panel:itemholders:{chat_id}")])
    keyboard_rows.append([InlineKeyboardButton("Settings", callback_data=f"panel:settings:{chat_id}")])
    return InlineKeyboardMarkup(keyboard_rows)


def build_item_revoke_confirm_message(chat_title: str, display_name: str, row: dict) -> str:
    bonus = f"+{int(row['bonus_chance'])}%" if row.get("bonus_chance") is not None else "-"
    expires_at = row["expires_at"]
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    expires_text = format_admin_date_label(expires_at)
    return "\n".join(
        [
            "[Renaiss Collector Console]",
            f"{chat_title} {display_name} Items",
            "",
            "Revoke the item below?",
            "",
            f"- Item: {item_display_name(str(row['item_name']))}",
            f"- Effect: {bonus}",
            f"- Expires: {expires_text}",
            "",
            "Revoked items cannot be restored automatically.",
        ]
    )


def build_item_revoke_confirm_keyboard(chat_id: int, user_id: int, item_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("Confirm Revoke", callback_data=f"panel:itemrevokeconfirm:{chat_id}:{user_id}:{item_id}")],
            [InlineKeyboardButton("Cancel", callback_data=f"panel:itemholder:{chat_id}:{user_id}")],
            [InlineKeyboardButton("Settings", callback_data=f"panel:settings:{chat_id}")],
        ]
    )


def build_item_events_message(chat_title: str, rows: list[dict], page: int) -> str:
    lines = ["[Renaiss Collector Console]", f"{chat_title} Item Grant/Revoke Log", f"Page {max(1, page)}", ""]
    if not rows:
        lines.append("There are no item events yet.")
        return "\n".join(lines)
    for row in rows:
        created_at = row.get("created_at")
        created_at_text = format_admin_date_label(created_at)
        action_name = row.get("action")
        if action_name == "grant":
            action_text = "granted"
        elif action_name == "revoke":
            action_text = "revoked"
        elif action_name == "expired":
            action_text = "expired"
        else:
            action_text = str(action_name)
        actor_name = row.get("actor_display_name") or str(row.get("actor_user_id"))
        target_name = row.get("target_display_name") or str(row.get("target_user_id"))
        bonus = row.get("bonus_chance")
        bonus_text = f" / +{int(bonus)}%" if bonus is not None else ""
        if action_name == "expired":
            lines.append(f"- {created_at_text} / {action_text} / {target_name} / {item_display_name(str(row.get('item_name')))}{bonus_text}")
        else:
            lines.append(f"- {created_at_text} / {action_text} / {target_name} / {item_display_name(str(row.get('item_name')))}{bonus_text} / by {actor_name}")
    return "\n".join(lines)


def build_item_events_keyboard(chat_id: int, page: int, has_next: bool) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    nav: list[InlineKeyboardButton] = []
    if page > 1:
        nav.append(InlineKeyboardButton("Previous", callback_data=f"panel:itemlogs:{chat_id}:{page - 1}"))
    if has_next:
        nav.append(InlineKeyboardButton("Next", callback_data=f"panel:itemlogs:{chat_id}:{page + 1}"))
    if nav:
        rows.append(nav)
    rows.append([InlineKeyboardButton("Settings", callback_data=f"panel:settings:{chat_id}")])
    return InlineKeyboardMarkup(rows)


async def send_menu_message(update: Update, context: ContextTypes.DEFAULT_TYPE, text: str | None = None) -> None:
    message = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    if not message or not chat or not user:
        return
    is_admin = False
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP}:
        try:
            is_admin = await is_admin_user(context, chat.id, user.id)
        except Exception:
            logger.exception("Failed to build menu keyboard")
    await reply_text_with_cleanup(
        context,
        message,
        text or f"Choose a {PACK_NAME} tool.",
        reply_markup=build_menu_keyboard(chat.id, user.id, is_admin),
        delay_seconds=120,
    )

def reward_for_position(position: int, settings: Settings) -> int:
    if position == 1:
        return settings.top1_reward
    if position == 2:
        return settings.top2_reward
    if position == 3:
        return settings.top3_reward
    if 4 <= position <= 10:
        return settings.top10_reward
    return 0


def resolve_chat_title(db: Database, chat_id: int, fallback: str = "Renaiss Community") -> str:
    for active_chat_id, title in db.get_active_chats():
        if int(active_chat_id) == int(chat_id):
            return title
    return fallback


def settle_season(db: Database, settings: Settings, chat_id: int, season_key: str) -> list[tuple[str, int]]:
    if db.is_settled(chat_id, season_key):
        return []
    rankings = db.get_rankings(chat_id, season_key)
    rewards: list[tuple[str, int]] = []
    for position, (user_id, display_name, _) in enumerate(rankings, start=1):
        ticket_reward = reward_for_position(position, settings)
        if ticket_reward <= 0:
            continue
        total = db.add_tickets_with_event(
            chat_id=chat_id,
            user_id=user_id,
            count=ticket_reward,
            note=f"season_settlement:{season_key}",
            idempotency_source="season_settlement",
            idempotency_key=f"{chat_id}:{season_key}:{user_id}",
        )
        if total is not None:
            rewards.append((display_name, ticket_reward))
    db.mark_settled(chat_id, season_key)
    return rewards


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings = get_settings(context)
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    if not await ensure_chat_allowed(update, context, allow_superadmin_override=True):
        return
    if user:
        db.upsert_user(user.id, user.username, display_name_from_update(update))
    if chat and chat.type in {ChatType.GROUP, ChatType.SUPERGROUP}:
        db.upsert_chat(chat.id, chat_title_from_update(update))
    await send_menu_message(update, context, build_start_message(settings.bot_name))


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    if not message or not chat or not user:
        return
    if not await ensure_chat_allowed(update, context, allow_superadmin_override=True):
        return
    get_db(context).upsert_user(user.id, user.username, display_name_from_update(update))
    await reply_text_with_cleanup(
        context,
        message,
        build_help_message(),
        reply_markup=build_menu_keyboard(chat.id, user.id, False),
        parse_mode=ParseMode.HTML,
        delay_seconds=120,
    )


async def admin_help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP}:
        if not await ensure_chat_allowed(update, context):
            return
        if not await ensure_admin(update, context):
            return
        await reply_text_with_cleanup(
            context,
            message,
            build_admin_help_message(),
            parse_mode=ParseMode.HTML,
            delay_seconds=120,
        )
        return

    manageable_rows: list[tuple[int, str]] = []
    for target_chat_id, title in db.get_active_chats():
        try:
            if await has_dm_settings_access(context, target_chat_id, user.id):
                manageable_rows.append((target_chat_id, title))
        except Exception:
            logger.exception("Failed to verify admin help access for chat %s", target_chat_id)
    if not manageable_rows:
        await message.reply_text("Operator help is available only to community admins or operator delegates.")
        return
    await reply_text_with_cleanup(
        context,
        message,
        build_admin_help_message(),
        parse_mode=ParseMode.HTML,
        delay_seconds=120,
    )

async def ticket_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    if not chat or not user:
        return
    if not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, chat.id, user.id, "ticket"):
        return
    db.upsert_user(user.id, user.username, display_name_from_update(update))
    db.ensure_ticket_row(chat.id, user.id)
    ticket_count = db.get_ticket_count(chat.id, user.id)
    await reply_text_with_cleanup(
        context,
        update.effective_message,
        build_ticket_message(display_name_from_update(update), ticket_count),
        delay_seconds=120,
    )


async def granttickets_command(update: Update, context: ContextTypes.DEFAULT_TYPE, amount_override: int | None = None) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    sender_actor = message.sender_chat if message else None
    if not chat or not message or (user is None and sender_actor is None):
        return
    if sender_actor is not None:
        if chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP}:
            await message.reply_text("Sender-profile grants can only be used in a community chat.")
            return
        if is_whitelist_enforced(context) and not get_cached_chat_whitelist_enabled(context, chat.id):
            await message.reply_text("This community is not on the Renaiss allowlist yet.")
            return
        if not allow_command_action(context, chat.id, sender_actor.id, "grant"):
            return
        if not get_cached_sender_grant_profile_enabled(context, chat.id, sender_actor.id):
            await message.reply_text("This profile is not approved as a sender profile yet.")
            return
    else:
        if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP} and not await ensure_chat_allowed(update, context):
            return
        if not allow_command_action(context, chat.id, user.id, "grant"):
            return
        if not await has_chat_settings_access(context, chat.id, user.id):
            await message.reply_text("Only a community admin or operator delegate can use this feature.")
            return
    amount = amount_override
    if amount is None:
        if not context.args:
            await message.reply_text(build_grant_usage_message())
            return
        try:
            amount = int(context.args[0])
        except ValueError:
            await message.reply_text(build_grant_usage_message())
            return
    if amount <= 0:
        await message.reply_text("Credit grant amount must be at least 1.")
        return
    if sender_actor is not None:
        target_user = message.reply_to_message.from_user if message.reply_to_message and message.reply_to_message.from_user else None
        if target_user is None:
            await message.reply_text("Reply to the collector who should receive Credits.")
            return
    else:
        target_user = message.reply_to_message.from_user if message.reply_to_message and message.reply_to_message.from_user else None
        if target_user is None:
            await message.reply_text("Reply to the collector who should receive Credits.")
            return
    target_name = display_name_from_user(target_user)
    db.upsert_user(target_user.id, target_user.username, target_name)
    grant_event_key = message_event_key(update, "granttickets")
    if sender_actor is not None:
        actor_name = display_name_from_sender_chat(sender_actor)
        total = db.add_tickets_with_event(
            chat_id=chat.id,
            user_id=target_user.id,
            count=amount,
            note="sender_chat_grant",
            actor_user_id=None,
            actor_sender_chat_id=sender_actor.id,
            actor_sender_chat_title=actor_name,
            idempotency_source="ticket_grant_command",
            idempotency_key=grant_event_key,
            update_id=update.update_id,
            message_id=message.message_id,
        )
        if total is None:
            await message.reply_text("This Credit grant request was already processed.")
            return
        increment_daily_metric(context, chat.id, "manual_ticket_grants", amount)
        await message.reply_text(f"{actor_name} granted {amount} {CREDIT_NAME} to {target_name}. Current balance: {total}.")
    else:
        total = db.add_tickets_with_event(
            chat_id=chat.id,
            user_id=target_user.id,
            count=amount,
            note="manual_grant",
            actor_user_id=user.id,
            actor_sender_chat_id=None,
            actor_sender_chat_title=None,
            idempotency_source="ticket_grant_command",
            idempotency_key=grant_event_key,
            update_id=update.update_id,
            message_id=message.message_id,
        )
        if total is None:
            await message.reply_text("This Credit grant request was already processed.")
            return
        increment_daily_metric(context, chat.id, "manual_ticket_grants", amount)
        await message.reply_text(build_grant_message(display_name_from_update(update), target_name, amount, total))


async def deducttickets_command(update: Update, context: ContextTypes.DEFAULT_TYPE, amount_override: int | None = None) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP} and not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, chat.id, user.id, "deduct"):
        return
    if not await has_chat_settings_access(context, chat.id, user.id):
        await message.reply_text("Only a community admin or operator delegate can use this feature.")
        return
    amount = amount_override
    if amount is None:
        if not context.args:
            await message.reply_text("Usage: reply to a collector message with `renaiss credits 3 deduct`.")
            return
        try:
            amount = int(context.args[0])
        except ValueError:
            await message.reply_text("Usage: reply to a collector message with `renaiss credits 3 deduct`.")
            return
    if amount <= 0:
        await message.reply_text("Credit deduction must be at least 1.")
        return
    target_user = message.reply_to_message.from_user if message.reply_to_message and message.reply_to_message.from_user else None
    if target_user is None:
        await message.reply_text("Reply to the collector whose Credits should be deducted.")
        return
    target_name = display_name_from_user(target_user)
    actor_name = display_name_from_update(update)
    db.upsert_user(target_user.id, target_user.username, target_name)
    result = db.deduct_tickets_with_event(
        chat_id=chat.id,
        user_id=target_user.id,
        count=amount,
        note="manual_deduct",
        actor_user_id=user.id,
        actor_sender_chat_id=None,
        actor_sender_chat_title=None,
        idempotency_source="ticket_deduct_command",
        idempotency_key=message_event_key(update, "deducttickets"),
        update_id=update.update_id,
        message_id=message.message_id,
    )
    if result.get("status") == "duplicate":
        await message.reply_text("This Credit deduct request was already processed.")
        return
    if result.get("status") == "insufficient":
        current_tickets = int(result.get("current_tickets", 0))
        await message.reply_text(f"{target_name} only has {current_tickets} {CREDIT_NAME}, so {amount} cannot be deducted.")
        return
    remaining_tickets = int(result["remaining_tickets"])
    increment_daily_metric(context, chat.id, "manual_ticket_deducts", amount)
    await message.reply_text(f"{actor_name} deducted {amount} {CREDIT_NAME} from {target_name}. Current balance: {remaining_tickets}.")


async def prizes_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    if not chat or not user:
        return
    if not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, chat.id, user.id, "prizes"):
        return
    db.upsert_chat(chat.id, chat_title_from_update(update))
    await reply_text_with_cleanup(
        context,
        update.effective_message,
        build_prize_settings_message(db.get_prize_settings(chat.id), build_public_season_label(context, chat.id)),
        delay_seconds=120,
    )


async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    if not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, chat.id, user.id, "settings"):
        return
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP}:
        if not await ensure_admin(update, context):
            return
        db.upsert_chat(chat.id, chat_title_from_update(update))
        await reply_text_with_cleanup(
            context,
            message,
            "[Renaiss Collector Console]\n\nThe operator panel can only be opened in the bot's private chat (DM).\n\nSend renaiss settings in DM to choose a community to manage.",
            delay_seconds=120,
        )
        return

    manageable_rows: list[tuple[int, str]] = []
    for target_chat_id, title in db.get_active_chats():
        try:
            if await has_dm_settings_access(context, target_chat_id, user.id):
                manageable_rows.append((target_chat_id, title))
        except Exception:
            logger.exception("Failed to verify admin access for chat %s", target_chat_id)

    await reply_text_with_cleanup(
        context,
        message,
        build_admin_chat_picker_message(manageable_rows),
        reply_markup=build_admin_chat_picker_keyboard(manageable_rows) if manageable_rows else None,
        delay_seconds=120,
    )


async def allowchat_command(update: Update, context: ContextTypes.DEFAULT_TYPE, enabled: bool = True) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    if chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP}:
        await message.reply_text("This command can only be used in a community chat.")
        return
    if not is_superadmin_user(context, user.id) and not await is_admin_user(context, chat.id, user.id):
        await message.reply_text("Only community admins can register or remove this community.")
        return
    db.upsert_chat(chat.id, chat_title_from_update(update))
    db.set_chat_whitelist_enabled(chat.id, enabled)
    set_cached_chat_whitelist_enabled(context, chat.id, enabled)
    if enabled:
        await message.reply_text(f"This community was added to the Renaiss allowlist.\nchat_id: {chat.id}")
    else:
        await message.reply_text(f"This community was removed from the Renaiss allowlist.\nchat_id: {chat.id}")


async def manager_whitelist_command(update: Update, context: ContextTypes.DEFAULT_TYPE, enabled: bool = True) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    if chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP}:
        await message.reply_text("This command can only be used in a community chat.")
        return
    if not is_superadmin_user(context, user.id):
        await message.reply_text("Only the Renaiss operator can use this feature.")
        return
    reply = message.reply_to_message
    target_user = reply.from_user if reply and reply.from_user else None
    if target_user is None:
        await message.reply_text("Reply to the admin whose manager access should be allowed or blocked.")
        return
    db.upsert_chat(chat.id, chat_title_from_update(update))
    db.upsert_user(target_user.id, target_user.username, display_name_from_user(target_user))
    db.set_manager_whitelisted(chat.id, target_user.id, enabled)
    set_cached_manager_whitelist_enabled(context, chat.id, target_user.id, enabled)
    action_text = "added to" if enabled else "removed from"
    await message.reply_text(f"{display_name_from_user(target_user)} was {action_text} this community's Renaiss manager allowlist.")


async def manager_whitelist_list_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    if not is_superadmin_user(context, user.id):
        await message.reply_text("Only the Renaiss operator can use this feature.")
        return
    if chat.type == ChatType.PRIVATE:
        chat_rows = db.get_whitelisted_chats()
        if not chat_rows:
            await message.reply_text("[Renaiss]\n\nNo communities are currently on the allowlist.")
            return
        lines = ["[Renaiss]", "", "Manager Allowlist by Community", ""]
        has_any = False
        for target_chat_id, title in chat_rows:
            rows = db.get_manager_whitelist(target_chat_id)
            lines.append(f"{title}")
            if rows:
                has_any = True
                for index, (manager_user_id, display_name) in enumerate(rows, start=1):
                    lines.append(f"{index}. {display_name} ({manager_user_id})")
            else:
                lines.append("- No managers are registered.")
            lines.append("")
        if lines[-1] == "":
            lines.pop()
        if not has_any:
            lines.append("")
            lines.append("No community has a manager allowlist entry yet.")
        await message.reply_text("\n".join(lines))
        return
    if chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP}:
        await message.reply_text("This command can only be used in a community chat or DM.")
        return
    rows = db.get_manager_whitelist(chat.id)
    if not rows:
        await message.reply_text("[Renaiss]\n\nThis community's manager allowlist is empty.")
        return
    lines = ["[Renaiss]", "", f"{chat_title_from_update(update)} Manager Allowlist", ""]
    for index, (manager_user_id, display_name) in enumerate(rows, start=1):
        lines.append(f"{index}. {display_name} ({manager_user_id})")
    await message.reply_text("\n".join(lines))


async def operator_delegate_command(update: Update, context: ContextTypes.DEFAULT_TYPE, enabled: bool = True) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    if not is_superadmin_user(context, user.id):
        await message.reply_text("Only the Renaiss operator can use this feature.")
        return
    target_chat_id: int | None = None
    target_user_id: int | None = None
    target_username: str | None = None
    target_name: str | None = None

    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP}:
        reply = message.reply_to_message
        target_user = reply.from_user if reply and reply.from_user else None
        if target_user is None:
            await message.reply_text("Reply to the person whose operator-delegate access should be allowed or blocked.")
            return
        target_chat_id = chat.id
        target_user_id = target_user.id
        target_username = target_user.username
        target_name = display_name_from_user(target_user)
        db.upsert_chat(chat.id, chat_title_from_update(update))
    elif chat.type == ChatType.PRIVATE:
        action_name = "운영권허용" if enabled else "운영권차단"
        parsed = parse_operator_delegate_command(message.text or "", action_name)
        if parsed is None:
            slash_command = "/allowoperator" if enabled else "/blockoperator"
            await message.reply_text(
                f"DM usage: {slash_command} <chat_id> @username\n"
                f"Example: {slash_command} -1001234567890 @username"
            )
            return
        target_chat_id, mention_username = parsed
        user_row = db.get_user_by_username(mention_username)
        if user_row is None:
            await message.reply_text("The bot has not seen that @username yet. The user must send a message before operator-delegate access can be granted.")
            return
        target_user_id = int(user_row["user_id"])
        target_username = user_row["username"]
        target_name = user_row["display_name"] or mention_username.lstrip("@")
    else:
        await message.reply_text("This command can only be used in a community chat or DM.")
        return

    if target_chat_id is None or target_user_id is None or target_name is None:
        return

    db.upsert_user(target_user_id, target_username, target_name)
    db.set_operator_delegate(target_chat_id, target_user_id, enabled)
    set_cached_operator_delegate_enabled(context, target_chat_id, target_user_id, enabled)
    action_text = "added to" if enabled else "removed from"
    await message.reply_text(f"{target_name} was {action_text} this community's Renaiss operator-delegate list.\nchat_id: {target_chat_id}")


async def operator_delegate_list_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    if not is_superadmin_user(context, user.id):
        await message.reply_text("Only the Renaiss operator can use this feature.")
        return
    if chat.type == ChatType.PRIVATE:
        chat_rows = db.get_whitelisted_chats()
        if not chat_rows:
            await message.reply_text("[Renaiss]\n\nNo communities are currently on the allowlist.")
            return
        lines = ["[Renaiss]", "", "Operator Delegates by Community", ""]
        has_any = False
        for target_chat_id, title in chat_rows:
            rows = db.get_operator_delegates(target_chat_id)
            lines.append(f"{title}")
            if rows:
                has_any = True
                for index, (delegate_user_id, display_name) in enumerate(rows, start=1):
                    lines.append(f"{index}. {display_name} ({delegate_user_id})")
            else:
                lines.append("- No operator delegates are registered.")
            lines.append("")
        if lines[-1] == "":
            lines.pop()
        if not has_any:
            lines.append("")
            lines.append("No community has an operator delegate yet.")
        await message.reply_text("\n".join(lines))
        return
    if chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP}:
        await message.reply_text("This command can only be used in a community chat or DM.")
        return
    rows = db.get_operator_delegates(chat.id)
    if not rows:
        await message.reply_text("[Renaiss]\n\nThis community's operator-delegate list is empty.")
        return
    lines = ["[Renaiss]", "", f"{chat_title_from_update(update)} Operator Delegates", ""]
    for index, (delegate_user_id, display_name) in enumerate(rows, start=1):
        lines.append(f"{index}. {display_name} ({delegate_user_id})")
    await message.reply_text("\n".join(lines))


async def sender_grant_profile_command(update: Update, context: ContextTypes.DEFAULT_TYPE, enabled: bool = True) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    sender_actor = message.sender_chat if message else None
    if not chat or not message:
        return
    reply = message.reply_to_message
    logger.info(
        "sender_grant_profile_command: chat_id=%s user_id=%s sender_chat_id=%s reply_sender_chat_id=%s text=%r",
        getattr(chat, "id", None),
        getattr(user, "id", None) if user is not None else None,
        getattr(sender_actor, "id", None) if sender_actor is not None else None,
        getattr(getattr(reply, "sender_chat", None), "id", None) if reply is not None else None,
        message.text,
    )
    if user is None:
        if sender_actor is not None:
            await message.reply_text("Sender-profile access must be changed from a personal account, not a channel profile.")
        return
    if chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP}:
        await message.reply_text("This command can only be used in a community chat.")
        return
    if not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, chat.id, user.id, "sendergrantprofile"):
        await message.reply_text("Please wait briefly before trying again.")
        return
    if not await has_chat_settings_access(context, chat.id, user.id):
        await message.reply_text("Only a community admin or operator delegate can use this feature.")
        return
    sender_chat = reply.sender_chat if reply else None
    if sender_chat is None:
        await message.reply_text("Reply to the channel or group profile message whose sender-profile access should be allowed or blocked.")
        return
    if reply.from_user is not None and sender_chat is None:
        await message.reply_text("Sender-profile access can only be linked to a channel or group profile message, not a personal user.")
        return
    sender_chat_title = display_name_from_sender_chat(sender_chat)
    db.set_sender_grant_profile(chat.id, sender_chat.id, sender_chat_title, user.id, enabled)
    db.record_sender_grant_profile_event(
        chat_id=chat.id,
        actor_user_id=user.id,
        action="allow" if enabled else "block",
        sender_chat_id=sender_chat.id,
        sender_chat_title=sender_chat_title,
    )
    set_cached_sender_grant_profile_enabled(context, chat.id, sender_chat.id, enabled)
    action_text = "allowed" if enabled else "blocked"
    await message.reply_text(f"Credit grant commands from the {sender_chat_title} profile are now {action_text}.")


async def sender_grant_profile_list_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    if chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP}:
        await message.reply_text("This command can only be used in a community chat.")
        return
    if not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, chat.id, user.id, "sendergrantprofilelist"):
        await message.reply_text("Please wait briefly before trying again.")
        return
    if not await has_chat_settings_access(context, chat.id, user.id):
        await message.reply_text("Only a community admin or operator delegate can use this feature.")
        return
    rows = db.get_sender_grant_profiles(chat.id)
    if not rows:
        await message.reply_text("[Renaiss]\n\nThis community has no registered sender profiles yet.")
        return
    lines = ["[Renaiss]", "", f"{chat_title_from_update(update)} Sender Profiles", ""]
    for index, row in enumerate(rows, start=1):
        state_text = "Allowed" if bool(row["enabled"]) else "Blocked"
        lines.append(f"{index}. {row['sender_chat_title']} ({row['sender_chat_id']}) - {state_text}")
    await message.reply_text("\n".join(lines))


async def blockoperator_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await operator_delegate_command(update, context, enabled=False)


async def blockmanager_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await manager_whitelist_command(update, context, enabled=False)


async def whitelist_status_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    if chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP}:
        await message.reply_text("This command can only be used in a community chat.")
        return
    if not is_superadmin_user(context, user.id):
        await message.reply_text("Only the Renaiss operator can use this feature.")
        return
    allowed = get_cached_chat_whitelist_enabled(context, chat.id)
    status_text = "Allowed" if allowed else "Not allowed"
    await message.reply_text(f"Community allowlist status: {status_text}\nchat_id: {chat.id}")


async def blockchat_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await allowchat_command(update, context, enabled=False)


async def whitelist_list_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    if not is_superadmin_user(context, user.id):
        await message.reply_text("Only the Renaiss operator can use this feature.")
        return
    if chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP, ChatType.PRIVATE}:
        await message.reply_text("This command can only be used in a community chat or DM.")
        return
    rows = db.get_whitelisted_chats()
    if not rows:
        await message.reply_text("No communities are currently on the allowlist.")
        return
    lines = ["[Renaiss]", "", "Allowlisted Communities", ""]
    for index, (chat_id, title) in enumerate(rows, start=1):
        lines.append(f"{index}. {title}")
        lines.append(f"chat_id: {chat_id}")
    await message.reply_text("\n".join(lines))


async def itemholders_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    if chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP, ChatType.PRIVATE}:
        await message.reply_text("This command can only be used in a community chat or DM.")
        return
    if chat.type == ChatType.PRIVATE:
        manageable_rows: list[tuple[int, str]] = []
        for manageable_chat_id, manageable_title in db.get_active_chats():
            try:
                if await is_admin_user(context, manageable_chat_id, user.id) and await is_config_manager(context, manageable_chat_id, user.id):
                    manageable_rows.append((manageable_chat_id, manageable_title))
            except Exception:
                logger.exception("Failed to load item holders permission for chat %s", manageable_chat_id)
        if not manageable_rows:
            await message.reply_text("Only admins on a Renaiss manager allowlist can view item holders.")
            return
        lines = ["[Renaiss]", "", "Item Holders in Manageable Communities", ""]
        for chat_id_value, title in manageable_rows:
            rows = db.get_active_item_holders(chat_id_value)
            lines.append(f"{title}: {len(rows)} active items")
        await message.reply_text("\n".join(lines))
        return
    if not await ensure_chat_allowed(update, context):
        return
    if not await ensure_admin(update, context):
        return
    if not await ensure_config_manager(update, context, chat.id):
        return
    rows = db.get_active_item_holders(chat.id)
    await message.reply_text(
        build_item_holders_message(chat_title_from_update(update), rows),
        reply_markup=build_item_holders_keyboard(chat.id, rows),
    )


async def panel_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    if not query or not query.data or not user:
        return
    parts = query.data.split(":")
    if len(parts) < 3:
        await query.answer()
        return
    action = parts[1]
    chat_id = int(parts[2])
    extra = parts[3:]
    if query.message and query.message.chat.type != ChatType.PRIVATE:
        await query.answer("The admin panel is available only in a private chat (DM) with the bot.", show_alert=True)
        return
    if is_whitelist_enforced(context) and not get_cached_chat_whitelist_enabled(context, chat_id):
        await query.answer("This community is not on the Renaiss allowlist yet.", show_alert=True)
        return
    button_key = f"panel:{action}"
    if extra:
        button_key = f"{button_key}:{extra[0]}"
    if not allow_button_action(context, chat_id, user.id, button_key):
        await query.answer("Please wait a moment before trying again.", show_alert=False)
        return
    if not await has_chat_settings_access(context, chat_id, user.id):
        increment_metric(context, "admin_denied", chat_id=chat_id)
        await query.answer("Only a community admin or operator delegate can use this feature.", show_alert=True)
        return
    db = get_db(context)
    title = resolve_chat_title(db, chat_id)

    if action == "open":
        set_selected_admin_chat(context, user.id, chat_id)
        await query.edit_message_text(
            text=build_admin_settings_text(context, chat_id, title),
            reply_markup=build_settings_keyboard(chat_id),
        )
        await query.answer("Admin panel opened.")
        return

    if action == "prizes":
        rows = db.get_prize_settings(chat_id)
        await query.edit_message_text(
            text=build_prize_picker_message(rows),
            reply_markup=build_prize_selection_keyboard(chat_id, rows),
        )
        await query.answer("Choose a card tier to edit.")
        return

    if action == "prizepick":
        if not extra:
            await query.answer()
            return
        tier = int(extra[0])
        rows = db.get_prize_settings(chat_id)
        row = next((item for item in rows if int(item["prize_tier"]) == tier), None)
        if row is None:
            await query.answer("That tier no longer exists.", show_alert=True)
            return
        await query.edit_message_text(
            text=build_prize_edit_message(title, row, rows),
            reply_markup=build_prize_edit_keyboard(chat_id, tier),
        )
        await query.answer(f"Tier {tier} editor opened.")
        return

    if action in {"editname", "editweight", "editstock", "editstockadd", "editstockremove"}:
        if not extra:
            await query.answer()
            return
        tier = int(extra[0])
        field = {"editname": "name", "editweight": "weight", "editstock": "stock", "editstockadd": "stock_add", "editstockremove": "stock_remove"}[action]
        prompts = {
            "name": f"Send the new card name for Tier {tier}.\nExample: Coffee Coupon\n\nSend another Renaiss command to leave this edit.",
            "weight": f"Send the new chance for Tier {tier} as a number.\nExample: 8\n\nThe remaining tiers will be rebalanced automatically.",
            "stock": f"Send the total stock for Tier {tier} as a number.\nCards already drawn remain counted.",
            "stock_add": f"Send the stock amount to add to Tier {tier}.\nOnly remaining stock increases; total stock is unchanged.",
            "stock_remove": f"Send the stock amount to remove from Tier {tier}.\nOnly remaining stock decreases; total stock is unchanged.",
        }
        session_chat_id = query.message.chat.id if query.message else chat_id
        if query.message:
            await archive_old_panel(context, session_chat_id, query.message.message_id)
        prompt_message = await context.bot.send_message(chat_id=session_chat_id, text=f"[Renaiss Collector Console]\n\n{prompts[field]}")
        pending_bucket = get_pending_prize_edit_bucket(context)
        pending_bucket[(session_chat_id, user.id)] = {
            "tier": tier,
            "field": field,
            "message_id": prompt_message.message_id,
            "target_chat_id": chat_id,
        }
        await query.answer("Edit prompt opened.")
        return

    if action == "editstockresetask":
        if not extra:
            await query.answer()
            return
        tier = int(extra[0])
        rows = db.get_prize_settings(chat_id)
        row = next((item for item in rows if int(item["prize_tier"]) == tier), None)
        if row is None:
            await query.answer("That tier no longer exists.", show_alert=True)
            return
        await query.edit_message_text(
            text=build_prize_stock_reset_confirm_message(title, row, rows),
            reply_markup=build_prize_stock_reset_confirm_keyboard(chat_id, tier),
        )
        await query.answer("Stock reset confirmation opened.")
        return

    if action == "editstockresetconfirm":
        if not extra:
            await query.answer()
            return
        tier = int(extra[0])
        db.reset_prize_stock(chat_id, tier)
        updated_rows = db.get_prize_settings(chat_id)
        updated_row = next((item for item in updated_rows if int(item["prize_tier"]) == tier), None)
        if updated_row is None:
            await query.answer("That tier no longer exists.", show_alert=True)
            return
        await query.edit_message_text(
            text=build_prize_edit_message(title, updated_row, updated_rows),
            reply_markup=build_prize_edit_keyboard(chat_id, tier),
        )
        await query.answer(f"Tier {tier} stock was reset to its initial state.")
        return

    if action == "editstockresetcancel":
        if not extra:
            await query.answer()
            return
        tier = int(extra[0])
        rows = db.get_prize_settings(chat_id)
        row = next((item for item in rows if int(item["prize_tier"]) == tier), None)
        if row is None:
            await query.answer("That tier no longer exists.", show_alert=True)
            return
        await query.edit_message_text(
            text=build_prize_edit_message(title, row, rows),
            reply_markup=build_prize_edit_keyboard(chat_id, tier),
        )
        await query.answer("Stock reset canceled.")
        return

    if action == "editduplicate":
        if not extra:
            await query.answer()
            return
        tier = int(extra[0])
        rows = db.get_prize_settings(chat_id)
        row = next((item for item in rows if int(item["prize_tier"]) == tier), None)
        if row is None:
            await query.answer("That tier no longer exists.", show_alert=True)
            return
        next_state = not bool(row.get("duplicate_win_blocked"))
        db.set_duplicate_win_blocked(chat_id, tier, next_state)
        updated_rows = db.get_prize_settings(chat_id)
        updated_row = next((item for item in updated_rows if int(item["prize_tier"]) == tier), None)
        if updated_row is None:
            await query.answer("That tier no longer exists.", show_alert=True)
            return
        await query.edit_message_text(
            text=build_prize_edit_message(title, updated_row, updated_rows),
            reply_markup=build_prize_edit_keyboard(chat_id, tier),
        )
        await query.answer("The campaign duplicate-drop setting was updated.")
        return

    if action == "winners":
        period = "all"
        page = 1
        if extra:
            period = normalize_winners_period(extra[0])
        if len(extra) > 1:
            try:
                page = int(extra[1])
            except ValueError:
                page = 1
        safe_page = max(1, page)
        winners_start_at, winners_end_at = resolve_winners_window(context, chat_id, period)
        page_rows = db.get_chat_draw_history_page(chat_id, safe_page, WINNERS_PAGE_SIZE + 1, period=period, start_at=winners_start_at, end_at=winners_end_at)
        has_next = len(page_rows) > WINNERS_PAGE_SIZE
        rows = page_rows[:WINNERS_PAGE_SIZE]
        text = build_winners_page_message(title, rows, safe_page, period)
        await query.edit_message_text(text=text, reply_markup=build_winners_keyboard(chat_id, safe_page, has_next, period))
        await query.answer()
        return
    if action == "winnercollect":
        options = build_winner_collection_options(context, chat_id)
        await query.edit_message_text(
            text=build_winner_collection_picker_message(title, options),
            reply_markup=build_winner_collection_picker_keyboard(chat_id, options),
        )
        await query.answer("Choose a campaign to collect.")
        return
    if action == "winnercollectseason":
        offset = 0
        page = 1
        if extra:
            try:
                offset = int(extra[0])
            except ValueError:
                offset = 0
        if len(extra) > 1:
            try:
                page = int(extra[1])
            except ValueError:
                page = 1
        safe_page = max(1, page)
        option = resolve_winner_collection_option(context, chat_id, offset)
        if option is None:
            options = build_winner_collection_options(context, chat_id)
            await query.edit_message_text(
                text=build_winner_collection_picker_message(title, options),
                reply_markup=build_winner_collection_picker_keyboard(chat_id, options),
            )
            await query.answer("There is no campaign history to collect yet.", show_alert=True)
            return
        page_rows = db.get_chat_draw_history_page(
            chat_id,
            safe_page,
            WINNER_COLLECTION_PAGE_SIZE + 1,
            period="all",
            start_at=option["start_at"].isoformat(),
            end_at=option["end_at"].isoformat(),
        )
        has_next = len(page_rows) > WINNER_COLLECTION_PAGE_SIZE
        rows = page_rows[:WINNER_COLLECTION_PAGE_SIZE]
        await query.edit_message_text(
            text=build_winner_collection_message(title, rows, safe_page, option),
            reply_markup=build_winner_collection_keyboard(chat_id, safe_page, has_next, offset),
        )
        await query.answer()
        return
    if action == "itemholders":
        rows = db.get_active_item_holders(chat_id)
        await query.edit_message_text(
            text=build_item_holders_message(title, rows),
            reply_markup=build_item_holders_keyboard(chat_id, rows),
        )
        await query.answer()
        return
    if action == "itemlogs":
        page = 1
        if extra:
            try:
                page = int(extra[0])
            except ValueError:
                page = 1
        safe_page = max(1, page)
        page_rows = db.get_chat_item_events_page(chat_id, safe_page, ITEM_EVENT_PAGE_SIZE + 1)
        has_next = len(page_rows) > ITEM_EVENT_PAGE_SIZE
        rows = page_rows[:ITEM_EVENT_PAGE_SIZE]
        await query.edit_message_text(
            text=build_item_events_message(title, rows, safe_page),
            reply_markup=build_item_events_keyboard(chat_id, safe_page, has_next),
        )
        await query.answer()
        return
    if action == "itemholder":
        if not extra:
            await query.answer()
            return
        target_user_id = int(extra[0])
        rows = [row for row in db.get_active_item_holders(chat_id) if int(row["user_id"]) == target_user_id]
        display_name = rows[0]["display_name"] if rows else str(target_user_id)
        await query.edit_message_text(
            text=build_item_holder_detail_message(title, display_name, rows),
            reply_markup=build_item_holder_detail_keyboard(chat_id, target_user_id, rows),
        )
        await query.answer()
        return
    if action == "itemrevokeask":
        if len(extra) < 2:
            await query.answer()
            return
        target_user_id = int(extra[0])
        item_id = int(extra[1])
        rows = [row for row in db.get_active_item_holders(chat_id) if int(row["user_id"]) == target_user_id]
        target_row = next((row for row in rows if int(row["id"]) == item_id), None)
        display_name = rows[0]["display_name"] if rows else str(target_user_id)
        if not target_row:
            await query.edit_message_text(
                text=build_item_holder_detail_message(title, display_name, rows),
                reply_markup=build_item_holder_detail_keyboard(chat_id, target_user_id, rows),
            )
            await query.answer("This item is no longer available.")
            return
        await query.edit_message_text(
            text=build_item_revoke_confirm_message(title, display_name, target_row),
            reply_markup=build_item_revoke_confirm_keyboard(chat_id, target_user_id, item_id),
        )
        await query.answer()
        return
    if action == "itemrevokeconfirm":
        if len(extra) < 2:
            await query.answer()
            return
        target_user_id = int(extra[0])
        item_id = int(extra[1])
        revoked = db.revoke_item_instance_with_event(
            chat_id,
            item_id,
            actor_user_id=user.id,
            note="manual_revoke",
            idempotency_source="item_revoke_callback",
            idempotency_key=callback_message_event_key(
                "item_revoke",
                chat_id,
                query.message.message_id if query.message else 0,
                item_id,
            ),
            update_id=update.update_id,
            callback_query_id=query.id,
            message_id=query.message.message_id if query.message else None,
        )
        if revoked and revoked.get("duplicate"):
            await query.answer("This revoke request was already processed.", show_alert=False)
            return
        if revoked:
            increment_daily_metric(context, chat_id, "item_revokes", 1)
        cache = get_runtime_state(context).setdefault("pack_booster_item_cache", {})
        cache.pop((chat_id, target_user_id), None)
        rows = [row for row in db.get_active_item_holders(chat_id) if int(row["user_id"]) == target_user_id]
        display_name = rows[0]["display_name"] if rows else str(target_user_id)
        await query.edit_message_text(
            text=build_item_holder_detail_message(title, display_name, rows),
            reply_markup=build_item_holder_detail_keyboard(chat_id, target_user_id, rows),
        )
        item_label = item_display_name(str(revoked["item_name"])) if revoked else "Item"
        await query.answer(f"{item_label} was revoked.")
        return
    if action == "rankmenu":
        await query.edit_message_text(
            text="[Renaiss Collector Console]\n\nChoose a ranking view.",
            reply_markup=build_panel_rank_keyboard(chat_id),
        )
        await query.answer()
        return
    if action == "rankseason":
        season_mode, season_length_days, season_anchor = get_chat_season_config(context, chat_id)
        text = build_rank_message(
            db.get_rankings(chat_id, season_start_key(datetime.now(get_timezone(context)), season_length_days, season_mode, season_anchor)),
            "Current Campaign Ranking",
        )
        await query.edit_message_text(text=text, reply_markup=build_settings_keyboard(chat_id))
        await query.answer()
        return
    if action == "rankall":
        text = build_rank_message(db.get_total_rankings(chat_id), "All-Time Ranking")
        await query.edit_message_text(text=text, reply_markup=build_settings_keyboard(chat_id))
        await query.answer()
        return
    if action == "adminhelp":
        await query.edit_message_text(text=build_admin_help_message(), reply_markup=build_settings_keyboard(chat_id), parse_mode=ParseMode.HTML)
        await query.answer()
        return
    if action == "tierup":
        rows = db.get_prize_settings(chat_id)
        tiers = get_prize_tiers(rows)
        next_tier = (tiers[-1] if tiers else 0) + 1
        if next_tier > MAX_PRIZE_TIERS:
            await query.answer(f"You can add up to {MAX_PRIZE_TIERS} tiers.", show_alert=True)
            return
        db.add_prize_tier(chat_id, next_tier)
        await query.edit_message_text(
            text=build_admin_settings_text(context, chat_id, title),
            reply_markup=build_settings_keyboard(chat_id),
        )
        await query.answer(f"Tier {next_tier} added.")
        return
    if action == "tierdown":
        rows = db.get_prize_settings(chat_id)
        tiers = get_prize_tiers(rows)
        if len(tiers) <= 1:
            await query.answer("At least one tier must remain.", show_alert=True)
            return
        remove_tier = tiers[-1]
        db.delete_prize_tier(chat_id, remove_tier)
        rows = db.get_prize_settings(chat_id)
        normalized = normalize_existing_percentages(rows)
        tiers = get_prize_tiers(rows)
        for current_tier, weight in zip(tiers, normalized):
            db.set_prize_weight(chat_id, current_tier, weight)
        await query.edit_message_text(
            text=build_admin_settings_text(context, chat_id, title),
            reply_markup=build_settings_keyboard(chat_id),
        )
        await query.answer(f"Tier {remove_tier} removed.")
        return
    if action == "tierquick":
        rows = db.get_prize_settings(chat_id)
        tiers = get_prize_tiers(rows)
        next_tier = (tiers[-1] if tiers else 0) + 1
        if next_tier > MAX_PRIZE_TIERS:
            await query.answer(f"You can add up to {MAX_PRIZE_TIERS} tiers.", show_alert=True)
            return
        pending_bucket = get_pending_setup_bucket(context)
        session_chat_id = query.message.chat.id if query.message else chat_id
        pending_bucket[(session_chat_id, user.id)] = {"tier": next_tier, "stage": "name", "target_chat_id": chat_id}
        guide_text = (
            f"[Renaiss Collector Console]\n\n"
            f"Tier {next_tier} quick setup is starting.\n\n"
            "1. Send the card name in your next message.\n"
            "Example: Coffee Coupon\n\n"
            "Send another Renaiss command to leave quick setup."
        )
        await query.edit_message_text(text=guide_text, reply_markup=build_settings_keyboard(chat_id))
        await query.answer(f"Tier {next_tier} quick setup started.")
        return
    if action in {"messageguide", "ticketchanceguide"}:
        current_chance = get_cached_message_ticket_chance(context, chat_id)
        current_cooldown = get_cached_message_cooldown_seconds(context, chat_id)
        current_min_length = get_cached_minimum_message_length(context, chat_id)
        current_season_mode = season_mode_label(*get_chat_season_config(context, chat_id)[:2])
        guide_text = (
            "[Renaiss Collector Console]\n\n"
            f"Current Credit Drop Chance: {current_chance}%\n"
            f"Current message cooldown: {current_cooldown} seconds\n"
            f"Current minimum message length: {current_min_length} characters\n\n"
            f"Current campaign schedule: {current_season_mode}\n\n"
            "Community admins can update these settings with:\n"
            "/setticketchance 5\n"
            "/setcooldown 30\n"
            "/setminlength 3\n"
            "/setseason weekly\n"
            "/setseason monthly\n"
            "/setseason custom 14\n"
            "/setseason range 04-10 04-24"
        )
        await query.edit_message_text(text=guide_text, reply_markup=build_settings_keyboard(chat_id))
        await query.answer("The community configuration guide is open.")
        return

    if action == "prizeguide":
        guide_text = (
            "[Renaiss Collector Console]\n\n"
            "Use this order to configure a card tier.\n\n"
            "1. Add the tier\n"
            "/settiercount 6\n\n"
            "2. Set the card name\n"
            "/setprize 6 Coffee Coupon\n\n"
            "3. Set Card Drop Chances\n"
            "/setweight 6 8\n"
            "/setpercent 5 10 15 20 42 8\n\n"
            "4. Set stock\n"
            "/setstock 6 20\n\n"
            "5. Block duplicate campaign drops\n"
            "/setduplicateblock 6 on\n\n"
            "Use Quick Add Tier in the settings panel to start the guided flow."
        )
        await query.edit_message_text(text=guide_text, reply_markup=build_settings_keyboard(chat_id))
        await query.answer("Card tier setup guide opened.")
        return

    text = build_admin_settings_text(context, chat_id, title)
    await query.edit_message_text(text=text, reply_markup=build_settings_keyboard(chat_id))
    await query.answer()


async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    if not query or not query.data or not user:
        return
    parts = query.data.split(":")
    if len(parts) < 4:
        await query.answer()
        return
    _, action, chat_id_text, owner_id_text = parts[:4]
    extra = parts[4:]
    chat_id = int(chat_id_text)
    owner_id = int(owner_id_text)
    if is_whitelist_enforced(context) and not get_cached_chat_whitelist_enabled(context, chat_id):
        await query.answer("This community is not enabled for the Renaiss demo yet.", show_alert=True)
        return
    if user.id != owner_id:
        await query.answer("Only the collector who opened this menu can use it.", show_alert=True)
        return
    if not allow_button_action(context, chat_id, user.id, f"menu:{action}"):
        await query.answer("Please wait a moment before trying again.", show_alert=False)
        return
    db = get_db(context)
    is_admin = await is_admin_user(context, chat_id, user.id)
    menu_markup = build_menu_keyboard(chat_id, owner_id, is_admin)
    rank_menu_markup = build_menu_rank_keyboard(chat_id, owner_id, is_admin)

    if action == "ticket":
        db.upsert_user(user.id, user.username, display_name_from_user(user))
        db.ensure_ticket_row(chat_id, user.id)
        ticket_count = db.get_ticket_count(chat_id, user.id)
        await query.edit_message_text(build_ticket_message(display_name_from_user(user), ticket_count), reply_markup=menu_markup)
        await query.answer()
        return

    if action == "inventory":
        raw_items = db.get_active_user_items(chat_id, user.id)
        credit_count = db.get_ticket_count(chat_id, user.id)
        items: list[dict] = []
        for row in raw_items:
            expires_at = row["expires_at"]
            if isinstance(expires_at, str):
                expires_at = datetime.fromisoformat(expires_at)
            items.append(build_item_view(chat_id, row["item_name"], expires_at, context, row.get("bonus_chance"), int(row["id"])))
        await query.answer("Pack Boosters opened.")
        inventory_text = build_inventory_message(display_name_from_user(user), credit_count, items)
        inventory_markup = build_inventory_keyboard(chat_id, owner_id, items, is_admin)
        message_text = getattr(query.message, "text", None)
        if message_text:
            await query.edit_message_text(
                inventory_text,
                reply_markup=inventory_markup,
            )
        else:
            sent_message = await context.bot.send_message(
                chat_id=query.message.chat_id,
                text=inventory_text,
                reply_markup=inventory_markup,
            )
            schedule_message_deletion(context, sent_message.chat_id, sent_message.message_id, 120)
            try:
                await query.message.delete()
            except Exception:
                pass
        return

    if action == "inventoryitem":
        item_id = int(extra[0]) if extra else 0
        raw_items = db.get_active_user_items(chat_id, user.id)
        selected_row = next((row for row in raw_items if int(row["id"]) == item_id), None)
        if selected_row is None:
            await query.answer("You do not currently own that item.", show_alert=True)
            return
        expires_at = selected_row["expires_at"]
        if isinstance(expires_at, str):
            expires_at = datetime.fromisoformat(expires_at)
        item = build_item_view(chat_id, selected_row["item_name"], expires_at, context, selected_row.get("bonus_chance"), int(selected_row["id"]))
        await query.answer(f"{item['display_name']} details opened.")
        detail_text = build_item_detail_message(display_name_from_user(user), item)
        if item.get("photo_path") and Path(item["photo_path"]).exists():
            with Path(item["photo_path"]).open("rb") as image_file:
                sent_message = await context.bot.send_photo(
                    chat_id=query.message.chat_id,
                    photo=image_file,
                    caption=detail_text,
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Pack Boosters", callback_data=f"menu:inventory:{chat_id}:{owner_id}")]]),
                )
            schedule_message_deletion(context, sent_message.chat_id, sent_message.message_id, 120)
        else:
            sent_message = await context.bot.send_message(
                chat_id=query.message.chat_id,
                text=detail_text,
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Pack Boosters", callback_data=f"menu:inventory:{chat_id}:{owner_id}")]]),
            )
            schedule_message_deletion(context, sent_message.chat_id, sent_message.message_id, 120)
        try:
            await query.message.delete()
        except Exception:
            pass
        return

    if action == "draw":
        state = get_runtime_state(context)
        now = datetime.now(get_timezone(context))
        draw_key = (chat_id, user.id)
        last_opened = state["menu_draw_cooldowns"].get(draw_key)
        cooldown_seconds = get_settings(context).menu_draw_cooldown_seconds
        if last_opened is not None and now - last_opened < timedelta(seconds=cooldown_seconds):
            await query.answer(f"You can open the pack board once every {cooldown_seconds} seconds.", show_alert=False)
            return
        db.upsert_user(user.id, user.username, display_name_from_user(user))
        db.ensure_ticket_row(chat_id, user.id)
        ticket_count = db.get_ticket_count(chat_id, user.id)
        if ticket_count <= 0:
            await query.answer(f"Not enough {CREDIT_NAME}.", show_alert=True)
            return
        if choose_prize_for_chat(db.get_prize_settings(chat_id)) is None:
            await query.answer("No card drops remain.", show_alert=True)
            return
        state["menu_draw_cooldowns"][draw_key] = now
        await query.answer("Pack board opened.")
        board_message = await query.message.reply_text(
            build_draw_board_message(display_name_from_user(user), ticket_count),
            reply_markup=build_draw_keyboard(chat_id, user.id),
        )
        schedule_message_deletion(context, chat_id, board_message.message_id, delay_seconds=60)
        return

    if action == "home":
        await query.edit_message_text("Choose a Renaiss tool.", reply_markup=menu_markup)
        await query.answer()
        return

    if action == "rankmenu":
        await query.edit_message_text(
            "[Renaiss Collector Console]\n\nChoose a ranking view.",
            reply_markup=rank_menu_markup,
        )
        await query.answer()
        return

    if action == "rankseason":
        season_mode, season_length_days, season_anchor = get_chat_season_config(context, chat_id)
        text = build_rank_message(
            db.get_rankings(chat_id, season_start_key(datetime.now(get_timezone(context)), season_length_days, season_mode, season_anchor)),
            "Current Campaign Ranking",
            build_public_season_label(context, chat_id),
        )
        await query.edit_message_text(text, reply_markup=rank_menu_markup)
        await query.answer()
        return

    if action == "rankall":
        text = build_rank_message(db.get_total_rankings(chat_id), "All-time Ranking")
        await query.edit_message_text(text, reply_markup=rank_menu_markup)
        await query.answer()
        return

    if action == "history":
        rows = db.get_user_collection_summary(chat_id, user.id)
        text = build_collection_summary_message(display_name_from_user(user), rows, len(CARD_CATALOG))
        await query.edit_message_text(text, reply_markup=menu_markup)
        await send_collection_gallery(context, query.message, rows)
        await query.answer()
        return

    if action == "prizes":
        await query.edit_message_text(
            build_prize_settings_message(db.get_prize_settings(chat_id), build_public_season_label(context, chat_id)),
            reply_markup=menu_markup,
        )
        await query.answer()
        return

    if action == "winners":
        period = "all"
        page = 1
        if extra:
            period = normalize_winners_period(extra[0])
        if len(extra) > 1:
            try:
                page = int(extra[1])
            except ValueError:
                page = 1
        safe_page = max(1, page)
        winners_start_at, winners_end_at = resolve_winners_window(context, chat_id, period)
        page_rows = db.get_chat_draw_history_page(chat_id, safe_page, WINNERS_PAGE_SIZE + 1, period=period, start_at=winners_start_at, end_at=winners_end_at)
        has_next = len(page_rows) > WINNERS_PAGE_SIZE
        rows = page_rows[:WINNERS_PAGE_SIZE]
        text = build_winners_page_message(resolve_chat_title(db, chat_id), rows, safe_page, period)
        if period == "season":
            text = f"{text}\n\nCurrent campaign: {build_public_season_label(context, chat_id)}"
        await query.edit_message_text(
            text,
            reply_markup=build_public_winners_keyboard(chat_id, owner_id, safe_page, has_next, period, is_admin),
        )
        await query.answer()
        return

    if action == "help":
        await query.edit_message_text(build_help_message(), reply_markup=menu_markup, parse_mode=ParseMode.HTML)
        await query.answer()
        return

    if action == "settings":
        if not is_admin:
            increment_metric(context, "admin_denied", chat_id=chat_id)
            await query.answer("Only administrators can use Settings.", show_alert=True)
            return
        if not await is_config_manager(context, chat_id, user.id):
            increment_metric(context, "admin_denied", chat_id=chat_id)
            await query.answer("Only administrators on this community's Renaiss allowlist can use Settings.", show_alert=True)
            return
        await query.answer("Open Settings in a direct message with the bot.", show_alert=True)
        return

    if action == "status":
        if not is_admin:
            increment_metric(context, "admin_denied", chat_id=chat_id)
            await query.answer("Only administrators can use Status.", show_alert=True)
            return
        state = get_runtime_state(context)
        runtime_metrics = dict(state["metrics"])
        chat_totals = {}
        global_totals = {}
        active_chat_count = 0
        try:
            flush_metric_buffer(context)
            totals = db.get_metric_totals(chat_id)
            chat_totals = totals.get("chat", {})
            global_totals = totals.get("global", {})
            active_chat_count = len(db.get_active_chats())
        except Exception:
            logger.exception("Failed to build status metrics")
        await query.edit_message_text(
            build_status_message("Renaiss Community Status", runtime_metrics, chat_totals, global_totals, active_chat_count),
            reply_markup=menu_markup,
        )
        await query.answer()
        return

    await query.answer()

async def settiercount_command(update: Update, context: ContextTypes.DEFAULT_TYPE, count_override: int | None = None) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    target = await resolve_admin_target_chat(update, context)
    if target is None:
        return
    target_chat_id, target_chat_title = target
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP} and not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, target_chat_id, user.id, "settiercount"):
        return
    if not await has_chat_settings_access(context, target_chat_id, user.id):
        await message.reply_text(f"Only a community admin or operator delegate for {chat_scope_label(update, target_chat_title)} can use this feature.")
        return
    count = count_override
    if count is None:
        if len(context.args) != 1:
            await message.reply_text(build_settiercount_usage_message())
            return
        try:
            count = int(context.args[0])
        except ValueError:
            await message.reply_text(build_settiercount_usage_message())
            return
    if count < 1 or count > MAX_PRIZE_TIERS:
        await message.reply_text(f"Tier count must be between 1 and {MAX_PRIZE_TIERS}.")
        return
    db.upsert_chat(target_chat_id, target_chat_title)
    rows = db.get_prize_settings(target_chat_id)
    current_tiers = get_prize_tiers(rows)
    current_count = len(current_tiers)
    if count > current_count:
        for tier in range(current_count + 1, count + 1):
            db.add_prize_tier(target_chat_id, tier)
    elif count < current_count:
        for tier in range(current_count, count, -1):
            db.delete_prize_tier(target_chat_id, tier)
        rows = db.get_prize_settings(target_chat_id)
        normalized = normalize_existing_percentages(rows)
        tiers = get_prize_tiers(rows)
        for tier, weight in zip(tiers, normalized):
            db.set_prize_weight(target_chat_id, tier, weight)
    await message.reply_text(build_settiercount_success_message(count))


async def addtier_command(update: Update, context: ContextTypes.DEFAULT_TYPE, tier_override: int | None = None) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    target = await resolve_admin_target_chat(update, context)
    if target is None:
        return
    target_chat_id, target_chat_title = target
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP} and not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, target_chat_id, user.id, "addtier"):
        return
    if not await has_chat_settings_access(context, target_chat_id, user.id):
        await message.reply_text(f"Only a community admin or operator delegate for {chat_scope_label(update, target_chat_title)} can use this feature.")
        return
    tier = tier_override
    if tier is None:
        if len(context.args) != 1:
            await message.reply_text(build_addtier_usage_message())
            return
        try:
            tier = int(context.args[0])
        except ValueError:
            await message.reply_text(build_addtier_usage_message())
            return
    db.upsert_chat(target_chat_id, target_chat_title)
    rows = db.get_prize_settings(target_chat_id)
    tiers = get_prize_tiers(rows)
    expected_tier = (tiers[-1] if tiers else 0) + 1
    if tier != expected_tier or tier > MAX_PRIZE_TIERS:
        await message.reply_text(f"Only the next tier can be added. The next available tier is {expected_tier}.")
        return
    db.add_prize_tier(target_chat_id, tier)
    await message.reply_text(build_addtier_success_message(tier))


async def removetier_command(update: Update, context: ContextTypes.DEFAULT_TYPE, tier_override: int | None = None) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    target = await resolve_admin_target_chat(update, context)
    if target is None:
        return
    target_chat_id, target_chat_title = target
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP} and not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, target_chat_id, user.id, "removetier"):
        return
    if not await has_chat_settings_access(context, target_chat_id, user.id):
        await message.reply_text(f"Only a community admin or operator delegate for {chat_scope_label(update, target_chat_title)} can use this feature.")
        return
    tier = tier_override
    if tier is None:
        if len(context.args) != 1:
            await message.reply_text(build_removetier_usage_message())
            return
        try:
            tier = int(context.args[0])
        except ValueError:
            await message.reply_text(build_removetier_usage_message())
            return
    db.upsert_chat(target_chat_id, target_chat_title)
    rows = db.get_prize_settings(target_chat_id)
    tiers = get_prize_tiers(rows)
    if len(tiers) <= 1:
        await message.reply_text("At least tier 1 must remain, so the tier count cannot be reduced further.")
        return
    if tier != tiers[-1]:
        await message.reply_text(f"Only the last tier can be removed. The removable tier is {tiers[-1]}.")
        return
    db.delete_prize_tier(target_chat_id, tier)
    rows = db.get_prize_settings(target_chat_id)
    normalized = normalize_existing_percentages(rows)
    tiers = get_prize_tiers(rows)
    for current_tier, weight in zip(tiers, normalized):
        db.set_prize_weight(target_chat_id, current_tier, weight)
    await message.reply_text(build_removetier_success_message(tier))


async def setprize_command(update: Update, context: ContextTypes.DEFAULT_TYPE, tier_override: int | None = None, name_override: str | None = None) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    target = await resolve_admin_target_chat(update, context)
    if target is None:
        return
    target_chat_id, target_chat_title = target
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP} and not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, target_chat_id, user.id, "setprize"):
        return
    if not await has_chat_settings_access(context, target_chat_id, user.id):
        await message.reply_text(f"Only a community admin or operator delegate for {chat_scope_label(update, target_chat_title)} can use this feature.")
        return
    tier = tier_override
    prize_name = name_override
    if tier is None or prize_name is None:
        if len(context.args) < 2:
            await message.reply_text(build_setprize_usage_message())
            return
        try:
            tier = int(context.args[0])
        except ValueError:
            await message.reply_text(build_setprize_usage_message())
            return
        prize_name = " ".join(context.args[1:]).strip()
    if not prize_name:
        await message.reply_text(build_setprize_usage_message())
        return
    db.upsert_chat(target_chat_id, target_chat_title)
    tiers = set(get_prize_tiers(db.get_prize_settings(target_chat_id)))
    if tier not in tiers:
        await message.reply_text(f"Tier {tier} does not exist in this community. Add it with the Renaiss tier command first.")
        return
    db.set_prize_name(target_chat_id, tier, prize_name)
    await message.reply_text(build_setprize_success_message(tier, prize_name))


async def setweight_command(update: Update, context: ContextTypes.DEFAULT_TYPE, tier_override: int | None = None, weight_override: int | None = None) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    target = await resolve_admin_target_chat(update, context)
    if target is None:
        return
    target_chat_id, target_chat_title = target
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP} and not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, target_chat_id, user.id, "setweight"):
        return
    if not await has_chat_settings_access(context, target_chat_id, user.id):
        await message.reply_text(f"Only a community admin or operator delegate for {chat_scope_label(update, target_chat_title)} can use this feature.")
        return
    tier = tier_override
    weight = weight_override
    if tier is None or weight is None:
        if len(context.args) != 2:
            await message.reply_text(build_setweight_usage_message())
            return
        try:
            tier = int(context.args[0])
            weight = parse_percentage_text(context.args[1])
        except ValueError:
            await message.reply_text(build_setweight_usage_message())
            return
    if weight is None or weight < 0 or weight > PROBABILITY_TOTAL_UNITS:
        await message.reply_text("Chance must be a number from 0.0 to 100.0, for example 0.5.")
        return
    db.upsert_chat(target_chat_id, target_chat_title)
    rows = db.get_prize_settings(target_chat_id)
    tiers = get_prize_tiers(rows)
    if tier not in tiers:
        await message.reply_text(f"Tier {tier} does not exist in this community. Add it with the Renaiss tier command first.")
        return
    rebalanced = rebalance_percentages(rows, tier, weight)
    if rebalanced is None:
        await message.reply_text("The current settings cannot be rebalanced automatically.")
        return
    for prize_tier, prize_weight in zip(tiers, rebalanced):
        db.set_prize_weight(target_chat_id, prize_tier, prize_weight)
    await message.reply_text(build_setweight_success_message(target_chat_title, tier, weight))


async def setstock_command(update: Update, context: ContextTypes.DEFAULT_TYPE, tier_override: int | None = None, stock_override: int | None = None) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    target = await resolve_admin_target_chat(update, context)
    if target is None:
        return
    target_chat_id, target_chat_title = target
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP} and not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, target_chat_id, user.id, "setstock"):
        return
    if not await has_chat_settings_access(context, target_chat_id, user.id):
        await message.reply_text(f"Only a community admin or operator delegate for {chat_scope_label(update, target_chat_title)} can use this feature.")
        return
    tier = tier_override
    stock = stock_override
    if tier is None or stock is None:
        if len(context.args) != 2:
            await message.reply_text(build_setstock_usage_message())
            return
        try:
            tier = int(context.args[0])
            stock = int(context.args[1])
        except ValueError:
            await message.reply_text(build_setstock_usage_message())
            return
    if stock < 0:
        await message.reply_text("Stock must be at least 0.")
        return
    db.upsert_chat(target_chat_id, target_chat_title)
    tiers = set(get_prize_tiers(db.get_prize_settings(target_chat_id)))
    if tier not in tiers:
        await message.reply_text(f"Tier {tier} does not exist in this community. Add it with the Renaiss tier command first.")
        return
    db.set_prize_stock(target_chat_id, tier, stock)
    await message.reply_text(build_setstock_success_message(tier, stock))


async def setduplicateblock_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    tier_override: int | None = None,
    blocked_override: bool | None = None,
) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    target = await resolve_admin_target_chat(update, context)
    if target is None:
        return
    target_chat_id, target_chat_title = target
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP} and not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, target_chat_id, user.id, "setduplicateblock"):
        return
    if not await has_chat_settings_access(context, target_chat_id, user.id):
        await message.reply_text(f"Only a community admin or operator delegate for {chat_scope_label(update, target_chat_title)} can use this feature.")
        return

    tier = tier_override
    blocked = blocked_override
    if tier is None or blocked is None:
        if len(context.args) < 2:
            await message.reply_text(build_setduplicate_usage_message())
            return
        try:
            tier = int(context.args[0])
        except ValueError:
            await message.reply_text(build_setduplicate_usage_message())
            return
        state_text = context.args[1].strip().lower()
        if state_text in {"on", "켜기", "금지", "true", "1"}:
            blocked = True
        elif state_text in {"off", "끄기", "해제", "false", "0"}:
            blocked = False
        else:
            await message.reply_text(build_setduplicate_usage_message())
            return

    rows = db.get_prize_settings(target_chat_id)
    tiers = get_prize_tiers(rows)
    if tier not in tiers:
        await message.reply_text(f"Tier {tier} does not exist yet.")
        return

    db.set_duplicate_win_blocked(target_chat_id, tier, bool(blocked))
    await message.reply_text(build_setduplicate_success_message(tier, bool(blocked)))


async def setmessagecooldown_command(update: Update, context: ContextTypes.DEFAULT_TYPE, cooldown_override: int | None = None) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    target = await resolve_admin_target_chat(update, context)
    if target is None:
        return
    target_chat_id, target_chat_title = target
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP} and not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, target_chat_id, user.id, "setmessagecooldown"):
        return
    if not await has_chat_settings_access(context, target_chat_id, user.id):
        await message.reply_text(f"Only a community admin or operator delegate for {chat_scope_label(update, target_chat_title)} can use this feature.")
        return
    cooldown = cooldown_override
    if cooldown is None:
        if len(context.args) != 1:
            await message.reply_text("Usage: renaiss cooldown 30 or /setcooldown 30.")
            return
        try:
            cooldown = int(context.args[0])
        except ValueError:
            await message.reply_text("Usage: renaiss cooldown 30 or /setcooldown 30.")
            return
    if cooldown < 0 or cooldown > 3600:
        await message.reply_text("Cooldown must be between 0 and 3600 seconds.")
        return
    db.upsert_chat(target_chat_id, target_chat_title)
    db.set_chat_setting_int(target_chat_id, "message_cooldown_seconds", cooldown)
    set_cached_message_cooldown_seconds(context, target_chat_id, cooldown)
    await message.reply_text(f"{chat_scope_label(update, target_chat_title)} message cooldown is now {cooldown} seconds.")


async def setminlength_command(update: Update, context: ContextTypes.DEFAULT_TYPE, length_override: int | None = None) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    target = await resolve_admin_target_chat(update, context)
    if target is None:
        return
    target_chat_id, target_chat_title = target
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP} and not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, target_chat_id, user.id, "setminlength"):
        return
    if not await has_chat_settings_access(context, target_chat_id, user.id):
        await message.reply_text(f"Only a community admin or operator delegate for {chat_scope_label(update, target_chat_title)} can use this feature.")
        return
    minimum_length = length_override
    if minimum_length is None:
        if len(context.args) != 1:
            await message.reply_text("Usage: renaiss minimum length 3 or /setminlength 3.")
            return
        try:
            minimum_length = int(context.args[0])
        except ValueError:
            await message.reply_text("Usage: renaiss minimum length 3 or /setminlength 3.")
            return
    if minimum_length < 1 or minimum_length > 100:
        await message.reply_text("Minimum message length must be between 1 and 100 characters.")
        return
    db.upsert_chat(target_chat_id, target_chat_title)
    db.set_chat_setting_int(target_chat_id, "minimum_message_length", minimum_length)
    set_cached_minimum_message_length(context, target_chat_id, minimum_length)
    await message.reply_text(f"{chat_scope_label(update, target_chat_title)} minimum message length is now {minimum_length}.")


async def setseason_command(update: Update, context: ContextTypes.DEFAULT_TYPE, season_override: str | None = None) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    target = await resolve_admin_target_chat(update, context)
    if target is None:
        return
    target_chat_id, target_chat_title = target
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP} and not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, target_chat_id, user.id, "setseason"):
        return
    if not await has_chat_settings_access(context, target_chat_id, user.id):
        await message.reply_text(f"Only a community admin or operator delegate for {chat_scope_label(update, target_chat_title)} can use this feature.")
        return

    season_expression = season_override.strip() if season_override else " ".join(context.args).strip()
    if not season_expression:
        await message.reply_text("Usage: renaiss campaign weekly, renaiss campaign monthly, renaiss campaign custom 14, or /setseason weekly|monthly|custom 14.")
        return

    tz = get_timezone(context)
    current_mode, current_length_days, current_anchor = get_chat_season_config(context, target_chat_id)
    current_config_start_at = current_season_start_datetime(datetime.now(tz), current_mode, current_length_days, current_anchor)
    season_mode = "weekly"
    season_length_days = 7
    db.upsert_chat(target_chat_id, target_chat_title)
    anchor_datetime: datetime | None = None
    normalized_expression = season_expression.replace(" ", "")

    mapping = {
        "weekly": "weekly",
        "주간": "weekly",
        "monthly": "monthly",
        "월간": "monthly",
    }
    if normalized_expression.startswith("설정"):
        configured_expression = normalized_expression[len("설정") :]
        if not configured_expression:
            await message.reply_text("Include a campaign setting, for example: renaiss campaign weekly, renaiss campaign monthly, or renaiss campaign custom 14.")
            return
        normalized_expression = configured_expression

    if normalized_expression in mapping:
        season_mode = mapping[normalized_expression]
        season_length_days = 30 if season_mode == "monthly" else 7
    elif normalized_expression.startswith("직접"):
        custom_part = normalized_expression[len("직접") :]
        parsed_range = parse_custom_season_range(custom_part, tz)
        if parsed_range is not None:
            season_mode = "custom"
            anchor_datetime, season_length_days = parsed_range
        elif custom_part.endswith("일"):
            try:
                season_length_days = int(custom_part[:-1])
            except ValueError:
                await message.reply_text("Custom campaigns need a day count or date range.")
                return
            if season_length_days < 1 or season_length_days > 365:
                await message.reply_text("Custom campaign length must be between 1 and 365 days.")
                return
            season_mode = "custom"
            anchor_datetime = datetime.now(tz).replace(hour=0, minute=0, second=0, microsecond=0)
        else:
            await message.reply_text("Enter a custom campaign as a day count or date range, for example: custom 14 or range 04-10 04-24.")
            return
    elif (parsed_range := parse_custom_season_range(normalized_expression, tz)) is not None:
        season_mode = "custom"
        anchor_datetime, season_length_days = parsed_range
    elif normalized_expression.endswith("일"):
        try:
            season_length_days = int(normalized_expression[:-1])
        except ValueError:
            await message.reply_text("The campaign setting could not be parsed.")
            return
        if season_length_days < 1 or season_length_days > 365:
            await message.reply_text("Custom campaign length must be between 1 and 365 days.")
            return
        season_mode = "custom"
        anchor_datetime = datetime.now(tz).replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        raw_parts = season_expression.split()
        if len(raw_parts) >= 1 and raw_parts[0].lower() == "custom":
            if len(raw_parts) >= 3 and raw_parts[1].lower() == "range":
                range_text = f"{raw_parts[1]} {raw_parts[2]}"
            if len(raw_parts) >= 3 and raw_parts[1].count("-") == 1 and raw_parts[2].count("-") == 1:
                parsed_range = parse_custom_season_range(f"{raw_parts[1]}~{raw_parts[2]}", tz)
                if parsed_range is None:
                    await message.reply_text("The custom campaign date range could not be parsed. Example: /setseason range 04-10 04-24.")
                    return
                season_mode = "custom"
                anchor_datetime, season_length_days = parsed_range
            elif len(raw_parts) >= 2:
                try:
                    season_length_days = int(raw_parts[1].replace("일", ""))
                except ValueError:
                    await message.reply_text("Provide a custom campaign day count or date range. Example: /setseason custom 14 or /setseason range 04-10 04-24.")
                    return
                if season_length_days < 1 or season_length_days > 365:
                    await message.reply_text("Custom campaign length must be between 1 and 365 days.")
                    return
                season_mode = "custom"
                anchor_datetime = datetime.now(tz).replace(hour=0, minute=0, second=0, microsecond=0)
            else:
                await message.reply_text("Provide a custom campaign day count or date range. Example: renaiss campaign custom 14 or /setseason range 04-10 04-24.")
                return
        elif len(raw_parts) >= 3 and raw_parts[0].lower() == "range":
            parsed_range = parse_custom_season_range(f"{raw_parts[1]}~{raw_parts[2]}", tz)
            if parsed_range is None:
                await message.reply_text("The campaign date range could not be parsed. Example: /setseason range 04-10 04-24.")
                return
            season_mode = "custom"
            anchor_datetime, season_length_days = parsed_range
        else:
            await message.reply_text("Choose a weekly, monthly, or custom campaign. Example: renaiss campaign weekly, renaiss campaign monthly, or renaiss campaign custom 14.")
            return

    now = datetime.now(tz)
    new_start_at = current_season_start_datetime(now, season_mode, season_length_days, anchor_datetime)
    new_end_at = season_end_datetime(now, season_mode, season_length_days, anchor_datetime)
    active_season = db.get_active_chat_season(target_chat_id, now.isoformat())
    if active_season is not None:
        if new_start_at != current_config_start_at:
            await message.reply_text(
                "The start date of an active campaign cannot be changed.\n"
                "Change only the end date, or end the campaign before configuring a new one."
            )
            return

    db.set_chat_setting_int(target_chat_id, "season_mode_type", {"weekly": 0, "monthly": 1, "custom": 2}[season_mode])
    db.set_chat_setting_int(target_chat_id, "season_length_days", season_length_days)
    if season_mode == "custom" and anchor_datetime is not None:
        db.set_chat_setting_int(target_chat_id, "season_anchor_ymd", int(anchor_datetime.strftime("%Y%m%d")))
    elif season_mode != "custom":
        db.set_chat_setting_int(target_chat_id, "season_anchor_ymd", 0)
    set_cached_season_length_days(context, target_chat_id, season_length_days)
    set_cached_season_mode(context, target_chat_id, season_mode)
    set_cached_season_anchor_datetime(context, target_chat_id, anchor_datetime)
    db.upsert_chat_season_history(
        target_chat_id,
        season_mode,
        season_length_days,
        new_start_at.isoformat(),
        new_end_at.isoformat(),
    )
    await message.reply_text(f"{chat_scope_label(update, target_chat_title)} campaign mode is now {season_mode_label(season_mode, season_length_days, anchor_datetime)}.")


async def seasonend_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    target = await resolve_admin_target_chat(update, context)
    if target is None:
        return
    target_chat_id, target_chat_title = target
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP} and not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, target_chat_id, user.id, "seasonend"):
        return
    if not await has_chat_settings_access(context, target_chat_id, user.id):
        await message.reply_text(f"Only a community admin or operator delegate for {chat_scope_label(update, target_chat_title)} can use this feature.")
        return

    tz = get_timezone(context)
    now = datetime.now(tz).replace(second=0, microsecond=0)
    active_season = db.get_active_chat_season(target_chat_id, now.isoformat())
    if active_season is None:
        season_mode, season_length_days, season_anchor = get_chat_season_config(context, target_chat_id)
        current_start_at = current_season_start_datetime(now, season_mode, season_length_days, season_anchor)
        current_end_at = season_end_datetime(now, season_mode, season_length_days, season_anchor)
        db.upsert_chat_season_history(
            target_chat_id,
            season_mode,
            season_length_days,
            current_start_at.isoformat(),
            current_end_at.isoformat(),
        )
        active_season = db.get_active_chat_season(target_chat_id, now.isoformat())
        if active_season is None:
            await message.reply_text(f"{chat_scope_label(update, target_chat_title)} has no active campaign.")
            return
    ended = db.end_active_chat_season(target_chat_id, now.isoformat())
    if not ended:
        await message.reply_text(f"{chat_scope_label(update, target_chat_title)} active campaign could not be ended. Try again shortly.")
        return
    await message.reply_text(
        f"{chat_scope_label(update, target_chat_title)} active campaign ended.\n"
        f"Ended at: {format_admin_date_label(now)}\n"
        "You can now configure a new campaign."
    )


async def setticketchance_command(update: Update, context: ContextTypes.DEFAULT_TYPE, chance_override: int | None = None) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    target = await resolve_admin_target_chat(update, context)
    if target is None:
        return
    target_chat_id, target_chat_title = target
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP} and not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, target_chat_id, user.id, "setticketchance"):
        return
    if not await has_chat_settings_access(context, target_chat_id, user.id):
        await message.reply_text(f"Only a community admin or operator delegate for {chat_scope_label(update, target_chat_title)} can use this feature.")
        return
    chance = chance_override
    if chance is None:
        if len(context.args) != 1:
            await message.reply_text(build_setticketchance_usage_message())
            return
        try:
            chance = int(context.args[0])
        except ValueError:
            await message.reply_text(build_setticketchance_usage_message())
            return
    if chance < 0 or chance > 100:
        await message.reply_text("Credit Drop Chance must be between 0 and 100.")
        return
    db.upsert_chat(target_chat_id, target_chat_title)
    db.set_message_ticket_chance(target_chat_id, chance)
    set_cached_message_ticket_chance(context, target_chat_id, chance)
    await message.reply_text(build_setticketchance_success_message(target_chat_title, chance))


async def setpackboosterbonus_command(update: Update, context: ContextTypes.DEFAULT_TYPE, bonus_override: int | None = None) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    target = await resolve_admin_target_chat(update, context)
    if target is None:
        return
    target_chat_id, target_chat_title = target
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP} and not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, target_chat_id, user.id, "setpackboosterbonus"):
        return
    if not await has_chat_settings_access(context, target_chat_id, user.id):
        await message.reply_text(f"Only a community admin or operator delegate for {chat_scope_label(update, target_chat_title)} can use this feature.")
        return
    bonus = bonus_override
    if bonus is None:
        await message.reply_text("Usage: renaiss pack booster chance 5.")
        return
    if bonus < 0 or bonus > 100:
        await message.reply_text("Pack Booster bonus chance must be between 0 and 100.")
        return
    db.upsert_chat(target_chat_id, target_chat_title)
    db.set_chat_setting_int(target_chat_id, "pack_booster_bonus_chance", bonus)
    set_cached_pack_booster_bonus_chance(context, target_chat_id, bonus)
    await message.reply_text(f"{chat_scope_label(update, target_chat_title)} Pack Booster bonus chance is now +{bonus}%.")


async def setpackboosterduration_command(update: Update, context: ContextTypes.DEFAULT_TYPE, duration_minutes_override: int | None = None) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    target = await resolve_admin_target_chat(update, context)
    if target is None:
        return
    target_chat_id, target_chat_title = target
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP} and not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, target_chat_id, user.id, "setpackboosterduration"):
        return
    if not await has_chat_settings_access(context, target_chat_id, user.id):
        await message.reply_text(f"Only a community admin or operator delegate for {chat_scope_label(update, target_chat_title)} can use this feature.")
        return
    duration_minutes = duration_minutes_override
    if duration_minutes is None:
        await message.reply_text("Usage: renaiss pack booster duration 7 days.")
        return
    if duration_minutes < 1 or duration_minutes > 365 * 24 * 60:
        await message.reply_text("Pack Booster duration must be between 1 minute and 365 days.")
        return
    db.upsert_chat(target_chat_id, target_chat_title)
    db.set_chat_setting_int(target_chat_id, "pack_booster_duration_minutes", duration_minutes)
    set_cached_pack_booster_duration_minutes(context, target_chat_id, duration_minutes)
    await message.reply_text(f"{chat_scope_label(update, target_chat_title)} Pack Booster duration is now {format_duration_text(duration_minutes)}.")


async def grantpackbooster_command(update: Update, context: ContextTypes.DEFAULT_TYPE, *, seasonal: bool = False) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    sender_actor = message.sender_chat if message else None
    if not chat or not message or (user is None and sender_actor is None):
        return
    target = await resolve_admin_target_chat(update, context)
    if target is None:
        return
    target_chat_id, target_chat_title = target
    actor_sender_chat_id: int | None = None
    actor_sender_chat_title: str | None = None
    if sender_actor is not None:
        if chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP}:
            await message.reply_text("Sender-profile grants can only be used in a community chat.")
            return
        if is_whitelist_enforced(context) and not get_cached_chat_whitelist_enabled(context, chat.id):
            await message.reply_text("This community is not on the Renaiss allowlist yet.")
            return
        if not allow_command_action(context, target_chat_id, sender_actor.id, "grantpackbooster"):
            return
        if not get_cached_sender_grant_profile_enabled(context, target_chat_id, sender_actor.id):
            await message.reply_text("This profile is not approved as a sender profile yet.")
            return
        actor_sender_chat_id = sender_actor.id
        actor_sender_chat_title = display_name_from_sender_chat(sender_actor)
    else:
        if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP} and not await ensure_chat_allowed(update, context):
            return
        if not allow_command_action(context, target_chat_id, user.id, "grantpackbooster"):
            return
        if not await has_chat_settings_access(context, target_chat_id, user.id):
            await message.reply_text(f"Only a community admin or operator delegate for {chat_scope_label(update, target_chat_title)} can use this feature.")
            return
    parsed_grant = parse_season_pack_booster_grant_command(message.text or "") if seasonal else parse_pack_booster_grant_command(message.text or "")
    if parsed_grant is None:
        if seasonal:
            await message.reply_text("Usage: reply to a collector with `renaiss campaign pack booster grant`, or add a bonus and optional @username.")
        else:
            await message.reply_text("Usage: reply to a collector with `renaiss pack booster grant`, or add a bonus, duration, and optional @username.")
        return
    mention_username, bonus_override, duration_override = parsed_grant
    if mention_username and message.reply_to_message and message.reply_to_message.from_user:
        await message.reply_text("Use either an @username or a replied message, not both.")
        return
    if bonus_override is not None and (bonus_override < 0 or bonus_override > 100):
        await message.reply_text("Pack Booster bonus chance must be a number from 0 to 100.")
        return
    target_user = message.reply_to_message.from_user if message.reply_to_message and message.reply_to_message.from_user else None
    target_user_id: int | None = None
    target_username: str | None = None
    target_name: str | None = None
    if target_user is not None:
        target_user_id = target_user.id
        target_username = target_user.username
        target_name = display_name_from_user(target_user)
    elif mention_username:
        user_row = db.get_user_by_username(mention_username)
        if user_row is None:
            await message.reply_text("The bot has not seen that @username yet. The collector must send a message in this community before receiving a grant.")
            return
        target_user_id = int(user_row["user_id"])
        target_username = user_row["username"]
        target_name = user_row["display_name"] or mention_username.lstrip("@")
    if target_user is None:
        if target_user_id is None:
            await message.reply_text("Reply to the collector or include an @username. In DM, only the @username form is available.")
            return
    if target_user_id is None or target_name is None:
        await message.reply_text("The grant recipient could not be found.")
        return
    if sender_actor is not None and target_user is None and not mention_username:
        await message.reply_text("Sender-profile item grants require a replied collector message or an @username.")
        return
    db.upsert_user(target_user_id, target_username, target_name)
    now = datetime.now(get_timezone(context))
    if seasonal:
        season_mode, season_length_days, season_anchor = get_chat_season_config(context, target_chat_id)
        new_expiry = season_end_datetime(now, season_mode, season_length_days, season_anchor)
        duration_minutes = None
    else:
        duration_minutes = duration_override if duration_override is not None else get_cached_pack_booster_duration_minutes(context, target_chat_id)
        new_expiry = now + timedelta(minutes=duration_minutes)
    bonus = bonus_override if bonus_override is not None else get_cached_pack_booster_bonus_chance(context, target_chat_id)
    item_name = SEASON_PACK_BOOSTER_ITEM_NAME if seasonal else PACK_BOOSTER_ITEM_NAME
    item_label = item_display_name(item_name)
    item_instance_id = db.add_user_item_with_event(
        chat_id=target_chat_id,
        user_id=target_user_id,
        item_name=item_name,
        expires_at=new_expiry.isoformat(),
        bonus_chance=bonus,
        actor_user_id=user.id if sender_actor is None else None,
        action="grant",
        actor_sender_chat_id=actor_sender_chat_id,
        actor_sender_chat_title=actor_sender_chat_title,
        note="season_grant" if seasonal else "manual_grant",
        idempotency_source="item_grant_command",
        idempotency_key=message_event_key(update, "season_pack_booster_grant" if seasonal else "pack_booster_grant"),
        update_id=update.update_id,
        message_id=message.message_id,
    )
    if item_instance_id is None:
        await message.reply_text("This item grant request was already processed.")
        return
    increment_daily_metric(context, target_chat_id, "item_grants", 1, now)
    set_cached_pack_booster_item(context, target_chat_id, target_user_id, item_name, new_expiry, bonus)
    actor_label = actor_sender_chat_title if sender_actor is not None else display_name_from_update(update)
    if seasonal:
        await message.reply_text(
            f"{actor_label} granted {item_label} to {target_name}.\n"
            f"- Bonus chance: +{bonus}%\n"
            f"- Expires: at the end of the current campaign\n"
            f"- End time: {format_admin_date_label(new_expiry)}"
        )
    else:
        await message.reply_text(
            f"{actor_label} granted {item_label} to {target_name}.\n"
            f"- Bonus chance: +{bonus}%\n"
            f"- Duration: {format_duration_text(duration_minutes)}\n"
            f"- Expires: {format_admin_date_label(new_expiry)}"
        )


async def setpercent_command(update: Update, context: ContextTypes.DEFAULT_TYPE, percentages_override: list[int] | None = None) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    target = await resolve_admin_target_chat(update, context)
    if target is None:
        return
    target_chat_id, target_chat_title = target
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP} and not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, target_chat_id, user.id, "setpercent"):
        return
    if not await has_chat_settings_access(context, target_chat_id, user.id):
        await message.reply_text(f"Only a community admin or operator delegate for {chat_scope_label(update, target_chat_title)} can use this feature.")
        return
    percentages = percentages_override
    if percentages is None:
        if not context.args:
            await message.reply_text(build_setpercent_usage_message())
            return
        try:
            percentages = [parse_percentage_text(value) for value in context.args]
        except ValueError:
            await message.reply_text(build_setpercent_usage_message())
            return
        if any(value is None for value in percentages):
            await message.reply_text(build_setpercent_usage_message())
            return
    db.upsert_chat(target_chat_id, target_chat_title)
    rows = db.get_prize_settings(target_chat_id)
    tiers = get_prize_tiers(rows)
    expanded = expand_partial_percentages(rows, percentages)
    if expanded is None:
        await message.reply_text("Enter Card Drop Chances in tier order. The total cannot exceed 100%.")
        return
    for tier, weight in zip(tiers, expanded):
        db.set_prize_weight(target_chat_id, tier, weight)
    await message.reply_text(build_setpercent_success_message(target_chat_title, list(zip(tiers, expanded))))


async def winners_command(update: Update, context: ContextTypes.DEFAULT_TYPE, period_override: str | None = None) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    if not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, chat.id, user.id, "winners"):
        return
    period = normalize_winners_period(period_override or (context.args[0] if context.args else None))
    db.upsert_chat(chat.id, chat_title_from_update(update))
    is_admin = False
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP}:
        try:
            is_admin = await is_admin_user(context, chat.id, user.id)
        except Exception:
            logger.exception("Failed to verify admin access for winners view")
    winners_start_at, winners_end_at = resolve_winners_window(context, chat.id, period)
    page_rows = db.get_chat_draw_history_page(chat.id, 1, WINNERS_PAGE_SIZE + 1, period=period, start_at=winners_start_at, end_at=winners_end_at)
    has_next = len(page_rows) > WINNERS_PAGE_SIZE
    rows = page_rows[:WINNERS_PAGE_SIZE]
    text = build_winners_page_message(chat_title_from_update(update), rows, 1, period)
    if period == "season":
        text = f"{text}\n\nCurrent campaign: {build_public_season_label(context, chat.id)}"
    await reply_text_with_cleanup(
        context,
        message,
        text,
        reply_markup=build_public_winners_keyboard(chat.id, user.id, 1, has_next, period, is_admin),
        delay_seconds=120,
    )


async def winner_collection_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    message = update.effective_message
    if not user or not message:
        return
    target = await resolve_admin_target_chat(update, context)
    if target is None:
        return
    target_chat_id, target_chat_title = target
    if not allow_command_action(context, target_chat_id, user.id, "winnercollection"):
        await message.reply_text("Please wait briefly before trying again.")
        return
    if not await has_chat_settings_access(context, target_chat_id, user.id):
        await message.reply_text("Only a community admin or operator delegate can use this feature.")
        return
    options = build_winner_collection_options(context, target_chat_id)
    await reply_text_with_cleanup(
        context,
        message,
        build_winner_collection_picker_message(target_chat_title, options),
        reply_markup=build_winner_collection_picker_keyboard(target_chat_id, options),
        delay_seconds=120,
    )


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    if not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, chat.id, user.id, "status"):
        await message.reply_text("Please wait briefly before trying again.")
        return
    if not await ensure_admin(update, context):
        return
    if not await ensure_config_manager(update, context, chat.id):
        return
    state = get_runtime_state(context)
    runtime_metrics = dict(state["metrics"])
    chat_totals: dict = {}
    global_totals: dict = {}
    active_chat_count = 0
    try:
        flush_metric_buffer(context)
        totals = db.get_metric_totals(chat.id) or {"chat": {}, "global": {}}
        chat_totals = totals.get("chat", {})
        global_totals = totals.get("global", {})
        active_chat_count = len(db.get_active_chats())
    except Exception:
        logger.exception("Failed to build status metrics")
    await reply_text_with_cleanup(
        context,
        message,
        build_status_message(
            chat_title_from_update(update),
            runtime_metrics,
            chat_totals,
            global_totals,
            active_chat_count,
        ),
        delay_seconds=120,
    )
async def rank_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    if not chat or not user:
        return
    if not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, chat.id, user.id, "rank"):
        return
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP}:
        db.upsert_chat(chat.id, chat_title_from_update(update))
    mode = "season"
    if getattr(context, "args", None):
        first_arg = context.args[0].strip().lower()
        if first_arg in {"all", "total", "전체"}:
            mode = "all"
    if mode == "all":
        rankings = db.get_total_rankings(chat.id)
        await reply_text_with_cleanup(
            context,
            update.effective_message,
            build_rank_message(rankings, "All-time Ranking"),
            delay_seconds=120,
        )
        return
    season_mode, season_length_days, season_anchor = get_chat_season_config(context, chat.id)
    rankings = db.get_rankings(chat.id, season_start_key(datetime.now(get_timezone(context)), season_length_days, season_mode, season_anchor))
    await reply_text_with_cleanup(
        context,
        update.effective_message,
        build_rank_message(rankings, "Current Campaign Ranking", build_public_season_label(context, chat.id)),
        delay_seconds=120,
    )


async def history_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    if not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, chat.id, user.id, "history"):
        return
    rows = db.get_user_collection_summary(chat.id, user.id)
    await reply_text_with_cleanup(
        context,
        message,
        build_collection_summary_message(display_name_from_update(update), rows, len(CARD_CATALOG)),
        delay_seconds=120,
    )
    await send_collection_gallery(context, message, rows)


async def inventory_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    if not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, chat.id, user.id, "inventory"):
        return
    raw_items = db.get_active_user_items(chat.id, user.id)
    credit_count = db.get_ticket_count(chat.id, user.id)
    items: list[dict] = []
    for row in raw_items:
        expires_at = row["expires_at"]
        if isinstance(expires_at, str):
            expires_at = datetime.fromisoformat(expires_at)
        items.append(build_item_view(chat.id, row["item_name"], expires_at, context, row.get("bonus_chance"), int(row["id"])))

    await send_inventory_response(context, message, display_name_from_update(update), credit_count, items)


async def send_inventory_response(context: ContextTypes.DEFAULT_TYPE, message, display_name: str, credit_count: int, items: list[dict]) -> None:
    inventory_text = build_inventory_message(display_name, credit_count, items)
    owner_id = getattr(getattr(message, "from_user", None), "id", None)
    chat_id = getattr(getattr(message, "chat", None), "id", None)
    reply_markup = None
    if owner_id is not None and chat_id is not None:
        is_admin = await is_admin_user(context, chat_id, owner_id)
        reply_markup = build_inventory_keyboard(chat_id, owner_id, items, is_admin)
    await reply_text_with_cleanup(
        context,
        message,
        inventory_text,
        reply_markup=reply_markup,
        delay_seconds=120,
    )


async def wallet_command(update: Update, context: ContextTypes.DEFAULT_TYPE, wallet_address: str) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    if not await ensure_chat_allowed(update, context, allow_superadmin_override=True):
        return
    normalized_wallet = wallet_address.strip()
    if not is_valid_bnb_wallet(normalized_wallet):
        await message.reply_text("Invalid BNB Chain wallet address. Use `renaiss wallet 0x...` with 40 hex characters.")
        return
    db.upsert_user(user.id, user.username, display_name_from_update(update))
    db.set_collector_wallet(chat.id, user.id, normalized_wallet)
    await message.reply_text(
        "Wallet linked for display only. This demo does not request private keys, sign messages, mint NFTs, or send transactions."
    )


async def play_pack_opening_animation(query, name: str, selected_index: int) -> None:
    frames = build_pack_opening_frames(name, selected_index)
    for frame_index, frame in enumerate(frames):
        try:
            await query.edit_message_text(frame)
        except BadRequest:
            logger.debug("Pack opening animation frame could not be edited")
            break
        if frame_index < len(frames) - 1:
            await asyncio.sleep(0.65)


async def draw_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    chat = update.effective_chat
    user = update.effective_user
    if not chat or not user:
        return
    if not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, chat.id, user.id, "draw"):
        return
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP}:
        db.upsert_chat(chat.id, chat_title_from_update(update))
    db.upsert_user(user.id, user.username, display_name_from_update(update))
    db.ensure_ticket_row(chat.id, user.id)
    ticket_count = db.get_ticket_count(chat.id, user.id)
    if ticket_count <= 0:
        await update.effective_message.reply_text(build_no_ticket_message())
        return
    if choose_prize_for_chat(db.get_prize_settings(chat.id)) is None:
        await update.effective_message.reply_text(build_no_available_prize_message())
        return
    board_message = await update.effective_message.reply_text(
        build_draw_board_message(display_name_from_update(update), ticket_count),
        reply_markup=build_draw_keyboard(chat.id, user.id),
    )
    schedule_message_deletion(context, chat.id, board_message.message_id, delay_seconds=60)


def perform_bulk_draws(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    user,
    requested_count: int,
) -> dict:
    db = get_db(context)
    settings = get_settings(context)
    available_tickets = db.get_ticket_count(chat_id, user.id)
    if available_tickets <= 0:
        return {"status": "no_ticket"}

    actual_count = min(requested_count, available_tickets)
    if actual_count <= 0:
        return {"status": "no_ticket"}

    prize_counts: Counter[tuple[int, str]] = Counter()
    remaining_tickets = available_tickets
    season_started_at = current_season_started_at_for_chat(context, chat_id)

    for _ in range(actual_count):
        result = db.perform_draw(
            chat_id,
            user.id,
            user.username,
            display_name_from_user(user),
            settings.draw_cost,
            season_started_at=season_started_at,
        )
        increment_metric(context, "draw_requests", chat_id=chat_id)
        if result["status"] == "no_ticket":
            break
        if result["status"] == "no_prize":
            if not prize_counts:
                return {"status": "no_prize"}
            break
        increment_metric(context, "draw_success", chat_id=chat_id)
        remaining_tickets = int(result["remaining_tickets"])
        prize_key = (int(result["prize_tier"]), str(result["prize_name"]))
        prize_counts[prize_key] += 1

    summary = [(tier, name, count) for (tier, name), count in sorted(prize_counts.items(), key=lambda item: item[0][0])]
    return {
        "status": "ok" if summary else "no_prize",
        "used_tickets": sum(count for _tier, _name, count in summary),
        "remaining_tickets": remaining_tickets,
        "prize_counter": summary,
    }


async def draw_button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    message = query.message if query else None
    if not query or not user or not query.data or not message:
        return
    parts = query.data.split(":")
    action = parts[0]
    chat_id_text = parts[1]
    owner_id_text = parts[2]
    chat_id = int(chat_id_text)
    owner_id = int(owner_id_text)
    if is_whitelist_enforced(context) and not get_cached_chat_whitelist_enabled(context, chat_id):
        await query.answer("This community is not enabled for the Renaiss demo yet.", show_alert=True)
        return
    if user.id != owner_id:
        await query.answer("Only the collector who opened this pack can reveal it.", show_alert=True)
        return
    button_action = "draw" if action == "draw" else "drawmulti"
    if not allow_button_action(context, chat_id, user.id, button_action):
        await query.answer("Please wait a moment before opening another pack.", show_alert=False)
        return
    state = get_runtime_state(context)
    lock_key = (chat_id, message.message_id)
    if lock_key in state["locked_draw_messages"]:
        await query.answer("This pack is already being opened.", show_alert=False)
        return
    state["locked_draw_messages"].add(lock_key)
    db = get_db(context)
    settings = get_settings(context)
    draw_event_key = callback_message_event_key("draw_button", chat_id, message.message_id, owner_id)
    try:
        await query.edit_message_reply_markup(reply_markup=None)
    except Exception:
        pass
    try:
        if action == "drawmulti":
            if not db.try_record_processed_event(
                "draw_button",
                draw_event_key,
                chat_id=chat_id,
                user_id=user.id,
                update_id=update.update_id,
                callback_query_id=query.id,
                message_id=message.message_id,
                note=action,
            ):
                await query.answer("This pack opening was already processed.", show_alert=False)
                return
            requested_text = parts[3]
            available_tickets = db.get_ticket_count(chat_id, user.id)
            if requested_text == "all":
                requested_count = available_tickets
            else:
                requested_count = int(requested_text)
                if available_tickets < requested_count:
                    await query.answer(f"Not enough {CREDIT_NAME}.", show_alert=True)
                    return

            upsert_current_season_history(context, chat_id)
            result = perform_bulk_draws(context, chat_id, user, requested_count)
            if result["status"] == "no_ticket":
                await query.answer(f"Not enough {CREDIT_NAME}.", show_alert=True)
                await query.edit_message_text(build_no_ticket_message())
                return
            if result["status"] == "no_prize":
                await query.answer("No card drops remain.", show_alert=True)
                await query.edit_message_text(build_no_available_prize_message())
                return

            await query.answer("Pack opening summary ready.")
            await query.edit_message_text(
                build_bulk_draw_message(
                    display_name_from_user(user),
                    int(result["used_tickets"]),
                    int(result["remaining_tickets"]),
                    list(result["prize_counter"]),
                )
            )
            return

        selected_index = int(parts[3])
        increment_metric(context, "draw_requests", chat_id=chat_id)
        upsert_current_season_history(context, chat_id)
        result = db.perform_draw(
            chat_id,
            user.id,
            user.username,
            display_name_from_user(user),
            settings.draw_cost,
            season_started_at=current_season_started_at_for_chat(context, chat_id),
            idempotency_source="draw_button",
            idempotency_key=draw_event_key,
            update_id=update.update_id,
            callback_query_id=query.id,
            message_id=message.message_id,
        )
        if result["status"] == "duplicate":
            await query.answer("This pack opening was already processed.", show_alert=False)
            return
        if result["status"] == "no_ticket":
            await query.answer(f"Not enough {CREDIT_NAME}.", show_alert=True)
            await query.edit_message_text(build_no_ticket_message())
            return
        if result["status"] == "no_prize":
            await query.answer("No card drops remain.", show_alert=True)
            await query.edit_message_text(build_no_available_prize_message())
            return

        remaining_tickets = int(result["remaining_tickets"])
        prize_tier = int(result["prize_tier"])
        prize_name = result["prize_name"]
        increment_metric(context, "draw_success", chat_id=chat_id)
        await query.answer("Opening sealed Campaign Pack...")
        collector_name = display_name_from_update(update)
        await play_pack_opening_animation(query, collector_name, selected_index)
        reveal_caption = build_draw_message(collector_name, remaining_tickets, prize_tier, prize_name, selected_index)
        reveal_header = build_card_reveal_header(prize_tier, prize_name)
        image_path = card_asset_path(prize_tier)
        if image_path is None:
            await query.edit_message_text(reveal_caption)
            return
        try:
            await query.edit_message_text(reveal_header)
            await reply_photo_with_cleanup(
                context,
                message,
                image_path,
                reveal_caption,
                has_spoiler=True,
                delay_seconds=600,
            )
        except Exception:
            logger.exception("Failed to send Slab Card reveal image")
            await query.edit_message_text(reveal_caption)
    finally:
        state["locked_draw_messages"].discard(lock_key)
async def settle_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    settings = get_settings(context)
    tz = get_timezone(context)
    chat = update.effective_chat
    user = update.effective_user
    message = update.effective_message
    if not chat or not user or not message:
        return
    if not await ensure_chat_allowed(update, context):
        return
    if not allow_command_action(context, chat.id, user.id, "settle"):
        return
    if not await ensure_admin(update, context):
        return
    if not await ensure_config_manager(update, context, chat.id):
        return
    if chat.type in {ChatType.GROUP, ChatType.SUPERGROUP}:
        db.upsert_chat(chat.id, chat_title_from_update(update))
    season_mode, season_length_days, season_anchor = get_chat_season_config(context, chat.id)
    target_season = previous_season_key(datetime.now(tz), season_length_days, season_mode, season_anchor)
    if db.is_settled(chat.id, target_season):
        await message.reply_text("The previous campaign rewards have already been distributed.")
        return
    rewards = settle_season(db, settings, chat.id, target_season)
    await message.reply_text(build_settlement_message(season_label(target_season, season_length_days, season_mode), rewards, "manual"))


async def handle_korean_trigger(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    if not is_new_message_update(update):
        return False
    message = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    if not message or not message.text:
        return False
    text = message.text.strip()
    text_lower = text.lower()
    if not text_lower.startswith(CALL_PREFIX):
        return False
    if WHITELIST_ALLOW_PATTERN.fullmatch(text):
        await allowchat_command(update, context, enabled=True)
        return True
    if WHITELIST_BLOCK_PATTERN.fullmatch(text):
        await allowchat_command(update, context, enabled=False)
        return True
    if WHITELIST_STATUS_PATTERN.fullmatch(text):
        await whitelist_status_command(update, context)
        return True
    if WHITELIST_LIST_PATTERN.fullmatch(text):
        await whitelist_list_command(update, context)
        return True
    if MANAGER_ALLOW_PATTERN.fullmatch(text):
        await manager_whitelist_command(update, context, enabled=True)
        return True
    if MANAGER_BLOCK_PATTERN.fullmatch(text):
        await manager_whitelist_command(update, context, enabled=False)
        return True
    if MANAGER_LIST_PATTERN.fullmatch(text):
        await manager_whitelist_list_command(update, context)
        return True
    if DELEGATE_ALLOW_PATTERN.fullmatch(text):
        await operator_delegate_command(update, context, enabled=True)
        return True
    if DELEGATE_BLOCK_PATTERN.fullmatch(text):
        await operator_delegate_command(update, context, enabled=False)
        return True
    if DELEGATE_LIST_PATTERN.fullmatch(text):
        await operator_delegate_list_command(update, context)
        return True
    if SENDER_GRANT_PROFILE_ALLOW_PATTERN.fullmatch(text):
        await sender_grant_profile_command(update, context, enabled=True)
        return True
    if SENDER_GRANT_PROFILE_BLOCK_PATTERN.fullmatch(text):
        await sender_grant_profile_command(update, context, enabled=False)
        return True
    if SENDER_GRANT_PROFILE_LIST_PATTERN.fullmatch(text):
        await sender_grant_profile_list_command(update, context)
        return True
    if is_whitelist_enforced(context) and chat and chat.type in {ChatType.GROUP, ChatType.SUPERGROUP}:
        if not get_cached_chat_whitelist_enabled(context, chat.id):
            if not (user and is_superadmin_user(context, user.id)):
                await ensure_chat_allowed(update, context, reply_when_blocked=True)
                return True
    if text_lower == "renaiss":
        await send_menu_message(update, context)
        return True
    if text_lower == "renaiss help":
        await help_command(update, context)
        return True
    if text_lower in {"renaiss admin", "renaiss operator", "renaiss admin help"}:
        await admin_help_command(update, context)
        return True
    if text_lower == "renaiss credits":
        await ticket_command(update, context)
        return True
    if text_lower == "renaiss collection":
        await history_command(update, context)
        return True
    if text_lower == "renaiss boosters":
        await inventory_command(update, context)
        return True
    if text_lower == "renaiss open pack":
        await draw_command(update, context)
        return True
    rank_mode_match = RANK_MODE_PATTERN.fullmatch(text)
    if rank_mode_match:
        mode = (rank_mode_match.group(1) or "campaign").lower()
        context.args = ["all"] if mode == "all" else []
        await rank_command(update, context)
        return True
    if text_lower in {"renaiss history", "renaiss my drops"}:
        await history_command(update, context)
        return True
    if text_lower == "renaiss cards":
        await prizes_command(update, context)
        return True
    if text_lower == "renaiss status":
        await status_command(update, context)
        return True
    if text_lower == "renaiss settings":
        await settings_command(update, context)
        return True
    wallet_match = WALLET_PATTERN.fullmatch(text)
    if wallet_match:
        await wallet_command(update, context, wallet_match.group(1))
        return True
    if SEASON_END_PATTERN.fullmatch(text):
        await seasonend_command(update, context)
        return True
    season_match = SEASON_PATTERN.fullmatch(text)
    if season_match:
        await setseason_command(update, context, season_override=season_match.group(1))
        return True
    duplicate_match = PRIZE_DUPLICATE_PATTERN.fullmatch(text)
    if duplicate_match:
        blocked = duplicate_match.group(2).lower() in {"켜기", "on"}
        await setduplicateblock_command(update, context, tier_override=int(duplicate_match.group(1)), blocked_override=blocked)
        return True
    winners_period_match = WINNERS_PERIOD_PATTERN.match(text)
    if winners_period_match:
        await winners_command(update, context, period_override=winners_period_match.group(1))
        return True
    if WINNER_COLLECTION_PATTERN.fullmatch(text):
        await winner_collection_command(update, context)
        return True
    if ITEM_HOLDERS_PATTERN.fullmatch(text):
        await itemholders_command(update, context)
        return True
    if text == "Renaiss 설정":
        await settings_command(update, context)
        return True
    tier_count_match = TIER_COUNT_PATTERN.match(text)
    if tier_count_match:
        await settiercount_command(update, context, count_override=int(tier_count_match.group(1)))
        return True
    tier_add_match = TIER_ADD_PATTERN.match(text)
    if tier_add_match:
        await addtier_command(update, context, tier_override=int(tier_add_match.group(1)))
        return True
    tier_remove_match = TIER_REMOVE_PATTERN.match(text)
    if tier_remove_match:
        await removetier_command(update, context, tier_override=int(tier_remove_match.group(1)))
        return True
    ticket_chance_match = TICKET_CHANCE_PATTERN.match(text)
    if ticket_chance_match:
        await setticketchance_command(update, context, chance_override=int(ticket_chance_match.group(1)))
        return True
    pack_booster_bonus_match = PACK_BOOSTER_BONUS_PATTERN.match(text)
    if pack_booster_bonus_match:
        await setpackboosterbonus_command(update, context, bonus_override=int(pack_booster_bonus_match.group(1)))
        return True
    pack_booster_duration_match = PACK_BOOSTER_DURATION_PATTERN.match(text)
    if pack_booster_duration_match:
        duration_minutes = parse_duration_text(pack_booster_duration_match.group(1))
        if duration_minutes is None:
            await update.effective_message.reply_text("Usage: renaiss pack booster duration 7 days.")
            return True
        await setpackboosterduration_command(update, context, duration_minutes_override=duration_minutes)
        return True
    if PACK_BOOSTER_GRANT_PATTERN.fullmatch(text):
        await grantpackbooster_command(update, context)
        return True
    if SEASON_PACK_BOOSTER_GRANT_PATTERN.fullmatch(text):
        await grantpackbooster_command(update, context, seasonal=True)
        return True
    cooldown_match = MESSAGE_COOLDOWN_PATTERN.match(text)
    if cooldown_match:
        await setmessagecooldown_command(update, context, cooldown_override=int(cooldown_match.group(1)))
        return True
    min_length_match = MIN_LENGTH_PATTERN.match(text)
    if min_length_match:
        await setminlength_command(update, context, length_override=int(min_length_match.group(1)))
        return True
    deduct_match = DEDUCT_PATTERN.match(text)
    if deduct_match:
        await deducttickets_command(update, context, amount_override=int(deduct_match.group(1)))
        return True
    grant_match = GRANT_PATTERN.match(text)
    if grant_match:
        await granttickets_command(update, context, amount_override=int(grant_match.group(1)))
        return True
    prize_match = PRIZE_NAME_PATTERN.match(text)
    if prize_match:
        await setprize_command(update, context, tier_override=int(prize_match.group(1)), name_override=prize_match.group(2).strip())
        return True
    percent_match = PERCENT_SET_PATTERN.match(text)
    if percent_match:
        percentage_values = [parse_percentage_text(value) for value in percent_match.group(1).split()]
        if any(value is None for value in percentage_values):
            await message.reply_text(build_setpercent_usage_message())
            return True
        await setpercent_command(update, context, percentages_override=percentage_values)
        return True
    weight_match = PRIZE_WEIGHT_PATTERN.match(text)
    if weight_match:
        parsed_weight = parse_percentage_text(weight_match.group(2))
        if parsed_weight is None:
            await update.effective_message.reply_text(build_setweight_usage_message())
            return True
        await setweight_command(update, context, tier_override=int(weight_match.group(1)), weight_override=parsed_weight)
        return True
    stock_match = PRIZE_STOCK_PATTERN.match(text)
    if stock_match:
        await setstock_command(update, context, tier_override=int(stock_match.group(1)), stock_override=int(stock_match.group(2)))
        return True
    return False


async def track_messages(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_new_message_update(update):
        return
    message = update.effective_message
    user = update.effective_user
    chat = update.effective_chat
    if not message or not chat:
        return
    if not message.text or message.text.startswith("/"):
        return
    if chat.type == ChatType.PRIVATE:
        if not user:
            return
        get_db(context).upsert_user(user.id, user.username, display_name_from_update(update))
        if await process_pending_prize_edit(update, context):
            return
        if await process_pending_quick_setup(update, context):
            return
        await handle_korean_trigger(update, context)
        return
    if chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP}:
        return
    # Exclude forwarded channel posts and automatic linked-channel posts from chat activity rewards.
    if getattr(message, "is_automatic_forward", False):
        return
    if getattr(message, "forward_origin", None) is not None:
        return
    if getattr(message, "sender_chat", None) is not None:
        await handle_korean_trigger(update, context)
        return
    if not user:
        return
    if await process_pending_prize_edit(update, context):
        return
    if await process_pending_quick_setup(update, context):
        return
    normalized = normalize_message_text(message.text)
    settings = get_settings(context)
    if await handle_korean_trigger(update, context):
        return
    if not await ensure_chat_allowed(update, context, allow_superadmin_override=False, reply_when_blocked=False):
        return
    db = get_db(context)
    now = datetime.now(get_timezone(context))
    if not should_count_message(context, db, settings, chat.id, user.id, message.text, now):
        return
    db.upsert_chat(chat.id, chat_title_from_update(update))
    db.upsert_user(user.id, user.username, display_name_from_update(update))
    db.ensure_ticket_row(chat.id, user.id)
    season_mode, season_length_days, season_anchor = get_chat_season_config(context, chat.id)
    upsert_current_season_history(context, chat.id, now)
    tracking_event_key = message_event_key(update, "message_tracking")
    if not db.record_counted_message(
        chat_id=chat.id,
        user_id=user.id,
        season_key=season_start_key(now, season_length_days, season_mode, season_anchor),
        counted_at=now.isoformat(),
        idempotency_source="message_tracking",
        idempotency_key=tracking_event_key,
        update_id=update.update_id,
        message_id=message.message_id,
        note="chat_activity",
    ):
        return
    mark_daily_active_user(context, chat.id, user.id, now)
    ticket_chance = get_cached_message_ticket_chance(context, chat.id)
    pack_booster_items = get_cached_pack_booster_items(context, chat.id, user.id)
    pack_booster_bonus = sum(int(item.get("bonus_chance", 0)) for item in pack_booster_items)
    base_ticket_chance = max(0, min(100, ticket_chance))
    bonus_ticket_chance = max(0, min(100 - base_ticket_chance, pack_booster_bonus))
    effective_ticket_chance = base_ticket_chance + bonus_ticket_chance
    if effective_ticket_chance > 0:
        roll = random.randint(1, 100)
        if roll <= effective_ticket_chance:
            reward_note = "chat_reward_pack_booster" if pack_booster_bonus > 0 else "chat_reward"
            total_tickets = db.add_tickets_with_event(
                chat_id=chat.id,
                user_id=user.id,
                count=1,
                note=reward_note,
                actor_user_id=user.id,
                idempotency_source="chat_reward",
                idempotency_key=message_event_key(update, "chat_reward"),
                update_id=update.update_id,
                message_id=message.message_id,
            )
            if total_tickets is None:
                return
            increment_daily_metric(context, chat.id, "ticket_rewards", 1, now)
            reward_text = (
                f"{display_name_from_update(update)} earned 1 {CREDIT_NAME}. "
                f"Current balance: {total_tickets}."
            )
            if pack_booster_bonus > 0:
                reward_text += f"\nPack Booster active: +{pack_booster_bonus}% Credit drop chance."
            await message.reply_text(
                reward_text,
                reply_to_message_id=message.message_id,
            )
    mark_message_counted(context, chat.id, user.id, now)
    increment_metric(context, "messages_counted", chat_id=chat.id)


async def run_scheduled_settlement(context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    settings = get_settings(context)
    tz = get_timezone(context)
    now = datetime.now(tz)
    for chat_id, _title in db.get_active_chats():
        season_mode, season_length_days, season_anchor = get_chat_season_config(context, chat_id)
        if not is_settlement_day(now, season_mode, season_length_days, season_anchor):
            continue
        target_season = previous_season_key(now, season_length_days, season_mode, season_anchor)
        if db.is_settled(chat_id, target_season):
            continue
        rewards = settle_season(db, settings, chat_id, target_season)
        await context.bot.send_message(chat_id=chat_id, text=build_settlement_message(season_label(target_season, season_length_days, season_mode), rewards, "auto"))


async def flush_metrics_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    flush_metric_buffer(context)
    flush_daily_metric_buffer(context)


async def expire_item_instances_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db(context)
    expired_rows = db.expire_due_item_instances(limit=100)
    if not expired_rows:
        return
    runtime_state = get_runtime_state(context)
    item_cache = runtime_state.setdefault("pack_booster_item_cache", {})
    affected_keys = {(int(row["chat_id"]), int(row["user_id"])) for row in expired_rows}
    for cache_key in affected_keys:
        item_cache.pop(cache_key, None)
    expired_by_chat = Counter(int(row["chat_id"]) for row in expired_rows)
    for chat_id, count in expired_by_chat.items():
        increment_daily_metric(context, chat_id, "item_expirations", int(count))
    logger.info("Expired %s item instance(s)", len(expired_rows))


def next_settlement_check_run(now: datetime, settings: Settings) -> datetime:
    candidate = now.replace(hour=settings.settlement_hour, minute=settings.settlement_minute, second=0, microsecond=0)
    if candidate <= now:
        candidate = candidate + timedelta(days=1)
    return candidate


async def post_init(application: Application) -> None:
    bot = await application.bot.get_me()
    runtime_session_id = os.getenv("RENAISS_RUNTIME_SESSION_ID", "manual")
    logger.info("Bot started: @%s session_id=%s", bot.username, runtime_session_id)
    settings: Settings = application.bot_data["settings"]
    tz: ZoneInfo = application.bot_data["tz"]
    first_run = next_settlement_check_run(datetime.now(tz), settings)
    application.job_queue.run_repeating(run_scheduled_settlement, interval=timedelta(days=1), first=first_run, name="season_settlement")
    application.job_queue.run_repeating(flush_metrics_job, interval=30, first=30, name="flush_metrics")
    application.job_queue.run_repeating(expire_item_instances_job, interval=300, first=60, name="expire_item_instances")
    logger.info("Season settlement check scheduled at %s", first_run.isoformat())


async def log_application_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    error = context.error
    if error is None:
        logger.error("Unhandled telegram update error without exception: %s", update)
        return
    if isinstance(error, NetworkError):
        logger.warning("Telegram network error while processing update: %s", error)
        return
    if isinstance(error, BadRequest):
        logger.warning("Telegram BadRequest while processing update: %s", error)
        return
    logger.exception("Unhandled telegram update error while processing update: %s", update, exc_info=error)


def build_application() -> Application:
    settings = load_settings()
    tz = ZoneInfo(settings.timezone)
    db = Database(
        settings.database_url,
        auto_init=settings.db_auto_init,
        pool_min_size=settings.db_pool_min_size,
        pool_max_size=settings.db_pool_max_size,
    )
    application = Application.builder().token(settings.bot_token).post_init(post_init).build()
    application.bot_data["db"] = db
    application.bot_data["settings"] = settings
    application.bot_data["tz"] = tz
    application.add_error_handler(log_application_error)
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("adminhelp", admin_help_command))
    application.add_handler(CommandHandler("settings", settings_command))
    application.add_handler(CommandHandler("ticket", ticket_command))
    application.add_handler(CommandHandler("inventory", inventory_command))
    application.add_handler(CommandHandler("granttickets", granttickets_command))
    application.add_handler(CommandHandler("deducttickets", deducttickets_command))
    application.add_handler(CommandHandler("prizes", prizes_command))
    application.add_handler(CommandHandler("allowchat", allowchat_command))
    application.add_handler(CommandHandler("blockchat", blockchat_command))
    application.add_handler(CommandHandler("chatstatus", whitelist_status_command))
    application.add_handler(CommandHandler("listchats", whitelist_list_command))
    application.add_handler(CommandHandler("allowmanager", manager_whitelist_command))
    application.add_handler(CommandHandler("blockmanager", blockmanager_command))
    application.add_handler(CommandHandler("listmanagers", manager_whitelist_list_command))
    application.add_handler(CommandHandler("allowoperator", operator_delegate_command))
    application.add_handler(CommandHandler("blockoperator", blockoperator_command))
    application.add_handler(CommandHandler("listoperators", operator_delegate_list_command))
    application.add_handler(CommandHandler("setprize", setprize_command))
    application.add_handler(CommandHandler("setweight", setweight_command))
    application.add_handler(CommandHandler("setpercent", setpercent_command))
    application.add_handler(CommandHandler("endseason", seasonend_command))
    application.add_handler(CommandHandler("setticketchance", setticketchance_command))
    application.add_handler(CommandHandler("setcooldown", setmessagecooldown_command))
    application.add_handler(CommandHandler("setminlength", setminlength_command))
    application.add_handler(CommandHandler("setseason", setseason_command))
    application.add_handler(CommandHandler("setstock", setstock_command))
    application.add_handler(CommandHandler("setduplicateblock", setduplicateblock_command))
    application.add_handler(CommandHandler("settiercount", settiercount_command))
    application.add_handler(CommandHandler("addtier", addtier_command))
    application.add_handler(CommandHandler("removetier", removetier_command))
    application.add_handler(CommandHandler("draw", draw_command))
    application.add_handler(CommandHandler("status", status_command))
    application.add_handler(CommandHandler("winners", winners_command))
    application.add_handler(CommandHandler("rank", rank_command))
    application.add_handler(CommandHandler("history", history_command))
    application.add_handler(CommandHandler("settle", settle_command))
    application.add_handler(CallbackQueryHandler(draw_button_callback, pattern=r"^draw(?:multi)?:"))
    application.add_handler(CallbackQueryHandler(menu_callback, pattern=r"^menu:"))
    application.add_handler(CallbackQueryHandler(panel_callback, pattern=r"^panel:"))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, track_messages), group=1)
    return application


def main() -> None:
    acquire_single_instance_lock()
    application = build_application()
    try:
        application.run_polling(allowed_updates=SUPPORTED_UPDATE_TYPES)
    finally:
        db = application.bot_data.get("db")
        if db is not None:
            db.close()
        release_single_instance_lock()


if __name__ == "__main__":
    main()
