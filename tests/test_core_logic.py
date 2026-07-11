import ast
import unittest
import hashlib
import re
import os
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, call, patch

import bot
from bot import (
    choose_prize_for_chat,
    CALL_PREFIX,
    DEDUCT_PATTERN,
    deducttickets_command,
    expand_partial_percentages,
    format_percentage_value,
    GRANT_PATTERN,
    granttickets_command,
    handle_korean_trigger,
    has_chat_settings_access,
    item_display_name,
    normalize_message_text,
    parse_custom_season_range,
    parse_season_pack_booster_grant_command,
    parse_percentage_text,
    rebalance_percentages,
    redact_sensitive_text,
    reply_photo_with_cleanup,
)
from config import DOTENV_VALUES, _get_env, _parse_superadmin_ids
from database import previous_season_key, season_start_key
from demo_bot_flow import build_demo_transcript
from messages import (
    build_admin_help_message,
    build_admin_settings_message,
    build_card_reveal_header,
    build_collection_media_caption,
    build_collection_preview_caption,
    build_collection_summary_message,
    build_draw_board_message,
    build_draw_message,
    build_grant_usage_message,
    build_help_message,
    build_no_available_prize_message,
    build_no_ticket_message,
    build_pack_opening_frames,
    build_setpercent_success_message,
    build_setticketchance_success_message,
    build_rank_message,
    build_start_message,
    build_ticket_message,
    build_winners_message,
)
from renaiss_domain import (
    CARD_CATALOG,
    RENAISS_TRIGGER_PATTERN,
    format_card_drop,
    format_collection_card,
    image_filename_for_tier,
    is_valid_bnb_wallet,
)


class FakeBot:
    def __init__(self) -> None:
        self.get_chat_member_called = False

    async def get_chat_member(self, chat_id: int, user_id: int):
        self.get_chat_member_called = True
        raise AssertionError("operator delegate access should not query Telegram admin status")


class FakeTicketDb:
    def __init__(self, result: dict) -> None:
        self.result = result
        self.upserted_users = []
        self.grant_calls = []
        self.deduct_calls = []

    def upsert_user(self, user_id: int, username: str | None, display_name: str) -> None:
        self.upserted_users.append((user_id, username, display_name))

    def add_tickets_with_event(self, **kwargs):
        self.grant_calls.append(kwargs)
        return 8

    def deduct_tickets_with_event(self, **kwargs):
        self.deduct_calls.append(kwargs)
        return self.result


class FakeReplyMessage:
    def __init__(self, from_user=None) -> None:
        self.from_user = from_user


class FakeMessage:
    def __init__(self, reply_to_message=None) -> None:
        self.reply_to_message = reply_to_message
        self.sender_chat = None
        self.message_id = 77
        self.replies = []

    async def reply_text(self, text: str) -> None:
        self.replies.append(text)


