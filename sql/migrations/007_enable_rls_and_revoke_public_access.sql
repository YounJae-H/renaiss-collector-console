BEGIN;

REVOKE ALL PRIVILEGES ON TABLE public.active_chats FROM anon, authenticated, PUBLIC;
REVOKE ALL PRIVILEGES ON TABLE public.chat_item_events FROM anon, authenticated, PUBLIC;
REVOKE ALL PRIVILEGES ON TABLE public.chat_prize_settings FROM anon, authenticated, PUBLIC;
REVOKE ALL PRIVILEGES ON TABLE public.chat_user_item_instances FROM anon, authenticated, PUBLIC;
REVOKE ALL PRIVILEGES ON TABLE public.draw_history FROM anon, authenticated, PUBLIC;
REVOKE ALL PRIVILEGES ON TABLE public.message_cooldowns FROM anon, authenticated, PUBLIC;
REVOKE ALL PRIVILEGES ON TABLE public.message_stats FROM anon, authenticated, PUBLIC;
REVOKE ALL PRIVILEGES ON TABLE public.operational_metrics FROM anon, authenticated, PUBLIC;
REVOKE ALL PRIVILEGES ON TABLE public.settlements FROM anon, authenticated, PUBLIC;
REVOKE ALL PRIVILEGES ON TABLE public.tickets FROM anon, authenticated, PUBLIC;
REVOKE ALL PRIVILEGES ON TABLE public.users FROM anon, authenticated, PUBLIC;
REVOKE ALL PRIVILEGES ON TABLE public.chat_prize_settings_view FROM anon, authenticated, PUBLIC;

ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM anon, authenticated, PUBLIC;

ALTER TABLE public.active_chats ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chat_item_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chat_prize_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chat_user_item_instances ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.draw_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.message_cooldowns ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.message_stats ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.operational_metrics ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.settlements ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tickets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS active_chats_renaiss_collector_app_all ON public.active_chats;
CREATE POLICY active_chats_renaiss_collector_app_all ON public.active_chats
    FOR ALL TO renaiss_collector_app
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS chat_item_events_renaiss_collector_app_all ON public.chat_item_events;
CREATE POLICY chat_item_events_renaiss_collector_app_all ON public.chat_item_events
    FOR ALL TO renaiss_collector_app
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS chat_prize_settings_renaiss_collector_app_all ON public.chat_prize_settings;
CREATE POLICY chat_prize_settings_renaiss_collector_app_all ON public.chat_prize_settings
    FOR ALL TO renaiss_collector_app
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS chat_user_item_instances_renaiss_collector_app_all ON public.chat_user_item_instances;
CREATE POLICY chat_user_item_instances_renaiss_collector_app_all ON public.chat_user_item_instances
    FOR ALL TO renaiss_collector_app
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS draw_history_renaiss_collector_app_all ON public.draw_history;
CREATE POLICY draw_history_renaiss_collector_app_all ON public.draw_history
    FOR ALL TO renaiss_collector_app
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS message_cooldowns_renaiss_collector_app_all ON public.message_cooldowns;
CREATE POLICY message_cooldowns_renaiss_collector_app_all ON public.message_cooldowns
    FOR ALL TO renaiss_collector_app
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS message_stats_renaiss_collector_app_all ON public.message_stats;
CREATE POLICY message_stats_renaiss_collector_app_all ON public.message_stats
    FOR ALL TO renaiss_collector_app
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS operational_metrics_renaiss_collector_app_all ON public.operational_metrics;
CREATE POLICY operational_metrics_renaiss_collector_app_all ON public.operational_metrics
    FOR ALL TO renaiss_collector_app
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS settlements_renaiss_collector_app_all ON public.settlements;
CREATE POLICY settlements_renaiss_collector_app_all ON public.settlements
    FOR ALL TO renaiss_collector_app
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS tickets_renaiss_collector_app_all ON public.tickets;
CREATE POLICY tickets_renaiss_collector_app_all ON public.tickets
    FOR ALL TO renaiss_collector_app
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS users_renaiss_collector_app_all ON public.users;
CREATE POLICY users_renaiss_collector_app_all ON public.users
    FOR ALL TO renaiss_collector_app
    USING (true)
    WITH CHECK (true);

COMMIT;
