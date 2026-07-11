CREATE TABLE IF NOT EXISTS public.chat_daily_metrics (
    chat_id BIGINT NOT NULL,
    metric_date DATE NOT NULL,
    metric_name TEXT NOT NULL,
    metric_value BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (chat_id, metric_date, metric_name)
);

CREATE INDEX IF NOT EXISTS idx_chat_daily_metrics_date
ON public.chat_daily_metrics (metric_date DESC, chat_id);

CREATE TABLE IF NOT EXISTS public.chat_daily_active_users (
    chat_id BIGINT NOT NULL,
    metric_date DATE NOT NULL,
    user_id BIGINT NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (chat_id, metric_date, user_id)
);

CREATE INDEX IF NOT EXISTS idx_chat_daily_active_users_date
ON public.chat_daily_active_users (metric_date DESC, chat_id);

GRANT SELECT, INSERT, UPDATE ON TABLE public.chat_daily_metrics TO renaiss_collector_app;
GRANT SELECT, INSERT ON TABLE public.chat_daily_active_users TO renaiss_collector_app;

ALTER TABLE public.chat_daily_metrics ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chat_daily_active_users ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS chat_daily_metrics_renaiss_collector_app_all ON public.chat_daily_metrics;
CREATE POLICY chat_daily_metrics_renaiss_collector_app_all ON public.chat_daily_metrics
    FOR ALL TO renaiss_collector_app
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS chat_daily_active_users_renaiss_collector_app_all ON public.chat_daily_active_users;
CREATE POLICY chat_daily_active_users_renaiss_collector_app_all ON public.chat_daily_active_users
    FOR ALL TO renaiss_collector_app
    USING (true)
    WITH CHECK (true);
