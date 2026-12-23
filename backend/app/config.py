from __future__ import annotations

import os
from pathlib import Path
from typing import List

DEFAULT_ORIGINS = [
    "https://tonton-gaspacho.github.io",
    "http://localhost",
    "http://localhost:3000",
    "http://localhost:5173",
    "http://localhost:5500",
    "http://localhost:8000",
    "http://localhost:8080",
    "http://127.0.0.1",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5500",
    "http://127.0.0.1:8000",
    "http://127.0.0.1:8080",
]


def get_allowed_origins() -> List[str]:
    env_origins = os.getenv("ALLOWED_ORIGINS", "").strip()
    if not env_origins:
        return DEFAULT_ORIGINS
    extra = [origin.strip().rstrip("/") for origin in env_origins.split(",") if origin.strip()]
    merged = list(dict.fromkeys([*DEFAULT_ORIGINS, *extra]))
    return merged


# Audio profile calibrated to match exemple/Bad Reputation-Joan Jett.mp3:
# 44100 Hz, stereo, ~136 kbps VBR (LAME -q:a 5), 500x500 square front cover.
MP3_SAMPLE_RATE = 44100
MP3_CHANNELS = 2
MP3_VBR_QUALITY = "5"  # LAME V5 (~130-136 kbps average)
MP3_ESTIMATED_BITRATE_KBPS = 136
COVER_SIZE = (500, 500)

# Temporary directory for conversion jobs
TEMP_ROOT = Path(os.getenv("FULL_CONVERTER_TMP", Path.home() / ".full_converter_tmp"))
JOB_TTL_SECONDS = int(os.getenv("JOB_TTL_SECONDS", "1800"))  # 30 minutes


def get_cookies_file() -> Path | None:
    """
    If YOUTUBE_COOKIES or YTDLP_COOKIES is provided in environment (Netscape cookies.txt format),
    persist it to TEMP_ROOT/cookies.txt and return its path for yt-dlp.
    """
    raw_cookies = (os.getenv("YOUTUBE_COOKIES") or os.getenv("YTDLP_COOKIES") or "").strip()
    if not raw_cookies:
        return None
    normalized = raw_cookies.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\r\n", "\n")
    TEMP_ROOT.mkdir(parents=True, exist_ok=True)
    cookies_path = TEMP_ROOT / "cookies.txt"
    cookies_path.write_text(normalized + "\n", encoding="utf-8")
    return cookies_path
