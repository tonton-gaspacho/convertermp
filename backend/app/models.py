from __future__ import annotations

from typing import List, Literal, Optional
from pydantic import BaseModel, Field


PlatformType = Literal["youtube", "instagram", "twitter"]
FormatType = Literal["mp3", "mp4"]
JobStatusType = Literal["queued", "downloading", "processing", "tagging", "ready", "error"]


class InspectRequest(BaseModel):
    url: str = Field(..., min_length=5, max_length=2048)


class MP4QualityOption(BaseModel):
    quality: Literal["360p", "720p", "1080p"]
    height: int
    available: bool
    estimated_mb: Optional[float] = None
    is_default: bool = False


class InspectResponse(BaseModel):
    url: str
    platform: PlatformType
    recommended_format: FormatType
    title: str
    author: str
    album: Optional[str] = None
    duration: Optional[float] = None
    thumbnail_url: Optional[str] = None
    mp3_filename: str
    mp3_estimated_mb: Optional[float] = None
    mp4_qualities: List[MP4QualityOption]
    default_mp4_quality: Literal["360p", "720p", "1080p"] = "720p"


class ConvertRequest(BaseModel):
    url: str = Field(..., min_length=5, max_length=2048)
    format: FormatType = "mp3"
    quality: Literal["360p", "720p", "1080p"] = "720p"


class ConvertStartResponse(BaseModel):
    job_id: str
    status: JobStatusType


class JobStatusResponse(BaseModel):
    job_id: str
    status: JobStatusType
    progress: int = Field(0, ge=0, le=100)
    message: str = ""
    filename: Optional[str] = None
    file_size_bytes: Optional[int] = None
    download_url: Optional[str] = None
    error: Optional[str] = None
