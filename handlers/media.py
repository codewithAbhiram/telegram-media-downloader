import html
import logging
import uuid
from typing import Dict, List
from aiogram import F, Router
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    InputMediaVideo,
    Message,
)

from config import ALLOWED_USERS
from services.downloader import MediaDownloader
from utils.cleaner import cleanup_path
from utils.helpers import (
    detect_platform,
    extract_urls,
    extract_youtube_id,
    format_duration,
    format_size,
    sanitize_caption,
)

logger = logging.getLogger(__name__)
router = Router(name="media_router")
downloader = MediaDownloader()

# Cache for URLs to avoid exceeding Telegram's 64-byte callback_data limit
URL_CACHE: Dict[str, str] = {}

def build_youtube_keyboard(info: dict, identifier: str) -> tuple[InlineKeyboardMarkup, str]:
    """Inspect video formats and build quality buttons."""
    formats = info.get("formats", [])
    # Find unique heights where video codec exists
    available_heights = sorted(
        list(set(f.get("height") for f in formats if f.get("height") and f.get("vcodec") != "none")),
        reverse=True
    )

    max_height = available_heights[0] if available_heights else 720
    max_label = f"{max_height}p FHD" if max_height >= 1080 else f"{max_height}p HD" if max_height >= 720 else f"{max_height}p"

    # Select candidate resolutions
    targets = [2160, 1440, 1080, 720, 480, 360]
    present = [h for h in targets if any(ah >= h for ah in available_heights)]
    if not present and available_heights:
        present = [available_heights[0]]

    # Take up to the top 4 distinct options to keep keyboard clean
    selected_targets = present[:4]

    keyboard_rows = []
    current_row = []

    for idx, h in enumerate(selected_targets):
        is_highest = (idx == 0)
        prefix = "✨ Highest " if is_highest else "📹 "
        if h >= 2160:
            text = f"{prefix}4K"
        elif h >= 1440:
            text = f"{prefix}2K"
        elif h >= 1080:
            text = f"{prefix}1080p FHD"
        elif h >= 720:
            text = f"{prefix}720p HD"
        elif h >= 480:
            text = f"{prefix}480p SD"
        else:
            text = f"{prefix}{h}p"

        current_row.append(InlineKeyboardButton(text=text, callback_data=f"yt_q:{identifier}:{h}"))
        if len(current_row) == 2:
            keyboard_rows.append(current_row)
            current_row = []

    if current_row:
        keyboard_rows.append(current_row)

    # Audio & Cancel row
    keyboard_rows.append([
        InlineKeyboardButton(text="🎵 Audio (MP3)", callback_data=f"yt_aud:{identifier}"),
        InlineKeyboardButton(text="❌ Cancel", callback_data="cancel_dl")
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard_rows), max_label

def get_short_id(url: str) -> str:
    short_id = uuid.uuid4().hex[:8]
    URL_CACHE[short_id] = url
    if len(URL_CACHE) > 1000:
        oldest_key = next(iter(URL_CACHE))
        del URL_CACHE[oldest_key]
    return short_id

async def safe_edit_message(message: Message, new_text: str, reply_markup=None):
    """Safely edit a message whether it is a photo, video or text message."""
    try:
        if message.photo or message.video or message.caption:
            await message.edit_caption(caption=new_text, reply_markup=reply_markup, parse_mode="HTML")
        elif message.text:
            await message.edit_text(text=new_text, reply_markup=reply_markup, parse_mode="HTML")
        else:
            await message.answer(new_text, reply_markup=reply_markup, parse_mode="HTML")
    except Exception as e:
        logger.warning(f"Could not edit message: {e}")


@router.callback_query(F.data == "help_info")
async def cb_help(callback: CallbackQuery):
    await callback.answer()
    help_text = (
        "💡 <b>Quick Guide:</b>\n\n"
        "1. Send any <b>YouTube</b> link (regular or Shorts) -> pick Video or MP3 Audio.\n"
        "2. Send any <b>Instagram</b> link (Reels, Posts, Carousels, Stories) -> downloaded automatically.\n"
        "3. Multi-photo or multi-video Instagram posts will arrive bundled as a native album!"
    )
    if callback.message:
        await callback.message.answer(help_text, parse_mode="HTML")


@router.callback_query(F.data == "limits_info")
async def cb_limits(callback: CallbackQuery):
    await callback.answer()
    limits_text = (
        "ℹ️ <b>Limits & Technical Details:</b>\n\n"
        "• <b>Max Upload Limit:</b> 50 MB (standard Telegram bot limit).\n"
        "• <b>Automatic Compression:</b> Videos larger than 50MB are automatically optimized and compressed with FFmpeg.\n"
        "• <b>Audio Extraction:</b> YouTube audio is converted to 192kbps MP3 with embedded metadata and artwork.\n"
        "• <b>Clean Storage:</b> All downloaded files are wiped immediately after upload."
    )
    if callback.message:
        await callback.message.answer(limits_text, parse_mode="HTML")


@router.callback_query(F.data == "cancel_dl")
async def cb_cancel(callback: CallbackQuery):
    await callback.answer("Cancelled")
    if callback.message:
        await callback.message.delete()


@router.message(F.text)
async def handle_incoming_text(message: Message):
    """Detect and process URLs sent in chat."""
    if not message.text:
        return

    # Authorization check
    if ALLOWED_USERS and message.from_user and message.from_user.id not in ALLOWED_USERS:
        return

    urls = extract_urls(message.text)
    if not urls:
        return

    # Process first valid media URL found
    url = urls[0]
    platform = detect_platform(url)
    if not platform:
        return

    if platform == "youtube":
        await process_youtube_url(message, url)
    elif platform == "instagram":
        await process_instagram_url(message, url)


async def process_youtube_url(message: Message, url: str):
    """Fetch YouTube metadata and present options."""
    status_msg = await message.reply("🔍 <b>Fetching YouTube video information...</b>", parse_mode="HTML")

    try:
        info = await downloader.get_info(url)
        if not info:
            await status_msg.edit_text("❌ Could not retrieve video information. Please ensure the link is public and valid.")
            return

        title = html.escape(info.get("title", "YouTube Media"))
        duration_sec = info.get("duration")
        duration_str = format_duration(duration_sec)
        uploader = html.escape(info.get("uploader", "Unknown"))

        yt_id = extract_youtube_id(url)
        identifier = yt_id if yt_id else get_short_id(url)
        URL_CACHE[identifier] = url

        keyboard, max_label = build_youtube_keyboard(info, identifier)

        caption_text = (
            f"🎬 <b>{title}</b>\n\n"
            f"👤 <b>Channel:</b> {uploader}\n"
            f"⏱ <b>Duration:</b> {duration_str}\n"
            f"✨ <b>Available Top Quality:</b> {max_label}\n\n"
            f"<i>Select the quality you want to download:</i>"
        )

        thumbnail_url = info.get("thumbnail")
        if thumbnail_url:
            try:
                await message.reply_photo(
                    photo=thumbnail_url,
                    caption=caption_text,
                    reply_markup=keyboard,
                    parse_mode="HTML"
                )
                await status_msg.delete()
                return
            except Exception:
                pass  # Fall back to editing text if thumbnail fails to load

        await status_msg.edit_text(caption_text, reply_markup=keyboard, parse_mode="HTML")

    except Exception as e:
        logger.error(f"Error processing YouTube URL: {e}")
        await status_msg.edit_text(f"❌ Failed to process YouTube link: {e}")


@router.callback_query(F.data.startswith("yt_q:") | F.data.startswith("yt_vid:"))
async def cb_youtube_video(callback: CallbackQuery):
    await callback.answer("Starting video download...")
    parts = callback.data.split(":")
    video_ref = parts[1]
    target_height = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else None
    
    # Resolve URL: check if it's an 11-char YouTube ID or cached short_id
    if len(video_ref) == 11 and not video_ref.startswith("http"):
        url = f"https://www.youtube.com/watch?v={video_ref}"
    else:
        url = URL_CACHE.get(video_ref)

    if not url:
        await safe_edit_message(callback.message, "⚠️ This download session has expired. Please send the link again.")
        return

    quality_label = f" in {target_height}p" if target_height else ""
    status_msg = await callback.message.reply(
        f"⏳ <b>Downloading YouTube video{quality_label}...</b>\n<i>Please wait while it downloads and optimizes for Telegram.</i>",
        parse_mode="HTML"
    )

    result = None
    try:
        result = await downloader.download_youtube_video(url, target_height=target_height)
        if not result.success or not result.items:
            err = result.error_message or "Unknown error"
            await status_msg.edit_text(f"❌ <b>Download failed:</b> {err}", parse_mode="HTML")
            return

        item = result.items[0]
        await status_msg.edit_text("📤 <b>Uploading video to Telegram...</b>", parse_mode="HTML")

        video_input = FSInputFile(path=item.file_path)
        thumb_input = FSInputFile(path=item.thumbnail_path) if item.thumbnail_path and item.thumbnail_path.exists() else None

        caption = sanitize_caption(item.title, platform="YouTube")

        await callback.message.answer_video(
            video=video_input,
            caption=caption,
            duration=item.duration or 0,
            width=item.width or 0,
            height=item.height or 0,
            thumbnail=thumb_input,
            supports_streaming=True,
            parse_mode="HTML"
        )
        await status_msg.delete()

    except Exception as e:
        logger.error(f"Error sending YouTube video: {e}")
        await status_msg.edit_text(f"❌ Error sending video: {e}")
    finally:
        if result and result.work_dir:
            cleanup_path(result.work_dir)


@router.callback_query(F.data.startswith("yt_aud:"))
async def cb_youtube_audio(callback: CallbackQuery):
    await callback.answer("Extracting MP3 audio...")
    video_ref = callback.data.split(":", 1)[1]
    
    # Resolve URL
    if len(video_ref) == 11:
        url = f"https://www.youtube.com/watch?v={video_ref}"
    else:
        url = URL_CACHE.get(video_ref)

    if not url:
        await safe_edit_message(callback.message, "⚠️ This download session has expired. Please send the link again.")
        return

    status_msg = await callback.message.reply("🎵 <b>Extracting audio to MP3...</b>", parse_mode="HTML")

    result = None
    try:
        result = await downloader.download_youtube_audio(url)
        if not result.success or not result.items:
            err = result.error_message or "Unknown error"
            await status_msg.edit_text(f"❌ <b>Audio download failed:</b> {err}", parse_mode="HTML")
            return

        item = result.items[0]
        await status_msg.edit_text("📤 <b>Uploading audio to Telegram...</b>", parse_mode="HTML")

        audio_input = FSInputFile(path=item.file_path)
        thumb_input = FSInputFile(path=item.thumbnail_path) if item.thumbnail_path and item.thumbnail_path.exists() else None

        caption = f"🎵 <b>{item.title}</b>\n📥 Via @MediaDownloaderBot (YouTube)"

        await callback.message.answer_audio(
            audio=audio_input,
            caption=caption,
            title=item.title[:100],
            duration=item.duration or 0,
            thumbnail=thumb_input,
            parse_mode="HTML"
        )
        await status_msg.delete()

    except Exception as e:
        logger.error(f"Error sending YouTube audio: {e}")
        await status_msg.edit_text(f"❌ Error sending audio: {e}")
    finally:
        if result and result.work_dir:
            cleanup_path(result.work_dir)


async def process_instagram_url(message: Message, url: str):
    """Download and send Instagram Reel, Post, Carousel, or Story."""
    status_msg = await message.reply("⏳ <b>Fetching Instagram media...</b>", parse_mode="HTML")

    result = None
    try:
        result = await downloader.download_instagram_media(url)
        if not result.success or not result.items:
            err = result.error_message or "Failed to download media"
            await status_msg.edit_text(f"❌ <b>Instagram Download Failed:</b>\n{err}", parse_mode="HTML")
            return

        items = result.items
        total = len(items)

        await status_msg.edit_text(f"📤 <b>Uploading {total} media item(s) to Telegram...</b>", parse_mode="HTML")

        if total == 1:
            item = items[0]
            caption = sanitize_caption(item.title, platform="Instagram")
            if item.media_type == "video":
                await message.answer_video(
                    video=FSInputFile(item.file_path),
                    caption=caption,
                    supports_streaming=True,
                    parse_mode="HTML"
                )
            else:
                await message.answer_photo(
                    photo=FSInputFile(item.file_path),
                    caption=caption,
                    parse_mode="HTML"
                )
        else:
            # Multi-item Carousel: Send as Album (Media Group)
            chunk_size = 10
            for i in range(0, total, chunk_size):
                chunk = items[i:i + chunk_size]
                media_group = []
                for idx, it in enumerate(chunk):
                    # Attach caption only to the first item in group
                    item_caption = sanitize_caption(it.title, platform="Instagram") if idx == 0 and i == 0 else ""
                    if it.media_type == "video":
                        media_group.append(InputMediaVideo(
                            media=FSInputFile(it.file_path),
                            caption=item_caption,
                            parse_mode="HTML",
                            supports_streaming=True
                        ))
                    else:
                        media_group.append(InputMediaPhoto(
                            media=FSInputFile(it.file_path),
                            caption=item_caption,
                            parse_mode="HTML"
                        ))
                if media_group:
                    await message.answer_media_group(media=media_group)

        await status_msg.delete()

    except Exception as e:
        logger.error(f"Error handling Instagram URL: {e}")
        await status_msg.edit_text(f"❌ Error sending Instagram media: {e}")
    finally:
        if result and result.work_dir:
            cleanup_path(result.work_dir)
