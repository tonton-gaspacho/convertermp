from __future__ import annotations

import io
from pathlib import Path
from typing import Optional

import httpx
from mutagen.id3 import APIC, ID3, ID3NoHeaderError, TALB, TIT2, TPE1
from PIL import Image

from app.config import COVER_SIZE


def prepare_square_cover(image_bytes: bytes, size: tuple[int, int] = COVER_SIZE) -> bytes:
    """
    Center-crop an arbitrary image (e.g. 16:9 YouTube thumbnail) to a 1:1 square
    and resize it to 500x500 JPEG, matching the reference MP3's 500x500 cover art.
    """
    with Image.open(io.BytesIO(image_bytes)) as img:
        rgb = img.convert("RGB")
        width, height = rgb.size
        side = min(width, height)
        left = (width - side) // 2
        top = (height - side) // 2
        cropped = rgb.crop((left, top, left + side, top + side))
        resized = cropped.resize(size, Image.Resampling.LANCZOS)

        out = io.BytesIO()
        resized.save(out, format="JPEG", quality=88, optimize=True)
        return out.getvalue()


def download_cover_bytes(thumbnail_url: str, timeout: float = 15.0) -> Optional[bytes]:
    """Fetch a thumbnail image from URL and return raw bytes, or None on failure."""
    if not thumbnail_url:
        return None
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            response = client.get(thumbnail_url)
            response.raise_for_status()
            return response.content
    except Exception:
        return None


def embed_mp3_tags(
    mp3_path: Path,
    title: str,
    author: str,
    album: Optional[str] = None,
    cover_image_bytes: Optional[bytes] = None,
) -> None:
    """
    Write ID3v2.3 tags (TIT2, TPE1, TALB, APIC) to an MP3 file.
    ID3v2.3 is used for maximum compatibility across Windows Explorer, iOS, Android, and car stereos.
    """
    try:
        tags = ID3(str(mp3_path))
    except ID3NoHeaderError:
        tags = ID3()

    tags.delall("TIT2")
    tags.delall("TPE1")
    tags.delall("TALB")
    tags.delall("APIC")

    tags.add(TIT2(encoding=3, text=title))
    tags.add(TPE1(encoding=3, text=author))
    if album:
        tags.add(TALB(encoding=3, text=album))

    if cover_image_bytes:
        square_jpeg = prepare_square_cover(cover_image_bytes)
        tags.add(
            APIC(
                encoding=3,
                mime="image/jpeg",
                type=3,  # Front cover
                desc="Cover (front)",
                data=square_jpeg,
            )
        )

    tags.save(str(mp3_path), v2_version=3)
