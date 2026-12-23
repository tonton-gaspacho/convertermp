import io
import shutil
import subprocess
from pathlib import Path

import pytest
from mutagen.id3 import ID3
from PIL import Image

from app.config import MP3_CHANNELS, MP3_SAMPLE_RATE, MP3_VBR_QUALITY
from app.services.tagger import embed_mp3_tags, prepare_square_cover


def _make_sample_16_9_image() -> bytes:
    img = Image.new("RGB", (1280, 720), color=(99, 102, 241))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_prepare_square_cover_crops_to_500x500_jpeg():
    raw = _make_sample_16_9_image()
    result = prepare_square_cover(raw)
    with Image.open(io.BytesIO(result)) as out:
        assert out.format == "JPEG"
        assert out.size == (500, 500)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_embed_mp3_tags_writes_id3v2_and_apic(tmp_path: Path):
    mp3_path = tmp_path / "Bad Reputation-Joan Jett.mp3"
    # Generate a 1-second silent MP3 matching the calibrated audio profile
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=44100:cl=stereo",
            "-t",
            "1",
            "-ar",
            str(MP3_SAMPLE_RATE),
            "-ac",
            str(MP3_CHANNELS),
            "-c:a",
            "libmp3lame",
            "-q:a",
            MP3_VBR_QUALITY,
            str(mp3_path),
        ],
        check=True,
        capture_output=True,
    )

    cover = _make_sample_16_9_image()
    embed_mp3_tags(
        mp3_path=mp3_path,
        title="Bad Reputation",
        author="Joan Jett",
        album="Bad Reputation",
        cover_image_bytes=cover,
    )

    tags = ID3(str(mp3_path))
    assert str(tags["TIT2"]) == "Bad Reputation"
    assert str(tags["TPE1"]) == "Joan Jett"
    assert str(tags["TALB"]) == "Bad Reputation"

    apics = tags.getall("APIC")
    assert len(apics) == 1
    assert apics[0].mime == "image/jpeg"
    assert apics[0].type == 3
    with Image.open(io.BytesIO(apics[0].data)) as embedded:
        assert embedded.size == (500, 500)
