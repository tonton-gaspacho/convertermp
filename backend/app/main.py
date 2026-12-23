from __future__ import annotations

import shutil
from pathlib import Path
from urllib.parse import quote

import yt_dlp
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_allowed_origins, get_cookies_file
from app.models import (
    ConvertRequest,
    ConvertStartResponse,
    InspectRequest,
    InspectResponse,
    JobStatusResponse,
)
from app.services.converter import (
    MediaExtractionError,
    inspect_url,
    job_manager,
    start_conversion,
)
from app.services.url_parser import UnsupportedURLError

app = FastAPI(
    title="Full Converter API",
    description="API REST de conversion audio/vidéo (YouTube, Instagram, Twitter/X) en MP3 tagué ou MP4 H.264/AAC.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


@app.get("/api/health")
def health_check() -> dict:
    cookies_file = get_cookies_file()
    cookie_entries = 0
    if cookies_file and cookies_file.exists():
        cookie_entries = sum(
            1
            for line in cookies_file.read_text(encoding="utf-8", errors="ignore").splitlines()
            if line.strip() and not line.strip().startswith("#")
        )
    return {
        "status": "ok",
        "service": "full-converter-backend",
        "ffmpeg_available": shutil.which("ffmpeg") is not None,
        "deno_available": shutil.which("deno") is not None,
        "cookies_configured": cookies_file is not None,
        "cookie_entries": cookie_entries,
        "yt_dlp_version": yt_dlp.version.__version__,
    }


@app.post("/api/inspect", response_model=InspectResponse)
def api_inspect(payload: InspectRequest) -> InspectResponse:
    try:
        return inspect_url(payload.url)
    except UnsupportedURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except MediaExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Erreur interne : {exc}") from exc


@app.post("/api/convert", response_model=ConvertStartResponse)
def api_convert(payload: ConvertRequest) -> ConvertStartResponse:
    try:
        job = start_conversion(payload.url, payload.format, payload.quality)
        return ConvertStartResponse(job_id=job.job_id, status=job.status)
    except UnsupportedURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Erreur lors du démarrage : {exc}") from exc


@app.get("/api/jobs/{job_id}", response_model=JobStatusResponse)
def api_job_status(job_id: str) -> JobStatusResponse:
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Tâche de conversion introuvable ou expirée.")

    download_url = f"/api/jobs/{job.job_id}/download" if job.status == "ready" else None
    return JobStatusResponse(
        job_id=job.job_id,
        status=job.status,
        progress=job.progress,
        message=job.message,
        filename=job.filename,
        file_size_bytes=job.file_size_bytes,
        download_url=download_url,
        error=job.error,
    )


@app.get("/api/jobs/{job_id}/download")
def api_job_download(job_id: str) -> FileResponse:
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Fichier introuvable ou expiré.")
    if job.status != "ready" or not job.output_path or not job.output_path.exists():
        raise HTTPException(status_code=409, detail="Le fichier n'est pas encore prêt.")

    filename = job.filename or job.output_path.name
    media_type = "audio/mpeg" if filename.lower().endswith(".mp3") else "video/mp4"
    ascii_fallback = filename.encode("ascii", "ignore").decode("ascii") or (
        "audio.mp3" if media_type == "audio/mpeg" else "video.mp4"
    )
    utf8_encoded = quote(filename)

    return FileResponse(
        path=str(job.output_path),
        media_type=media_type,
        headers={
            "Content-Disposition": (
                f'attachment; filename="{ascii_fallback}"; filename*=UTF-8\'\'{utf8_encoded}'
            )
        },
    )


FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
