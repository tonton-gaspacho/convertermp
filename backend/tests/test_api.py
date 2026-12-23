from fastapi.testclient import TestClient

from app.main import app
from app.services import converter

client = TestClient(app)


def test_health_endpoint_and_cors_header():
    res = client.get(
        "/api/health",
        headers={"Origin": "https://tonton-gaspacho.github.io"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert res.headers.get("access-control-allow-origin") == "https://tonton-gaspacho.github.io"


def test_root_serves_local_frontend():
    res = client.get("/")
    assert res.status_code == 200
    assert "Full Converter" in res.text


def test_inspect_twitter_recommends_mp4(monkeypatch):
    fake_info = {
        "title": "Demo clip",
        "uploader": "gaspacho",
        "duration": 20.0,
        "thumbnail": "https://pbs.twimg.com/media/example.jpg",
        "formats": [
            {"vcodec": "avc1", "acodec": "mp4a", "ext": "mp4", "width": 1280, "height": 720, "filesize": 4_194_304},
        ],
    }
    monkeypatch.setattr(converter, "extract_media_info", lambda url: fake_info)

    res = client.post("/api/inspect", json={"url": "https://x.com/gaspacho/status/123456"})
    assert res.status_code == 200
    data = res.json()
    assert data["platform"] == "twitter"
    assert data["recommended_format"] == "mp4"
    assert data["default_mp4_quality"] == "720p"
    assert data["mp3_filename"] == "Demo clip-gaspacho.mp3"


def test_inspect_invalid_url_returns_400():
    res = client.post("/api/inspect", json={"url": "https://unsupported-domain.org/video"})
    assert res.status_code == 400


def test_inspect_private_video_returns_422(monkeypatch):
    def raise_private(_url):
        raise converter.MediaExtractionError("Cette vidéo est privée ou nécessite une connexion.")

    monkeypatch.setattr(converter, "extract_media_info", raise_private)
    res = client.post("/api/inspect", json={"url": "https://www.youtube.com/watch?v=private123"})
    assert res.status_code == 422
    assert "privée" in res.json()["detail"]


def test_get_cookies_file_from_env(monkeypatch, tmp_path):
    from app import config

    monkeypatch.setattr(config, "TEMP_ROOT", tmp_path)
    monkeypatch.delenv("YOUTUBE_COOKIES", raising=False)
    monkeypatch.delenv("YTDLP_COOKIES", raising=False)
    assert config.get_cookies_file() is None

    sample = "# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t0\tPREF\ttz=UTC"
    monkeypatch.setenv("YOUTUBE_COOKIES", sample)
    path = config.get_cookies_file()
    assert path is not None
    assert path.exists()
    assert "PREF" in path.read_text(encoding="utf-8")
