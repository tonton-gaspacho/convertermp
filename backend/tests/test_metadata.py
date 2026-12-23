from app.services.metadata import (
    build_mp3_filename,
    compute_mp4_qualities,
    estimate_mp3_size_mb,
    extract_title_and_author,
)


def test_mp3_filename_strict_format_and_sanitization():
    filename = build_mp3_filename('Bad: Reputation / <Live>?', 'Joan* Jett | "The Blackhearts"')
    assert filename == "Bad Reputation Live-Joan Jett The Blackhearts.mp3"
    assert filename.endswith(".mp3")
    for forbidden in '<>:"/\\|?*':
        assert forbidden not in filename


def test_extract_title_and_author_from_music_metadata():
    info = {
        "track": "Bad Reputation",
        "artist": "Joan Jett & The Blackhearts - Topic",
        "album": "Bad Reputation",
        "title": "Bad Reputation",
        "uploader": "Joan Jett & The Blackhearts - Topic",
    }
    title, author, album = extract_title_and_author(info)
    assert title == "Bad Reputation"
    assert author == "Joan Jett & The Blackhearts"
    assert album == "Bad Reputation"
    assert build_mp3_filename(title, author) == "Bad Reputation-Joan Jett & The Blackhearts.mp3"


def test_extract_title_and_author_strips_noise_brackets():
    info = {
        "title": "Joan Jett - Bad Reputation (Official Music Video)",
        "uploader": "Joan JettVEVO",
    }
    title, author, _ = extract_title_and_author(info)
    assert title == "Bad Reputation"
    assert author == "Joan Jett"
    assert build_mp3_filename(title, author) == "Bad Reputation-Joan Jett.mp3"


def test_extract_title_and_author_splits_artist_title_on_label_channel():
    info = {
        "title": "Frankie Valli - Can't Take My Eyes Off You (Official Audio)",
        "uploader": "RHINO",
        "channel": "RHINO",
    }
    title, author, _ = extract_title_and_author(info)
    assert title == "Can't Take My Eyes Off You"
    assert author == "Frankie Valli"
    assert build_mp3_filename(title, author) == "Can't Take My Eyes Off You-Frankie Valli.mp3"


def test_estimate_mp3_size_matches_reference_order_of_magnitude():
    # Reference file: exemple/Bad Reputation-Joan Jett.mp3 -> 167.16s, ~2.87 MiB (3.01 MB)
    est = estimate_mp3_size_mb(167.16)
    assert est is not None
    assert 2.5 <= est <= 3.3


def test_compute_mp4_qualities_with_filesize_approx_and_tbr():
    info = {
        "duration": 100.0,
        "formats": [
            # Audio-only stream (~1.6 MB)
            {"vcodec": "none", "acodec": "mp4a.40.2", "ext": "m4a", "abr": 128, "filesize": 1_600_000},
            # 360p combined stream with exact filesize
            {"vcodec": "avc1.42001E", "acodec": "mp4a.40.2", "ext": "mp4", "height": 360, "width": 640, "filesize": 5_242_880},
            # 720p video-only stream with filesize_approx
            {"vcodec": "avc1.4d401f", "acodec": "none", "ext": "mp4", "height": 720, "width": 1280, "filesize_approx": 15_000_000},
            # 1080p video-only stream with only tbr (4000 kbps * 100s / 8 = 50 MB + 1.6 MB audio)
            {"vcodec": "avc1.640028", "acodec": "none", "ext": "mp4", "height": 1080, "width": 1920, "tbr": 4000},
        ],
    }
    options, default_q = compute_mp4_qualities(info)
    assert default_q == "720p"
    by_q = {o.quality: o for o in options}

    assert by_q["360p"].available is True
    assert by_q["360p"].estimated_mb == 5.0

    assert by_q["720p"].available is True
    assert by_q["720p"].is_default is True
    assert by_q["720p"].estimated_mb == round((15_000_000 + 1_600_000) / (1024 * 1024), 2)

    assert by_q["1080p"].available is True
    expected_1080_bytes = (4000 * 1000 / 8) * 100.0 + 1_600_000
    assert by_q["1080p"].estimated_mb == round(expected_1080_bytes / (1024 * 1024), 2)


def test_compute_mp4_qualities_marks_unavailable_and_handles_portrait():
    info = {
        "duration": 30.0,
        "formats": [
            # Portrait 720x1280 Reel (short side = 720 -> 720p)
            {"vcodec": "avc1", "acodec": "mp4a", "ext": "mp4", "width": 720, "height": 1280, "filesize": 6_291_456},
        ],
    }
    options, default_q = compute_mp4_qualities(info)
    by_q = {o.quality: o for o in options}
    assert default_q == "720p"
    assert by_q["360p"].available is False
    assert by_q["720p"].available is True
    assert by_q["720p"].estimated_mb == 6.0
    assert by_q["1080p"].available is False
