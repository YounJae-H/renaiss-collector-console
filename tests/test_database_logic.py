import unittest
from contextlib import contextmanager
from unittest.mock import patch

from database import Database, build_connection_kwargs, build_default_prize


class FakeCursor:
    def __init__(self, steps):
        self.steps = list(steps)
        self.current = None
        self.executed = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, query, params=None):
        normalized = " ".join(query.split())
        self.executed.append((normalized, params))
        if not self.steps:
            self.current = {"fetchone": None, "fetchall": []}
            return
        self.current = self.steps.pop(0)

    def fetchone(self):
        if self.current is None:
            return None
        return self.current.get("fetchone")

    def fetchall(self):
        if self.current is None:
            return []
        return self.current.get("fetchall", [])


class FakeConnection:
    def __init__(self, cursor):
        self._cursor = cursor

    def cursor(self):
        return self._cursor

    def commit(self):
        return None


class DatabaseLogicTests(unittest.TestCase):
    def build_database(self, steps):
        db = Database.__new__(Database)
        db.database_url = "postgresql://unused"
        db.auto_init = False
        db._prize_settings_ready = {123}
        db.pool = None
        cursor = FakeCursor(steps)
        connection = FakeConnection(cursor)

        @contextmanager
        def fake_connect():
            yield connection

        db.connect = fake_connect
        return db, cursor

    def test_build_default_prize_for_unknown_tier(self):
        self.assertEqual(build_default_prize(8), (8, "8등 상품", 0, None))

    def test_supabase_connections_require_ssl_by_default(self):
        kwargs = build_connection_kwargs(
            "postgresql://postgres.demo:password@aws-0-region.pooler.supabase.com:5432/postgres"
        )
        self.assertEqual(kwargs["sslmode"], "require")

    def test_explicit_database_ssl_mode_is_preserved(self):
        kwargs = build_connection_kwargs(
            "postgresql://user:password@example.test:5432/demo?sslmode=verify-full"
        )
        self.assertNotIn("sslmode", kwargs)

    def test_default_prizes_are_fictional_renaiss_slab_cards(self):
        self.assertEqual(build_default_prize(1)[1], "Origin Slab #099")
        self.assertEqual(build_default_prize(5)[1], "Genesis Signal #001")

    def test_set_collector_wallet_upserts_display_only_wallet(self):
        db, cursor = self.build_database([{}])

        db.set_collector_wallet(123, 456, "0x1234567890abcdef1234567890abcdef12345678")

        query, params = cursor.executed[0]
        self.assertIn("INSERT INTO collector_wallets", query)
        self.assertIn("ON CONFLICT", query)
        self.assertEqual(params, (123, 456, "0x1234567890abcdef1234567890abcdef12345678"))

    def test_get_collector_wallet_returns_saved_address(self):
        db, _cursor = self.build_database(
            [
                {"fetchone": {"wallet_address": "0x1234567890abcdef1234567890abcdef12345678"}},
            ]
        )

        self.assertEqual(
            db.get_collector_wallet(123, 456),
            "0x1234567890abcdef1234567890abcdef12345678",
        )

    def test_get_collector_wallet_returns_none_when_missing(self):
        db, _cursor = self.build_database(
            [
                {"fetchone": None},
            ]
        )

        self.assertIsNone(db.get_collector_wallet(123, 456))

    def test_get_user_collection_summary_groups_all_owned_card_types(self):
        db, cursor = self.build_database(
            [
                {
                    "fetchall": [
                        {
                            "prize_tier": 4,
                            "prize_name": "Vault Prism #007",
                            "quantity": 3,
                            "latest_acquired_at": "2026-07-11T03:00:00+09:00",
                        }
                    ]
                }
            ]
        )

        rows = db.get_user_collection_summary(123, 456)

        query, params = cursor.executed[-1]
        self.assertEqual(params, (123, 456))
        self.assertIn("WHERE chat_id = %s AND user_id = %s", query)
        self.assertIn("COUNT(*)::INTEGER AS quantity", query)
        self.assertIn("MAX(created_at) AS latest_acquired_at", query)
        self.assertIn("GROUP BY prize_tier, COALESCE(prize_name, 'Unknown Prize')", query)
        self.assertNotIn("LIMIT 10", query)
        self.assertEqual(rows[0]["quantity"], 3)

    def test_get_message_ticket_chance_returns_default_when_missing(self):
        db, _cursor = self.build_database(
            [
                {"fetchone": None},
            ]
        )

        self.assertEqual(db.get_message_ticket_chance(123, default_value=7), 7)

    def test_get_message_ticket_chance_returns_saved_value(self):
        db, _cursor = self.build_database(
            [
                {"fetchone": {"metric_value": 12}},
            ]
        )

        self.assertEqual(db.get_message_ticket_chance(123, default_value=7), 12)

    def test_set_message_ticket_chance_writes_chat_setting_metric(self):
        db, cursor = self.build_database([{}])

        db.set_message_ticket_chance(123, 9)

        query, params = cursor.executed[0]
        self.assertIn("INSERT INTO operational_metrics", query)
        self.assertEqual(params, (123, 9))

    def test_is_chat_whitelisted_uses_default_when_missing(self):
        db, _cursor = self.build_database(
            [
                {"fetchone": None},
            ]
        )

        self.assertTrue(db.is_chat_whitelisted(123, default_value=True))
        self.assertFalse(db.is_chat_whitelisted(123, default_value=False))

    def test_is_chat_whitelisted_returns_boolean_from_metric(self):
        db, _cursor = self.build_database(
            [
                {"fetchone": {"metric_value": 1}},
            ]
        )
        self.assertTrue(db.is_chat_whitelisted(123, default_value=False))

        db, _cursor = self.build_database(
            [
                {"fetchone": {"metric_value": 0}},
            ]
        )
        self.assertFalse(db.is_chat_whitelisted(123, default_value=True))

    def test_set_chat_whitelist_enabled_persists_one_or_zero(self):
        db, cursor = self.build_database([{}, {}])

        db.set_chat_whitelist_enabled(123, True)
        db.set_chat_whitelist_enabled(123, False)

        self.assertEqual(cursor.executed[0][1], (123, 1))
        self.assertEqual(cursor.executed[1][1], (123, 0))

    def test_get_chat_setting_int_returns_default_when_missing(self):
        db, _cursor = self.build_database(
            [
                {"fetchone": None},
            ]
        )

        self.assertEqual(db.get_chat_setting_int(123, "minimum_message_length", 3), 3)

    def test_get_chat_setting_int_returns_saved_value(self):
        db, _cursor = self.build_database(
            [
                {"fetchone": {"metric_value": 30}},
            ]
        )

        self.assertEqual(db.get_chat_setting_int(123, "message_cooldown_seconds", 3), 30)

    def test_set_chat_setting_int_writes_named_metric(self):
        db, cursor = self.build_database([{}])

        db.set_chat_setting_int(123, "season_length_days", 30)

        query, params = cursor.executed[0]
        self.assertIn("INSERT INTO operational_metrics", query)
        self.assertEqual(params, (123, "season_length_days", 30))

    def test_add_tickets_with_event_updates_balance_and_logs_event(self):
        db, cursor = self.build_database(
            [
                {"fetchone": {"ticket_count": 8}},
                {},
            ]
        )

        result = db.add_tickets_with_event(
            chat_id=123,
            user_id=456,
            count=1,
            note="chat_reward",
            actor_user_id=456,
        )

        self.assertEqual(result, 8)
        joined_queries = "\n".join(query for query, _params in cursor.executed)
        self.assertIn("INSERT INTO tickets", joined_queries)
        self.assertIn("INSERT INTO chat_ticket_grant_events", joined_queries)
        self.assertEqual(cursor.executed[0][1], (123, 456, 1))
        self.assertEqual(
            cursor.executed[1][1],
            (123, 456, None, None, 456, 1, "chat_reward"),
        )

    def test_add_tickets_with_event_records_idempotency_key_before_balance_update(self):
        db, cursor = self.build_database(
            [
                {"fetchone": {"event_key": "msg-1"}},
                {"fetchone": {"ticket_count": 8}},
                {},
            ]
        )

        result = db.add_tickets_with_event(
            chat_id=123,
            user_id=456,
            count=1,
            note="chat_reward",
            actor_user_id=456,
            idempotency_source="chat_reward",
            idempotency_key="msg-1",
            update_id=99,
            message_id=77,
        )

        self.assertEqual(result, 8)
        self.assertIn("INSERT INTO processed_telegram_events", cursor.executed[0][0])
        self.assertEqual(
            cursor.executed[0][1],
            ("chat_reward", "msg-1", 123, 456, 99, None, 77, "chat_reward"),
        )
        self.assertIn("INSERT INTO tickets", cursor.executed[1][0])

    def test_add_tickets_with_event_skips_duplicate_idempotency_key(self):
        db, cursor = self.build_database(
            [
                {"fetchone": None},
            ]
        )

        result = db.add_tickets_with_event(
            chat_id=123,
            user_id=456,
            count=1,
            note="chat_reward",
            actor_user_id=456,
            idempotency_source="chat_reward",
            idempotency_key="msg-1",
        )

        self.assertIsNone(result)
        self.assertEqual(len(cursor.executed), 1)

    def test_deduct_tickets_with_event_reduces_balance_and_logs_event(self):
        db, cursor = self.build_database(
            [
                {"fetchone": {"event_key": "deduct-1"}},
                {"fetchone": {"ticket_count": 7}},
                {},
            ]
        )

        result = db.deduct_tickets_with_event(
            chat_id=123,
            user_id=456,
            count=3,
            note="manual_deduct",
            actor_user_id=999,
            idempotency_source="ticket_deduct_command",
            idempotency_key="deduct-1",
            update_id=99,
            message_id=77,
        )

        self.assertEqual(result, {"status": "ok", "remaining_tickets": 4})
        joined_queries = "\n".join(query for query, _params in cursor.executed)
        self.assertIn("INSERT INTO processed_telegram_events", joined_queries)
        self.assertIn("FOR UPDATE", joined_queries)
        self.assertIn("UPDATE tickets SET ticket_count = %s", joined_queries)
        self.assertIn("INSERT INTO chat_ticket_grant_events", joined_queries)
        self.assertEqual(cursor.executed[2][1], (4, 123, 456))
        self.assertEqual(
            cursor.executed[3][1],
            (123, 999, None, None, 456, -3, "manual_deduct"),
        )

    def test_deduct_tickets_with_event_returns_insufficient_without_update_or_log(self):
        db, cursor = self.build_database(
            [
                {"fetchone": {"event_key": "deduct-1"}},
                {"fetchone": {"ticket_count": 2}},
            ]
        )

        result = db.deduct_tickets_with_event(
            chat_id=123,
            user_id=456,
            count=3,
            note="manual_deduct",
            actor_user_id=999,
            idempotency_source="ticket_deduct_command",
            idempotency_key="deduct-1",
        )

        self.assertEqual(result, {"status": "insufficient", "current_tickets": 2})
        joined_queries = "\n".join(query for query, _params in cursor.executed)
        self.assertNotIn("UPDATE tickets SET ticket_count", joined_queries)
        self.assertNotIn("INSERT INTO chat_ticket_grant_events", joined_queries)

    def test_deduct_tickets_with_event_skips_duplicate_idempotency_key(self):
        db, cursor = self.build_database(
            [
                {"fetchone": None},
            ]
        )

        result = db.deduct_tickets_with_event(
            chat_id=123,
            user_id=456,
            count=3,
            note="manual_deduct",
            actor_user_id=999,
            idempotency_source="ticket_deduct_command",
            idempotency_key="deduct-1",
        )

        self.assertEqual(result, {"status": "duplicate"})
        self.assertEqual(len(cursor.executed), 1)

    def test_try_record_processed_event_inserts_unique_event(self):
        db, cursor = self.build_database(
            [
                {"fetchone": {"event_key": "msg-1"}},
            ]
        )

        self.assertTrue(
            db.try_record_processed_event(
                "message_tracking",
                "msg-1",
                chat_id=123,
                user_id=456,
                update_id=99,
                message_id=77,
                note="chat_activity",
            )
        )
        self.assertIn("INSERT INTO processed_telegram_events", cursor.executed[0][0])

    def test_record_counted_message_records_event_stats_and_cooldown_together(self):
        db, cursor = self.build_database(
            [
                {"fetchone": {"event_key": "message-1"}},
                {},
                {},
            ]
        )

        result = db.record_counted_message(
            chat_id=123,
            user_id=456,
            season_key="2026-05-25",
            counted_at="2026-05-25T02:00:00+09:00",
            idempotency_source="message_tracking",
            idempotency_key="message-1",
            update_id=99,
            message_id=77,
            note="chat_activity",
        )

        self.assertTrue(result)
        joined_queries = "\n".join(query for query, _params in cursor.executed)
        self.assertIn("INSERT INTO processed_telegram_events", joined_queries)
        self.assertIn("INSERT INTO message_stats", joined_queries)
        self.assertIn("INSERT INTO message_cooldowns", joined_queries)

    def test_record_counted_message_skips_duplicate_event(self):
        db, cursor = self.build_database(
            [
                {"fetchone": None},
            ]
        )

        result = db.record_counted_message(
            chat_id=123,
            user_id=456,
            season_key="2026-05-25",
            counted_at="2026-05-25T02:00:00+09:00",
            idempotency_source="message_tracking",
            idempotency_key="message-1",
        )

        self.assertFalse(result)
        self.assertEqual(len(cursor.executed), 1)

    def test_get_total_rankings_returns_summed_counts(self):
        db, _cursor = self.build_database(
            [
                {
                    "fetchall": [
                        {"user_id": 1, "display_name": "Naroo", "total_message_count": 42},
                        {"user_id": 2, "display_name": "Y제이", "total_message_count": 21},
                    ]
                }
            ]
        )

        self.assertEqual(
            db.get_total_rankings(123),
            [
                (1, "Naroo", 42),
                (2, "Y제이", 21),
            ],
        )

    def test_set_prize_stock_preserves_already_consumed_count(self):
        db, cursor = self.build_database(
            [
                {"fetchone": {"prize_stock_total": 5, "prize_stock_remaining": 4}},
                {},
            ]
        )

        db.set_prize_stock(123, 1, 6)

        query, params = cursor.executed[-1]
        self.assertIn("UPDATE chat_prize_settings SET prize_stock_total = %s, prize_stock_remaining = %s", query)
        self.assertEqual(params, (6, 5, 123, 1))

    def test_set_prize_stock_uses_draw_history_when_previous_stock_was_unlimited(self):
        db, cursor = self.build_database(
            [
                {"fetchone": {"prize_stock_total": None, "prize_stock_remaining": None}},
                {"fetchone": {"consumed_count": 3}},
                {},
            ]
        )

        db.set_prize_stock(123, 1, 6)

        self.assertIn("SELECT COUNT(*) AS consumed_count", cursor.executed[1][0])
        self.assertEqual(cursor.executed[-1][1], (6, 3, 123, 1))

    def test_set_prize_stock_allows_switching_back_to_unlimited(self):
        db, cursor = self.build_database(
            [
                {"fetchone": {"prize_stock_total": 5, "prize_stock_remaining": 4}},
                {},
            ]
        )

        db.set_prize_stock(123, 1, None)

        self.assertEqual(cursor.executed[-1][1], (None, None, 123, 1))

    def test_add_prize_stock_replenishes_remaining_only(self):
        db, cursor = self.build_database(
            [
                {"fetchone": {"prize_stock_total": 10, "prize_stock_remaining": 6}},
                {},
            ]
        )

        db.add_prize_stock(123, 1, 4)

        self.assertEqual(cursor.executed[-1][1], (10, 123, 1))

    def test_add_prize_stock_does_not_exceed_total(self):
        db, cursor = self.build_database(
            [
                {"fetchone": {"prize_stock_total": 10, "prize_stock_remaining": 6}},
                {},
            ]
        )

        db.add_prize_stock(123, 1, 10)

        self.assertEqual(cursor.executed[-1][1], (10, 123, 1))

    def test_remove_prize_stock_reduces_remaining_only(self):
        db, cursor = self.build_database(
            [
                {"fetchone": {"prize_stock_total": 10, "prize_stock_remaining": 6}},
                {},
            ]
        )

        db.remove_prize_stock(123, 1, 3)

        self.assertEqual(cursor.executed[-1][1], (3, 123, 1))

    def test_remove_prize_stock_does_not_reduce_below_zero(self):
        db, cursor = self.build_database(
            [
                {"fetchone": {"prize_stock_total": 10, "prize_stock_remaining": 2}},
                {},
            ]
        )

        db.remove_prize_stock(123, 1, 9)

        self.assertEqual(cursor.executed[-1][1], (0, 123, 1))

    def test_reset_prize_stock_restores_remaining_to_total(self):
        db, cursor = self.build_database([{}])

        db.reset_prize_stock(123, 1)

        query, params = cursor.executed[-1]
        self.assertIn("SET prize_stock_remaining = prize_stock_total", query)
        self.assertEqual(params, (123, 1))

    def test_perform_draw_returns_no_ticket_when_insufficient(self):
        db, cursor = self.build_database(
            [
                {},
                {},
                {"fetchone": {"ticket_count": 0}},
            ]
        )

        result = db.perform_draw(123, 456, "naroo", "Naroo", 1)

        self.assertEqual(result, {"status": "no_ticket"})
        self.assertEqual(len(cursor.executed), 3)

    def test_perform_draw_returns_no_prize_when_no_eligible_rows(self):
        db, cursor = self.build_database(
            [
                {},
                {},
                {"fetchone": {"ticket_count": 1}},
                {"fetchall": []},
            ]
        )

        result = db.perform_draw(123, 456, "naroo", "Naroo", 1, season_started_at="2026-04-01T00:00:00+09:00")

        self.assertEqual(result, {"status": "no_prize"})
        self.assertEqual(len(cursor.executed), 4)

    def test_perform_draw_success_updates_stock_and_history(self):
        prize_rows = [
            {
                "prize_tier": 3,
                "prize_name": "간식",
                "prize_weight": 10,
                "prize_stock_remaining": 2,
                "duplicate_win_blocked": False,
            }
        ]
        db, cursor = self.build_database(
            [
                {},
                {},
                {"fetchone": {"ticket_count": 2}},
                {"fetchall": prize_rows},
                {"fetchone": {"prize_stock_remaining": 1}},
                {},
                {},
            ]
        )

        with patch("database.random.choices", return_value=[(3, "간식")]):
            result = db.perform_draw(123, 456, "naroo", "Naroo", 1)

        self.assertEqual(
            result,
            {
                "status": "ok",
                "remaining_tickets": 1,
                "prize_tier": 3,
                "prize_name": "간식",
            },
        )
        joined_queries = "\n".join(query for query, _params in cursor.executed)
        self.assertIn("UPDATE chat_prize_settings SET prize_stock_remaining = prize_stock_remaining - 1", joined_queries)
        self.assertIn("UPDATE tickets SET ticket_count = %s, updated_at = NOW()", joined_queries)
        self.assertIn("INSERT INTO draw_history", joined_queries)

    def test_perform_draw_skips_duplicate_idempotency_key(self):
        db, cursor = self.build_database(
            [
                {"fetchone": None},
            ]
        )

        result = db.perform_draw(
            123,
            456,
            "naroo",
            "Naroo",
            1,
            idempotency_source="draw_button",
            idempotency_key="draw-1",
        )

        self.assertEqual(result, {"status": "duplicate"})
        self.assertEqual(len(cursor.executed), 1)

    def test_add_user_item_with_event_logs_in_same_transaction(self):
        db, cursor = self.build_database(
            [
                {"fetchone": {"event_key": "item-1"}},
                {"fetchone": {"id": 42}},
                {},
            ]
        )

        result = db.add_user_item_with_event(
            chat_id=123,
            user_id=456,
            item_name="pack_booster",
            expires_at="2026-05-25T00:00:00+09:00",
            bonus_chance=5,
            actor_user_id=999,
            action="grant",
            note="manual_grant",
            idempotency_source="item_grant_command",
            idempotency_key="item-1",
        )

        self.assertEqual(result, 42)
        joined_queries = "\n".join(query for query, _params in cursor.executed)
        self.assertIn("INSERT INTO processed_telegram_events", joined_queries)
        self.assertIn("INSERT INTO chat_user_item_instances", joined_queries)
        self.assertIn("INSERT INTO chat_item_events", joined_queries)

    def test_revoke_item_instance_with_event_deletes_and_logs_in_same_transaction(self):
        db, cursor = self.build_database(
            [
                {"fetchone": {"event_key": "revoke-1"}},
                {
                    "fetchone": {
                        "id": 42,
                        "chat_id": 123,
                        "user_id": 456,
                        "item_name": "pack_booster",
                        "bonus_chance": 5,
                        "expires_at": "2026-05-25T00:00:00+09:00",
                    }
                },
                {},
            ]
        )

        result = db.revoke_item_instance_with_event(
            chat_id=123,
            item_id=42,
            actor_user_id=999,
            note="manual_revoke",
            idempotency_source="item_revoke_callback",
            idempotency_key="revoke-1",
        )

        self.assertEqual(result["id"], 42)
        joined_queries = "\n".join(query for query, _params in cursor.executed)
        self.assertIn("DELETE FROM chat_user_item_instances", joined_queries)
        self.assertIn("INSERT INTO chat_item_events", joined_queries)

    def test_flush_daily_metric_buffer_counts_active_users_once(self):
        db, cursor = self.build_database(
            [
                {"fetchone": {"inserted": 1}},
                {},
                {},
            ]
        )

        db.flush_daily_metric_buffer(
            {
                "metrics": {123: {"2026-05-14": {"messages_counted": 3}}},
                "active_users": {123: {"2026-05-14": {456}}},
            }
        )

        joined_queries = "\n".join(query for query, _params in cursor.executed)
        params_list = [params for _query, params in cursor.executed]
        self.assertIn("INSERT INTO chat_daily_active_users", joined_queries)
        self.assertIn("INSERT INTO chat_daily_metrics", joined_queries)
        self.assertIn((123, "2026-05-14", "active_users", 1), params_list)
        self.assertIn((123, "2026-05-14", "messages_counted", 3), params_list)


if __name__ == "__main__":
    unittest.main()
