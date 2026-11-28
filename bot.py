import asyncio
import logging
import os
import sys
from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

from config import BOT_TOKEN
from handlers.media import router as media_router
from handlers.start import router as start_router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("telegram_media_downloader")


async def start_health_server():
    """Start lightweight web server for Render / Cloud health checks."""
    port_str = os.getenv("PORT")
    if not port_str:
        return None

    port = int(port_str)
    app = web.Application()

    async def health_handler(request):
        return web.Response(text="Telegram Media Downloader Bot is running OK!\n")

    app.router.add_get("/", health_handler)
    app.router.add_get("/health", health_handler)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    logger.info(f"Health check server listening on port {port}")
    return runner


async def set_commands(bot: Bot):
    """Register slash commands in Telegram's menu button."""
    commands = [
        BotCommand(command="start", description="Start bot and see instructions"),
        BotCommand(command="help", description="How to use, supported links & limits"),
    ]
    await bot.set_my_commands(commands)


async def main():
    if not BOT_TOKEN or BOT_TOKEN == "your_telegram_bot_token_here":
        logger.error(
            "CRITICAL: BOT_TOKEN is missing or not configured!\n"
            "Please create a .env file and set your Telegram Bot token from @BotFather:\n"
            "BOT_TOKEN=123456789:ABCdefGHIjklMNOpqrsTUVwxyz"
        )
        sys.exit(1)

    logger.info("Starting Telegram Media Downloader Bot...")

    # 300 second (5 minute) timeout to allow large video uploads to Telegram without timing out
    session = AiohttpSession(timeout=300.0)

    bot = Bot(
        token=BOT_TOKEN,
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    dp = Dispatcher()

    # Include routers
    dp.include_router(start_router)
    dp.include_router(media_router)

    # Set commands menu
    await set_commands(bot)

    # Start health server for Render if PORT is provided
    health_runner = await start_health_server()

    # Start long polling
    try:
        # Drop pending updates to avoid processing backlog
        await bot.delete_webhook(drop_pending_updates=True)
        bot_info = await bot.get_me()
        logger.info(f"Bot connected as @{bot_info.username} (ID: {bot_info.id})")
        logger.info("Bot is ready and listening for incoming links!")
        await dp.start_polling(bot)
    finally:
        if health_runner:
            await health_runner.cleanup()
        await bot.session.close()
        logger.info("Bot stopped.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot process exited.")
