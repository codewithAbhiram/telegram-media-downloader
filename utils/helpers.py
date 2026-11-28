import re
from typing import Optional, Tuple

YOUTUBE_REGEX = re.compile(
    r'(https?://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?v=|shorts/|live/|embed/)|youtu\.be/)[a-zA-Z0-9_-]+(?:\S*)?)',
    re.IGNORECASE
)

INSTAGRAM_REGEX = re.compile(
    r'(https?://(?:www\.)?instagram\.com/(?:p|reel|reels|stories|tv|share)/[a-zA-Z0-9_\-\./]+(?:\S*)?)',
    re.IGNORECASE
)

YOUTUBE_ID_REGEX = re.compile(
    r'(?:v=|\/|shorts\/)([0-9A-Za-z_-]{11})',
    re.IGNORECASE
)

def extract_youtube_id(url: str) -> Optional[str]:
    """Extract 11-character YouTube video ID."""
    match = YOUTUBE_ID_REGEX.search(url)
    return match.group(1) if match else None

def extract_urls(text: str) -> list[str]:
    """Extract all URLs from a text string."""
    url_pattern = re.compile(r'https?://[^\s]+', re.IGNORECASE)
    return url_pattern.findall(text)

def detect_platform(url: str) -> Optional[str]:
    """Detect if URL is from YouTube or Instagram."""
    if YOUTUBE_REGEX.search(url):
        return "youtube"
    if INSTAGRAM_REGEX.search(url):
        return "instagram"
    return None

def format_size(bytes_size: Optional[int]) -> str:
    """Format bytes to human readable string (KB, MB, GB)."""
    if not bytes_size:
        return "Unknown size"
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes_size < 1024.0:
            return f"{bytes_size:.1f} {unit}"
        bytes_size /= 1024.0
    return f"{bytes_size:.1f} TB"

def format_duration(seconds: Optional[int]) -> str:
    """Format seconds into MM:SS or HH:MM:SS."""
    if not seconds:
        return "00:00"
    seconds = int(seconds)
    hours, remainder = divmod(seconds, 3600)
    minutes, sec = divmod(remainder, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{sec:02d}"
    return f"{minutes:02d}:{sec:02d}"

def sanitize_caption(title: str, uploader: Optional[str] = None, platform: str = "") -> str:
    """Format a clean caption within Telegram's 1024 char limit."""
    lines = []
    if title:
        lines.append(f"🎬 <b>{title.strip()}</b>")
    if uploader:
        lines.append(f"👤 <i>{uploader.strip()}</i>")
    
    display_platform = "YouTube" if platform.lower() == "youtube" else "Instagram" if platform.lower() == "instagram" else platform
    badge = f"📥 Via @MediaDownloaderBot ({display_platform})"
    lines.append(badge)
    
    caption = "\n".join(lines)
    if len(caption) > 1024:
        return caption[:1020] + "..."
    return caption