class CoreLogicTests(unittest.TestCase):
    def setUp(self) -> None:
        self.rows = [
            {"prize_tier": 1, "prize_name": "tier1", "prize_weight": 1, "prize_stock_remaining": None},
            {"prize_tier": 2, "prize_name": "tier2", "prize_weight": 4, "prize_stock_remaining": None},
            {"prize_tier": 3, "prize_name": "tier3", "prize_weight": 10, "prize_stock_remaining": None},
            {"prize_tier": 4, "prize_name": "tier4", "prize_weight": 25, "prize_stock_remaining": None},
            {"prize_tier": 5, "prize_name": "tier5", "prize_weight": 50, "prize_stock_remaining": None},
        ]

    def test_normalize_message_text_removes_whitespace(self) -> None:
        self.assertEqual(normalize_message_text(" re na \n iss "), "renaiss")

    def test_renaiss_domain_formats_card_drops_and_wallets(self) -> None:
        self.assertTrue(RENAISS_TRIGGER_PATTERN.match("renaiss"))
        self.assertTrue(RENAISS_TRIGGER_PATTERN.match("Renaiss open pack"))
        self.assertFalse(RENAISS_TRIGGER_PATTERN.match("legacybot"))
        self.assertTrue(is_valid_bnb_wallet("0x1234567890abcdef1234567890abcdef12345678"))
        self.assertFalse(is_valid_bnb_wallet("0x123"))
        drop = format_card_drop("Ada", 4, "Genesis Signal #001", 7, 12)
        self.assertIn("Genesis Signal #001", drop)
        self.assertIn("RENAISS GRADE", drop)
        self.assertIn("Ada", drop)
        self.assertIn("12 Renaiss Credits", drop)
        collection_card = format_collection_card(4, "Genesis Signal #001", "2026-07-08 12:00")
        self.assertIn("Rare", collection_card)
        self.assertIn("Genesis Signal #001", collection_card)
        self.assertEqual(len(CARD_CATALOG), 5)

    def test_card_assets_and_pack_opening_copy_are_complete(self) -> None:
        card_dir = Path(__file__).resolve().parents[1] / "assets" / "cards"
        expected_v1_filenames = [
            "origin_slab_099.png",
            "archive_key_021.png",
            "collector_flame_014.png",
            "vault_prism_007.png",
            "genesis_signal_001.png",
        ]
        expected_v2_filenames = [
            "origin_slab_099_v2.png",
            "archive_key_021_v2.png",
            "collector_flame_014_v2.png",
            "vault_prism_007_v2.png",
            "genesis_signal_001_v2.png",
        ]
        expected_v3_filenames = [
            "origin_slab_099_v3.png",
            "archive_key_021_v3.png",
            "collector_flame_014_v3.png",
            "vault_prism_007_v3.png",
            "genesis_signal_001_v3.png",
        ]
        expected_immutable_sha256 = {
            "origin_slab_099.png": "93536a12149eabc7349a9f5feb0c3368a5f0ced381fde667500b0fbd6beb5455",
            "archive_key_021.png": "10934ff2708ff79d0833d46bb0326908e1be2457fbef82f0cc7b61a7a1957e2d",
            "collector_flame_014.png": "9f0342c915945f200b5ff0a2ef373b1ef16e4804006c247d8abdcf5f32fd0f0b",
            "vault_prism_007.png": "a6b6e817808e938aad19518df14b337a764224cc3ef45cd6b82cc374624faab2",
            "genesis_signal_001.png": "17f3aee25b7136390103eb6b959c37ee3e06474d1a907723a87c055be6f010ea",
            "origin_slab_099_v2.png": "c390cab5a5d1bfab58b2b4b764c65102d9b5f036a78e54d694905bd4fdabf359",
            "archive_key_021_v2.png": "15737cb88c8b1aeef443cd3f285bfdc51debffcdf57a08f79cb3aeb45015092e",
            "collector_flame_014_v2.png": "2a267867cf47c908079f3297e046fe67127457810bd07d53357e333483edf788",
            "vault_prism_007_v2.png": "d7b9c0b72748c3a21ae5b39bded5d76263865107111d839987a60ffef45c33e7",
            "genesis_signal_001_v2.png": "ecc0c292e48e5b3cdd115301c71b08d74c5ff7e8df680ae0e17a4da4147cd464",
        }
        self.assertEqual(
            [str(card["image"]) for card in CARD_CATALOG],
            expected_v3_filenames,
        )
        for image_filename in expected_v1_filenames:
            image_path = card_dir / image_filename
            self.assertTrue(image_path.is_file(), image_path)

        for image_filename in expected_v1_filenames + expected_v2_filenames + expected_v3_filenames:
            image_path = card_dir / image_filename
            self.assertGreater(image_path.stat().st_size, 100_000)
            header = image_path.read_bytes()[:24]
            self.assertEqual(len(header), 24, image_path)
            self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n", image_path)
            self.assertEqual(header[12:16], b"IHDR", image_path)
            self.assertGreater(int.from_bytes(header[16:20], "big"), 0, image_path)
            self.assertGreater(int.from_bytes(header[20:24], "big"), 0, image_path)

        for image_filename, expected_hash in expected_immutable_sha256.items():
            image_path = card_dir / image_filename
            self.assertEqual(hashlib.sha256(image_path.read_bytes()).hexdigest(), expected_hash, image_path)

        for v2_filename, v3_filename in zip(expected_v2_filenames, expected_v3_filenames):
            v2_header = (card_dir / v2_filename).read_bytes()[:24]
            v3_header = (card_dir / v3_filename).read_bytes()[:24]
            self.assertEqual(v3_header[16:24], v2_header[16:24], v3_filename)

        for card in CARD_CATALOG:
            image_filename = image_filename_for_tier(int(card["tier"]))
            self.assertEqual(image_filename, card["image"])
            self.assertIsNotNone(image_filename)
            image_path = card_dir / str(image_filename)
            self.assertTrue(image_path.is_file(), image_path)
            self.assertGreater(image_path.stat().st_size, 100_000)

        frames = build_pack_opening_frames("Ada", 3)
        self.assertEqual(len(frames), 3)
        self.assertIn("Releasing Campaign Pack seal", frames[0])
        self.assertIn("Scanning slab signature", frames[1])
        self.assertIn("Resolving rarity spectrum", frames[2])
        reveal = build_card_reveal_header(1, "Origin Slab #099")
        self.assertIn("DROP CONFIRMED", reveal)
        self.assertIn("Black Label", reveal)
        preview = build_collection_preview_caption("2026-07-11", 1, "Origin Slab #099")
        self.assertIn("LATEST SLAB IN COLLECTION", preview)
        self.assertIn("RENAISS GRADE 10.0", preview)

    def test_bot_public_surface_uses_renaiss_collector_language(self) -> None:
        self.assertEqual(CALL_PREFIX, "renaiss")
        self.assertEqual(GRANT_PATTERN.match("renaiss credits 30 grant").group(1), "30")

    def test_runtime_logs_redact_tokens_and_database_urls(self) -> None:
        token = "123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi_123"
        database_url = "postgresql://demo-user:demo-password@127.0.0.1:5432/demo"
        redacted = redact_sensitive_text(f"token={token} database={database_url}")
        self.assertNotIn(token, redacted)
        self.assertNotIn(database_url, redacted)
        self.assertIn("<redacted-telegram-token>", redacted)
        self.assertIn("postgresql://<redacted>", redacted)
        self.assertEqual(DEDUCT_PATTERN.match("renaiss credits 30 deduct").group(1), "30")
        help_message = build_help_message()
        self.assertIn("Renaiss Collector Console", help_message)
        self.assertIn("Renaiss Credits", build_ticket_message("Ada", 3))
        self.assertIn("Campaign Pack", build_draw_board_message("Ada", 3))
        self.assertIn("Slab Card", build_draw_message("Ada", 2, 5, "Genesis Signal #001", 0))
        legacy_credit_label = "".join(chr(codepoint) for codepoint in (0xB9C9, 0xAC78, 0xB9AC))
        legacy_brand_label = "".join(chr(codepoint) for codepoint in (0xC218, 0xB2E4, 0xC8FC, 0xB9C9))
        self.assertNotIn(legacy_credit_label, help_message)
        self.assertNotIn(legacy_brand_label, help_message)

    def test_blank_process_env_falls_back_to_workspace_dotenv(self) -> None:
        key = "RENAISS_TEST_SETTING"
        with patch.dict(DOTENV_VALUES, {key: "workspace-value"}, clear=False):
            with patch.dict(os.environ, {key: ""}, clear=False):
                self.assertEqual(_get_env(key, "default-value"), "workspace-value")
            with patch.dict(os.environ, {key: "process-value"}, clear=False):
                self.assertEqual(_get_env(key, "default-value"), "process-value")

    def test_example_superadmin_id_does_not_enable_whitelist(self) -> None:
        self.assertEqual(_parse_superadmin_ids("123456789"), ())
        self.assertEqual(_parse_superadmin_ids(""), ())
        self.assertEqual(_parse_superadmin_ids("111, 222"), (111, 222))

    def test_offline_demo_transcript_covers_submission_flow(self) -> None:
        transcript = "\n".join(build_demo_transcript())
        source = Path(__file__).resolve().parents[1].joinpath("demo_bot_flow.py").read_text(encoding="utf-8")

        self.assertIn("Renaiss Collector Console", transcript)
        self.assertIn("Renaiss Pack Bot", transcript)
        self.assertIn("Renaiss Credits", transcript)
        self.assertIn("Campaign Pack", transcript)
        self.assertIn("Renaiss Slab Card", transcript)
        self.assertIn("Collection", transcript)
        self.assertIn("display-only", transcript)
        self.assertIn("http://127.0.0.1:3001/", transcript)
        setup_lines = [line for line in transcript.splitlines() if "RENAISS_DASHBOARD_PASSWORD" in line]
        self.assertEqual(len(setup_lines), 1)
        self.assertIn("configure the password locally", setup_lines[0].lower())
        self.assertNotIn("=", setup_lines[0])
        self.assertNotIn("Local demo password:", transcript)
        self.assertNotIn("DEMO_DASHBOARD_PASSWORD", source)
        self.assertNotRegex(source, r"RENAISS_DASHBOARD_PASSWORD\s*=")
        self.assertNotIn("private key", transcript.lower())
        self.assertNotIn("seed phrase", transcript.lower())

    def test_submission_docs_include_no_token_bot_demo_path(self) -> None:
        root = Path(__file__).resolve().parents[1]
        documents = tuple(
            path.read_text(encoding="utf-8")
            for path in (
                root.joinpath("README.md"),
                root.joinpath("docs", "DEMO_RUNBOOK.md"),
                root.joinpath("docs", "SUBMISSION_CHECKLIST.md"),
                root.joinpath("docs", "NEXT_THREAD_HANDOFF.md"),
            )
        )
        combined_docs = "\n".join(documents)

        self.assertIn("demo_bot_flow.py", combined_docs)
        self.assertIn("no-token", combined_docs.lower())
        self.assertIn("offline", combined_docs.lower())
        self.assertIn("RENAISS_DASHBOARD_PASSWORD", combined_docs)
        self.assertIn("never commit", combined_docs.lower())
        for document in documents:
            self.assertNotRegex(document, r"RENAISS_DASHBOARD_PASSWORD\s*=")
            self.assertNotRegex(document, r"(?i)(?:local|default|demo)\s+(?:dashboard\s+)?password\s*:")

    def legacy_test_deduct_pattern_accepts_single_visible_command_only(self) -> None:
        self.assertEqual(DEDUCT_PATTERN.match("Renaiss Credits 30잔 차감").group(1), "30")
        self.assertIsNone(DEDUCT_PATTERN.match("Renaiss 티켓 5장 회수"))
        self.assertIsNone(DEDUCT_PATTERN.match("Renaiss Credits 3잔 삭제"))
        self.assertIsNone(DEDUCT_PATTERN.match("Renaiss Credits 3잔 회수"))

    def legacy_test_grant_pattern_accepts_single_visible_command_only(self) -> None:
        self.assertEqual(GRANT_PATTERN.match("Renaiss Credits 30잔 지급").group(1), "30")
        self.assertIsNone(GRANT_PATTERN.match("Renaiss 티켓 5장 지급"))
        self.assertIsNone(GRANT_PATTERN.match("Renaiss Credits 3장 지급"))
        self.assertIsNone(GRANT_PATTERN.match("Renaiss 티켓 5잔 지급"))

    def legacy_test_help_messages_show_single_grant_and_deduct_commands(self) -> None:
        self.assertEqual(build_grant_usage_message(), "사용 방법: 지급할 사람 메시지에 답장 후 Renaiss Credits 5잔 지급")
        help_message = build_help_message()
        admin_help_message = build_admin_help_message()
        for message in (help_message, admin_help_message):
            self.assertIn("답글 후 Renaiss Credits 1잔 지급", message)
            self.assertIn("답글 후 Renaiss Credits 1잔 차감", message)
            self.assertNotIn("/granttickets", message)
            self.assertNotIn("/deducttickets", message)
            self.assertNotIn("Renaiss 티켓 1장 지급", message)
            self.assertNotIn("Renaiss 티켓 1장 차감", message)
        self.assertNotIn("Renaiss 아이템로그", admin_help_message)
        self.assertIn("아이템 로그는 설정 패널", admin_help_message)
        for expected_admin_command in (
            "Renaiss Credits확률 5",
            "Renaiss 쿨타임 30",
            "Renaiss 최소글자 3",
            "Renaiss 시즌 설정 주간",
            "Renaiss 당첨자취합",
            "Renaiss 지급프로필허용",
            "Renaiss 운영권허용",
        ):
            self.assertIn(expected_admin_command, admin_help_message)

    def test_hidden_slash_commands_remain_registered_for_operator_compatibility(self) -> None:
        source = Path(__file__).resolve().parents[1].joinpath("bot.py").read_text(encoding="utf-8-sig")
        tree = ast.parse(source)
        registered = set()
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if not isinstance(node.func, ast.Name) or node.func.id != "CommandHandler":
                continue
            if not node.args or not isinstance(node.args[0], ast.Constant):
                continue
            registered.add(node.args[0].value)

        self.assertIn("granttickets", registered)
        self.assertIn("deducttickets", registered)

    def test_admin_help_message_has_single_definition(self) -> None:
        source = Path(__file__).resolve().parents[1].joinpath("messages.py").read_text(encoding="utf-8-sig")
        tree = ast.parse(source)
        definitions = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == "build_admin_help_message"
        ]

        self.assertEqual(len(definitions), 1)

    def test_dashboard_surfaces_manual_ticket_deduct_metrics(self) -> None:
        root = Path(__file__).resolve().parents[1]
        kpi_source = root.joinpath("dashboard", "lib", "kpi.ts").read_text(encoding="utf-8")
        overview_source = root.joinpath("dashboard", "components", "OverviewDashboard.tsx").read_text(encoding="utf-8")
        room_source = root.joinpath("dashboard", "components", "RoomDetailDashboard.tsx").read_text(encoding="utf-8")
        season_source = root.joinpath("dashboard", "components", "SeasonReportDashboard.tsx").read_text(encoding="utf-8")

        self.assertIn("manualTicketDeducts: number;", kpi_source)
        self.assertIn("manualTicketDeducts: 0", kpi_source)
        self.assertIn("manualTicketDeducts: toNumber(row.manual_ticket_deducts)", kpi_source)
        self.assertIn("metric_name = 'manual_ticket_deducts'", kpi_source)
        self.assertIn("AS manual_ticket_deducts", kpi_source)
        self.assertIn("manualTicketDeducts", overview_source)
        self.assertIn("Manual Credit Deducts", overview_source)
        for component_source in (room_source, season_source):
            self.assertIn("manualTicketDeducts", component_source)
            self.assertIn("수동 Credits 차감", component_source)

    def test_dashboard_exposes_renaiss_collector_console_and_index_reference(self) -> None:
        root = Path(__file__).resolve().parents[1]
        overview_source = root.joinpath("dashboard", "components", "OverviewDashboard.tsx").read_text(encoding="utf-8")
        page_source = root.joinpath("dashboard", "app", "page.tsx").read_text(encoding="utf-8")
        index_source_path = root.joinpath("dashboard", "lib", "renaiss-index.ts")
        package_source = root.joinpath("dashboard", "package.json").read_text(encoding="utf-8")

        self.assertIn("Renaiss Collector Console", overview_source)
        self.assertIn("Renaiss Index Reference", overview_source)
        self.assertIn("Source: Renaiss OS Index", overview_source)
        self.assertIn("getRenaissIndexReference", page_source)
        self.assertTrue(index_source_path.exists())
        self.assertIn("renaiss-collector-console", package_source)
        self.assertNotIn("suda" + "jumak-kpi-dashboard", package_source)

    def test_dashboard_has_fictional_slab_card_preview(self) -> None:
        root = Path(__file__).resolve().parents[1]
        overview_source = root.joinpath("dashboard", "components", "OverviewDashboard.tsx").read_text(encoding="utf-8")
        style_source = root.joinpath("dashboard", "app", "globals.css").read_text(encoding="utf-8")

        self.assertIn("slabCards", overview_source)
        self.assertIn("Renaiss Slab Card Preview", overview_source)
        self.assertIn("Genesis Signal #001", overview_source)
        self.assertIn("Vault Prism #007", overview_source)
        self.assertIn("Origin Slab #099", overview_source)
        self.assertIn("slabGallery", style_source)
        self.assertIn("aspect-ratio", style_source)

    def test_dashboard_uses_renaiss_demo_data_without_original_db_fallback(self) -> None:
        root = Path(__file__).resolve().parents[1]
        db_source = root.joinpath("dashboard", "lib", "db.ts").read_text(encoding="utf-8")
        kpi_source = root.joinpath("dashboard", "lib", "kpi.ts").read_text(encoding="utf-8")
        demo_source = root.joinpath("dashboard", "lib", "demo-data.ts").read_text(encoding="utf-8")
        auth_source = root.joinpath("dashboard", "lib", "auth.ts").read_text(encoding="utf-8")
        legacy_supabase_key = "SUPABASE" + "_DB_URL"
        legacy_kpi_database_key = "KPI" + "_DATABASE_URL"
        legacy_kpi_dashboard_key = "KPI" + "_DASHBOARD"

        self.assertIn("RENAISS_DATABASE_URL", db_source)
        self.assertIn("shouldUseDemoData", db_source)
        self.assertIn("isPlaceholderDatabaseUrl", db_source)
        self.assertIn('value.startsWith("<")', db_source)
        self.assertNotIn(legacy_supabase_key, db_source)
        self.assertNotIn(legacy_kpi_database_key, db_source)
        self.assertNotIn('path.join(process.cwd(), "..", ".env")', db_source)
        self.assertIn("getDemoOverviewData", kpi_source)
        self.assertIn("getDemoChatOptions", kpi_source)
        self.assertIn("Renaiss Launch Room", demo_source)
        self.assertNotIn(legacy_kpi_dashboard_key, auth_source)

    def test_bot_config_uses_renaiss_env_keys_only(self) -> None:
        root = Path(__file__).resolve().parents[1]
        config_source = root.joinpath("config.py").read_text(encoding="utf-8")
        legacy_supabase_key = "SUPABASE" + "_DB_URL"
        legacy_bot_token_call = 'os.getenv("' + "BOT" + '_TOKEN"'

        self.assertIn("RENAISS_BOT_TOKEN", config_source)
        self.assertIn("RENAISS_DATABASE_URL", config_source)
        self.assertIn("Renaiss Pack Bot", config_source)
        self.assertNotIn(legacy_bot_token_call, config_source)
        self.assertNotIn(legacy_supabase_key, config_source)

    def test_pack_booster_rebrand_removes_legacy_item_terms(self) -> None:
        root = Path(__file__).resolve().parents[1]
        bot_source = root.joinpath("bot.py").read_text(encoding="utf-8-sig")
        messages_source = root.joinpath("messages.py").read_text(encoding="utf-8-sig")
        legacy_item_key = "don" + "dongju"
        legacy_brand_escape = "\\uc218\\ub2e4" + "\\uc8fc\\ub9c9"
        legacy_credit_escape = "\\ub9c9" + "\\uac78\\ub9ac"

        for source in (bot_source, messages_source):
            self.assertNotIn(legacy_item_key, source.lower())
            self.assertNotIn("\\ub3d9\\ub3d9\\uc8fc", source)
            self.assertNotIn(legacy_brand_escape, source)
            self.assertNotIn(legacy_credit_escape, source)

    def test_dashboard_chat_detail_page_awaits_next_params(self) -> None:
        source = (
            Path(__file__)
            .resolve()
            .parents[1]
            .joinpath("dashboard", "app", "chats", "[chatId]", "page.tsx")
            .read_text(encoding="utf-8")
        )

        self.assertIn("params: Promise<{ chatId: string }>", source)
        self.assertIn("const resolvedParams = await params", source)
        self.assertIn("decodeURIComponent(resolvedParams.chatId)", source)

    def test_dashboard_scripts_manage_port_owner_pid(self) -> None:
        root = Path(__file__).resolve().parents[1]
        start_source = root.joinpath("start_dashboard.ps1").read_text(encoding="utf-8-sig")
        stop_source = root.joinpath("stop_dashboard.ps1").read_text(encoding="utf-8-sig")

        self.assertIn("$dashboardPort = 3001", start_source)
        self.assertIn("Renaiss Collector Console", start_source)
        self.assertIn("dashboard_3001.pid", start_source)
        self.assertNotIn("http://127.0.0.1:3000", start_source)
        self.assertIn("$dashboardPort = 3001", stop_source)
        self.assertIn("dashboard_3001.pid", stop_source)
        self.assertIn("Get-NetTCPConnection", start_source)
        self.assertIn("OwningProcess", start_source)
        self.assertIn("Set-Content -Path $pidFile -Value $portPid", start_source)
        self.assertIn("Get-NetTCPConnection", stop_source)
        self.assertIn("OwningProcess", stop_source)
        self.assertIn("Stop-DashboardPortProcess", stop_source)

    def test_dashboard_supports_long_term_analysis_without_monthly_table(self) -> None:
        root = Path(__file__).resolve().parents[1]
        page_source = root.joinpath("dashboard", "app", "page.tsx").read_text(encoding="utf-8")
        overview_source = root.joinpath("dashboard", "components", "OverviewDashboard.tsx").read_text(encoding="utf-8")
        kpi_source = root.joinpath("dashboard", "lib", "kpi.ts").read_text(encoding="utf-8")
        long_term_page = root.joinpath("dashboard", "app", "long-term", "page.tsx")
        long_term_component = root.joinpath("dashboard", "components", "LongTermDashboard.tsx")

        self.assertIn("new Set([1, 7, 14, 30, 60, 90])", page_source)
        self.assertIn('{ value: "60"', overview_source)
        self.assertIn('{ value: "90"', overview_source)
        self.assertIn('href="/long-term"', overview_source)
        self.assertTrue(long_term_page.exists())
        self.assertTrue(long_term_component.exists())
        self.assertIn("getLongTermReport", long_term_page.read_text(encoding="utf-8"))
        self.assertIn("export type LongTermRange", kpi_source)
        self.assertIn("export async function getLongTermReport", kpi_source)
        self.assertIn("date_trunc($3::text", kpi_source)
        self.assertIn("FROM chat_daily_metrics", kpi_source)
        self.assertIn("FROM chat_daily_active_users", kpi_source)
        self.assertNotIn("monthly_metrics", kpi_source)

    def test_choose_prize_for_chat_excludes_zero_weight_and_empty_stock(self) -> None:
        rows = [
            {"prize_tier": 1, "prize_name": "zero", "prize_weight": 0, "prize_stock_remaining": None},
            {"prize_tier": 2, "prize_name": "empty", "prize_weight": 10, "prize_stock_remaining": 0},
            {"prize_tier": 3, "prize_name": "valid", "prize_weight": 5, "prize_stock_remaining": 2},
        ]
        with patch("bot.random.choices", return_value=[(3, "valid")]) as mock_choices:
            result = choose_prize_for_chat(rows)

        self.assertEqual(result, (3, "valid"))
        self.assertEqual(mock_choices.call_args.args[0], [(3, "valid")])
        self.assertEqual(mock_choices.call_args.kwargs["weights"], [5])

    def test_choose_prize_for_chat_returns_none_when_no_valid_prize(self) -> None:
        rows = [
            {"prize_tier": 1, "prize_name": "zero", "prize_weight": 0, "prize_stock_remaining": None},
            {"prize_tier": 2, "prize_name": "empty", "prize_weight": 10, "prize_stock_remaining": 0},
        ]
        self.assertIsNone(choose_prize_for_chat(rows))

    def test_parse_percentage_text_supports_decimal(self) -> None:
        self.assertEqual(parse_percentage_text("0.5"), 5)
        self.assertEqual(parse_percentage_text("1"), 10)
        self.assertEqual(parse_percentage_text("12.3"), 123)

    def test_format_percentage_value_formats_scaled_units(self) -> None:
        self.assertEqual(format_percentage_value(5), "0.5%")
        self.assertEqual(format_percentage_value(10), "1.0%")
        self.assertEqual(format_percentage_value(123), "12.3%")

    def test_parse_season_pack_booster_grant_command_supports_bonus_and_username(self) -> None:
        self.assertEqual(
            parse_season_pack_booster_grant_command("Renaiss 시즌Pack Booster지급 3 @Naroo"),
            ("@Naroo", 3, None),
        )
        self.assertIsNone(parse_season_pack_booster_grant_command("Renaiss 시즌Pack Booster지급 3 12시간 @Naroo"))

    def test_pack_booster_parsers_accept_english_and_keep_legacy_duration_aliases(self) -> None:
        self.assertEqual(bot.parse_duration_text("12 hours"), 720)
        self.assertEqual(bot.parse_duration_text("12시간"), 720)
        self.assertEqual(
            bot.parse_pack_booster_grant_command("renaiss pack booster grant 3 12 hours @Naroo"),
            ("@Naroo", 3, 720),
        )
        self.assertEqual(
            bot.parse_season_pack_booster_grant_command("renaiss campaign pack booster grant 3 @Naroo"),
            ("@Naroo", 3, None),
        )

    def test_item_display_name_maps_season_pack_booster(self) -> None:
        self.assertEqual(item_display_name("pack_booster"), "Pack Booster")
        self.assertEqual(item_display_name("season_pack_booster"), "Season Pack Booster")

    def test_expand_partial_percentages_fills_remaining_from_tail(self) -> None:
        self.assertEqual(expand_partial_percentages(self.rows, [10, 30, 50]), [10, 30, 50, 303, 607])

    def test_expand_partial_percentages_rejects_total_over_100(self) -> None:
        self.assertIsNone(expand_partial_percentages(self.rows, [600, 500]))

    def test_rebalance_percentages_keeps_previous_tiers_fixed(self) -> None:
        self.assertEqual(rebalance_percentages(self.rows, 4, 200), [10, 40, 100, 200, 650])

    def test_rebalance_percentages_rejects_invalid_target(self) -> None:
        self.assertIsNone(rebalance_percentages(self.rows, 9, 100))
        self.assertIsNone(rebalance_percentages(self.rows, 3, 1001))

    def test_season_start_key_weekly_uses_monday(self) -> None:
        target = datetime(2026, 4, 2, 15, 0, 0)
        self.assertEqual(season_start_key(target, 7), "2026-03-30")

    def test_previous_season_key_weekly_uses_previous_monday(self) -> None:
        target = datetime(2026, 4, 2, 15, 0, 0)
        self.assertEqual(previous_season_key(target, 7), "2026-03-23")

    def test_season_start_key_monthly_uses_first_day(self) -> None:
        target = datetime(2026, 4, 18, 15, 0, 0)
        self.assertEqual(season_start_key(target, 30), "2026-04-01")

    def test_previous_season_key_monthly_uses_previous_month_first_day(self) -> None:
        target = datetime(2026, 4, 18, 15, 0, 0)
        self.assertEqual(previous_season_key(target, 30), "2026-03-01")

    def test_season_start_key_custom_uses_anchor_cycle(self) -> None:
        target = datetime(2026, 4, 20, 15, 0, 0)
        anchor = datetime(2026, 4, 5, 0, 0, 0)
        self.assertEqual(season_start_key(target, 14, "custom", anchor), "2026-04-19")

    def test_previous_season_key_custom_uses_previous_cycle(self) -> None:
        target = datetime(2026, 4, 20, 15, 0, 0)
        anchor = datetime(2026, 4, 5, 0, 0, 0)
        self.assertEqual(previous_season_key(target, 14, "custom", anchor), "2026-04-05")

    def test_parse_custom_season_range_supports_korean_date_format(self) -> None:
        now = datetime(2026, 4, 9, 12, 0, 0, tzinfo=timezone.utc)
        anchor, length = parse_custom_season_range("4월10일~4월24일", timezone.utc, now)
        self.assertEqual(anchor.strftime("%Y-%m-%d"), "2026-04-10")
        self.assertEqual(length, 15)

    def legacy_test_build_winners_message_formats_rows(self) -> None:
        rows = [
            ("2026-04-03 00:10", "Naroo", 1, "Chicken"),
            ("2026-04-03 00:11", "YJ", 3, "Snack"),
        ]
        message = build_winners_message("Chat", rows)
        self.assertIn("Chat", message)
        self.assertIn("Naroo", message)
        self.assertIn("1등 Chicken", message)
        self.assertIn("3등 Snack", message)

    def legacy_test_build_winners_message_handles_empty_rows(self) -> None:
        message = build_winners_message("Chat", [])
        self.assertIn("당첨 기록이 없어요", message)

    def legacy_test_build_rank_message_uses_custom_title(self) -> None:
        message = build_rank_message([(1, "Naroo", 12)], "전체 누적 랭킹")
        self.assertIn("전체 누적 랭킹", message)
        self.assertIn("1위 Naroo - 메시지 12개", message)


    def test_renaiss_winners_and_rank_messages_use_collector_copy(self) -> None:
        rows = [
            ("2026-04-03 00:10", "Naroo", 1, "Origin Slab #099"),
            ("2026-04-03 00:11", "YJ", 3, "Collector Flame #014"),
        ]
        message = build_winners_message("Chat", rows)
        self.assertIn("Recent Card Drops", message)
        self.assertIn("Naroo", message)
        self.assertIn("Black Label", message)
        self.assertIn("Collector Flame #014", message)

        empty_message = build_winners_message("Chat", [])
        self.assertIn("has no card drops yet", empty_message)

        rank_message = build_rank_message([(1, "Naroo", 12)], "All-time Collector Ranking")
        self.assertIn("All-time Collector Ranking", rank_message)
        self.assertIn("1. Naroo - 12 activity points", rank_message)


class CollectionMessageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.rows = [
            {
                "prize_tier": 4,
                "prize_name": "Vault Prism #007",
                "quantity": 3,
                "latest_acquired_at": "2026-07-11T03:00:00+09:00",
            },
            {
                "prize_tier": 5,
                "prize_name": "Genesis Signal #001",
                "quantity": 5,
                "latest_acquired_at": "2026-07-11T02:00:00+09:00",
            },
        ]

    def test_collection_summary_groups_card_types_and_rarity_quantities(self) -> None:
        message = build_collection_summary_message("Ada", self.rows, catalog_size=5)

        self.assertIn("Collected types: 2/5", message)
        self.assertIn("Total Slab Cards: 8", message)
        self.assertIn("Rare: 3", message)
        self.assertIn("Common: 5", message)
        self.assertIn("Vault Prism #007 x3", message)

    def test_collection_summary_has_an_english_empty_state(self) -> None:
        self.assertIn(
            "has no Slab Cards yet",
            build_collection_summary_message("Ada", [], catalog_size=5),
        )

    def test_collection_media_caption_includes_grouped_card_details(self) -> None:
        caption = build_collection_media_caption(self.rows[0])

        self.assertIn("Vault Prism #007", caption)
        self.assertIn("Rare / RENAISS GRADE 8.8", caption)
        self.assertIn("Owned: 3", caption)
        self.assertIn("Latest: 2026-07-11T03:00:00+09:00", caption)

    def test_collection_media_caption_limits_an_extremely_long_card_name(self) -> None:
        row = {
            **self.rows[0],
            "prize_name": "Vault Prism " + ("X" * 2_000),
        }

        caption = build_collection_media_caption(row)

        self.assertLessEqual(len(caption), 1_024)
        self.assertEqual(caption.splitlines()[1], "Rare / RENAISS GRADE 8.8")
        self.assertIn("Rare / RENAISS GRADE 8.8", caption)
        self.assertIn("Owned: 3", caption)
        self.assertIn("Latest: 2026-07-11T03:00:00+09:00", caption)


