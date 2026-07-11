-- Run this with a privileged PostgreSQL database user.
-- 1) Create a least-privilege role for the bot.
-- 2) Grant only the table permissions the bot actually needs.

create role renaiss_collector_app login password 'CHANGE_ME_STRONG_PASSWORD' noinherit;

grant usage on schema public to renaiss_collector_app;

grant select, insert, update on table public.users to renaiss_collector_app;
grant select, insert, update on table public.tickets to renaiss_collector_app;
grant select, insert, update on table public.active_chats to renaiss_collector_app;
grant select, insert, update, delete on table public.chat_prize_settings to renaiss_collector_app;
grant select, insert, update on table public.message_stats to renaiss_collector_app;
grant select, insert, update on table public.message_cooldowns to renaiss_collector_app;
grant select, insert on table public.draw_history to renaiss_collector_app;
grant select, insert on table public.settlements to renaiss_collector_app;
grant select, insert, update on table public.operational_metrics to renaiss_collector_app;

grant usage, select on all sequences in schema public to renaiss_collector_app;

alter default privileges in schema public
grant usage, select on sequences to renaiss_collector_app;

alter default privileges in schema public
grant select, insert, update on tables to renaiss_collector_app;

comment on role renaiss_collector_app is 'Application role for Renaiss Collector Console';
