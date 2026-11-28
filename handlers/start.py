from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message
from config import ALLOWED_USERS

router = Router(name="start_router")

@router.message(CommandStart())
async def cmd_start(message: Message):
    """Handle /start command."""
    if ALLOWED_USERS and message.from_user and message.from_user.id not in ALLOWED_USERS:
        await message.answer("⛔ <b>Access Denied</b>: This bot is configured for authorized users only.")
        return

    text = (
        "👋 <b>Welcome to Media Downloader Bot!</b>\n\n"
        "Send me any link from <b>YouTube</b> or <b>Instagram</b>, and I will download and send it to you directly:\n\n"
        "📺 <b>YouTube</b>:\n"
        "• Videos & Shorts\n"
        "• Choose between <b>MP4 Video</b> or <b>MP3 Audio</b>\n\n"
        "📸 <b>Instagram</b>:\n"
        "• Reels & Videos\n"
        "• Posts & Multi-item Carousels (photos & videos)\n"
        "• Stories (supports cookies authentication)\n\n"
        "🚀 <i>Just paste a link into this chat to get started!</i>"
    )

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📖 Help & Guide", callback_data="help_info"),
            InlineKeyboardButton(text="ℹ️ Limits & Formats", callback_data="limits_info")
        ]
    ])

    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")

@router.message(Command("help"))
async def cmd_help(message: Message):
    """Handle /help command."""
    help_text = (
        "📖 <b>How to Use Media Downloader Bot</b>\n\n"
        "<b>1. Downloading YouTube:</b>\n"
        "• Paste any YouTube URL (video or Shorts).\n"
        "• Tap <b>📹 Video</b> to get the MP4 video.\n"
        "• Tap <b>🎵 Audio</b> to extract the MP3 track.\n\n"
        "<b>2. Downloading Instagram:</b>\n"
        "• Paste any Instagram post, reel, or story URL.\n"
        "• The bot will automatically detect single media or carousels and send them as high-quality files.\n\n"
        "<b>3. Instagram Stories & Private Content:</b>\n"
        "• Stories or private posts require login credentials.\n"
        "• Place a <code>cookies.txt</code> file in the bot directory or specify <code>COOKIES_PATH</code> in <code>.env</code>.\n\n"
        "<b>4. File Size Limits:</b>\n"
        "• Standard Telegram bots can upload up to 50MB.\n"
        "• Larger videos are automatically compressed via FFmpeg to fit within Telegram limits!\n"
    )
    await message.answer(help_text, parse_mode="HTML")