class CollectionGalleryTests(unittest.IsolatedAsyncioTestCase):
    image_path = Path(__file__).resolve().parents[1] / "assets" / "cards" / "genesis_signal_001_v2.png"

    @staticmethod
    def rows(count: int) -> list[dict]:
        return [
            {
                "prize_tier": ((index - 1) % 5) + 1,
                "prize_name": f"Slab Card #{index:03d}",
                "quantity": index,
                "latest_acquired_at": "2026-07-11T03:00:00+09:00",
            }
            for index in range(1, count + 1)
        ]

    def gallery_helper(self, name: str):
        self.assertTrue(hasattr(bot, name), f"bot.{name} must exist")
        return getattr(bot, name)

    def test_chunk_collection_rows_splits_twelve_rows_into_ten_and_two(self) -> None:
        chunks = self.gallery_helper("chunk_collection_rows")([{"prize_tier": index} for index in range(1, 13)])

        self.assertEqual([len(chunk) for chunk in chunks], [10, 2])

    def test_chunk_collection_rows_preserves_a_one_item_remainder(self) -> None:
        chunks = self.gallery_helper("chunk_collection_rows")([{"prize_tier": index} for index in range(1, 12)])

        self.assertEqual([len(chunk) for chunk in chunks], [10, 1])

    async def test_gallery_sends_one_valid_image_as_a_single_photo(self) -> None:
        self.assertTrue(self.image_path.is_file())
        context = SimpleNamespace(bot=SimpleNamespace(send_media_group=AsyncMock()))
        message = SimpleNamespace(chat=SimpleNamespace(id=-100123), message_id=77)
        row = self.rows(1)[0]

        with patch("bot.card_asset_path", return_value=self.image_path):
            with patch("bot.reply_photo_with_cleanup", new_callable=AsyncMock) as reply_photo:
                await self.gallery_helper("send_collection_gallery")(context, message, [row])

        reply_photo.assert_awaited_once_with(
            context,
            message,
            self.image_path,
            build_collection_media_caption(row),
            delay_seconds=600,
        )
        context.bot.send_media_group.assert_not_awaited()

    async def test_gallery_sends_two_valid_images_as_an_album_and_schedules_cleanup(self) -> None:
        self.assertTrue(self.image_path.is_file())
        context = SimpleNamespace(
            bot=SimpleNamespace(
                send_media_group=AsyncMock(
                    return_value=[SimpleNamespace(message_id=201), SimpleNamespace(message_id=202)]
                )
            )
        )
        message = SimpleNamespace(chat=SimpleNamespace(id=-100123), message_id=77)

        with patch("bot.card_asset_path", return_value=self.image_path):
            with patch("bot.schedule_message_deletion") as schedule_delete:
                await self.gallery_helper("send_collection_gallery")(context, message, self.rows(2))

        context.bot.send_media_group.assert_awaited_once()
        sent_media = context.bot.send_media_group.await_args.kwargs["media"]
        self.assertEqual(len(sent_media), 2)
        self.assertEqual(sent_media[0].caption, build_collection_media_caption(self.rows(2)[0]))
        schedule_delete.assert_has_calls(
            [
                call(context, -100123, 201, delay_seconds=600),
                call(context, -100123, 202, delay_seconds=600),
            ]
        )

    async def test_gallery_sends_a_one_item_remainder_as_a_single_photo(self) -> None:
        self.assertTrue(self.image_path.is_file())
        rows = self.rows(11)
        context = SimpleNamespace(
            bot=SimpleNamespace(
                send_media_group=AsyncMock(
                    return_value=[SimpleNamespace(message_id=index) for index in range(1, 11)]
                )
            )
        )
        message = SimpleNamespace(chat=SimpleNamespace(id=-100123), message_id=77)

        with patch("bot.card_asset_path", return_value=self.image_path):
            with patch("bot.reply_photo_with_cleanup", new_callable=AsyncMock) as reply_photo:
                with patch("bot.schedule_message_deletion"):
                    await self.gallery_helper("send_collection_gallery")(context, message, rows)

        context.bot.send_media_group.assert_awaited_once()
        reply_photo.assert_awaited_once_with(
            context,
            message,
            self.image_path,
            build_collection_media_caption(rows[-1]),
            delay_seconds=600,
        )

    async def test_gallery_skips_missing_images_without_raising(self) -> None:
        context = SimpleNamespace(bot=SimpleNamespace(send_media_group=AsyncMock()))
        message = SimpleNamespace(chat=SimpleNamespace(id=-100123), message_id=77)

        with patch("bot.card_asset_path", return_value=None):
            with patch("bot.reply_photo_with_cleanup", new_callable=AsyncMock) as reply_photo:
                await self.gallery_helper("send_collection_gallery")(context, message, self.rows(2))

        reply_photo.assert_not_awaited()
        context.bot.send_media_group.assert_not_awaited()


