BEGIN;

DELETE FROM public.chat_user_item_instances
WHERE item_name IN ('pack_booster', 'season_pack_booster');

DELETE FROM public.chat_item_events
WHERE item_name IN ('pack_booster', 'season_pack_booster');

DELETE FROM public.operational_metrics
WHERE scope_type = 'chat_setting'
  AND metric_name IN ('pack_booster_bonus_chance', 'pack_booster_duration_minutes');

COMMIT;
