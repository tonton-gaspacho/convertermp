from __future__ import annotations

import shutil
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Optional

import yt_dlp

from app.config import (
    JOB_TTL_SECONDS,
    MP3_CHANNELS,
    MP3_SAMPLE_RATE,
    MP3_VBR_QUALITY,
    TEMP_ROOT,
    get_cookies_file,
)
from app.models import FormatType, InspectResponse, JobStatusType
from app.services.metadata import (
    build_mp3_filename,
    build_mp4_filename,
    compute_mp4_qualities,
    estimate_mp3_size_mb,
    extract_title_and_author,
)
from app.services.tagger import download_cover_bytes, embed_mp3_tags
from app.services.url_parser import parse_media_url


class MediaExtractionError(RuntimeError):
    """Raised when yt-dlp cannot inspect or download the media."""


@dataclass
class ConversionJob:
    job_id: str
    url: str
    format: FormatType
    quality: str
    status: JobStatusType = "queued"
    progress: int = 0
    message: str = "En attente..."
    filename: Optional[str] = None
    output_path: Optional[Path] = None
    work_dir: Optional[Path] = None
    file_size_bytes: Optional[int] = None
    error: Optional[str] = None
    created_at: float = field(default_factory=time.time)


class JobManager:
    """Thread-safe in-memory job registry with automatic temporary file cleanup."""

    def __init__(self) -> None:
        self._jobs: Dict[str, ConversionJob] = {}
        self._info_cache: Dict[str, tuple[float, Dict[str, Any]]] = {}
        self._lock = threading.Lock()
        TEMP_ROOT.mkdir(parents=True, exist_ok=True)

    def get_cached_info(self, url: str, max_age_seconds: float = 300.0) -> Optional[Dict[str, Any]]:
        now = time.time()
        with self._lock:
            entry = self._info_cache.get(url)
            if entry and (now - entry[0]) <= max_age_seconds:
                return entry[1]
            self._info_cache.pop(url, None)
            return None

    def set_cached_info(self, url: str, info: Dict[str, Any]) -> None:
        with self._lock:
            self._info_cache[url] = (time.time(), info)

    def create_job(self, url: str, fmt: FormatType, quality: str) -> ConversionJob:
        self.cleanup_expired()
        job_id = uuid.uuid4().hex[:12]
        work_dir = TEMP_ROOT / job_id
        work_dir.mkdir(parents=True, exist_ok=True)
        job = ConversionJob(
            job_id=job_id,
            url=url,
            format=fmt,
            quality=quality,
            work_dir=work_dir,
        )
        with self._lock:
            self._jobs[job_id] = job
        return job

    def get_job(self, job_id: str) -> Optional[ConversionJob]:
        with self._lock:
            return self._jobs.get(job_id)

    def update_job(
        self,
        job_id: str,
        *,
        status: Optional[JobStatusType] = None,
        progress: Optional[int] = None,
        message: Optional[str] = None,
        filename: Optional[str] = None,
        output_path: Optional[Path] = None,
        file_size_bytes: Optional[int] = None,
        error: Optional[str] = None,
    ) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            if status is not None:
                job.status = status
            if progress is not None:
                job.progress = max(0, min(100, int(progress)))
            if message is not None:
                job.message = message
            if filename is not None:
                job.filename = filename
            if output_path is not None:
                job.output_path = output_path
            if file_size_bytes is not None:
                job.file_size_bytes = file_size_bytes
            if error is not None:
                job.error = error

    def cleanup_expired(self) -> None:
        now = time.time()
        expired_ids = []
        with self._lock:
            for job_id, job in self._jobs.items():
                if now - job.created_at > JOB_TTL_SECONDS:
                    expired_ids.append(job_id)
            for job_id in expired_ids:
                job = self._jobs.pop(job_id, None)
                if job and job.work_dir and job.work_dir.exists():
                    shutil.rmtree(job.work_dir, ignore_errors=True)


job_manager = JobManager()


def _humanize_yt_dlp_error(exc: Exception) -> str:
    msg = str(exc).lower()
    if "private video" in msg or "sign in" in msg or "login required" in msg:
        return "Cette vidéo est privée ou nécessite une connexion."
    if "video unavailable" in msg or "not available" in msg or "removed" in msg:
        return "Cette vidéo est indisponible ou a été supprimée."
    if "age" in msg and "confirm" in msg:
        return "Cette vidéo est soumise à une limite d'âge et ne peut pas être téléchargée."
    if "nsfw" in msg or "protected" in msg:
        return "Ce contenu est protégé et inaccessible sans authentification."
    return f"Impossible de récupérer le média : {str(exc).splitlines()[0]}"


