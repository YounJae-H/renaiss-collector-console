CREATE TABLE IF NOT EXISTS public.chat_item_events (
    id BIGSERIAL PRIMARY KEY,
    chat_id BIGINT NOT NULL,
    actor_user_id BIGINT NOT NULL,
    target_user_id BIGINT NOT NULL,
    action TEXT NOT NULL,
    item_name TEXT NOT NULL,
    item_instance_id BIGINT,
    bonus_chance INTEGER,
    expires_at TIMESTAMPTZ,
    note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_chat_item_events_chat_created
ON public.chat_item_events (chat_id, created_at DESC, id DESC);

GRANT SELECT, INSERT ON public.chat_item_events TO renaiss_collector_app;
GRANT USAGE, SELECT ON SEQUENCE public.chat_item_events_id_seq TO renaiss_collector_app;
