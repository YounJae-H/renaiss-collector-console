-- Baseline schema snapshot for the Renaiss Collector Console prototype.
-- This file is a reference point for future migrations.

CREATE TABLE IF NOT EXISTS public.users (
    user_id BIGINT PRIMARY KEY,
    username TEXT,
    display_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.tickets (
    chat_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    ticket_count INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (chat_id, user_id)
);

CREATE TABLE IF NOT EXISTS public.active_chats (
    chat_id BIGINT PRIMARY KEY,
    title TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.chat_prize_settings (
    chat_id BIGINT NOT NULL,
    prize_tier INTEGER NOT NULL,
    prize_name TEXT NOT NULL,
    prize_weight INTEGER NOT NULL,
    prize_stock_total INTEGER,
    prize_stock_remaining INTEGER,
    duplicate_win_blocked BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (chat_id, prize_tier)
);

ALTER TABLE public.chat_prize_settings
    ADD COLUMN IF NOT EXISTS prize_stock_total INTEGER;

ALTER TABLE public.chat_prize_settings
    ADD COLUMN IF NOT EXISTS prize_stock_remaining INTEGER;

ALTER TABLE public.chat_prize_settings
    ADD COLUMN IF NOT EXISTS duplicate_win_blocked BOOLEAN NOT NULL DEFAULT FALSE;

DELETE FROM public.chat_prize_settings
WHERE prize_tier = 0;

CREATE TABLE IF NOT EXISTS public.message_stats (
    chat_id BIGINT NOT NULL,
    season_key TEXT NOT NULL,
    user_id BIGINT NOT NULL,
    message_count INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (chat_id, season_key, user_id)
);

CREATE TABLE IF NOT EXISTS public.message_cooldowns (
    chat_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    last_counted_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (chat_id, user_id)
);

CREATE TABLE IF NOT EXISTS public.draw_history (
    id BIGSERIAL PRIMARY KEY,
    chat_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    prize_tier INTEGER NOT NULL,
    prize_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE public.draw_history
    ADD COLUMN IF NOT EXISTS prize_name TEXT;

CREATE TABLE IF NOT EXISTS public.settlements (
    chat_id BIGINT NOT NULL,
    season_key TEXT NOT NULL,
    settled_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (chat_id, season_key)
);

CREATE TABLE IF NOT EXISTS public.operational_metrics (
    scope_type TEXT NOT NULL,
    scope_id BIGINT NOT NULL DEFAULT 0,
    metric_name TEXT NOT NULL,
    metric_value BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (scope_type, scope_id, metric_name)
);

-- operational_metrics usage examples
-- scope_type = 'chat_setting'
--   metric_name = 'message_ticket_chance'
--   metric_name = 'message_cooldown_seconds'
--   metric_name = 'minimum_message_length'
--   metric_name = 'season_length_days'
--   metric_name = 'chat_whitelist_enabled'
--
-- scope_type = 'global'
--   metric_name = runtime-wide counters
--
-- scope_type = 'chat'
--   metric_name = per-chat counters
