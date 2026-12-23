from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from app.config import MP3_ESTIMATED_BITRATE_KBPS
from app.models import MP4QualityOption

TARGET_QUALITIES: Tuple[Tuple[str, int], ...] = (
    ("360p", 360),
    ("720p", 720),
    ("1080p", 1080),
)

# Forbidden characters on Windows / POSIX filesystems + control chars
_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WHITESPACE_COLLAPSE = re.compile(r"\s+")
_TOPIC_SUFFIX = re.compile(r"\s*-\s*Topic$", re.IGNORECASE)
_VEVO_SUFFIX = re.compile(r"VEVO$", re.IGNORECASE)
_NOISE_BRACKETS = re.compile(
    r"\s*[\(\[](?:official\s+(?:music\s+)?video|official\s+audio|lyrics?|audio|hd|4k|mv|visualizer)[\)\]]",
    re.IGNORECASE,
)


def sanitize_filename_part(value: str, fallback: str = "Inconnu") -> str:
    """Clean a filename segment so it is safe on Windows, macOS, Linux and mobile."""
    text = (value or "").strip()
    text = _INVALID_FILENAME_CHARS.sub("", text)
    text = _WHITESPACE_COLLAPSE.sub(" ", text).strip(" .-_")
    if not text:
        return fallback
    return text[:100].strip(" .-_") or fallback


def extract_title_and_author(info: Dict[str, Any]) -> Tuple[str, str, Optional[str]]:
    """
    Derive clean (title, author, album) from yt-dlp metadata.
    Prioritizes explicit music metadata (`track`, `artist`, `album`) when present,
    then falls back to `title` and `uploader`/`channel`, handling 'Artist - Title' patterns.
    """
    raw_track = (info.get("track") or "").strip()
    raw_artist = (info.get("artist") or info.get("creator") or "").strip()
    raw_album = (info.get("album") or "").strip() or None

    raw_title = (info.get("title") or "").strip()
    raw_uploader = (info.get("uploader") or info.get("channel") or "").strip()

    if raw_track and raw_artist:
        title = raw_track
        author = raw_artist
    else:
        title = raw_title
        author = raw_artist or raw_uploader

        # If title follows "Author - Title" and we don't have an explicit track tag
        if " - " in raw_title:
            left, right = raw_title.split(" - ", 1)
            left_clean = left.strip()
            right_clean = right.strip()
            if left_clean and right_clean:
                # Use split when uploader looks generic or matches the left part
                uploader_norm = _TOPIC_SUFFIX.sub("", raw_uploader).lower()
                if not author or uploader_norm in left_clean.lower() or left_clean.lower() in uploader_norm:
                    author = left_clean
                    title = right_clean

    # Clean common YouTube auto-generated suffixes
    author = _TOPIC_SUFFIX.sub("", author).strip()
    if len(author) > 4 and _VEVO_SUFFIX.search(author):
        author = _VEVO_SUFFIX.sub("", author).strip()

    title = _NOISE_BRACKETS.sub("", title).strip()

    # Keep only primary artist if comma-separated list is excessively long
    clean_title = sanitize_filename_part(title, fallback="Audio")
    clean_author = sanitize_filename_part(author, fallback="Artiste")

    return clean_title, clean_author, raw_album


def build_mp3_filename(title: str, author: str) -> str:
    """Strictly format MP3 download filename as 'Titre-Auteur.mp3'."""
    safe_title = sanitize_filename_part(title, fallback="Audio")
    safe_author = sanitize_filename_part(author, fallback="Artiste")
    return f"{safe_title}-{safe_author}.mp3"


def build_mp4_filename(title: str, author: str, quality: str) -> str:
    """Format MP4 download filename safely."""
    safe_title = sanitize_filename_part(title, fallback="Video")
    safe_author = sanitize_filename_part(author, fallback="Auteur")
    return f"{safe_title}-{safe_author}-{quality}.mp4"


def estimate_mp3_size_mb(duration: Optional[float]) -> Optional[float]:
    """Estimate MP3 size in MB based on calibrated ~136 kbps + ~150 KB cover overhead."""
    if not duration or duration <= 0:
        return None
    audio_bytes = (MP3_ESTIMATED_BITRATE_KBPS * 1000 / 8) * duration
    cover_overhead_bytes = 150 * 1024
    total_mb = (audio_bytes + cover_overhead_bytes) / (1024 * 1024)
    return round(total_mb, 2)


def _format_size_bytes(fmt: Dict[str, Any], duration: Optional[float]) -> Optional[float]:
    """Estimate a single yt-dlp format's byte size from filesize, filesize_approx, or bitrate."""
    for key in ("filesize", "filesize_approx"):
        val = fmt.get(key)
        if isinstance(val, (int, float)) and val > 0:
            return float(val)

    if duration and duration > 0:
        tbr = fmt.get("tbr")
        vbr = fmt.get("vbr")
        abr = fmt.get("abr")
        bitrate_kbps: Optional[float] = None
        if isinstance(tbr, (int, float)) and tbr > 0:
            bitrate_kbps = float(tbr)
        else:
            parts = [float(x) for x in (vbr, abr) if isinstance(x, (int, float)) and x > 0]
            if parts:
                bitrate_kbps = sum(parts)
        if bitrate_kbps:
            return (bitrate_kbps * 1000.0 / 8.0) * float(duration)

    return None


