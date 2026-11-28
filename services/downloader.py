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

        probe_cmd = [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)
        ]
        try:
            proc = subprocess.run(probe_cmd, capture_output=True, text=True, check=True)
            duration = float(proc.stdout.strip())
            target_bits = 44 * 8 * 1024 * 1024
            total_bitrate = target_bits / max(duration, 1.0)
            audio_bitrate = 128 * 1024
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