def _base_ydl_opts() -> Dict[str, Any]:
    opts: Dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 25,
        "retries": 3,
        "concurrent_fragment_downloads": 4,
    }
    cookies_file = get_cookies_file()
    if cookies_file:
        opts["cookiefile"] = str(cookies_file)
    return opts


def extract_media_info(url: str, *, use_cache: bool = False) -> Dict[str, Any]:
    """Fetch metadata from yt-dlp without downloading the media."""
    if use_cache:
        cached = job_manager.get_cached_info(url)
        if cached is not None:
            return cached

    base_opts = {**_base_ydl_opts(), "skip_download": True, "quiet": False, "no_warnings": False}
    has_cookies = "cookiefile" in base_opts
    fallback_clients = ["web", "mweb", "tv"] if has_cookies else ["tv", "mweb", "android_vr", "web"]
    attempts = [
        base_opts,
        {
            **base_opts,
            "extractor_args": {"youtube": {"player_client": fallback_clients}},
        },
    ]
    last_exc: Optional[Exception] = None
    for ydl_opts in attempts:
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                if not info:
                    raise MediaExtractionError("Aucune métadonnée trouvée pour ce lien.")
                # If yt-dlp returned a playlist-like wrapper with entries, pick the first entry
                if "entries" in info and info["entries"]:
                    info = next((e for e in info["entries"] if e), info)
                job_manager.set_cached_info(url, info)
                return info
        except MediaExtractionError:
            raise
        except Exception as exc:
            last_exc = exc
            if "failed to extract any player response" not in str(exc).lower():
                break
    raise MediaExtractionError(_humanize_yt_dlp_error(last_exc or RuntimeError("Erreur inconnue"))) from last_exc


def inspect_url(raw_url: str) -> InspectResponse:
    """Validate URL, inspect media via yt-dlp, and build the structured API response."""
    parsed = parse_media_url(raw_url)
    info = extract_media_info(parsed.normalized_url)

    title, author, album = extract_title_and_author(info)
    duration = info.get("duration")
    thumbnail_url = info.get("thumbnail")
    if not thumbnail_url and info.get("thumbnails"):
        thumbnail_url = info["thumbnails"][-1].get("url")

    mp3_filename = build_mp3_filename(title, author)
    mp3_estimated_mb = estimate_mp3_size_mb(duration)
    mp4_qualities, default_mp4_quality = compute_mp4_qualities(info)

    return InspectResponse(
        url=parsed.normalized_url,
        platform=parsed.platform,
        recommended_format=parsed.recommended_format,
        title=title,
        author=author,
        album=album,
        duration=float(duration) if duration else None,
        thumbnail_url=thumbnail_url,
        mp3_filename=mp3_filename,
        mp3_estimated_mb=mp3_estimated_mb,
        mp4_qualities=mp4_qualities,
        default_mp4_quality=default_mp4_quality,  # type: ignore[arg-type]
    )


def _run_ffmpeg(args: list[str]) -> None:
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        err = proc.stderr.strip() or "Erreur FFmpeg inconnue."
        raise RuntimeError(f"Échec de conversion FFmpeg : {err}")


def _probe_video_audio_codecs(file_path: Path) -> tuple[str, str]:
    """Return (video_codec, audio_codec) using ffprobe, or ('', '') on error."""
    try:
        v_proc = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=codec_name",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(file_path),
            ],
            capture_output=True,
            text=True,
        )
        a_proc = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "a:0",
                "-show_entries",
                "stream=codec_name",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(file_path),
            ],
            capture_output=True,
            text=True,
        )
        return v_proc.stdout.strip().lower(), a_proc.stdout.strip().lower()
    except Exception:
        return "", ""