class AccessLogicTests(unittest.IsolatedAsyncioTestCase):
    def settings_context(self, *, superadmin_ids: tuple[int, ...] = (999,)) -> SimpleNamespace:
        return SimpleNamespace(
            application=SimpleNamespace(
                bot_data={
                    "settings": SimpleNamespace(
                        superadmin_ids=superadmin_ids,
                        admin_cache_seconds=30,
                    ),
                    "tz": timezone.utc,
                    "runtime_state": {
                        "admin_cache": {},
                        "chat_whitelist_cache": {},
                        "operator_delegate_cache": {(123, 456): False},
                        "manager_whitelist_cache": {(123, 456): False},
                    },
                }
            )
        )

    async def test_telegram_admin_can_access_settings_without_manager_allowlist(self) -> None:
        context = self.settings_context()

        with patch("bot.is_admin_user", new=AsyncMock(return_value=True)) as is_admin:
            allowed = await has_chat_settings_access(context, 123, 456)

        self.assertTrue(allowed)
        is_admin.assert_awaited_once_with(context, 123, 456)

    async def test_telegram_admin_can_access_dm_settings_without_manager_allowlist(self) -> None:
        context = self.settings_context()

        with patch("bot.is_admin_user", new=AsyncMock(return_value=True)) as is_admin:
            allowed = await bot.has_dm_settings_access(context, 123, 456)

        self.assertTrue(allowed)
        is_admin.assert_awaited_once_with(context, 123, 456)

    async def test_group_admin_can_self_register_current_community(self) -> None:
        db = SimpleNamespace(
            upsert_chat=Mock(),
            set_chat_whitelist_enabled=Mock(),
        )
        message = SimpleNamespace(reply_text=AsyncMock())
        update = SimpleNamespace(
            effective_message=message,
            effective_chat=SimpleNamespace(id=123, type="supergroup", title="Renaiss Test"),
            effective_user=SimpleNamespace(id=456),
        )
        context = self.settings_context()

        with patch("bot.get_db", return_value=db), \
                patch("bot.is_admin_user", new=AsyncMock(return_value=True)) as is_admin:
            await bot.allowchat_command(update, context)

        is_admin.assert_awaited_once_with(context, 123, 456)
        db.upsert_chat.assert_called_once_with(123, "Renaiss Test")
        db.set_chat_whitelist_enabled.assert_called_once_with(123, True)
        self.assertIn("added to the Renaiss allowlist", message.reply_text.await_args.args[0])

    async def test_non_admin_cannot_self_register_current_community(self) -> None:
        db = SimpleNamespace(
            upsert_chat=Mock(),
            set_chat_whitelist_enabled=Mock(),
        )
        message = SimpleNamespace(reply_text=AsyncMock())
        update = SimpleNamespace(
            effective_message=message,
            effective_chat=SimpleNamespace(id=123, type="supergroup", title="Renaiss Test"),
            effective_user=SimpleNamespace(id=456),
        )
        context = self.settings_context()

        with patch("bot.get_db", return_value=db), \
                patch("bot.is_admin_user", new=AsyncMock(return_value=False)):
            await bot.allowchat_command(update, context)

        db.set_chat_whitelist_enabled.assert_not_called()
        self.assertIn("Only community admins", message.reply_text.await_args.args[0])

    async def test_group_admin_gets_dm_settings_handoff_without_manager_allowlist(self) -> None:
        db = SimpleNamespace(upsert_chat=Mock())
        message = SimpleNamespace()
        update = SimpleNamespace(
            effective_message=message,
            effective_chat=SimpleNamespace(id=123, type="supergroup", title="Renaiss Test"),
            effective_user=SimpleNamespace(id=456),
        )
        context = self.settings_context()

        with patch("bot.get_db", return_value=db), \
                patch("bot.ensure_chat_allowed", new=AsyncMock(return_value=True)), \
                patch("bot.allow_command_action", return_value=True), \
                patch("bot.ensure_admin", new=AsyncMock(return_value=True)), \
                patch("bot.ensure_config_manager", new=AsyncMock(side_effect=AssertionError("manager allowlist should not be required"))) as manager_check, \
                patch("bot.reply_text_with_cleanup", new=AsyncMock()) as reply:
            await bot.settings_command(update, context)

        manager_check.assert_not_awaited()
        db.upsert_chat.assert_called_once_with(123, "Renaiss Test")
        self.assertIn("private chat (DM)", reply.await_args.args[2])

    async def test_group_admin_can_open_operator_help_without_manager_allowlist(self) -> None:
        message = SimpleNamespace()
        update = SimpleNamespace(
            effective_message=message,
            effective_chat=SimpleNamespace(id=123, type="supergroup"),
            effective_user=SimpleNamespace(id=456),
        )
        context = self.settings_context()

        with patch("bot.get_db", return_value=SimpleNamespace()), \
                patch("bot.ensure_chat_allowed", new=AsyncMock(return_value=True)), \
                patch("bot.ensure_admin", new=AsyncMock(return_value=True)), \
                patch("bot.ensure_config_manager", new=AsyncMock(side_effect=AssertionError("manager allowlist should not be required"))) as manager_check, \
                patch("bot.reply_text_with_cleanup", new=AsyncMock()) as reply:
            await bot.admin_help_command(update, context)

        manager_check.assert_not_awaited()
        self.assertIn("Operator", reply.await_args.args[2])

    async def test_dm_settings_picker_includes_telegram_admin_community(self) -> None:
        db = SimpleNamespace(get_active_chats=Mock(return_value=[(123, "Renaiss Test")]))
        message = SimpleNamespace()
        update = SimpleNamespace(
            effective_message=message,
            effective_chat=SimpleNamespace(id=456, type="private"),
            effective_user=SimpleNamespace(id=456),
        )
        context = self.settings_context()

        with patch("bot.get_db", return_value=db), \
                patch("bot.ensure_chat_allowed", new=AsyncMock(return_value=True)), \
                patch("bot.allow_command_action", return_value=True), \
                patch("bot.is_admin_user", new=AsyncMock(return_value=True)) as is_admin, \
                patch("bot.reply_text_with_cleanup", new=AsyncMock()) as reply:
            await bot.settings_command(update, context)

        is_admin.assert_awaited_once_with(context, 123, 456)
        self.assertIn("Choose a community to manage", reply.await_args.args[2])
        keyboard = reply.await_args.kwargs["reply_markup"]
        self.assertEqual(keyboard.inline_keyboard[0][0].text, "Renaiss Test")

    async def test_disabled_whitelist_allows_group_menu_trigger(self) -> None:
        update = SimpleNamespace(
            effective_message=SimpleNamespace(text="renaiss"),
            effective_chat=SimpleNamespace(id=-100123, type="supergroup"),
            effective_user=SimpleNamespace(id=456),
        )
        context = SimpleNamespace(
            application=SimpleNamespace(
                bot_data={"settings": SimpleNamespace(superadmin_ids=())}
            )
        )

        with patch("bot.is_new_message_update", return_value=True):
            with patch("bot.send_menu_message", new_callable=AsyncMock) as send_menu:
                handled = await handle_korean_trigger(update, context)

        self.assertTrue(handled)
        send_menu.assert_awaited_once_with(update, context)

    async def test_collection_trigger_uses_card_history_not_booster_inventory(self) -> None:
        update = SimpleNamespace(
            effective_message=SimpleNamespace(text="renaiss collection"),
            effective_chat=SimpleNamespace(id=-100123, type="supergroup"),
            effective_user=SimpleNamespace(id=456),
        )
        context = SimpleNamespace(
            application=SimpleNamespace(
                bot_data={"settings": SimpleNamespace(superadmin_ids=())}
            )
        )

        with patch("bot.is_new_message_update", return_value=True):
            with patch("bot.history_command", new_callable=AsyncMock) as history:
                with patch("bot.inventory_command", new_callable=AsyncMock) as inventory:
                    handled = await handle_korean_trigger(update, context)

        self.assertTrue(handled)
        history.assert_awaited_once_with(update, context)
        inventory.assert_not_awaited()

    async def test_drops_triggers_route_to_community_winners_by_period(self) -> None:
        context = SimpleNamespace(
            application=SimpleNamespace(
                bot_data={"settings": SimpleNamespace(superadmin_ids=())}
            )
        )
        expected_periods = {
            "renaiss drops": None,
            "renaiss drops all": "all",
            "renaiss drops campaign": "campaign",
            "renaiss drops weekly": "weekly",
            "renaiss drops monthly": "monthly",
        }

        for text, period in expected_periods.items():
            with self.subTest(text=text):
                update = SimpleNamespace(
                    effective_message=SimpleNamespace(text=text),
                    effective_chat=SimpleNamespace(id=-100123, type="supergroup"),
                    effective_user=SimpleNamespace(id=456),
                )
                with patch("bot.is_new_message_update", return_value=True):
                    with patch("bot.history_command", new_callable=AsyncMock) as history:
                        with patch("bot.winners_command", new_callable=AsyncMock) as winners:
                            handled = await handle_korean_trigger(update, context)

                self.assertTrue(handled)
                winners.assert_awaited_once_with(update, context, period_override=period)
                history.assert_not_awaited()

    async def test_operator_delegate_access_does_not_query_telegram_admin_status(self) -> None:
        fake_bot = FakeBot()
        context = SimpleNamespace(
            bot=fake_bot,
            application=SimpleNamespace(
                bot_data={
                    "settings": SimpleNamespace(superadmin_ids=(), admin_cache_seconds=30),
                    "tz": timezone.utc,
                    "runtime_state": {
                        "admin_cache": {},
                        "operator_delegate_cache": {(123, 456): True},
                        "manager_whitelist_cache": {},
                    },
                }
            ),
        )

        self.assertTrue(await has_chat_settings_access(context, 123, 456))
        self.assertFalse(fake_bot.get_chat_member_called)


