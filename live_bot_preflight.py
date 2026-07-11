from __future__ import annotations

import argparse
import asyncio

from telegram import Bot

from config import Settings, load_settings
from database import Database


def check_database(settings: Settings) -> None:
    database = Database(
        settings.database_url,
        auto_init=settings.db_auto_init,
        pool_min_size=settings.db_pool_min_size,
        pool_max_size=settings.db_pool_max_size,
    )
    try:
        with database.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                if cursor.fetchone() is None:
                    raise RuntimeError("Database readiness query returned no row.")
    finally:
        database.close()


async def check_telegram(settings: Settings) -> str:
    async with Bot(settings.bot_token) as bot:
        identity = await bot.get_me()
    return identity.username or "unknown"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate the isolated Renaiss live bot configuration.")
    parser.add_argument("--database-only", action="store_true", help="Skip the Telegram API check.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        settings = load_settings()
    except Exception as exc:
        print(f"preflight=failed stage=config type={type(exc).__name__}")
        return 1

    try:
        check_database(settings)
        print("database=ok")
    except Exception as exc:
        print(f"preflight=failed stage=database type={type(exc).__name__}")
        return 1

    if not args.database_only:
        try:
            username = asyncio.run(check_telegram(settings))
            print(f"telegram=ok username=@{username}")
        except Exception as exc:
            print(f"preflight=failed stage=telegram type={type(exc).__name__}")
            return 1
    print("preflight=ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
