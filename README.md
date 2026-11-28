# 🤖 Telegram Media Downloader Bot

A fast, modern, and reliable Telegram bot built with **Python 3**, **Aiogram 3**, and **yt-dlp** to download videos and media from **YouTube** and **Instagram** directly within Telegram.

---

## ✨ Features

- **📺 YouTube Downloader**:
  - Regular Videos, Shorts, and Music links.
  - Interactive choice between **📹 MP4 Video** and **🎵 MP3 Audio** (with embedded cover art and metadata).
  - High resolution support (up to 1080p).
  - **Automatic Compression**: If a video exceeds Telegram's standard 50 MB bot upload limit, the bot automatically compresses it using FFmpeg so it never fails to deliver.

- **📸 Instagram Downloader**:
  - **Reels** & video clips.
  - **Feed Posts** (photos and videos).
  - **Multi-Item Carousels**: Automatically bundles multiple photos/videos and sends them as a native Telegram Album (`MediaGroup`).
  - **Stories & Highlights**: Supports authenticated downloads via `cookies.txt`.

- **⚡ Performance & Storage**:
  - Non-blocking async architecture.
  - Streaming upload support (`supports_streaming=True`) for instant playback without waiting for full download on client devices.
  - **Auto-Cleanup**: Automatically wipes downloaded files from disk immediately after sending to conserve storage.

---

## 🚀 Quick Start Guide

### 1. Prerequisites
- Python 3.10+ (tested on Python 3.11 - 3.13)
- [FFmpeg](https://ffmpeg.org/) installed and available in system PATH.

### 2. Clone / Setup Directory
Navigate to the bot folder:
```bash
cd telegram_media_downloader
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Create Telegram Bot & Configure `.env`
1. Open Telegram and search for [@BotFather](https://t.me/BotFather).
2. Send `/newbot` and follow the prompts to get your **Bot API Token**.
3. Create a `.env` file in the project folder (or copy from `.env.example`):

```ini
# Your Telegram Bot Token from @BotFather
BOT_TOKEN=1234567890:ABCdefGHIjklMNOpqrsTUVwxyz

# Maximum file size for Telegram bot API uploads (Standard Telegram limit is 50MB)
MAX_FILE_SIZE_MB=50

# Optional: Restrict bot usage to specific Telegram user IDs (comma-separated).
# Leave empty or comment out to allow everyone.
# ALLOWED_USERS=123456789,987654321

# Optional: Path to Instagram / YouTube cookies file for private content/stories
# COOKIES_PATH=cookies.txt
```

### 5. Run the Bot
```bash
python bot.py
```

Now open your bot on Telegram and press `/start`!

---

## 🍪 How to Enable Instagram Stories & Private Content (Cookies)

Instagram frequently restricts or requires login to view stories and certain reels. You can provide cookies to the bot:

1. Install a browser extension such as **"Get cookies.txt LOCALLY"** (Chrome / Firefox).
2. Log into your Instagram account in your browser.
3. Export cookies for `instagram.com` as a Netscape formatted `cookies.txt` file.
4. Place the `cookies.txt` file into the bot root directory (`telegram_media_downloader/cookies.txt`).
5. Restart the bot. The bot will automatically detect `cookies.txt` and use it for authenticated Instagram extraction!

---

## 🐳 Docker Deployment

You can deploy the bot 24/7 with a single command using Docker:

```bash
# Build and start container in background
docker compose up -d --build

# View real-time logs
docker compose logs -f
```

To stop:
```bash
docker compose down
```

---

## 📂 Project Architecture

```
telegram_media_downloader/
├── bot.py                  # Main entry point & polling dispatcher
├── config.py               # Settings, environment variables, directories
├── requirements.txt        # Python package dependencies
├── Dockerfile              # Container definition with Python & FFmpeg
├── docker-compose.yml      # Docker compose configuration
├── test_helpers.py         # Unit tests for URL parsers and helpers
├── handlers/
│   ├── __init__.py
│   ├── start.py            # /start, /help commands and info popups
│   └── media.py            # Link processing, inline buttons, media sender
├── services/
│   ├── __init__.py
│   └── downloader.py       # yt-dlp & FFmpeg engine (YouTube & Instagram)
└── utils/
    ├── __init__.py
    ├── cleaner.py          # Auto-cleanup for temporary files
    └── helpers.py          # Regex parsers, formatters, caption sanitizer
```

---

## 🛡️ License
MIT License. Free to use and customize!
