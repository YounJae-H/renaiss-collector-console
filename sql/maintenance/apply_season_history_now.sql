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

WITH chat_configs AS (
    SELECT
        ac.chat_id,
        CASE COALESCE(mode_metric.metric_value, 0)
            WHEN 1 THEN 'monthly'
            WHEN 2 THEN 'custom'
            ELSE 'weekly'
        END AS season_mode,
        CASE COALESCE(mode_metric.metric_value, 0)
            WHEN 1 THEN 30
            WHEN 2 THEN GREATEST(COALESCE(length_metric.metric_value, 14), 1)
            ELSE 7
        END AS season_length_days,
        NULLIF(anchor_metric.metric_value, 0) AS season_anchor_ymd
    FROM public.active_chats ac
    LEFT JOIN public.operational_metrics AS mode_metric
        ON mode_metric.scope_type = 'chat_setting'
       AND mode_metric.scope_id = ac.chat_id
       AND mode_metric.metric_name = 'season_mode_type'
    LEFT JOIN public.operational_metrics AS length_metric
        ON length_metric.scope_type = 'chat_setting'
       AND length_metric.scope_id = ac.chat_id
       AND length_metric.metric_name = 'season_length_days'
    LEFT JOIN public.operational_metrics AS anchor_metric
        ON anchor_metric.scope_type = 'chat_setting'
       AND anchor_metric.scope_id = ac.chat_id
       AND anchor_metric.metric_name = 'season_anchor_ymd'
    WHERE ac.chat_id < 0
),
current_windows AS (
    SELECT
        cfg.chat_id,
        cfg.season_mode,
        cfg.season_length_days,
        CASE
            WHEN cfg.season_mode = 'monthly' THEN
                date_trunc('month', timezone('Asia/Seoul', now()))
            WHEN cfg.season_mode = 'weekly' THEN
                date_trunc('week', timezone('Asia/Seoul', now()))
            ELSE
                CASE
                    WHEN cfg.season_anchor_ymd IS NULL THEN
                        date_trunc('day', timezone('Asia/Seoul', now()))
                    ELSE
                        CASE
                            WHEN timezone('Asia/Seoul', now())::date < to_date(cfg.season_anchor_ymd::text, 'YYYYMMDD') THEN
                                to_date(cfg.season_anchor_ymd::text, 'YYYYMMDD')::timestamp
                            ELSE
                                to_date(cfg.season_anchor_ymd::text, 'YYYYMMDD')::timestamp
                                + (
                                    (
                                        (timezone('Asia/Seoul', now())::date - to_date(cfg.season_anchor_ymd::text, 'YYYYMMDD'))
                                        / GREATEST(cfg.season_length_days, 1)
                                    ) * GREATEST(cfg.season_length_days, 1)
                                ) * INTERVAL '1 day'
                        END
                END
        END AS start_local
    FROM chat_configs cfg
),
normalized_windows AS (
    SELECT
        chat_id,
        season_mode,
        season_length_days,
        (start_local AT TIME ZONE 'Asia/Seoul') AS start_at,
        CASE
            WHEN season_mode = 'monthly' THEN ((start_local + INTERVAL '1 month') AT TIME ZONE 'Asia/Seoul')
            WHEN season_mode = 'weekly' THEN ((start_local + INTERVAL '7 day') AT TIME ZONE 'Asia/Seoul')
            ELSE ((start_local + (GREATEST(season_length_days, 1) * INTERVAL '1 day')) AT TIME ZONE 'Asia/Seoul')
        END AS end_at
    FROM current_windows
),
backfill_targets AS (
    SELECT nw.*
    FROM normalized_windows nw
    WHERE EXISTS (
        SELECT 1
        FROM public.draw_history dh
        WHERE dh.chat_id = nw.chat_id
          AND dh.created_at >= nw.start_at
          AND dh.created_at < nw.end_at
    )
)
INSERT INTO public.chat_season_history (
    chat_id,
    season_mode,
    season_length_days,
    start_at,
    end_at
)
SELECT
    chat_id,
    season_mode,
    season_length_days,
    start_at,
    end_at
FROM backfill_targets
ON CONFLICT (chat_id, start_at) DO UPDATE SET
    season_mode = EXCLUDED.season_mode,
    season_length_days = EXCLUDED.season_length_days,
    end_at = EXCLUDED.end_at,
    updated_at = NOW();