class CardRevealMediaTests(unittest.IsolatedAsyncioTestCase):
    async def test_pack_reveal_photo_uses_telegram_spoiler(self) -> None:
        image_path = Path(__file__).resolve().parents[1] / "assets" / "cards" / "genesis_signal_001.png"
        message = SimpleNamespace(
            chat=SimpleNamespace(id=-100123),
            reply_photo=AsyncMock(return_value=SimpleNamespace(message_id=77)),
        )

        with patch("bot.schedule_message_deletion") as schedule_delete:
            await reply_photo_with_cleanup(
                SimpleNamespace(),
                message,
                image_path,
                "sealed reveal",
                has_spoiler=True,
            )

        self.assertTrue(message.reply_photo.await_args.kwargs["has_spoiler"])
        schedule_delete.assert_called_once()


class TicketGrantCommandTests(unittest.IsolatedAsyncioTestCase):
    def build_context(self, db: FakeTicketDb):
        return SimpleNamespace(
            args=[],
            application=SimpleNamespace(
                bot_data={
                    "db": db,
                    "settings": SimpleNamespace(
                        superadmin_ids=(999,),
                        command_cooldown_seconds=0,
                        admin_cache_seconds=30,
                    ),
                    "tz": timezone.utc,
                    "runtime_state": {
                        "command_cooldowns": {},
                        "metric_buffer": {"global": {}, "chat": {}},
                        "daily_metric_buffer": {"metrics": {}, "active_users": {}},
                        "metrics": {},
                        "chat_whitelist_cache": {123: True},
                    },
                }
            ),
        )

    async def test_granttickets_command_requires_reply_target(self) -> None:
        db = FakeTicketDb({"status": "ok", "remaining_tickets": 4})
        admin = SimpleNamespace(id=999, username="admin", full_name="Admin")
        chat = SimpleNamespace(id=123, type="supergroup")
        message = FakeMessage(reply_to_message=None)
        update = SimpleNamespace(
            update_id=99,
            effective_chat=chat,
            effective_user=admin,
            effective_message=message,
        )

        await granttickets_command(update, self.build_context(db), amount_override=3)

        self.assertEqual(db.grant_calls, [])
        self.assertEqual(message.replies, ["Reply to the collector who should receive Credits."])


class TicketDeductCommandTests(unittest.IsolatedAsyncioTestCase):
    def build_context(self, db: FakeTicketDb):
        return SimpleNamespace(
            args=[],
            application=SimpleNamespace(
                bot_data={
                    "db": db,
                    "settings": SimpleNamespace(
                        superadmin_ids=(999,),
                        command_cooldown_seconds=0,
                        admin_cache_seconds=30,
                    ),
                    "tz": timezone.utc,
                    "runtime_state": {
                        "command_cooldowns": {},
                        "metric_buffer": {"global": {}, "chat": {}},
                        "daily_metric_buffer": {"metrics": {}, "active_users": {}},
                        "metrics": {},
                        "chat_whitelist_cache": {123: True},
                    },
                }
            ),
        )

    async def test_deducttickets_command_requires_reply_target(self) -> None:
        db = FakeTicketDb({"status": "ok", "remaining_tickets": 4})
        admin = SimpleNamespace(id=999, username="admin", full_name="Admin")
        chat = SimpleNamespace(id=123, type="supergroup")
        message = FakeMessage(reply_to_message=None)
        update = SimpleNamespace(
            update_id=99,
            effective_chat=chat,
            effective_user=admin,
            effective_message=message,
        )

        await deducttickets_command(update, self.build_context(db), amount_override=3)

        self.assertEqual(db.deduct_calls, [])
        self.assertEqual(message.replies, ["Reply to the collector whose Credits should be deducted."])

    async def legacy_test_deducttickets_command_reports_insufficient_balance(self) -> None:
        db = FakeTicketDb({"status": "insufficient", "current_tickets": 2})
        admin = SimpleNamespace(id=999, username="admin", full_name="Admin")
        target = SimpleNamespace(id=456, username="naroo", full_name="Naroo")
        chat = SimpleNamespace(id=123, type="supergroup")
        message = FakeMessage(reply_to_message=FakeReplyMessage(target))
        update = SimpleNamespace(
            update_id=99,
            effective_chat=chat,
            effective_user=admin,
            effective_message=message,
        )

        await deducttickets_command(update, self.build_context(db), amount_override=3)

        self.assertEqual(message.replies, ["Naroo님의 Credits가 부족해요. 현재 2잔이라 3잔 차감할 수 없어요."])
        self.assertEqual(db.deduct_calls[0]["chat_id"], 123)
        self.assertEqual(db.deduct_calls[0]["user_id"], 456)
        self.assertEqual(db.deduct_calls[0]["count"], 3)

    async def legacy_test_deducttickets_command_replies_with_remaining_balance(self) -> None:
        db = FakeTicketDb({"status": "ok", "remaining_tickets": 4})
        admin = SimpleNamespace(id=999, username="admin", full_name="Admin")
        target = SimpleNamespace(id=456, username="naroo", full_name="Naroo")
        chat = SimpleNamespace(id=123, type="supergroup")
        message = FakeMessage(reply_to_message=FakeReplyMessage(target))
        update = SimpleNamespace(
            update_id=99,
            effective_chat=chat,
            effective_user=admin,
            effective_message=message,
        )

        await deducttickets_command(update, self.build_context(db), amount_override=3)

        self.assertEqual(message.replies, ["Admin가 Naroo님에게서 Credits 3잔을 차감했어요. 현재 4잔입니다."])
        self.assertEqual(db.deduct_calls[0]["note"], "manual_deduct")
        self.assertEqual(db.deduct_calls[0]["idempotency_source"], "ticket_deduct_command")