def run_conversion_job(job_id: str) -> None:
    """Execute download, ffmpeg transcoding/remuxing, and ID3 tagging in a worker thread."""
    job = job_manager.get_job(job_id)
    if not job or not job.work_dir:
        return

    work_dir = job.work_dir
    try:
        job_manager.update_job(
            job_id,
            status="downloading",
            progress=5,
            message="Analyse des métadonnées...",
        )
        parsed = parse_media_url(job.url)
        info = extract_media_info(parsed.normalized_url, use_cache=True)
        title, author, album = extract_title_and_author(info)
        thumbnail_url = info.get("thumbnail")
        if not thumbnail_url and info.get("thumbnails"):
            thumbnail_url = info["thumbnails"][-1].get("url")

        def progress_hook(d: Dict[str, Any]) -> None:
            if d.get("status") == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                downloaded = d.get("downloaded_bytes") or 0
                if total > 0:
                    pct = int(10 + (downloaded / total) * 55)
                    job_manager.update_job(
                        job_id,
                        status="downloading",
                        progress=min(pct, 65),
                        message="Téléchargement du flux source...",
                    )
            elif d.get("status") == "finished":
                job_manager.update_job(
                    job_id,
                    status="processing",
                    progress=70,
                    message="Conversion en cours...",
                )

        if job.format == "mp3":
            final_filename = build_mp3_filename(title, author)
            raw_template = str(work_dir / "source.%(ext)s")
            ydl_opts = {
                **_base_ydl_opts(),
                "format": "bestaudio/best",
                "outtmpl": raw_template,
                "progress_hooks": [progress_hook],
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([parsed.normalized_url])

            downloaded_files = [p for p in work_dir.glob("source.*") if p.is_file()]
            if not downloaded_files:
                raise RuntimeError("Le fichier audio source n'a pas pu être téléchargé.")
            source_file = downloaded_files[0]

            job_manager.update_job(
                job_id,
                status="processing",
                progress=75,
                message="Encodage MP3 (44.1 kHz, ~136 kbps)...",
            )
            output_path = work_dir / final_filename
            _run_ffmpeg(
                [
                    "-i",
                    str(source_file),
                    "-vn",
                    "-ar",
                    str(MP3_SAMPLE_RATE),
                    "-ac",
                    str(MP3_CHANNELS),
                    "-c:a",
                    "libmp3lame",
                    "-q:a",
                    MP3_VBR_QUALITY,
                    str(output_path),
                ]
            )

            job_manager.update_job(
                job_id,
                status="tagging",
                progress=90,
                message="Intégration de la pochette et des tags ID3...",
            )
            cover_bytes = download_cover_bytes(thumbnail_url) if thumbnail_url else None
            embed_mp3_tags(
                mp3_path=output_path,
                title=title,
                author=author,
                album=album or title,
                cover_image_bytes=cover_bytes,
            )

        else:
            target_height = int(job.quality.replace("p", ""))
            final_filename = build_mp4_filename(title, author, job.quality)
            raw_template = str(work_dir / "source.%(ext)s")

            # Prefer H.264 + AAC MP4 streams at or below target height for speed & compatibility
            fmt_selector = (
                f"bestvideo[height<={target_height}][vcodec^=avc1]+bestaudio[acodec^=mp4a]/"
                f"bestvideo[height<={target_height}]+bestaudio/"
                f"best[height<={target_height}]/best"
            )
            ydl_opts = {
                **_base_ydl_opts(),
                "format": fmt_selector,
                "merge_output_format": "mp4",
                "outtmpl": raw_template,
                "progress_hooks": [progress_hook],
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([parsed.normalized_url])

            downloaded_files = [p for p in work_dir.glob("source.*") if p.is_file()]
            if not downloaded_files:
                raise RuntimeError("Le fichier vidéo source n'a pas pu être téléchargé.")
            source_file = downloaded_files[0]

            job_manager.update_job(
                job_id,
                status="processing",
                progress=80,
                message=f"Finalisation MP4 {job.quality} (H.264 / AAC)...",
            )
            output_path = work_dir / final_filename
            vcodec, acodec = _probe_video_audio_codecs(source_file)

            if vcodec == "h264" and acodec in ("aac", ""):
                # Fast remux with faststart for instant mobile/web playback
                _run_ffmpeg(
                    [
                        "-i",
                        str(source_file),
                        "-c:v",
                        "copy",
                        "-c:a",
                        "copy" if acodec == "aac" else "aac",
                        "-movflags",
                        "+faststart",
                        str(output_path),
                    ]
                )
            else:
                # Universal transcode to H.264 / AAC
                _run_ffmpeg(
                    [
                        "-i",
                        str(source_file),
                        "-c:v",
                        "libx264",
                        "-preset",
                        "veryfast",
                        "-crf",
                        "23",
                        "-pix_fmt",
                        "yuv420p",
                        "-c:a",
                        "aac",
                        "-b:a",
                        "128k",
                        "-movflags",
                        "+faststart",
                        str(output_path),
                    ]
                )

        size_bytes = output_path.stat().st_size
        job_manager.update_job(
            job_id,
            status="ready",
            progress=100,
            message="Prêt au téléchargement !",
            filename=final_filename,
            output_path=output_path,
            file_size_bytes=size_bytes,
        )
    except Exception as exc:
        job_manager.update_job(
            job_id,
            status="error",
            progress=0,
            message="Échec de la conversion.",
            error=_humanize_yt_dlp_error(exc) if isinstance(exc, yt_dlp.utils.DownloadError) else str(exc),
        )


def start_conversion(url: str, fmt: FormatType, quality: str) -> ConversionJob:
    """Create a job and launch conversion in a background daemon thread."""
    parse_media_url(url)
    job = job_manager.create_job(url=url, fmt=fmt, quality=quality)
    thread = threading.Thread(target=run_conversion_job, args=(job.job_id,), daemon=True)
    thread.start()
    return job
