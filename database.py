from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import Iterator

import random
import psycopg
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from renaiss_domain import CARD_CATALOG

DEFAULT_PRIZE_WEIGHTS = {
    1: 1,
    2: 4,
    3: 10,
    4: 25,
    5: 50,
}
DEFAULT_PRIZE_SETTINGS = [
    (int(card["tier"]), str(card["name"]), DEFAULT_PRIZE_WEIGHTS[int(card["tier"])], None)
    for card in CARD_CATALOG
]


def build_connection_kwargs(database_url: str) -> dict:
    connection_kwargs = {"row_factory": dict_row}
    connection_info = conninfo_to_dict(database_url)
    hostname = str(connection_info.get("host", "")).lower()
    uses_supabase = hostname.endswith(".supabase.co") or hostname.endswith(".supabase.com")
    if uses_supabase and not connection_info.get("sslmode"):
        connection_kwargs["sslmode"] = "require"
    return connection_kwargs


def build_default_prize(tier: int) -> tuple[int, str, int, int | None]:
    for default_tier, prize_name, prize_weight, prize_stock_total in DEFAULT_PRIZE_SETTINGS:
        if default_tier == tier:
            return default_tier, prize_name, prize_weight, prize_stock_total
    return tier, f"{tier}등 상품", 0, None


def _normalize_season_mode(season_length_days: int, season_mode: str | None = None) -> str:
    if season_mode in {"weekly", "monthly", "custom"}:
        return season_mode
    return "monthly" if int(season_length_days) == 30 else "weekly"


def _normalize_custom_anchor(target: datetime, custom_anchor: datetime | None = None) -> datetime:
    anchor = custom_anchor or target
    if anchor.tzinfo is None and target.tzinfo is not None:
        anchor = anchor.replace(tzinfo=target.tzinfo)
    return anchor.replace(hour=0, minute=0, second=0, microsecond=0)


def season_start_datetime(
    target: datetime | None = None,
    season_length_days: int = 7,
    season_mode: str | None = None,
    custom_anchor: datetime | None = None,
) -> datetime:
    current = target or datetime.now()
    mode = _normalize_season_mode(season_length_days, season_mode)
    if mode == "monthly":
        return current.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if mode == "weekly":
        monday = current - timedelta(days=current.weekday())
        return monday.replace(hour=0, minute=0, second=0, microsecond=0)

    safe_length = max(1, int(season_length_days))
    anchor = _normalize_custom_anchor(current, custom_anchor)
    if current < anchor:
        return anchor
    elapsed_days = (current.date() - anchor.date()).days
    cycle_index = elapsed_days // safe_length
    return anchor + timedelta(days=cycle_index * safe_length)


def season_start_key(
    target: datetime | None = None,
    season_length_days: int = 7,
    season_mode: str | None = None,
    custom_anchor: datetime | None = None,
) -> str:
    return season_start_datetime(target, season_length_days, season_mode, custom_anchor).strftime("%Y-%m-%d")


def previous_season_key(
    target: datetime | None = None,
    season_length_days: int = 7,
    season_mode: str | None = None,
    custom_anchor: datetime | None = None,
) -> str:
    current_start = season_start_datetime(target, season_length_days, season_mode, custom_anchor)
    mode = _normalize_season_mode(season_length_days, season_mode)
    if mode == "monthly":
        previous_month_last_day = current_start - timedelta(days=1)
        previous_month_start = previous_month_last_day.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        return previous_month_start.strftime("%Y-%m-%d")
    safe_length = 7 if mode == "weekly" else max(1, int(season_length_days))
    return (current_start - timedelta(days=safe_length)).strftime("%Y-%m-%d")


def season_label(season_key: str, season_length_days: int = 7, season_mode: str | None = None) -> str:
    mode = _normalize_season_mode(season_length_days, season_mode)
    if mode == "monthly":
        return f"{season_key[:7]} 월간 시즌"
    if mode == "custom":
        return f"{season_length_days}일 시즌 ({season_key} 시작)"
    return f"{season_key} 주간 시즌"


