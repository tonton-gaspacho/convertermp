import pytest

from app.services.url_parser import UnsupportedURLError, parse_media_url


@pytest.mark.parametrize(
    "url,expected_platform,expected_format",
    [
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "youtube", "mp3"),
        ("https://youtu.be/dQw4w9WgXcQ", "youtube", "mp3"),
        ("https://music.youtube.com/watch?v=abc123", "youtube", "mp3"),
        ("https://www.instagram.com/reel/C9abc123/", "instagram", "mp4"),
        ("https://www.instagram.com/reels/C9abc123/", "instagram", "mp4"),
        ("https://instagram.com/p/C9abc123/", "instagram", "mp3"),
        ("https://twitter.com/user/status/1234567890", "twitter", "mp4"),
        ("https://x.com/user/status/1234567890", "twitter", "mp4"),
        ("https://mobile.twitter.com/user/status/1234567890", "twitter", "mp4"),
        ("https://fxtwitter.com/user/status/1234567890", "twitter", "mp4"),
        ("x.com/user/status/1234567890", "twitter", "mp4"),
    ],
)
def test_parse_supported_urls(url, expected_platform, expected_format):
    parsed = parse_media_url(url)
    assert parsed.platform == expected_platform
    assert parsed.recommended_format == expected_format
    assert parsed.normalized_url.startswith("http")


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "   ",
        "https://vimeo.com/123456",
        "https://example.com/video.mp4",
        "not a url at all",
    ],
)
def test_parse_unsupported_urls(bad_url):
    with pytest.raises(UnsupportedURLError):
        parse_media_url(bad_url)
