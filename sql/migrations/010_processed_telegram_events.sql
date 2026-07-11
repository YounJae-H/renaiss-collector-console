CREATE TABLE IF NOT EXISTS public.processed_telegram_events (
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
);

CREATE INDEX IF NOT EXISTS idx_processed_telegram_events_created
ON public.processed_telegram_events (created_at DESC);

CREATE INDEX IF NOT EXISTS idx_processed_telegram_events_chat_created
ON public.processed_telegram_events (chat_id, created_at DESC);

GRANT SELECT, INSERT ON TABLE public.processed_telegram_events TO renaiss_collector_app;

ALTER TABLE public.processed_telegram_events ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS processed_telegram_events_renaiss_collector_app_all ON public.processed_telegram_events;
CREATE POLICY processed_telegram_events_renaiss_collector_app_all ON public.processed_telegram_events
    FOR ALL TO renaiss_collector_app
    USING (true)
    WITH CHECK (true);
