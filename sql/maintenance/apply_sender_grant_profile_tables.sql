CREATE TABLE IF NOT EXISTS public.chat_sender_grant_profiles (
    chat_id BIGINT NOT NULL,
    sender_chat_id BIGINT NOT NULL,
    sender_chat_title TEXT NOT NULL,
    updated_by_user_id BIGINT NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (chat_id, sender_chat_id)
);

CREATE TABLE IF NOT EXISTS public.chat_sender_grant_profile_events (
    id BIGSERIAL PRIMARY KEY,
    chat_id BIGINT NOT NULL,
    actor_user_id BIGINT NOT NULL,
    action TEXT NOT NULL,
    sender_chat_id BIGINT NOT NULL,
    sender_chat_title TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_chat_sender_grant_profile_events_chat_created
ON public.chat_sender_grant_profile_events (chat_id, created_at DESC, id DESC);

CREATE TABLE IF NOT EXISTS public.chat_ticket_grant_events (
    id BIGSERIAL PRIMARY KEY,
    chat_id BIGINT NOT NULL,
    actor_user_id BIGINT,
    actor_sender_chat_id BIGINT,
    actor_sender_chat_title TEXT,
    target_user_id BIGINT NOT NULL,
    amount INTEGER NOT NULL,
    note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_chat_ticket_grant_events_chat_created
ON public.chat_ticket_grant_events (chat_id, created_at DESC, id DESC);

ALTER TABLE public.chat_item_events
    ALTER COLUMN actor_user_id DROP NOT NULL;

ALTER TABLE public.chat_item_events
    ADD COLUMN IF NOT EXISTS actor_sender_chat_id BIGINT;

ALTER TABLE public.chat_item_events
    ADD COLUMN IF NOT EXISTS actor_sender_chat_title TEXT;

GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.chat_sender_grant_profiles TO renaiss_collector_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.chat_sender_grant_profile_events TO renaiss_collector_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.chat_ticket_grant_events TO renaiss_collector_app;

GRANT USAGE, SELECT ON SEQUENCE public.chat_sender_grant_profile_events_id_seq TO renaiss_collector_app;
GRANT USAGE, SELECT ON SEQUENCE public.chat_ticket_grant_events_id_seq TO renaiss_collector_app;

ALTER TABLE public.chat_sender_grant_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chat_sender_grant_profile_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chat_ticket_grant_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chat_item_events ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS chat_sender_grant_profiles_renaiss_collector_app_all ON public.chat_sender_grant_profiles;
CREATE POLICY chat_sender_grant_profiles_renaiss_collector_app_all ON public.chat_sender_grant_profiles
    FOR ALL TO renaiss_collector_app
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS chat_sender_grant_profile_events_renaiss_collector_app_all ON public.chat_sender_grant_profile_events;
CREATE POLICY chat_sender_grant_profile_events_renaiss_collector_app_all ON public.chat_sender_grant_profile_events
    FOR ALL TO renaiss_collector_app
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS chat_ticket_grant_events_renaiss_collector_app_all ON public.chat_ticket_grant_events;
CREATE POLICY chat_ticket_grant_events_renaiss_collector_app_all ON public.chat_ticket_grant_events
    FOR ALL TO renaiss_collector_app
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS chat_item_events_renaiss_collector_app_all ON public.chat_item_events;
CREATE POLICY chat_item_events_renaiss_collector_app_all ON public.chat_item_events
    FOR ALL TO renaiss_collector_app
    USING (true)
    WITH CHECK (true);
