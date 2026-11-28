import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

# Bot credentials
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()

# Limits & Storage
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "50"))
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024

DOWNLOAD_DIR = BASE_DIR / os.getenv("DOWNLOAD_DIR", "downloads")
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Cookies for authenticated requests (IG stories, age-restricted YT)
COOKIES_PATH = os.getenv("COOKIES_PATH")
if COOKIES_PATH:
    cookies_file = Path(COOKIES_PATH)
    COOKIES_PATH = str(cookies_file) if cookies_file.exists() else None
else:
    default_cookies = BASE_DIR / "cookies.txt"
    COOKIES_PATH = str(default_cookies) if default_cookies.exists() else None

# Access control (empty = allow everyone)
allowed_str = os.getenv("ALLOWED_USERS", "").strip()
ALLOWED_USERS = set(int(uid.strip()) for uid in allowed_str.split(",") if uid.strip().isdigit()) if allowed_str else set()
