from __future__ import annotations

import asyncio
import logging

from pyrogram import Client

from config import load_config
from handlers import BotRuntime, register_handlers


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
    config = load_config()
    if not config.api_id or not config.api_hash or not config.bot_token:
        raise RuntimeError("Set API_ID, API_HASH, and BOT_TOKEN environment variables before starting the bot.")
    config.download_path.mkdir(parents=True, exist_ok=True)

    app = Client("unified_bot", api_id=config.api_id, api_hash=config.api_hash, bot_token=config.bot_token)
    runtime = BotRuntime(app, config)
    register_handlers(runtime)

    await app.start()
    me = await app.get_me()
    print(f"Bot @{me.username} is running.")
    try:
        await asyncio.Event().wait()
    finally:
        await app.stop()


if __name__ == "__main__":
    asyncio.run(main())
