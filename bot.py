import asyncio
import logging
import sys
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

    # Start long polling
    try:
        # Drop pending updates to avoid processing backlog
        await bot.delete_webhook(drop_pending_updates=True)
        bot_info = await bot.get_me()
        logger.info(f"Bot connected as @{bot_info.username} (ID: {bot_info.id})")
        logger.info("Bot is ready and listening for incoming links!")
        await dp.start_polling(bot)
    finally:
        await bot.session.close()
        logger.info("Bot stopped.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot process exited.")
