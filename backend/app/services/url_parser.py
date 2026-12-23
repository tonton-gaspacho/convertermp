from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse

from app.models import FormatType, PlatformType


YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
}

INSTAGRAM_HOSTS = {
    "instagram.com",
    "www.instagram.com",
    "m.instagram.com",
    "instagr.am",
}

TWITTER_HOSTS = {
    "twitter.com",
    "www.twitter.com",
    "mobile.twitter.com",
    "m.twitter.com",
    "x.com",
    "www.x.com",
    "mobile.x.com",
    "fxtwitter.com",
    "vxtwitter.com",
    "fixupx.com",
}


class UnsupportedURLError(ValueError):
    """Raised when the provided URL is invalid or from an unsupported platform."""


@dataclass(frozen=True)
class ParsedURL:
    normalized_url: str
    platform: PlatformType
    recommended_format: FormatType


def parse_media_url(raw_url: str) -> ParsedURL:
    """Validate a media URL and detect its platform and recommended format."""
    cleaned = (raw_url or "").strip()
    if not cleaned:
        raise UnsupportedURLError("Veuillez saisir un lien vidéo ou audio.")

    if not cleaned.startswith(("http://", "https://")):
        cleaned = f"https://{cleaned}"

    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise UnsupportedURLError("Le format du lien est invalide.")

    host = parsed.hostname.lower() if parsed.hostname else ""
    if not host:
        raise UnsupportedURLError("Impossible de détecter le domaine du lien.")

    if host in YOUTUBE_HOSTS:
        platform: PlatformType = "youtube"
        recommended: FormatType = "mp3"
    elif host in INSTAGRAM_HOSTS:
        platform = "instagram"
        path_lower = (parsed.path or "").lower()
        is_reel = "/reel/" in path_lower or "/reels/" in path_lower
        recommended = "mp4" if is_reel else "mp3"
    elif host in TWITTER_HOSTS:
        platform = "twitter"
        recommended = "mp4"
    else:
        raise UnsupportedURLError(
            "Plateforme non supportée. Utilisez un lien YouTube, Instagram ou Twitter / X."
        )

    return ParsedURL(
        normalized_url=cleaned,
        platform=platform,
        recommended_format=recommended,
    )