class Database:
    def __init__(self, database_url: str, auto_init: bool = True, pool_min_size: int = 1, pool_max_size: int = 8) -> None:
        self.database_url = database_url
        self.auto_init = auto_init
        self._prize_settings_ready: set[int] = set()
        self.pool = ConnectionPool(
            conninfo=self.database_url,
            min_size=pool_min_size,
            max_size=pool_max_size,
            kwargs=build_connection_kwargs(self.database_url),
            open=True,
        )
        if self.auto_init:
            self._initialize()

    @contextmanager
    def connect(self) -> Iterator[psycopg.Connection]:
        with self.pool.connection() as conn:
            yield conn
            conn.commit()

    def close(self) -> None:
        self.pool.close()

    def _initialize(self) -> None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        user_id BIGINT PRIMARY KEY,
                        username TEXT,
                        display_name TEXT NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS tickets (
                        chat_id BIGINT NOT NULL,
                        user_id BIGINT NOT NULL,
                        ticket_count INTEGER NOT NULL DEFAULT 0,
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        PRIMARY KEY (chat_id, user_id)
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS active_chats (
                        chat_id BIGINT PRIMARY KEY,
                        title TEXT NOT NULL,
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS collector_wallets (
                        chat_id BIGINT NOT NULL,
                        user_id BIGINT NOT NULL,
                        wallet_address TEXT NOT NULL,
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        PRIMARY KEY (chat_id, user_id)
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS chat_prize_settings (
                        chat_id BIGINT NOT NULL,
                        prize_tier INTEGER NOT NULL,
                        prize_name TEXT NOT NULL,
                        prize_weight INTEGER NOT NULL,
                        prize_stock_total INTEGER,
                        prize_stock_remaining INTEGER,
                        duplicate_win_blocked BOOLEAN NOT NULL DEFAULT FALSE,
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        PRIMARY KEY (chat_id, prize_tier)
                    )
                    """
                )
                cur.execute("ALTER TABLE chat_prize_settings ADD COLUMN IF NOT EXISTS prize_stock_total INTEGER")
                cur.execute("ALTER TABLE chat_prize_settings ADD COLUMN IF NOT EXISTS prize_stock_remaining INTEGER")
                cur.execute("ALTER TABLE chat_prize_settings ADD COLUMN IF NOT EXISTS duplicate_win_blocked BOOLEAN NOT NULL DEFAULT FALSE")
                cur.execute("DELETE FROM chat_prize_settings WHERE prize_tier = 0")
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS message_stats (
                        chat_id BIGINT NOT NULL,
                        season_key TEXT NOT NULL,
                        user_id BIGINT NOT NULL,
                        message_count INTEGER NOT NULL DEFAULT 0,
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        PRIMARY KEY (chat_id, season_key, user_id)
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS message_cooldowns (
                        chat_id BIGINT NOT NULL,
                        user_id BIGINT NOT NULL,
                        last_counted_at TIMESTAMPTZ NOT NULL,
                        PRIMARY KEY (chat_id, user_id)
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS draw_history (
                        id BIGSERIAL PRIMARY KEY,
                        chat_id BIGINT NOT NULL,
                        user_id BIGINT NOT NULL,
                        prize_tier INTEGER NOT NULL,
                        prize_name TEXT NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS settlements (
                        chat_id BIGINT NOT NULL,
                        season_key TEXT NOT NULL,
                        settled_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        PRIMARY KEY (chat_id, season_key)
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS operational_metrics (
                        scope_type TEXT NOT NULL,
                        scope_id BIGINT NOT NULL DEFAULT 0,
                        metric_name TEXT NOT NULL,
                        metric_value BIGINT NOT NULL DEFAULT 0,
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        PRIMARY KEY (scope_type, scope_id, metric_name)
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS chat_season_history (
                        id BIGSERIAL PRIMARY KEY,
                        chat_id BIGINT NOT NULL,
                        season_mode TEXT NOT NULL,
                        season_length_days INTEGER NOT NULL,
                        start_at TIMESTAMPTZ NOT NULL,
                        end_at TIMESTAMPTZ NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        UNIQUE (chat_id, start_at)
                    )
                    """
                )
                cur.execute("ALTER TABLE draw_history ADD COLUMN IF NOT EXISTS prize_name TEXT")
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS chat_user_item_instances (
                        id BIGSERIAL PRIMARY KEY,
                        chat_id BIGINT NOT NULL,
                        user_id BIGINT NOT NULL,
                        item_name TEXT NOT NULL,
                        bonus_chance INTEGER,
                        expires_at TIMESTAMPTZ NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_chat_user_item_instances_active
                    ON chat_user_item_instances (chat_id, user_id, item_name, expires_at)
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS chat_item_events (
                        id BIGSERIAL PRIMARY KEY,
                        chat_id BIGINT NOT NULL,
                        actor_user_id BIGINT,
                        actor_sender_chat_id BIGINT,
                        actor_sender_chat_title TEXT,
                        target_user_id BIGINT NOT NULL,
                        action TEXT NOT NULL,
                        item_name TEXT NOT NULL,
                        item_instance_id BIGINT,
                        bonus_chance INTEGER,
                        expires_at TIMESTAMPTZ,
                        note TEXT,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
                cur.execute("ALTER TABLE chat_item_events ALTER COLUMN actor_user_id DROP NOT NULL")
                cur.execute("ALTER TABLE chat_item_events ADD COLUMN IF NOT EXISTS actor_sender_chat_id BIGINT")
                cur.execute("ALTER TABLE chat_item_events ADD COLUMN IF NOT EXISTS actor_sender_chat_title TEXT")
                cur.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_chat_item_events_chat_created
                    ON chat_item_events (chat_id, created_at DESC, id DESC)
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS chat_sender_grant_profiles (
                        chat_id BIGINT NOT NULL,
                        sender_chat_id BIGINT NOT NULL,
                        sender_chat_title TEXT NOT NULL,
                        updated_by_user_id BIGINT NOT NULL,
                        enabled BOOLEAN NOT NULL DEFAULT TRUE,
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        PRIMARY KEY (chat_id, sender_chat_id)
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS chat_sender_grant_profile_events (
                        id BIGSERIAL PRIMARY KEY,
                        chat_id BIGINT NOT NULL,
                        actor_user_id BIGINT NOT NULL,
                        action TEXT NOT NULL,
                        sender_chat_id BIGINT NOT NULL,
                        sender_chat_title TEXT,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_chat_sender_grant_profile_events_chat_created
                    ON chat_sender_grant_profile_events (chat_id, created_at DESC, id DESC)
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS chat_ticket_grant_events (
                        id BIGSERIAL PRIMARY KEY,
                        chat_id BIGINT NOT NULL,
                        actor_user_id BIGINT,
                        actor_sender_chat_id BIGINT,
                        actor_sender_chat_title TEXT,
                        target_user_id BIGINT NOT NULL,
                        amount INTEGER NOT NULL,
                        note TEXT,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_chat_ticket_grant_events_chat_created
                    ON chat_ticket_grant_events (chat_id, created_at DESC, id DESC)
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS chat_daily_metrics (
                        chat_id BIGINT NOT NULL,
                        metric_date DATE NOT NULL,
                        metric_name TEXT NOT NULL,
                        metric_value BIGINT NOT NULL DEFAULT 0,
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        PRIMARY KEY (chat_id, metric_date, metric_name)
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_chat_daily_metrics_date
                    ON chat_daily_metrics (metric_date DESC, chat_id)
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS chat_daily_active_users (
                        chat_id BIGINT NOT NULL,
                        metric_date DATE NOT NULL,
                        user_id BIGINT NOT NULL,
                        first_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        PRIMARY KEY (chat_id, metric_date, user_id)
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_chat_daily_active_users_date
                    ON chat_daily_active_users (metric_date DESC, chat_id)
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS processed_telegram_events (
                        source TEXT NOT NULL,
                        event_key TEXT NOT NULL,
                        chat_id BIGINT,
                        user_id BIGINT,
                        update_id BIGINT,
                        callback_query_id TEXT,
                        message_id BIGINT,
                        note TEXT,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        PRIMARY KEY (source, event_key)
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_processed_telegram_events_created
                    ON processed_telegram_events (created_at DESC)
                    """
                )
                cur.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_processed_telegram_events_chat_created
                    ON processed_telegram_events (chat_id, created_at DESC)
                    """
                )

    def _record_processed_event_cursor(
        self,
        cur,
        source: str | None,
        event_key: str | None,
        chat_id: int | None = None,
        user_id: int | None = None,
        update_id: int | None = None,
        callback_query_id: str | None = None,
        message_id: int | None = None,
        note: str | None = None,
    ) -> bool:
        if not source or not event_key:
            return True
        cur.execute(
            """
            INSERT INTO processed_telegram_events (
                source,
                event_key,
                chat_id,
                user_id,
                update_id,
                callback_query_id,
                message_id,
                note
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (source, event_key) DO NOTHING
            RETURNING event_key
            """,
            (source, event_key, chat_id, user_id, update_id, callback_query_id, message_id, note),
        )
        return cur.fetchone() is not None

    def try_record_processed_event(
        self,
        source: str,
        event_key: str,
        chat_id: int | None = None,
        user_id: int | None = None,
        update_id: int | None = None,
        callback_query_id: str | None = None,
        message_id: int | None = None,
        note: str | None = None,
    ) -> bool:
        with self.connect() as conn:
            with conn.cursor() as cur:
                return self._record_processed_event_cursor(
                    cur,
                    source,
                    event_key,
                    chat_id=chat_id,
                    user_id=user_id,
                    update_id=update_id,
                    callback_query_id=callback_query_id,
                    message_id=message_id,
                    note=note,
                )

    def upsert_user(self, user_id: int, username: str | None, display_name: str) -> None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO users (user_id, username, display_name)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (user_id) DO UPDATE SET
                        username = EXCLUDED.username,
                        display_name = EXCLUDED.display_name
                    """,
                    (user_id, username, display_name),
                )

    def get_user_by_username(self, username: str) -> dict | None:
        normalized = username.strip().lstrip("@")
        if not normalized:
            return None
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT user_id, username, display_name
                    FROM users
                    WHERE username IS NOT NULL
                      AND LOWER(username) = LOWER(%s)
                    LIMIT 1
                    """,
                    (normalized,),
                )
                return cur.fetchone()

    def ensure_ticket_row(self, chat_id: int, user_id: int) -> None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO tickets (chat_id, user_id, ticket_count)
                    VALUES (%s, %s, 0)
                    ON CONFLICT (chat_id, user_id) DO NOTHING
                    """,
                    (chat_id, user_id),
                )

    def ensure_prize_settings(self, chat_id: int) -> None:
        if chat_id in self._prize_settings_ready:
            return
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT 1
                    FROM chat_prize_settings
                    WHERE chat_id = %s
                    LIMIT 1
                    """,
                    (chat_id,),
                )
                existing_row = cur.fetchone()
                if existing_row:
                    self._prize_settings_ready.add(chat_id)
                    return
                for prize_tier, prize_name, prize_weight, prize_stock_total in DEFAULT_PRIZE_SETTINGS:
                    cur.execute(
                        """
                        INSERT INTO chat_prize_settings (chat_id, prize_tier, prize_name, prize_weight, prize_stock_total, prize_stock_remaining)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        ON CONFLICT (chat_id, prize_tier) DO NOTHING
                        """,
                        (chat_id, prize_tier, prize_name, prize_weight, prize_stock_total, prize_stock_total),
                    )
        self._prize_settings_ready.add(chat_id)

    def upsert_chat(self, chat_id: int, title: str) -> None:
        if int(chat_id) >= 0:
            return
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO active_chats (chat_id, title)
                    VALUES (%s, %s)
                    ON CONFLICT (chat_id) DO UPDATE SET
                        title = EXCLUDED.title,
                        updated_at = NOW()
                    """,
                    (chat_id, title),
                )
        if chat_id not in self._prize_settings_ready:
            self.ensure_prize_settings(chat_id)

    def get_message_ticket_chance(self, chat_id: int, default_value: int = 5) -> int:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT metric_value
                    FROM operational_metrics
                    WHERE scope_type = 'chat_setting'
                      AND scope_id = %s
                      AND metric_name = 'message_ticket_chance'
                    """,
                    (chat_id,),
                )
                row = cur.fetchone()
                return int(row["metric_value"]) if row else int(default_value)

    def set_message_ticket_chance(self, chat_id: int, chance: int) -> None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO operational_metrics (scope_type, scope_id, metric_name, metric_value)
                    VALUES ('chat_setting', %s, 'message_ticket_chance', %s)
                    ON CONFLICT (scope_type, scope_id, metric_name) DO UPDATE SET
                        metric_value = EXCLUDED.metric_value,
                        updated_at = NOW()
                    """,
                    (chat_id, chance),
                )

    def is_chat_whitelisted(self, chat_id: int, default_value: bool = False) -> bool:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT metric_value
                    FROM operational_metrics
                    WHERE scope_type = 'chat_setting'
                      AND scope_id = %s
                      AND metric_name = 'chat_whitelist_enabled'
                    """,
                    (chat_id,),
                )
                row = cur.fetchone()
                if row is None:
                    return bool(default_value)
                return bool(int(row["metric_value"]))

    def set_chat_whitelist_enabled(self, chat_id: int, enabled: bool) -> None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO operational_metrics (scope_type, scope_id, metric_name, metric_value)
                    VALUES ('chat_setting', %s, 'chat_whitelist_enabled', %s)
                    ON CONFLICT (scope_type, scope_id, metric_name) DO UPDATE SET
                        metric_value = EXCLUDED.metric_value,
                        updated_at = NOW()
                    """,
                    (chat_id, 1 if enabled else 0),
                )

    def is_manager_whitelisted(self, chat_id: int, user_id: int, default_value: bool = False) -> bool:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT metric_value
                    FROM operational_metrics
                    WHERE scope_type = 'chat_manager'
                      AND scope_id = %s
                      AND metric_name = %s
                    """,
                    (chat_id, str(user_id)),
                )
                row = cur.fetchone()
                if row is None:
                    return bool(default_value)
                return bool(int(row["metric_value"]))

    def set_manager_whitelisted(self, chat_id: int, user_id: int, enabled: bool) -> None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO operational_metrics (scope_type, scope_id, metric_name, metric_value)
                    VALUES ('chat_manager', %s, %s, %s)
                    ON CONFLICT (scope_type, scope_id, metric_name) DO UPDATE SET
                        metric_value = EXCLUDED.metric_value,
                        updated_at = NOW()
                    """,
                    (chat_id, str(user_id), 1 if enabled else 0),
                )

    def get_manager_whitelist(self, chat_id: int) -> list[tuple[int, str]]:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT om.metric_name AS user_id, COALESCE(u.display_name, u.username, om.metric_name) AS display_name
                    FROM operational_metrics om
                    LEFT JOIN users u
                      ON u.user_id = om.metric_name::bigint
                    WHERE om.scope_type = 'chat_manager'
                      AND om.scope_id = %s
                      AND om.metric_value = 1
                    ORDER BY display_name ASC, om.metric_name ASC
                    """,
                    (chat_id,),
                )
                rows = cur.fetchall()
                return [(int(row["user_id"]), row["display_name"]) for row in rows]

    def is_operator_delegate(self, chat_id: int, user_id: int, default_value: bool = False) -> bool:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT metric_value
                    FROM operational_metrics
                    WHERE scope_type = 'chat_delegate'
                      AND scope_id = %s
                      AND metric_name = %s
                    """,
                    (chat_id, str(user_id)),
                )
                row = cur.fetchone()
                if row is None:
                    return bool(default_value)
                return bool(int(row["metric_value"]))

    def set_operator_delegate(self, chat_id: int, user_id: int, enabled: bool) -> None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO operational_metrics (scope_type, scope_id, metric_name, metric_value)
                    VALUES ('chat_delegate', %s, %s, %s)
                    ON CONFLICT (scope_type, scope_id, metric_name) DO UPDATE SET
                        metric_value = EXCLUDED.metric_value,
                        updated_at = NOW()
                    """,
                    (chat_id, str(user_id), 1 if enabled else 0),
                )

    def get_operator_delegates(self, chat_id: int) -> list[tuple[int, str]]:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT om.metric_name AS user_id, COALESCE(u.display_name, u.username, om.metric_name) AS display_name
                    FROM operational_metrics om
                    LEFT JOIN users u
                      ON u.user_id = om.metric_name::bigint
                    WHERE om.scope_type = 'chat_delegate'
                      AND om.scope_id = %s
                      AND om.metric_value = 1
                    ORDER BY display_name ASC, om.metric_name ASC
                    """,
                    (chat_id,),
                )
                rows = cur.fetchall()
                return [(int(row["user_id"]), row["display_name"]) for row in rows]

    def is_sender_grant_profile_allowed(self, chat_id: int, sender_chat_id: int, default_value: bool = False) -> bool:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT enabled
                    FROM chat_sender_grant_profiles
                    WHERE chat_id = %s
                      AND sender_chat_id = %s
                    """,
                    (chat_id, sender_chat_id),
                )
                row = cur.fetchone()
                if row is None:
                    return bool(default_value)
                return bool(row["enabled"])

    def set_sender_grant_profile(
        self,
        chat_id: int,
        sender_chat_id: int,
        sender_chat_title: str,
        updated_by_user_id: int,
        enabled: bool,
    ) -> None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO chat_sender_grant_profiles (
                        chat_id, sender_chat_id, sender_chat_title, updated_by_user_id, enabled
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (chat_id, sender_chat_id) DO UPDATE SET
                        sender_chat_title = EXCLUDED.sender_chat_title,
                        updated_by_user_id = EXCLUDED.updated_by_user_id,
                        enabled = EXCLUDED.enabled,
                        updated_at = NOW()
                    """,
                    (chat_id, sender_chat_id, sender_chat_title, updated_by_user_id, enabled),
                )

    def get_sender_grant_profiles(self, chat_id: int) -> list[dict]:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT sender_chat_id, sender_chat_title, updated_by_user_id, enabled, updated_at
                    FROM chat_sender_grant_profiles
                    WHERE chat_id = %s
                    ORDER BY updated_at DESC, sender_chat_title ASC
                    """,
                    (chat_id,),
                )
                return list(cur.fetchall())

    def record_sender_grant_profile_event(
        self,
        chat_id: int,
        actor_user_id: int,
        action: str,
        sender_chat_id: int,
        sender_chat_title: str | None,
    ) -> None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO chat_sender_grant_profile_events (
                        chat_id, actor_user_id, action, sender_chat_id, sender_chat_title
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (chat_id, actor_user_id, action, sender_chat_id, sender_chat_title),
                )

    def get_chat_setting_int(self, chat_id: int, setting_name: str, default_value: int) -> int:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT metric_value
                    FROM operational_metrics
                    WHERE scope_type = 'chat_setting'
                      AND scope_id = %s
                      AND metric_name = %s
                    """,
                    (chat_id, setting_name),
                )
                row = cur.fetchone()
                return int(row["metric_value"]) if row else int(default_value)

    def set_chat_setting_int(self, chat_id: int, setting_name: str, value: int) -> None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO operational_metrics (scope_type, scope_id, metric_name, metric_value)
                    VALUES ('chat_setting', %s, %s, %s)
                    ON CONFLICT (scope_type, scope_id, metric_name) DO UPDATE SET
                        metric_value = EXCLUDED.metric_value,
                        updated_at = NOW()
                    """,
                    (chat_id, setting_name, value),
                )

    def upsert_chat_season_history(
        self,
        chat_id: int,
        season_mode: str,
        season_length_days: int,
        start_at: str,
        end_at: str,
    ) -> bool:
        try:
            with self.connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO chat_season_history (
                            chat_id, season_mode, season_length_days, start_at, end_at
                        )
                        VALUES (%s, %s, %s, %s::timestamptz, %s::timestamptz)
                        ON CONFLICT (chat_id, start_at) DO UPDATE SET
                            season_mode = EXCLUDED.season_mode,
                            season_length_days = EXCLUDED.season_length_days,
                            end_at = EXCLUDED.end_at,
                            updated_at = NOW()
                        """,
                        (chat_id, season_mode, season_length_days, start_at, end_at),
                    )
            return True
        except psycopg.Error as exc:
            if getattr(exc, "sqlstate", "") == "42P01":
                return False
            raise

    def get_chat_season_history(self, chat_id: int, limit: int = 10) -> list[dict]:
        try:
            with self.connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT start_at, end_at, season_mode, season_length_days
                        FROM chat_season_history
                        WHERE chat_id = %s
                        ORDER BY start_at DESC
                        LIMIT %s
                        """,
                        (chat_id, max(1, int(limit))),
                    )
                    return list(cur.fetchall())
        except psycopg.Error as exc:
            if getattr(exc, "sqlstate", "") == "42P01":
                return []
            raise

    def get_active_chat_season(self, chat_id: int, now_at: str) -> dict | None:
        try:
            with self.connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT id, start_at, end_at, season_mode, season_length_days
                        FROM chat_season_history
                        WHERE chat_id = %s
                          AND start_at <= %s::timestamptz
                          AND end_at > %s::timestamptz
                        ORDER BY start_at DESC
                        LIMIT 1
                        """,
                        (chat_id, now_at, now_at),
                    )
                    return cur.fetchone()
        except psycopg.Error as exc:
            if getattr(exc, "sqlstate", "") == "42P01":
                return None
            raise

    def end_active_chat_season(self, chat_id: int, end_at: str) -> bool:
        try:
            with self.connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE chat_season_history
                        SET end_at = %s::timestamptz,
                            updated_at = NOW()
                        WHERE chat_id = %s
                          AND start_at < %s::timestamptz
                          AND end_at > %s::timestamptz
                        """,
                        (end_at, chat_id, end_at, end_at),
                    )
                    return cur.rowcount > 0
        except psycopg.Error as exc:
            if getattr(exc, "sqlstate", "") == "42P01":
                return False
            raise

    def get_chat_winner_collection_seasons(
        self,
        chat_id: int,
        current_start_at: str | None = None,
        current_end_at: str | None = None,
        limit: int = 10,
    ) -> list[dict]:
        try:
            with self.connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT sh.start_at,
                               sh.end_at,
                               sh.season_mode,
                               sh.season_length_days
                        FROM chat_season_history sh
                        WHERE sh.chat_id = %s
                          AND (
                              (
                                  %s::timestamptz IS NOT NULL
                                  AND %s::timestamptz IS NOT NULL
                                  AND sh.start_at = %s::timestamptz
                                  AND sh.end_at = %s::timestamptz
                              )
                              OR (
                                  EXISTS (
                                      SELECT 1
                                      FROM draw_history dh
                                      WHERE dh.chat_id = sh.chat_id
                                        AND dh.created_at >= sh.start_at
                                        AND dh.created_at < sh.end_at
                                  )
                                  AND (
                                      %s::timestamptz IS NULL
                                      OR sh.end_at <= %s::timestamptz
                                  )
                              )
                          )
                        ORDER BY sh.start_at DESC
                        LIMIT %s
                        """,
                        (
                            chat_id,
                            current_start_at,
                            current_end_at,
                            current_start_at,
                            current_end_at,
                            current_start_at,
                            current_start_at,
                            max(1, int(limit)),
                        ),
                    )
                    return list(cur.fetchall())
        except psycopg.Error as exc:
            if getattr(exc, "sqlstate", "") == "42P01":
                return []
            raise

    def add_user_item(self, chat_id: int, user_id: int, item_name: str, expires_at: str, bonus_chance: int | None = None) -> int:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO chat_user_item_instances (chat_id, user_id, item_name, bonus_chance, expires_at)
                    VALUES (%s, %s, %s, %s, %s::timestamptz)
                    RETURNING id
                    """,
                    (chat_id, user_id, item_name, bonus_chance, expires_at),
                )
                row = cur.fetchone()
                return int(row["id"])

    def add_user_item_with_event(
        self,
        chat_id: int,
        user_id: int,
        item_name: str,
        expires_at: str,
        bonus_chance: int | None,
        actor_user_id: int | None,
        action: str,
        note: str | None = None,
        actor_sender_chat_id: int | None = None,
        actor_sender_chat_title: str | None = None,
        idempotency_source: str | None = None,
        idempotency_key: str | None = None,
        update_id: int | None = None,
        message_id: int | None = None,
        callback_query_id: str | None = None,
    ) -> int | None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                if not self._record_processed_event_cursor(
                    cur,
                    idempotency_source,
                    idempotency_key,
                    chat_id=chat_id,
                    user_id=user_id,
                    update_id=update_id,
                    message_id=message_id,
                    callback_query_id=callback_query_id,
                    note=note,
                ):
                    return None
                cur.execute(
                    """
                    INSERT INTO chat_user_item_instances (chat_id, user_id, item_name, bonus_chance, expires_at)
                    VALUES (%s, %s, %s, %s, %s::timestamptz)
                    RETURNING id
                    """,
                    (chat_id, user_id, item_name, bonus_chance, expires_at),
                )
                row = cur.fetchone()
                item_instance_id = int(row["id"])
                cur.execute(
                    """
                    INSERT INTO chat_item_events (
                        chat_id,
                        actor_user_id,
                        actor_sender_chat_id,
                        actor_sender_chat_title,
                        target_user_id,
                        action,
                        item_name,
                        item_instance_id,
                        bonus_chance,
                        expires_at,
                        note
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::timestamptz, %s)
                    """,
                    (
                        chat_id,
                        actor_user_id,
                        actor_sender_chat_id,
                        actor_sender_chat_title,
                        user_id,
                        action,
                        item_name,
                        item_instance_id,
                        bonus_chance,
                        expires_at,
                        note,
                    ),
                )
                return item_instance_id

    def get_active_user_items(self, chat_id: int, user_id: int) -> list[dict]:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, item_name, bonus_chance, expires_at
                    FROM chat_user_item_instances
                    WHERE chat_id = %s
                      AND user_id = %s
                      AND expires_at > NOW()
                    ORDER BY expires_at ASC, id ASC
                    """,
                    (chat_id, user_id),
                )
                return list(cur.fetchall())

    def get_active_item_holders(self, chat_id: int) -> list[dict]:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT i.id, i.chat_id, i.user_id, i.item_name, i.bonus_chance, i.expires_at,
                           COALESCE(u.display_name, u.username, i.user_id::text) AS display_name
                    FROM chat_user_item_instances i
                    LEFT JOIN users u
                      ON u.user_id = i.user_id
                    WHERE i.chat_id = %s
                      AND i.expires_at > NOW()
                    ORDER BY display_name ASC, i.expires_at ASC, i.id ASC
                    """,
                    (chat_id,),
                )
                return list(cur.fetchall())

    def revoke_item_instance(self, chat_id: int, item_id: int) -> dict | None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    DELETE FROM chat_user_item_instances
                    WHERE chat_id = %s AND id = %s
                    RETURNING id, chat_id, user_id, item_name, bonus_chance, expires_at
                    """,
                    (chat_id, item_id),
                )
                return cur.fetchone()

    def revoke_item_instance_with_event(
        self,
        chat_id: int,
        item_id: int,
        actor_user_id: int | None,
        note: str | None = None,
        actor_sender_chat_id: int | None = None,
        actor_sender_chat_title: str | None = None,
        idempotency_source: str | None = None,
        idempotency_key: str | None = None,
        update_id: int | None = None,
        message_id: int | None = None,
        callback_query_id: str | None = None,
    ) -> dict | None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                if not self._record_processed_event_cursor(
                    cur,
                    idempotency_source,
                    idempotency_key,
                    chat_id=chat_id,
                    user_id=actor_user_id,
                    update_id=update_id,
                    message_id=message_id,
                    callback_query_id=callback_query_id,
                    note=note,
                ):
                    return {"duplicate": True}
                cur.execute(
                    """
                    DELETE FROM chat_user_item_instances
                    WHERE chat_id = %s AND id = %s
                    RETURNING id, chat_id, user_id, item_name, bonus_chance, expires_at
                    """,
                    (chat_id, item_id),
                )
                revoked = cur.fetchone()
                if not revoked:
                    return None
                cur.execute(
                    """
                    INSERT INTO chat_item_events (
                        chat_id,
                        actor_user_id,
                        actor_sender_chat_id,
                        actor_sender_chat_title,
                        target_user_id,
                        action,
                        item_name,
                        item_instance_id,
                        bonus_chance,
                        expires_at,
                        note
                    )
                    VALUES (%s, %s, %s, %s, %s, 'revoke', %s, %s, %s, %s::timestamptz, %s)
                    """,
                    (
                        chat_id,
                        actor_user_id,
                        actor_sender_chat_id,
                        actor_sender_chat_title,
                        int(revoked["user_id"]),
                        revoked["item_name"],
                        int(revoked["id"]),
                        int(revoked["bonus_chance"]) if revoked.get("bonus_chance") is not None else None,
                        revoked["expires_at"].isoformat() if getattr(revoked.get("expires_at"), "isoformat", None) else revoked.get("expires_at"),
                        note,
                    ),
                )
                return revoked

    def record_item_event(
        self,
        chat_id: int,
        actor_user_id: int | None,
        target_user_id: int,
        action: str,
        item_name: str,
        item_instance_id: int | None = None,
        bonus_chance: int | None = None,
        expires_at: str | None = None,
        note: str | None = None,
        actor_sender_chat_id: int | None = None,
        actor_sender_chat_title: str | None = None,
    ) -> None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO chat_item_events (
                        chat_id,
                        actor_user_id,
                        actor_sender_chat_id,
                        actor_sender_chat_title,
                        target_user_id,
                        action,
                        item_name,
                        item_instance_id,
                        bonus_chance,
                        expires_at,
                        note
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::timestamptz, %s)
                    """,
                    (
                        chat_id,
                        actor_user_id,
                        actor_sender_chat_id,
                        actor_sender_chat_title,
                        target_user_id,
                        action,
                        item_name,
                        item_instance_id,
                        bonus_chance,
                        expires_at,
                        note,
                    ),
                )

    def get_chat_item_events_page(self, chat_id: int, page: int, page_size: int) -> list[dict]:
        safe_page = max(1, page)
        safe_size = max(1, page_size)
        offset = (safe_page - 1) * safe_size
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT e.id,
                           e.chat_id,
                           e.actor_user_id,
                           e.actor_sender_chat_id,
                           e.actor_sender_chat_title,
                           e.target_user_id,
                           e.action,
                           e.item_name,
                           e.item_instance_id,
                           e.bonus_chance,
                           e.expires_at,
                           e.note,
                           e.created_at,
                           COALESCE(
                               e.actor_sender_chat_title,
                               actor.display_name,
                               actor.username,
                               e.actor_user_id::text
                           ) AS actor_display_name,
                           COALESCE(target.display_name, target.username, e.target_user_id::text) AS target_display_name
                    FROM chat_item_events e
                    LEFT JOIN users actor
                      ON actor.user_id = e.actor_user_id
                    LEFT JOIN users target
                      ON target.user_id = e.target_user_id
                    WHERE e.chat_id = %s
                    ORDER BY e.created_at DESC, e.id DESC
                    LIMIT %s OFFSET %s
                    """,
                    (chat_id, safe_size, offset),
                )
                return list(cur.fetchall())

    def expire_due_item_instances(self, limit: int = 100) -> list[dict]:
        safe_limit = max(1, int(limit))
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    WITH due AS (
                        SELECT id, chat_id, user_id, item_name, bonus_chance, expires_at
                        FROM chat_user_item_instances
                        WHERE expires_at <= NOW()
                        ORDER BY expires_at ASC, id ASC
                        LIMIT %s
                    ),
                    deleted AS (
                        DELETE FROM chat_user_item_instances i
                        USING due
                        WHERE i.id = due.id
                        RETURNING due.id, due.chat_id, due.user_id, due.item_name, due.bonus_chance, due.expires_at
                    ),
                    logged AS (
                        INSERT INTO chat_item_events (
                            chat_id,
                            actor_user_id,
                            actor_sender_chat_id,
                            actor_sender_chat_title,
                            target_user_id,
                            action,
                            item_name,
                            item_instance_id,
                            bonus_chance,
                            expires_at,
                            note
                        )
                        SELECT
                            chat_id,
                            0,
                            NULL,
                            NULL,
                            user_id,
                            'expired',
                            item_name,
                            id,
                            bonus_chance,
                            expires_at,
                            'natural_expire'
                        FROM deleted
                    )
                    SELECT id, chat_id, user_id, item_name, bonus_chance, expires_at
                    FROM deleted
                    ORDER BY expires_at ASC, id ASC
                    """,
                    (safe_limit,),
                )
                return list(cur.fetchall())

    def record_ticket_grant_event(
        self,
        chat_id: int,
        target_user_id: int,
        amount: int,
        note: str | None = None,
        actor_user_id: int | None = None,
        actor_sender_chat_id: int | None = None,
        actor_sender_chat_title: str | None = None,
    ) -> None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO chat_ticket_grant_events (
                        chat_id,
                        actor_user_id,
                        actor_sender_chat_id,
                        actor_sender_chat_title,
                        target_user_id,
                        amount,
                        note
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        chat_id,
                        actor_user_id,
                        actor_sender_chat_id,
                        actor_sender_chat_title,
                        target_user_id,
                        amount,
                        note,
                    ),
                )

    def get_active_chats(self) -> list[tuple[int, str]]:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT chat_id, title
                    FROM active_chats
                    WHERE chat_id < 0
                    ORDER BY updated_at DESC
                    """
                )
                rows = cur.fetchall()
                return [(int(row["chat_id"]), row["title"]) for row in rows]

    def get_whitelisted_chats(self) -> list[tuple[int, str]]:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT ac.chat_id, ac.title
                    FROM active_chats ac
                    JOIN operational_metrics om
                      ON om.scope_type = 'chat_setting'
                     AND om.scope_id = ac.chat_id
                     AND om.metric_name = 'chat_whitelist_enabled'
                    WHERE om.metric_value = 1
                    ORDER BY ac.updated_at DESC, ac.title ASC
                    """
                )
                rows = cur.fetchall()
                return [(int(row["chat_id"]), row["title"]) for row in rows]

    def get_prize_settings(self, chat_id: int) -> list[dict]:
        if chat_id not in self._prize_settings_ready:
            self.ensure_prize_settings(chat_id)
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT prize_tier, prize_name, prize_weight, prize_stock_total, prize_stock_remaining, duplicate_win_blocked FROM chat_prize_settings WHERE chat_id = %s ORDER BY prize_tier ASC",
                    (chat_id,),
                )
                return list(cur.fetchall())

    def add_prize_tier(self, chat_id: int, prize_tier: int) -> None:
        if chat_id not in self._prize_settings_ready:
            self.ensure_prize_settings(chat_id)
        _, prize_name, prize_weight, prize_stock_total = build_default_prize(prize_tier)
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO chat_prize_settings (chat_id, prize_tier, prize_name, prize_weight, prize_stock_total, prize_stock_remaining)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (chat_id, prize_tier) DO NOTHING
                    """,
                    (chat_id, prize_tier, prize_name, prize_weight, prize_stock_total, prize_stock_total),
                )

    def delete_prize_tier(self, chat_id: int, prize_tier: int) -> None:
        if chat_id not in self._prize_settings_ready:
            self.ensure_prize_settings(chat_id)
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM chat_prize_settings WHERE chat_id = %s AND prize_tier = %s",
                    (chat_id, prize_tier),
                )

    def set_prize_name(self, chat_id: int, prize_tier: int, prize_name: str) -> None:
        if chat_id not in self._prize_settings_ready:
            self.ensure_prize_settings(chat_id)
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE chat_prize_settings SET prize_name = %s, updated_at = NOW() WHERE chat_id = %s AND prize_tier = %s",
                    (prize_name, chat_id, prize_tier),
                )

    def set_prize_weight(self, chat_id: int, prize_tier: int, prize_weight: int) -> None:
        if chat_id not in self._prize_settings_ready:
            self.ensure_prize_settings(chat_id)
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE chat_prize_settings SET prize_weight = %s, updated_at = NOW() WHERE chat_id = %s AND prize_tier = %s",
                    (prize_weight, chat_id, prize_tier),
                )

    def set_prize_stock(self, chat_id: int, prize_tier: int, prize_stock_total: int | None) -> None:
        if chat_id not in self._prize_settings_ready:
            self.ensure_prize_settings(chat_id)
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT prize_stock_total, prize_stock_remaining
                    FROM chat_prize_settings
                    WHERE chat_id = %s AND prize_tier = %s
                    """,
                    (chat_id, prize_tier),
                )
                current_row = cur.fetchone()
                current_total = current_row["prize_stock_total"] if current_row else None
                current_remaining = current_row["prize_stock_remaining"] if current_row else None

                if prize_stock_total is None:
                    prize_stock_remaining = None
                else:
                    consumed_count = 0
                    if current_total is None:
                        cur.execute(
                            """
                            SELECT COUNT(*) AS consumed_count
                            FROM draw_history
                            WHERE chat_id = %s AND prize_tier = %s
                            """,
                            (chat_id, prize_tier),
                        )
                        consumed_row = cur.fetchone()
                        consumed_count = int(consumed_row["consumed_count"]) if consumed_row else 0
                    elif current_remaining is not None:
                        consumed_count = max(int(current_total) - int(current_remaining), 0)
                    else:
                        consumed_count = int(current_total)

                    prize_stock_remaining = max(int(prize_stock_total) - consumed_count, 0)

                cur.execute(
                    "UPDATE chat_prize_settings SET prize_stock_total = %s, prize_stock_remaining = %s, updated_at = NOW() WHERE chat_id = %s AND prize_tier = %s",
                    (prize_stock_total, prize_stock_remaining, chat_id, prize_tier),
                )

    def add_prize_stock(self, chat_id: int, prize_tier: int, amount: int) -> None:
        if chat_id not in self._prize_settings_ready:
            self.ensure_prize_settings(chat_id)
        safe_amount = max(0, int(amount))
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT prize_stock_total, prize_stock_remaining
                    FROM chat_prize_settings
                    WHERE chat_id = %s AND prize_tier = %s
                    """,
                    (chat_id, prize_tier),
                )
                current_row = cur.fetchone()
                if not current_row or current_row["prize_stock_total"] is None:
                    return
                current_total = int(current_row["prize_stock_total"])
                current_remaining = int(current_row["prize_stock_remaining"]) if current_row["prize_stock_remaining"] is not None else current_total
                next_remaining = min(current_total, current_remaining + safe_amount)
                cur.execute(
                    """
                    UPDATE chat_prize_settings
                    SET prize_stock_remaining = %s,
                        updated_at = NOW()
                    WHERE chat_id = %s AND prize_tier = %s
                    """,
                    (next_remaining, chat_id, prize_tier),
                )

    def remove_prize_stock(self, chat_id: int, prize_tier: int, amount: int) -> None:
        if chat_id not in self._prize_settings_ready:
            self.ensure_prize_settings(chat_id)
        safe_amount = max(0, int(amount))
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT prize_stock_total, prize_stock_remaining
                    FROM chat_prize_settings
                    WHERE chat_id = %s AND prize_tier = %s
                    """,
                    (chat_id, prize_tier),
                )
                current_row = cur.fetchone()
                if not current_row or current_row["prize_stock_total"] is None:
                    return
                current_total = int(current_row["prize_stock_total"])
                current_remaining = int(current_row["prize_stock_remaining"]) if current_row["prize_stock_remaining"] is not None else current_total
                next_remaining = max(0, current_remaining - safe_amount)
                cur.execute(
                    """
                    UPDATE chat_prize_settings
                    SET prize_stock_remaining = %s,
                        updated_at = NOW()
                    WHERE chat_id = %s AND prize_tier = %s
                    """,
                    (next_remaining, chat_id, prize_tier),
                )

    def reset_prize_stock(self, chat_id: int, prize_tier: int) -> None:
        if chat_id not in self._prize_settings_ready:
            self.ensure_prize_settings(chat_id)
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE chat_prize_settings
                    SET prize_stock_remaining = prize_stock_total,
                        updated_at = NOW()
                    WHERE chat_id = %s
                      AND prize_tier = %s
                      AND prize_stock_total IS NOT NULL
                    """,
                    (chat_id, prize_tier),
                )

    def set_duplicate_win_blocked(self, chat_id: int, prize_tier: int, blocked: bool) -> None:
        if chat_id not in self._prize_settings_ready:
            self.ensure_prize_settings(chat_id)
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE chat_prize_settings SET duplicate_win_blocked = %s, updated_at = NOW() WHERE chat_id = %s AND prize_tier = %s",
                    (blocked, chat_id, prize_tier),
                )

    def consume_prize_stock(self, chat_id: int, prize_tier: int) -> bool:
        if chat_id not in self._prize_settings_ready:
            self.ensure_prize_settings(chat_id)
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE chat_prize_settings
                    SET prize_stock_remaining = CASE
                        WHEN prize_stock_remaining IS NULL THEN NULL
                        ELSE prize_stock_remaining - 1
                    END,
                    updated_at = NOW()
                    WHERE chat_id = %s
                      AND prize_tier = %s
                      AND (prize_stock_remaining IS NULL OR prize_stock_remaining > 0)
                    RETURNING prize_stock_remaining
                    """,
                    (chat_id, prize_tier),
                )
                return cur.fetchone() is not None

    def add_message(self, chat_id: int, user_id: int, season_key: str) -> None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO message_stats (chat_id, season_key, user_id, message_count)
                    VALUES (%s, %s, %s, 1)
                    ON CONFLICT (chat_id, season_key, user_id) DO UPDATE SET
                        message_count = message_stats.message_count + 1,
                        updated_at = NOW()
                    """,
                    (chat_id, season_key, user_id),
                )

    def record_counted_message(
        self,
        chat_id: int,
        user_id: int,
        season_key: str,
        counted_at: str,
        idempotency_source: str | None = None,
        idempotency_key: str | None = None,
        update_id: int | None = None,
        message_id: int | None = None,
        note: str | None = None,
    ) -> bool:
        with self.connect() as conn:
            with conn.cursor() as cur:
                if not self._record_processed_event_cursor(
                    cur,
                    idempotency_source,
                    idempotency_key,
                    chat_id=chat_id,
                    user_id=user_id,
                    update_id=update_id,
                    message_id=message_id,
                    note=note,
                ):
                    return False
                cur.execute(
                    """
                    INSERT INTO message_stats (chat_id, season_key, user_id, message_count)
                    VALUES (%s, %s, %s, 1)
                    ON CONFLICT (chat_id, season_key, user_id) DO UPDATE SET
                        message_count = message_stats.message_count + 1,
                        updated_at = NOW()
                    """,
                    (chat_id, season_key, user_id),
                )
                cur.execute(
                    """
                    INSERT INTO message_cooldowns (chat_id, user_id, last_counted_at)
                    VALUES (%s, %s, %s::timestamptz)
                    ON CONFLICT (chat_id, user_id) DO UPDATE SET
                        last_counted_at = EXCLUDED.last_counted_at
                    """,
                    (chat_id, user_id, counted_at),
                )
                return True

    def get_last_counted_at(self, chat_id: int, user_id: int) -> str | None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT last_counted_at FROM message_cooldowns WHERE chat_id = %s AND user_id = %s", (chat_id, user_id))
                row = cur.fetchone()
                return row["last_counted_at"].isoformat() if row else None

    def set_last_counted_at(self, chat_id: int, user_id: int, counted_at: str) -> None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO message_cooldowns (chat_id, user_id, last_counted_at)
                    VALUES (%s, %s, %s::timestamptz)
                    ON CONFLICT (chat_id, user_id) DO UPDATE SET
                        last_counted_at = EXCLUDED.last_counted_at
                    """,
                    (chat_id, user_id, counted_at),
                )

    def get_ticket_count(self, chat_id: int, user_id: int) -> int:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT ticket_count FROM tickets WHERE chat_id = %s AND user_id = %s", (chat_id, user_id))
                row = cur.fetchone()
                return int(row["ticket_count"]) if row else 0

    def set_collector_wallet(self, chat_id: int, user_id: int, wallet_address: str) -> None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO collector_wallets (chat_id, user_id, wallet_address)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (chat_id, user_id) DO UPDATE SET
                        wallet_address = EXCLUDED.wallet_address,
                        updated_at = NOW()
                    """,
                    (chat_id, user_id, wallet_address),
                )

    def get_collector_wallet(self, chat_id: int, user_id: int) -> str | None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT wallet_address
                    FROM collector_wallets
                    WHERE chat_id = %s AND user_id = %s
                    """,
                    (chat_id, user_id),
                )
                row = cur.fetchone()
                return str(row["wallet_address"]) if row else None

    def add_tickets(self, chat_id: int, user_id: int, count: int) -> int:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO tickets (chat_id, user_id, ticket_count)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (chat_id, user_id) DO UPDATE SET
                        ticket_count = tickets.ticket_count + EXCLUDED.ticket_count,
                        updated_at = NOW()
                    RETURNING ticket_count
                    """,
                    (chat_id, user_id, count),
                )
                row = cur.fetchone()
                return int(row["ticket_count"])

    def add_tickets_with_event(
        self,
        chat_id: int,
        user_id: int,
        count: int,
        note: str,
        actor_user_id: int | None = None,
        actor_sender_chat_id: int | None = None,
        actor_sender_chat_title: str | None = None,
        idempotency_source: str | None = None,
        idempotency_key: str | None = None,
        update_id: int | None = None,
        message_id: int | None = None,
        callback_query_id: str | None = None,
    ) -> int | None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                if not self._record_processed_event_cursor(
                    cur,
                    idempotency_source,
                    idempotency_key,
                    chat_id=chat_id,
                    user_id=user_id,
                    update_id=update_id,
                    message_id=message_id,
                    callback_query_id=callback_query_id,
                    note=note,
                ):
                    return None
                cur.execute(
                    """
                    INSERT INTO tickets (chat_id, user_id, ticket_count)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (chat_id, user_id) DO UPDATE SET
                        ticket_count = tickets.ticket_count + EXCLUDED.ticket_count,
                        updated_at = NOW()
                    RETURNING ticket_count
                    """,
                    (chat_id, user_id, count),
                )
                row = cur.fetchone()
                cur.execute(
                    """
                    INSERT INTO chat_ticket_grant_events (
                        chat_id,
                        actor_user_id,
                        actor_sender_chat_id,
                        actor_sender_chat_title,
                        target_user_id,
                        amount,
                        note
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        chat_id,
                        actor_user_id,
                        actor_sender_chat_id,
                        actor_sender_chat_title,
                        user_id,
                        count,
                        note,
                    ),
                )
                return int(row["ticket_count"])

    def deduct_tickets_with_event(
        self,
        chat_id: int,
        user_id: int,
        count: int,
        note: str,
        actor_user_id: int | None = None,
        actor_sender_chat_id: int | None = None,
        actor_sender_chat_title: str | None = None,
        idempotency_source: str | None = None,
        idempotency_key: str | None = None,
        update_id: int | None = None,
        message_id: int | None = None,
        callback_query_id: str | None = None,
    ) -> dict:
        safe_count = max(0, int(count))
        with self.connect() as conn:
            with conn.cursor() as cur:
                if not self._record_processed_event_cursor(
                    cur,
                    idempotency_source,
                    idempotency_key,
                    chat_id=chat_id,
                    user_id=user_id,
                    update_id=update_id,
                    message_id=message_id,
                    callback_query_id=callback_query_id,
                    note=note,
                ):
                    return {"status": "duplicate"}
                cur.execute(
                    """
                    SELECT ticket_count
                    FROM tickets
                    WHERE chat_id = %s AND user_id = %s
                    FOR UPDATE
                    """,
                    (chat_id, user_id),
                )
                row = cur.fetchone()
                current_tickets = int(row["ticket_count"]) if row else 0
                if current_tickets < safe_count:
                    return {"status": "insufficient", "current_tickets": current_tickets}
                remaining_tickets = current_tickets - safe_count
                cur.execute(
                    """
                    UPDATE tickets SET ticket_count = %s, updated_at = NOW()
                    WHERE chat_id = %s AND user_id = %s
                    """,
                    (remaining_tickets, chat_id, user_id),
                )
                cur.execute(
                    """
                    INSERT INTO chat_ticket_grant_events (
                        chat_id,
                        actor_user_id,
                        actor_sender_chat_id,
                        actor_sender_chat_title,
                        target_user_id,
                        amount,
                        note
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        chat_id,
                        actor_user_id,
                        actor_sender_chat_id,
                        actor_sender_chat_title,
                        user_id,
                        -safe_count,
                        note,
                    ),
                )
                return {"status": "ok", "remaining_tickets": remaining_tickets}

    def spend_ticket(self, chat_id: int, user_id: int, cost: int) -> int | None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT ticket_count FROM tickets WHERE chat_id = %s AND user_id = %s", (chat_id, user_id))
                row = cur.fetchone()
                if not row or row["ticket_count"] < cost:
                    return None
                remaining = int(row["ticket_count"]) - cost
                cur.execute("UPDATE tickets SET ticket_count = %s, updated_at = NOW() WHERE chat_id = %s AND user_id = %s", (remaining, chat_id, user_id))
                return remaining

    def record_draw(self, chat_id: int, user_id: int, prize_tier: int, prize_name: str) -> None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute("INSERT INTO draw_history (chat_id, user_id, prize_tier, prize_name) VALUES (%s, %s, %s, %s)", (chat_id, user_id, prize_tier, prize_name))

    def perform_draw(
        self,
        chat_id: int,
        user_id: int,
        username: str | None,
        display_name: str,
        cost: int,
        season_started_at: str | None = None,
        idempotency_source: str | None = None,
        idempotency_key: str | None = None,
        update_id: int | None = None,
        message_id: int | None = None,
        callback_query_id: str | None = None,
    ) -> dict:
        if chat_id not in self._prize_settings_ready:
            self.ensure_prize_settings(chat_id)
        with self.connect() as conn:
            with conn.cursor() as cur:
                if not self._record_processed_event_cursor(
                    cur,
                    idempotency_source,
                    idempotency_key,
                    chat_id=chat_id,
                    user_id=user_id,
                    update_id=update_id,
                    message_id=message_id,
                    callback_query_id=callback_query_id,
                    note="draw",
                ):
                    return {"status": "duplicate"}
                cur.execute(
                    """
                    INSERT INTO users (user_id, username, display_name)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (user_id) DO UPDATE SET
                        username = EXCLUDED.username,
                        display_name = EXCLUDED.display_name
                    """,
                    (user_id, username, display_name),
                )
                cur.execute(
                    """
                    INSERT INTO tickets (chat_id, user_id, ticket_count)
                    VALUES (%s, %s, 0)
                    ON CONFLICT (chat_id, user_id) DO NOTHING
                    """,
                    (chat_id, user_id),
                )
                cur.execute("SELECT ticket_count FROM tickets WHERE chat_id = %s AND user_id = %s", (chat_id, user_id))
                row = cur.fetchone()
                if not row or int(row["ticket_count"]) < cost:
                    return {"status": "no_ticket"}

                remaining_tickets = int(row["ticket_count"]) - cost
                attempts = 0
                while attempts < 5:
                    if season_started_at:
                        cur.execute(
                            """
                            SELECT cps.prize_tier, cps.prize_name, cps.prize_weight, cps.prize_stock_remaining, cps.duplicate_win_blocked
                            FROM chat_prize_settings cps
                            WHERE cps.chat_id = %s
                              AND cps.prize_weight > 0
                              AND (cps.prize_stock_remaining IS NULL OR cps.prize_stock_remaining > 0)
                              AND (
                                  COALESCE(cps.duplicate_win_blocked, FALSE) = FALSE
                                  OR NOT EXISTS (
                                      SELECT 1
                                      FROM draw_history dh
                                      WHERE dh.chat_id = cps.chat_id
                                        AND dh.user_id = %s
                                        AND dh.prize_tier = cps.prize_tier
                                        AND dh.created_at >= %s::timestamptz
                                  )
                              )
                            ORDER BY prize_tier ASC
                            """,
                            (chat_id, user_id, season_started_at),
                        )
                    else:
                        cur.execute(
                            """
                            SELECT cps.prize_tier, cps.prize_name, cps.prize_weight, cps.prize_stock_remaining, cps.duplicate_win_blocked
                            FROM chat_prize_settings cps
                            WHERE cps.chat_id = %s
                              AND cps.prize_weight > 0
                              AND (cps.prize_stock_remaining IS NULL OR cps.prize_stock_remaining > 0)
                              AND (
                                  COALESCE(cps.duplicate_win_blocked, FALSE) = FALSE
                                  OR NOT EXISTS (
                                      SELECT 1
                                      FROM draw_history dh
                                      WHERE dh.chat_id = cps.chat_id
                                        AND dh.user_id = %s
                                        AND dh.prize_tier = cps.prize_tier
                                  )
                              )
                            ORDER BY prize_tier ASC
                            """,
                            (chat_id, user_id),
                        )
                    prize_rows = cur.fetchall()
                    if not prize_rows:
                        return {"status": "no_prize"}

                    prizes = [(int(item["prize_tier"]), item["prize_name"]) for item in prize_rows]
                    weights = [int(item["prize_weight"]) for item in prize_rows]
                    prize_tier, prize_name = random.choices(prizes, weights=weights, k=1)[0]

                    chosen_row = next(item for item in prize_rows if int(item["prize_tier"]) == prize_tier)
                    if chosen_row["prize_stock_remaining"] is not None:
                        cur.execute(
                            """
                            UPDATE chat_prize_settings
                            SET prize_stock_remaining = prize_stock_remaining - 1,
                                updated_at = NOW()
                            WHERE chat_id = %s
                              AND prize_tier = %s
                              AND prize_stock_remaining > 0
                            RETURNING prize_stock_remaining
                            """,
                            (chat_id, prize_tier),
                        )
                        if cur.fetchone() is None:
                            attempts += 1
                            continue

                    cur.execute(
                        "UPDATE tickets SET ticket_count = %s, updated_at = NOW() WHERE chat_id = %s AND user_id = %s",
                        (remaining_tickets, chat_id, user_id),
                    )
                    cur.execute(
                        "INSERT INTO draw_history (chat_id, user_id, prize_tier, prize_name) VALUES (%s, %s, %s, %s)",
                        (chat_id, user_id, prize_tier, prize_name),
                    )
                    return {
                        "status": "ok",
                        "remaining_tickets": remaining_tickets,
                        "prize_tier": prize_tier,
                        "prize_name": prize_name,
                    }

                return {"status": "no_prize"}

    def get_rankings(self, chat_id: int, season_key: str, limit: int = 10) -> list[tuple[int, str, int]]:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT u.user_id, u.display_name, ms.message_count
                    FROM message_stats ms
                    JOIN users u ON u.user_id = ms.user_id
                    WHERE ms.chat_id = %s AND ms.season_key = %s
                    ORDER BY ms.message_count DESC, u.display_name ASC
                    LIMIT %s
                    """,
                    (chat_id, season_key, limit),
                )
                rows = cur.fetchall()
                return [(int(row["user_id"]), row["display_name"], int(row["message_count"])) for row in rows]

    def get_total_rankings(self, chat_id: int, limit: int = 10) -> list[tuple[int, str, int]]:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT u.user_id, u.display_name, SUM(ms.message_count) AS total_message_count
                    FROM message_stats ms
                    JOIN users u ON u.user_id = ms.user_id
                    WHERE ms.chat_id = %s
                    GROUP BY u.user_id, u.display_name
                    ORDER BY total_message_count DESC, u.display_name ASC
                    LIMIT %s
                    """,
                    (chat_id, limit),
                )
                rows = cur.fetchall()
                return [(int(row["user_id"]), row["display_name"], int(row["total_message_count"])) for row in rows]

    def get_draw_history(self, chat_id: int, user_id: int, limit: int = 10) -> list[tuple[str, int, str]]:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT created_at, prize_tier, COALESCE(prize_name, 'Unknown Prize') AS prize_name
                    FROM draw_history
                    WHERE chat_id = %s AND user_id = %s
                    ORDER BY id DESC
                    LIMIT %s
                    """,
                    (chat_id, user_id, limit),
                )
                rows = cur.fetchall()
                return [(row["created_at"].isoformat(), int(row["prize_tier"]), row["prize_name"]) for row in rows]

    def get_user_collection_summary(self, chat_id: int, user_id: int) -> list[dict]:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT prize_tier,
                           COALESCE(prize_name, 'Unknown Prize') AS prize_name,
                           COUNT(*)::INTEGER AS quantity,
                           MAX(created_at) AS latest_acquired_at
                    FROM draw_history
                    WHERE chat_id = %s AND user_id = %s
                    GROUP BY prize_tier, COALESCE(prize_name, 'Unknown Prize')
                    ORDER BY prize_tier ASC, prize_name ASC
                    """,
                    (chat_id, user_id),
                )
                return [dict(row) for row in cur.fetchall()]

    def get_chat_draw_history(
        self,
        chat_id: int,
        limit: int | None = 20,
        period: str = "all",
        offset: int = 0,
        start_at: str | None = None,
        end_at: str | None = None,
    ) -> list[tuple[str, str, int, str]]:
        where_clauses = ["dh.chat_id = %s"]
        params: list[object] = [chat_id]
        if period == "weekly":
            where_clauses.append("dh.created_at >= NOW() - INTERVAL '7 days'")
        elif period == "monthly":
            where_clauses.append("dh.created_at >= NOW() - INTERVAL '30 days'")
        if start_at is not None:
            where_clauses.append("dh.created_at >= %s::timestamptz")
            params.append(start_at)
        if end_at is not None:
            where_clauses.append("dh.created_at < %s::timestamptz")
            params.append(end_at)
        where_sql = " AND ".join(where_clauses)
        with self.connect() as conn:
            with conn.cursor() as cur:
                if limit is None:
                    cur.execute(
                        f"""
                        SELECT dh.created_at,
                               CASE
                                   WHEN u.username IS NOT NULL AND u.display_name IS NOT NULL AND u.display_name <> ''
                                       THEN u.display_name || ' (@' || u.username || ')'
                                   WHEN u.username IS NOT NULL
                                       THEN '@' || u.username
                                   ELSE COALESCE(u.display_name, CAST(dh.user_id AS TEXT))
                               END AS display_name,
                               dh.prize_tier,
                               COALESCE(dh.prize_name, 'Unknown Prize') AS prize_name
                        FROM draw_history dh
                        LEFT JOIN users u ON u.user_id = dh.user_id
                        WHERE {where_sql}
                        ORDER BY dh.prize_tier ASC, dh.id DESC
                        """,
                        tuple(params),
                    )
                else:
                    cur.execute(
                        f"""
                        SELECT dh.created_at,
                               CASE
                                   WHEN u.username IS NOT NULL AND u.display_name IS NOT NULL AND u.display_name <> ''
                                       THEN u.display_name || ' (@' || u.username || ')'
                                   WHEN u.username IS NOT NULL
                                       THEN '@' || u.username
                                   ELSE COALESCE(u.display_name, CAST(dh.user_id AS TEXT))
                               END AS display_name,
                               dh.prize_tier,
                               COALESCE(dh.prize_name, 'Unknown Prize') AS prize_name
                        FROM draw_history dh
                        LEFT JOIN users u ON u.user_id = dh.user_id
                        WHERE {where_sql}
                        ORDER BY dh.prize_tier ASC, dh.id DESC
                        LIMIT %s
                        OFFSET %s
                        """,
                        (*params, limit, max(0, int(offset))),
                    )
                rows = cur.fetchall()
                return [
                    (row["created_at"].isoformat(), row["display_name"], int(row["prize_tier"]), row["prize_name"])
                    for row in rows
                ]

    def get_chat_draw_history_count(self, chat_id: int, period: str = "all", start_at: str | None = None, end_at: str | None = None) -> int:
        where_clauses = ["dh.chat_id = %s"]
        params: list[object] = [chat_id]
        if period == "weekly":
            where_clauses.append("dh.created_at >= NOW() - INTERVAL '7 days'")
        elif period == "monthly":
            where_clauses.append("dh.created_at >= NOW() - INTERVAL '30 days'")
        if start_at is not None:
            where_clauses.append("dh.created_at >= %s::timestamptz")
            params.append(start_at)
        if end_at is not None:
            where_clauses.append("dh.created_at < %s::timestamptz")
            params.append(end_at)
        where_sql = " AND ".join(where_clauses)
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT COUNT(*) AS total_count
                    FROM draw_history dh
                    WHERE {where_sql}
                    """,
                    tuple(params),
                )
                row = cur.fetchone()
                return int(row["total_count"]) if row else 0

    def get_chat_draw_history_page(
        self,
        chat_id: int,
        page: int,
        page_size: int,
        period: str = "all",
        start_at: str | None = None,
        end_at: str | None = None,
    ) -> list[tuple[str, str, int, str]]:
        safe_page = max(1, int(page))
        safe_page_size = max(1, int(page_size))
        offset = (safe_page - 1) * safe_page_size
        return self.get_chat_draw_history(chat_id, limit=safe_page_size, period=period, offset=offset, start_at=start_at, end_at=end_at)

    def is_settled(self, chat_id: int, season_key: str) -> bool:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM settlements WHERE chat_id = %s AND season_key = %s", (chat_id, season_key))
                return cur.fetchone() is not None

    def mark_settled(self, chat_id: int, season_key: str) -> None:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO settlements (chat_id, season_key)
                    VALUES (%s, %s)
                    ON CONFLICT (chat_id, season_key) DO NOTHING
                    """,
                    (chat_id, season_key),
                )
    def flush_metric_buffer(self, metric_buffer: dict) -> None:
        global_metrics = metric_buffer.get("global", {})
        chat_metrics = metric_buffer.get("chat", {})
        if not global_metrics and not chat_metrics:
            return
        with self.connect() as conn:
            with conn.cursor() as cur:
                for metric_name, amount in global_metrics.items():
                    cur.execute(
                        """
                        INSERT INTO operational_metrics (scope_type, scope_id, metric_name, metric_value)
                        VALUES ('global', 0, %s, %s)
                        ON CONFLICT (scope_type, scope_id, metric_name) DO UPDATE SET
                            metric_value = operational_metrics.metric_value + EXCLUDED.metric_value,
                            updated_at = NOW()
                        """,
                        (metric_name, amount),
                    )
                for chat_id, metrics in chat_metrics.items():
                    for metric_name, amount in metrics.items():
                        cur.execute(
                            """
                            INSERT INTO operational_metrics (scope_type, scope_id, metric_name, metric_value)
                            VALUES ('chat', %s, %s, %s)
                            ON CONFLICT (scope_type, scope_id, metric_name) DO UPDATE SET
                                metric_value = operational_metrics.metric_value + EXCLUDED.metric_value,
                                updated_at = NOW()
                            """,
                            (chat_id, metric_name, amount),
                        )

    def flush_daily_metric_buffer(self, daily_buffer: dict) -> None:
        metrics = daily_buffer.get("metrics", {})
        active_users = daily_buffer.get("active_users", {})
        if not metrics and not active_users:
            return
        with self.connect() as conn:
            with conn.cursor() as cur:
                daily_metric_increments: dict[tuple[int, str, str], int] = {}
                for chat_id, dates in active_users.items():
                    for metric_date, user_ids in dates.items():
                        inserted_count = 0
                        for user_id in user_ids:
                            cur.execute(
                                """
                                INSERT INTO chat_daily_active_users (chat_id, metric_date, user_id)
                                VALUES (%s, %s::date, %s)
                                ON CONFLICT (chat_id, metric_date, user_id) DO NOTHING
                                RETURNING 1
                                """,
                                (chat_id, metric_date, user_id),
                            )
                            if cur.fetchone() is not None:
                                inserted_count += 1
                        if inserted_count:
                            key = (int(chat_id), str(metric_date), "active_users")
                            daily_metric_increments[key] = daily_metric_increments.get(key, 0) + inserted_count

                for chat_id, dates in metrics.items():
                    for metric_date, metric_values in dates.items():
                        for metric_name, amount in metric_values.items():
                            key = (int(chat_id), str(metric_date), str(metric_name))
                            daily_metric_increments[key] = daily_metric_increments.get(key, 0) + int(amount)

                for (chat_id, metric_date, metric_name), amount in daily_metric_increments.items():
                    if amount == 0:
                        continue
                    cur.execute(
                        """
                        INSERT INTO chat_daily_metrics (chat_id, metric_date, metric_name, metric_value)
                        VALUES (%s, %s::date, %s, %s)
                        ON CONFLICT (chat_id, metric_date, metric_name) DO UPDATE SET
                            metric_value = chat_daily_metrics.metric_value + EXCLUDED.metric_value,
                            updated_at = NOW()
                        """,
                        (chat_id, metric_date, metric_name, amount),
                    )

    def get_metric_totals(self, chat_id: int) -> dict[str, dict[str, int]]:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT scope_type, scope_id, metric_name, metric_value
                    FROM operational_metrics
                    WHERE (scope_type = 'global' AND scope_id = 0)
                       OR (scope_type = 'chat' AND scope_id = %s)
                    """,
                    (chat_id,),
                )
                rows = cur.fetchall()
        result = {"global": {}, "chat": {}}
        for row in rows:
            bucket = "global" if row["scope_type"] == "global" else "chat"
            result[bucket][row["metric_name"]] = int(row["metric_value"])
        return result