def _pick_best_audio_bytes(formats: List[Dict[str, Any]], duration: Optional[float]) -> float:
    """Estimate the best audio stream size in bytes for video-only DASH formats."""
    audio_only = [
        f for f in formats
        if f.get("vcodec") in (None, "none") and f.get("acodec") not in (None, "none")
    ]
    if not audio_only:
        return (128 * 1000.0 / 8.0) * float(duration or 0)

    # Prefer m4a / aac around 128k, else highest abr
    audio_only.sort(
        key=lambda f: (
            1 if f.get("ext") == "m4a" else 0,
            float(f.get("abr") or f.get("tbr") or 0),
        ),
        reverse=True,
    )
    best = audio_only[0]
    size = _format_size_bytes(best, duration)
    if size:
        return size
    return (128 * 1000.0 / 8.0) * float(duration or 0)


def _match_video_format_for_height(
    video_formats: List[Dict[str, Any]], target_height: int
) -> Optional[Dict[str, Any]]:
    """
    Find the best video stream matching a target height bucket (360, 720, 1080).
    Uses a small tolerance so portrait/cropped videos (e.g. 720x1280 or 1080x1920)
    or slightly non-standard heights match properly using min(width, height) when portrait.
    """
    def effective_height(fmt: Dict[str, Any]) -> int:
        h = fmt.get("height") or 0
        w = fmt.get("width") or 0
        if not isinstance(h, (int, float)):
            return 0
        h_int = int(h)
        w_int = int(w) if isinstance(w, (int, float)) else 0
        # For vertical videos (Reels/Shorts/Twitter portrait), resolution label corresponds to short side
        if w_int > 0 and h_int > w_int:
            return min(h_int, w_int)
        return h_int

    tolerance_ranges = {
        360: (240, 480),
        720: (540, 820),
        1080: (900, 1200),
    }
    low, high = tolerance_ranges[target_height]

    candidates = [f for f in video_formats if low <= effective_height(f) <= high]
    if not candidates:
        return None

    # Prefer exact height match, H.264/mp4, and higher bitrate
    candidates.sort(
        key=lambda f: (
            1 if effective_height(f) == target_height else 0,
            1 if str(f.get("vcodec") or "").startswith(("avc", "h264")) else 0,
            1 if f.get("ext") == "mp4" else 0,
            float(f.get("tbr") or f.get("vbr") or 0),
        ),
        reverse=True,
    )
    return candidates[0]


def compute_mp4_qualities(info: Dict[str, Any]) -> Tuple[List[MP4QualityOption], str]:
    """
    Compute availability and estimated file size (in MB) for 360p, 720p, and 1080p.
    Default selection is 720p (neutral position per cdc.txt) when available,
    otherwise falls back to the highest available option (or 720p if none detected).
    """
    formats = info.get("formats") or []
    duration = info.get("duration")

    video_formats = [
        f for f in formats
        if f.get("vcodec") not in (None, "none") and (f.get("height") or 0) > 0
    ]

    best_audio_bytes = _pick_best_audio_bytes(formats, duration)

    options: List[MP4QualityOption] = []
    for label, target_height in TARGET_QUALITIES:
        matched = _match_video_format_for_height(video_formats, target_height)
        if matched is None:
            options.append(
                MP4QualityOption(
                    quality=label,  # type: ignore[arg-type]
                    height=target_height,
                    available=False,
                    estimated_mb=None,
                    is_default=False,
                )
            )
            continue

        video_bytes = _format_size_bytes(matched, duration)
        has_audio = matched.get("acodec") not in (None, "none")

        total_bytes: Optional[float] = None
        if video_bytes is not None:
            total_bytes = video_bytes if has_audio else video_bytes + best_audio_bytes

        estimated_mb = round(total_bytes / (1024 * 1024), 2) if total_bytes else None
        options.append(
            MP4QualityOption(
                quality=label,  # type: ignore[arg-type]
                height=target_height,
                available=True,
                estimated_mb=estimated_mb,
                is_default=False,
            )
        )

    # Neutral default is 720p per cdc.txt
    default_quality = "720p"
    available_map = {opt.quality: opt for opt in options if opt.available}
    if "720p" in available_map:
        default_quality = "720p"
    elif "1080p" in available_map:
        default_quality = "1080p"
    elif "360p" in available_map:
        default_quality = "360p"

    for opt in options:
        if opt.quality == default_quality:
            opt.is_default = True

    return options, default_quality
