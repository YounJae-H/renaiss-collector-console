create or replace view public.chat_prize_settings_view as
select
  cps.chat_id,
  coalesce(ac.title, '(unknown chat)') as chat_title,
  cps.prize_tier,
  cps.prize_name,
  cps.prize_weight,
  case
    when totals.total_weight > 0 then round((cps.prize_weight::numeric / totals.total_weight::numeric) * 100, 2)
    else 0
  end as prize_percent,
  cps.prize_stock_total,
  cps.prize_stock_remaining,
  cps.updated_at
from public.chat_prize_settings cps
left join public.active_chats ac
  on ac.chat_id = cps.chat_id
left join (
  select chat_id, sum(prize_weight) as total_weight
  from public.chat_prize_settings
  group by chat_id
) totals
  on totals.chat_id = cps.chat_id
order by chat_title, cps.chat_id, cps.prize_tier;