class PublicSurfaceLocalizationTests(unittest.TestCase):
    hangul_pattern = re.compile(r"[\uac00-\ud7a3]")

    def assert_no_hangul(self, value) -> None:
        if isinstance(value, str):
            self.assertIsNone(self.hangul_pattern.search(value), value)
            return
        if isinstance(value, dict):
            for item in value.values():
                self.assert_no_hangul(item)
            return
        if isinstance(value, (list, tuple, set)):
            for item in value:
                self.assert_no_hangul(item)
            return
        if hasattr(value, "inline_keyboard"):
            self.assert_no_hangul(value.inline_keyboard)
            return
        if hasattr(value, "text"):
            self.assert_no_hangul(value.text)

    def test_public_keyboards_and_representative_messages_are_english_only(self) -> None:
        expires_at = datetime(2026, 7, 12, 12, 0, tzinfo=timezone.utc)
        context = SimpleNamespace(application=SimpleNamespace(bot_data={}))
        pack_booster = bot.build_item_view(123, bot.PACK_BOOSTER_ITEM_NAME, expires_at, context, bonus_chance=15, item_id=1)
        season_booster = bot.build_item_view(123, bot.SEASON_PACK_BOOSTER_ITEM_NAME, expires_at, context, bonus_chance=20, item_id=2)
        item_rows = [pack_booster, season_booster]

        public_keyboards = [
            bot.build_menu_keyboard(123, 456, is_admin=True),
            bot.build_menu_rank_keyboard(123, 456, is_admin=True),
            bot.build_public_winners_keyboard(123, 456, page=2, has_next=True, period="all", is_admin=True),
            bot.build_draw_keyboard(123, 456),
            bot.build_inventory_keyboard(123, 456, item_rows, is_admin=True),
        ]
        public_messages = [
            build_help_message(),
            build_ticket_message("Ada", 10),
            build_draw_board_message("Ada", 10),
            build_rank_message([(1, "Ada", 10)]),
            build_collection_summary_message("Ada", [{"prize_tier": 1, "prize_name": "Origin Slab #099", "quantity": 1}], 5),
            build_winners_message("Renaiss Community", [("2026-07-11 12:00", "Ada", 1, "Origin Slab #099")]),
            bot.build_winners_page_message("Renaiss Community", [("2026-07-11 12:00", "Ada", 1, "Origin Slab #099")], 1, "all"),
            bot.build_inventory_message("Ada", 10, item_rows),
            bot.build_item_detail_message("Ada", pack_booster),
        ]

        self.assert_no_hangul(public_keyboards)
        self.assert_no_hangul(public_messages)
        self.assertEqual(public_keyboards[2].inline_keyboard[-2][0].callback_data, "menu:home:123:456")
        self.assertEqual(public_keyboards[3].inline_keyboard[0][0].callback_data, "draw:123:456:0")
        self.assertEqual(public_keyboards[4].inline_keyboard[-2][0].callback_data, "menu:home:123:456")


class OperatorSurfaceLocalizationTests(unittest.TestCase):
    hangul_pattern = re.compile(r"[\uac00-\ud7a3]")

    def assert_no_hangul(self, value) -> None:
        if isinstance(value, str):
            self.assertIsNone(self.hangul_pattern.search(value), value)
            return
        if isinstance(value, dict):
            for item in value.values():
                self.assert_no_hangul(item)
            return
        if isinstance(value, (list, tuple, set)):
            for item in value:
                self.assert_no_hangul(item)
            return
        if hasattr(value, "inline_keyboard"):
            self.assert_no_hangul(value.inline_keyboard)
            return
        if hasattr(value, "text"):
            self.assert_no_hangul(value.text)

    def setUp(self) -> None:
        self.rows = [
            {
                "prize_tier": 1,
                "prize_name": "Origin Slab #099",
                "prize_weight": 250,
                "prize_stock_total": 10,
                "prize_stock_remaining": 8,
                "duplicate_win_blocked": True,
            },
            {
                "prize_tier": 2,
                "prize_name": "Archive Key #021",
                "prize_weight": 750,
                "prize_stock_total": None,
                "prize_stock_remaining": None,
                "duplicate_win_blocked": False,
            },
        ]
        self.item_rows = [
            {
                "id": 7,
                "user_id": 456,
                "display_name": "Ada",
                "item_name": bot.PACK_BOOSTER_ITEM_NAME,
                "bonus_chance": 15,
                "expires_at": "2026-07-12T12:00:00+00:00",
            }
        ]

    def test_operator_keyboards_and_messages_are_recursively_hangul_free(self) -> None:
        option = {
            "offset": 0,
            "title": "Current Campaign",
            "period_label": "7/7 00:00 ~ 7/13 23:59",
        }
        surfaces = [
            bot.build_settings_keyboard(123),
            bot.build_admin_chat_picker_keyboard([(123, "Renaiss Community")]),
            bot.build_admin_chat_picker_message([]),
            bot.build_admin_chat_picker_message([(123, "Renaiss Community")]),
            bot.build_panel_rank_keyboard(123),
            bot.build_prize_selection_keyboard(123, self.rows),
            bot.build_prize_edit_keyboard(123, 1),
            bot.build_prize_stock_reset_confirm_message("Renaiss Community", self.rows[0], self.rows),
            bot.build_prize_stock_reset_confirm_keyboard(123, 1),
            bot.build_prize_picker_message(self.rows),
            bot.build_prize_edit_message("Renaiss Community", self.rows[0], self.rows),
            bot.build_item_holders_message("Renaiss Community", self.item_rows),
            bot.build_item_holders_keyboard(123, self.item_rows),
            bot.build_item_holder_detail_message("Renaiss Community", "Ada", self.item_rows),
            bot.build_item_holder_detail_keyboard(123, 456, self.item_rows),
            bot.build_item_revoke_confirm_message("Renaiss Community", "Ada", self.item_rows[0]),
            bot.build_item_revoke_confirm_keyboard(123, 456, 7),
            bot.build_item_events_message("Renaiss Community", [{
                "created_at": "2026-07-11T12:00:00+00:00",
                "action": "grant",
                "target_display_name": "Ada",
                "item_name": bot.PACK_BOOSTER_ITEM_NAME,
                "bonus_chance": 15,
                "actor_display_name": "Operator",
            }], 1),
            bot.build_item_events_keyboard(123, 2, True),
            bot.build_winner_collection_picker_message("Renaiss Community", [option]),
            bot.build_winner_collection_picker_keyboard(123, [option]),
            bot.build_winner_collection_message("Renaiss Community", [], 1, option),
            bot.build_winner_collection_keyboard(123, 2, True, 0),
            build_admin_help_message(),
            build_admin_settings_message("Renaiss Community", self.rows, 5, 10, "7 days", 30, 3, "Weekly", "2026-07-07", "2026-07-14"),
            bot.format_prize_stock(None, None),
            bot.format_duplicate_win_blocked(True),
            bot.season_mode_label("custom", 14),
            bot.format_duration_text(90),
            build_setticketchance_success_message("Renaiss Community", 5),
            build_setpercent_success_message("Renaiss Community", [(1, 250), (2, 750)]),
        ]
        self.assert_no_hangul(surfaces)

    def test_chance_success_labels_include_community_and_explicit_drop_terms(self) -> None:
        credit_label = build_setticketchance_success_message("North Hub", 7)
        plural_card_label = build_setpercent_success_message("North Hub", [(1, 500), (2, 500)])
        tier_card_label = bot.build_setweight_success_message("North Hub", 2, 375)

        self.assertIn("North Hub", credit_label)
        self.assertIn("Credit Drop Chance", credit_label)
        self.assertIn("North Hub", plural_card_label)
        self.assertIn("Card Drop Chances", plural_card_label)
        self.assertIn("North Hub", tier_card_label)
        self.assertIn("Tier 2 Card Drop Chance", tier_card_label)

    def test_remaining_hangul_is_limited_to_hidden_compatibility_parsers(self) -> None:
        source_path = Path(__file__).resolve().parents[1] / "bot.py"
        allowed_fragments = (
            "_PATTERN = re.compile",
            "Pack Booster확률",
            "Pack Booster기간",
            "Pack Booster지급",
            "시즌Pack Booster지급",
            "minutes?|hours?|days?",
            "match = re.fullmatch",
            "if unit in ",
            "parse_item_grant_command(text,",
            '"전체": "all"',
            '"시즌": "season"',
            '"주간": "weekly"',
            '"월간": "monthly"',
            'text in {"취소"',
            'text == "무제한"',
            're.compile(r"^(\\d{1,2})월',
            'action_name = "운영권허용"',
            "state_text in {",
            'normalized_expression.startswith("설정")',
            'len("설정")',
            'normalized_expression.startswith("직접")',
            'len("직접")',
            'custom_part.endswith("일")',
            'normalized_expression.endswith("일")',
            'raw_parts[1].replace("일", "")',
            'first_arg in {"all", "total", "전체"}',
            'duplicate_match.group(2).lower() in {"켜기", "on"}',
            'text == "Renaiss 설정"',
        )
        violations = []
        for line_number, line in enumerate(source_path.read_text(encoding="utf-8-sig").splitlines(), start=1):
            if not self.hangul_pattern.search(line):
                continue
            if any(fragment in line for fragment in allowed_fragments):
                continue
            violations.append(f"{line_number}: {line.strip()}")

        self.assertEqual([], violations, "Visible Hangul remains:\n" + "\n".join(violations))

    def test_operator_flow_ast_constants_are_english_except_hidden_input_aliases(self) -> None:
        source_path = Path(__file__).resolve().parents[1] / "bot.py"
        tree = ast.parse(source_path.read_text(encoding="utf-8-sig"))
        hidden_aliases = {
            "process_pending_prize_edit": {"취소", "문방구 취소", "Renaiss 취소", "무제한"},
            "process_pending_quick_setup": {"취소", "문방구 취소", "Renaiss 취소", "무제한"},
            "parse_season_text": {"주간", "월간", "직접"},
        }
        inspected_functions = {
            "restore_prize_edit_panel",
            "process_pending_prize_edit",
            "process_pending_quick_setup",
            "ensure_admin",
            "parse_season_text",
            "panel_callback",
            "settle_command",
        }
        parents = {
            child: parent
            for parent in ast.walk(tree)
            for child in ast.iter_child_nodes(parent)
        }
        violations = []

        for function in (
            node for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in inspected_functions
        ):
            allowed_values = hidden_aliases.get(function.name, set())
            for node in ast.walk(function):
                if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
                    continue
                if not self.hangul_pattern.search(node.value):
                    continue
                ancestor = parents.get(node)
                used_in_comparison = False
                while ancestor is not None and ancestor is not function:
                    if isinstance(ancestor, ast.Compare):
                        used_in_comparison = True
                        break
                    ancestor = parents.get(ancestor)
                if node.value in allowed_values and used_in_comparison:
                    continue
                violations.append(f"{function.name}:{node.lineno}: {node.value!r}")

        self.assertEqual(
            [],
            violations,
            "Visible Hangul remains in decoded operator-flow constants:\n" + "\n".join(violations),
        )


