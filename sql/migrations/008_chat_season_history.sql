CREATE TABLE IF NOT EXISTS public.chat_season_history (
    id BIGSERIAL PRIMARY KEY,
    chat_id BIGINT NOT NULL,
    season_mode TEXT NOT NULL,
    season_length_days INTEGER NOT NULL,
    start_at TIMESTAMPTZ NOT NULL,
    end_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (chat_id, start_at)
);

CREATE INDEX IF NOT EXISTS idx_chat_season_history_chat_start
ON public.chat_season_history (chat_id, start_at DESC);

GRANT SELECT, INSERT, UPDATE ON TABLE public.chat_season_history TO renaiss_collector_app;
GRANT USAGE, SELECT ON SEQUENCE public.chat_season_history_id_seq TO renaiss_collector_app;
