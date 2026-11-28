import asyncio
import logging
import os
import subprocess
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yt_dlp
from config import COOKIES_PATH, DOWNLOAD_DIR, MAX_FILE_SIZE_BYTES

logger = logging.getLogger(__name__)

@dataclass
class MediaItem:
    media_type: str  # "video", "photo", "audio"
    file_path: Path
    title: str = ""
    caption: str = ""
    duration: Optional[int] = None
    width: Optional[int] = None
    height: Optional[int] = None
    thumbnail_path: Optional[Path] = None
    filesize: int = 0

@dataclass
class DownloadResult:
    success: bool
    platform: str
    items: List[MediaItem] = field(default_factory=list)
    error_message: Optional[str] = None
    work_dir: Optional[Path] = None

class MediaDownloader:
    def __init__(self, cookies_path: Optional[str] = COOKIES_PATH):
        self.cookies_path = cookies_path

    def _get_base_ydl_opts(self, out_dir: Path) -> Dict[str, Any]:
        """Base options for yt-dlp."""
        opts: Dict[str, Any] = {
            'outtmpl': str(out_dir / '%(id)s_%(autonumber)s.%(ext)s'),
            'restrictfilenames': True,
            'noplaylist': True,
            'quiet': True,
            'no_warnings': True,
            'ignoreerrors': False,
            'extractor_args': {
                'youtube': {
                    'player_client': ['android', 'ios', 'web'],
                }
            },
        }
        if self.cookies_path and os.path.exists(self.cookies_path):
            opts['cookiefile'] = self.cookies_path
        return opts

    async def get_info(self, url: str) -> Optional[Dict[str, Any]]:
        """Fetch metadata without downloading."""
        opts = {
            'quiet': True,
            'no_warnings': True,
            'skip_download': True,
            'extractor_args': {
                'youtube': {
                    'player_client': ['android', 'ios', 'web'],
                }
            },
        }
        if self.cookies_path and os.path.exists(self.cookies_path):
            opts['cookiefile'] = self.cookies_path

        def _extract():
            with yt_dlp.YoutubeDL(opts) as ydl:
                return ydl.extract_info(url, download=False)

        try:
            return await asyncio.to_thread(_extract)
        except Exception as e:
            logger.error(f"Error extracting info from {url}: {e}")
            return None

    def _compress_video_if_needed(self, video_path: Path, target_max_bytes: int = MAX_FILE_SIZE_BYTES) -> Path:
        """Compress video using ffmpeg if it exceeds Telegram's size limit."""
        current_size = video_path.stat().st_size
        if current_size <= target_max_bytes:
            return video_path

        logger.info(f"File {video_path.name} is {current_size / (1024*1024):.2f}MB, compressing to fit under {target_max_bytes / (1024*1024):.2f}MB...")
        compressed_path = video_path.with_name(f"compressed_{video_path.stem}.mp4")

        # Target video bitrate calculation based on duration
        # Probe duration via ffprobe
        probe_cmd = [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)
        ]
        try:
            proc = subprocess.run(probe_cmd, capture_output=True, text=True, check=True)
            duration = float(proc.stdout.strip())
            # Calculate target bitrate in kbps (target 44MB to have safe margin)
            target_bits = 44 * 8 * 1024 * 1024
            total_bitrate = target_bits / max(duration, 1.0)
            audio_bitrate = 128 * 1024  # 128k audio
            video_bitrate = max(int((total_bitrate - audio_bitrate) / 1000), 200)

            compress_cmd = [
                "ffmpeg", "-y", "-i", str(video_path),
                "-vf", "scale='min(1280,iw)':-2",
                "-c:v", "libx264", "-b:v", f"{video_bitrate}k", "-preset", "fast",
                "-c:a", "aac", "-b:a", "128k",
                "-movflags", "+faststart",
                str(compressed_path)
            ]
            subprocess.run(compress_cmd, capture_output=True, check=True)
            if compressed_path.exists() and compressed_path.stat().st_size > 0:
                logger.info(f"Compressed file size: {compressed_path.stat().st_size / (1024*1024):.2f}MB")
                return compressed_path
        except Exception as e:
            logger.warning(f"Compression failed: {e}. Falling back to original.")
        return video_path

    async def download_youtube_video(self, url: str, target_height: Optional[int] = None) -> DownloadResult:
        """Download YouTube video in specified quality, optimized for Telegram upload."""
        job_id = uuid.uuid4().hex[:10]
        work_dir = DOWNLOAD_DIR / f"yt_vid_{job_id}"
        work_dir.mkdir(parents=True, exist_ok=True)

        ydl_opts = self._get_base_ydl_opts(work_dir)
        
        # Build format selector based on requested quality
        if target_height:
            format_spec = (
                f"bestvideo[ext=mp4][height<={target_height}]+bestaudio[ext=m4a]/"
                f"best[ext=mp4][height<={target_height}]/"
                f"bestvideo[height<={target_height}]+bestaudio/"
                f"best[height<={target_height}]/best"
            )
        else:
            format_spec = (
                "bestvideo[ext=mp4][height<=1080]+bestaudio[ext=m4a]/"
                "best[ext=mp4][height<=1080]/"
                "bestvideo[height<=720]+bestaudio/"
                "best[height<=720]/best"
            )

        ydl_opts.update({
            'format': format_spec,
            'merge_output_format': 'mp4',
            'writethumbnail': True,
            'postprocessors': [
                {'key': 'FFmpegVideoConvertor', 'preferedformat': 'mp4'},
            ],
        })

        def _download():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                return info

        try:
            info = await asyncio.to_thread(_download)
            if not info:
                return DownloadResult(success=False, platform="youtube", error_message="Failed to extract video info", work_dir=work_dir)

            title = info.get('title', 'YouTube Video')
            duration = info.get('duration')
            width = info.get('width')
            height = info.get('height')

            # Find generated files
            mp4_files = list(work_dir.glob("*.mp4"))
            if not mp4_files:
                # check any video file
                video_files = [f for f in work_dir.iterdir() if f.suffix.lower() in ['.mkv', '.webm', '.mov', '.avi']]
                if video_files:
                    mp4_files = video_files
                else:
                    return DownloadResult(success=False, platform="youtube", error_message="No video file produced", work_dir=work_dir)

            target_file = mp4_files[0]
            # Compress if exceeding Telegram Bot API limit
            target_file = self._compress_video_if_needed(target_file)

            # Find thumbnail if available
            thumb_files = list(work_dir.glob("*.jpg")) + list(work_dir.glob("*.webp"))
            thumb_path = thumb_files[0] if thumb_files else None

            item = MediaItem(
                media_type="video",
                file_path=target_file,
                title=title,
                duration=duration,
                width=width,
                height=height,
                thumbnail_path=thumb_path,
                filesize=target_file.stat().st_size
            )
            return DownloadResult(success=True, platform="youtube", items=[item], work_dir=work_dir)

        except Exception as e:
            logger.error(f"YouTube video download failed: {e}")
            return DownloadResult(success=False, platform="youtube", error_message=str(e), work_dir=work_dir)

    async def download_youtube_audio(self, url: str) -> DownloadResult:
        """Download YouTube audio as high-quality MP3."""
        job_id = uuid.uuid4().hex[:10]
        work_dir = DOWNLOAD_DIR / f"yt_aud_{job_id}"
        work_dir.mkdir(parents=True, exist_ok=True)

        ydl_opts = self._get_base_ydl_opts(work_dir)
        ydl_opts.update({
            'format': 'bestaudio/best',
            'writethumbnail': True,
            'postprocessors': [
                {
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                },
                {'key': 'FFmpegMetadata'},
            ],
        })

        def _download():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                return info

        try:
            info = await asyncio.to_thread(_download)
            if not info:
                return DownloadResult(success=False, platform="youtube", error_message="Failed to extract audio info", work_dir=work_dir)

            title = info.get('title', 'YouTube Audio')
            duration = info.get('duration')

            mp3_files = list(work_dir.glob("*.mp3"))
            if not mp3_files:
                return DownloadResult(success=False, platform="youtube", error_message="No mp3 file generated", work_dir=work_dir)

            target_file = mp3_files[0]
            thumb_files = list(work_dir.glob("*.jpg")) + list(work_dir.glob("*.png"))
            thumb_path = thumb_files[0] if thumb_files else None

            item = MediaItem(
                media_type="audio",
                file_path=target_file,
                title=title,
                duration=duration,
                thumbnail_path=thumb_path,
                filesize=target_file.stat().st_size
            )
            return DownloadResult(success=True, platform="youtube", items=[item], work_dir=work_dir)

        except Exception as e:
            logger.error(f"YouTube audio download failed: {e}")
            return DownloadResult(success=False, platform="youtube", error_message=str(e), work_dir=work_dir)

    async def download_instagram_media(self, url: str) -> DownloadResult:
        """Download Instagram Reels, Posts (photos/videos/carousels), or Stories."""
        job_id = uuid.uuid4().hex[:10]
        work_dir = DOWNLOAD_DIR / f"ig_{job_id}"
        work_dir.mkdir(parents=True, exist_ok=True)

        ydl_opts = self._get_base_ydl_opts(work_dir)
        # Enable multi-item download for carousel posts
        ydl_opts.update({
            'noplaylist': False,
            'format': 'best/bestvideo+bestaudio',
            'outtmpl': str(work_dir / '%(id)s_%(playlist_index,autonumber)s.%(ext)s'),
        })

        def _download():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                return info

        try:
            info = await asyncio.to_thread(_download)
            if not info:
                return DownloadResult(success=False, platform="instagram", error_message="Failed to retrieve Instagram content", work_dir=work_dir)

            caption = info.get('description') or info.get('title') or ""
            uploader = info.get('uploader') or info.get('channel') or ""

            # Discover all downloaded media files in work directory
            media_files = sorted(
                [f for f in work_dir.iterdir() if f.is_file() and not f.name.endswith(('.part', '.ytdl'))],
                key=lambda x: x.name
            )

            items: List[MediaItem] = []
            for f in media_files:
                ext = f.suffix.lower()
                if ext in ['.mp4', '.mov', '.mkv', '.webm']:
                    # Video item (Reel or Carousel Video)
                    compressed_f = self._compress_video_if_needed(f)
                    items.append(MediaItem(
                        media_type="video",
                        file_path=compressed_f,
                        title=caption[:100],
                        caption=caption,
                        filesize=compressed_f.stat().st_size
                    ))
                elif ext in ['.jpg', '.jpeg', '.png', '.webp']:
                    # Photo item (Post Image or Carousel Image)
                    items.append(MediaItem(
                        media_type="photo",
                        file_path=f,
                        title=caption[:100],
                        caption=caption,
                        filesize=f.stat().st_size
                    ))

            if not items:
                return DownloadResult(
                    success=False,
                    platform="instagram",
                    error_message="No media could be downloaded. If this is a private account or story, cookies authentication is required.",
                    work_dir=work_dir
                )

            return DownloadResult(success=True, platform="instagram", items=items, work_dir=work_dir)

        except Exception as e:
            err = str(e)
            logger.error(f"Instagram download error: {err}")
            hint = ""
            if "login" in err.lower() or "checkpoint" in err.lower() or "cookies" in err.lower():
                hint = "\n💡 <i>Note: This post/story may require login cookies. See /help for instructions on setting up cookies.txt.</i>"
            return DownloadResult(success=False, platform="instagram", error_message=f"{err}{hint}", work_dir=work_dir)