class OperatorChanceScopeTests(unittest.IsolatedAsyncioTestCase):
    hangul_pattern = re.compile(r"[\uac00-\ud7a3]")

    def assert_no_hangul(self, value) -> None:
        if isinstance(value, str):
            self.assertIsNone(self.hangul_pattern.search(value), value)
            return
        if isinstance(value, dict):
            for item in value.values():
                self.assert_no_hangul(item)
            return
        if isinstance(value, (list, tuple, set)):
            for item in value:
                self.assert_no_hangul(item)
            return
        if hasattr(value, "inline_keyboard"):
            self.assert_no_hangul(value.inline_keyboard)
            return
        if hasattr(value, "text"):
            self.assert_no_hangul(value.text)

    class FakeChanceDb:
        def __init__(self) -> None:
            self.prize_rows = [
                {"prize_tier": 1, "prize_name": "Origin Slab #099", "prize_weight": 500},
                {"prize_tier": 2, "prize_name": "Archive Key #021", "prize_weight": 500},
            ]
            self.ticket_chance_calls = []
            self.prize_weight_calls = []
            self.prize_settings_chat_ids = []
            self.upsert_calls = []

        def upsert_chat(self, chat_id: int, title: str) -> None:
            self.upsert_calls.append((chat_id, title))

        def set_message_ticket_chance(self, chat_id: int, chance: int) -> None:
            self.ticket_chance_calls.append((chat_id, chance))

        def get_prize_settings(self, chat_id: int) -> list[dict]:
            self.prize_settings_chat_ids.append(chat_id)
            return self.prize_rows

        def set_prize_weight(self, chat_id: int, tier: int, weight: int) -> None:
            self.prize_weight_calls.append((chat_id, tier, weight))

    async def test_activity_and_card_chances_write_to_target_chat_id(self) -> None:
        db = self.FakeChanceDb()
        target_chat_id = 991
        update = SimpleNamespace(
            effective_chat=SimpleNamespace(id=123, type="private", title=None),
            effective_user=SimpleNamespace(id=456),
            effective_message=FakeMessage(),
        )
        context = SimpleNamespace(
            args=[],
            application=SimpleNamespace(
                bot_data={"runtime_state": {}, "settings": SimpleNamespace(superadmin_ids=())}
            ),
        )

        allow_command_action = Mock(return_value=True)
        has_chat_settings_access = AsyncMock(return_value=True)

        with patch.object(bot, "get_db", return_value=db), \
                patch.object(bot, "resolve_admin_target_chat", new=AsyncMock(return_value=(target_chat_id, "Target Community"))), \
                patch.object(bot, "has_chat_settings_access", new=has_chat_settings_access), \
                patch.object(bot, "allow_command_action", new=allow_command_action), \
                patch.object(bot, "ensure_chat_allowed", new=AsyncMock(return_value=True)), \
                patch.object(bot, "ensure_admin", new=AsyncMock(return_value=True)), \
                patch.object(bot, "ensure_config_manager", new=AsyncMock(return_value=True)), \
                patch.object(bot, "set_cached_message_ticket_chance"):
            await bot.setticketchance_command(update, context, chance_override=7)
            await bot.setweight_command(update, context, tier_override=2, weight_override=375)
            await bot.setpercent_command(update, context, percentages_override=[250, 750])

        self.assertEqual(db.ticket_chance_calls, [(target_chat_id, 7)])
        self.assertTrue(db.prize_settings_chat_ids)
        self.assertTrue(all(chat_id == target_chat_id for chat_id in db.prize_settings_chat_ids))
        self.assertTrue(db.prize_weight_calls)
        self.assertTrue(all(call[0] == target_chat_id for call in db.prize_weight_calls))
        self.assertTrue(db.upsert_calls)
        self.assertTrue(all(call[0] == target_chat_id for call in db.upsert_calls))
        self.assertTrue(all(call.args[1] == target_chat_id for call in allow_command_action.call_args_list))
        self.assertTrue(all(call.args[1] == target_chat_id for call in has_chat_settings_access.call_args_list))
        self.assertIn("Credit Drop Chance", update.effective_message.replies[0])
        self.assertIn("Card Drop Chances", update.effective_message.replies[-1])
        self.assertIn("Target Community", update.effective_message.replies[-1])

    def test_public_messages_and_keyboards_are_recursively_hangul_free(self) -> None:
        context = SimpleNamespace(application=SimpleNamespace(bot_data={}))
        expires_at = datetime(2026, 7, 12, 12, 0, tzinfo=timezone.utc)
        item = bot.build_item_view(
            123,
            bot.PACK_BOOSTER_ITEM_NAME,
            expires_at,
            context,
            bonus_chance=15,
            item_id=7,
        )
        owned_rows = [{
            "prize_tier": 1,
            "prize_name": "Origin Slab #099",
            "quantity": 2,
            "latest_acquired_at": "2026-07-11 12:00",
        }]
        public_messages = [
            build_start_message("Renaiss Pack Bot"),
            build_help_message(),
            build_ticket_message("Ada", 10),
            build_draw_board_message("Ada", 10),
            *build_pack_opening_frames("Ada", 0),
            build_card_reveal_header(1, "Origin Slab #099"),
            build_collection_preview_caption("2026-07-11", 1, "Origin Slab #099"),
            build_collection_summary_message("Ada", owned_rows, 5),
            build_collection_summary_message("Ada", [], 5),
            build_rank_message([(1, "Ada", 10)]),
            build_rank_message([]),
            build_winners_message("Renaiss Community", [("2026-07-11 12:00", "Ada", 1, "Origin Slab #099")]),
            bot.build_winners_page_message(
                "Renaiss Community",
                [("2026-07-11 12:00", "Ada", 1, "Origin Slab #099")],
                1,
                "all",
            ),
            bot.build_inventory_message("Ada", 10, [item]),
            bot.build_inventory_message("Ada", 10, []),
            bot.build_item_detail_message("Ada", item),
            build_no_ticket_message(),
            build_no_available_prize_message(),
        ]
        public_keyboards = [
            bot.build_menu_keyboard(123, 456, is_admin=False),
            bot.build_menu_rank_keyboard(123, 456, is_admin=False),
            bot.build_public_winners_keyboard(123, 456, page=2, has_next=True, period="all", is_admin=False),
            bot.build_draw_keyboard(123, 456),
            bot.build_inventory_keyboard(123, 456, [item], is_admin=False),
        ]

        self.assert_no_hangul(public_messages)
        self.assert_no_hangul(public_keyboards)
        self.assert_no_hangul(item)

        self.assertEqual(
            [button.callback_data for row in public_keyboards[0].inline_keyboard for button in row],
            [
                "menu:ticket:123:456",
                "menu:draw:123:456",
                "menu:rankmenu:123:456",
                "menu:history:123:456",
                "menu:inventory:123:456",
                "menu:prizes:123:456",
                "menu:winners:123:456",
                "menu:help:123:456",
            ],
        )
        self.assertEqual(
            [button.callback_data for row in public_keyboards[2].inline_keyboard for button in row],
            [
                "menu:winners:123:456:all:1",
                "menu:winners:123:456:season:1",
                "menu:winners:123:456:weekly:1",
                "menu:winners:123:456:monthly:1",
                "menu:winners:123:456:all:1",
                "menu:winners:123:456:all:3",
                "menu:home:123:456",
            ],
        )


if __name__ == "__main__":
    unittest.main()
