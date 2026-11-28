"""Unit tests to verify helpers and regex patterns."""
import pytest
from utils.helpers import detect_platform, extract_urls, format_duration, format_size, sanitize_caption

def test_extract_urls():
    text = "Check this out https://youtu.be/dQw4w9WgXcQ and also https://www.instagram.com/reel/C8XYZ123/"
    urls = extract_urls(text)
    assert len(urls) == 2
    assert "https://youtu.be/dQw4w9WgXcQ" in urls
    assert "https://www.instagram.com/reel/C8XYZ123/" in urls

def test_detect_platform():
    assert detect_platform("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "youtube"
    assert detect_platform("https://youtu.be/dQw4w9WgXcQ") == "youtube"
    assert detect_platform("https://youtube.com/shorts/abcdef12345") == "youtube"
    assert detect_platform("https://www.instagram.com/reel/C8XYZ123/") == "instagram"
    assert detect_platform("https://instagram.com/p/C8XYZ123/") == "instagram"
    assert detect_platform("https://instagram.com/stories/username/123456789/") == "instagram"
    assert detect_platform("https://github.com/trending") is None

def test_format_size():
    assert format_size(500) == "500.0 B"
    assert format_size(1024 * 1024) == "1.0 MB"
    assert format_size(50 * 1024 * 1024) == "50.0 MB"

def test_format_duration():
    assert format_duration(45) == "00:45"
    assert format_duration(75) == "01:15"
    assert format_duration(3665) == "01:01:05"

def test_sanitize_caption():
    cap = sanitize_caption("Rick Astley - Never Gonna Give You Up", "RickAstleyVEVO", "YouTube")
    assert "Rick Astley" in cap
    assert "RickAstleyVEVO" in cap
    assert "YouTube" in cap
