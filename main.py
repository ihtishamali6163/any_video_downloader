from __future__ import annotations

import ipaddress
import logging
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator
from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


MAX_FILES = max(1, _env_int("MAX_FILES", 20))
MAX_FILE_SIZE_MB = max(1, _env_int("MAX_FILE_SIZE_MB", 5000))
MAX_FILE_SIZE = MAX_FILE_SIZE_MB * 1024 * 1024
DOWNLOAD_TIMEOUT = max(30, _env_int("DOWNLOAD_TIMEOUT_SECONDS", 600))
COOKIES_FILE = os.getenv("COOKIES_FILE")
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "*").split(",")
    if origin.strip()
]

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
INVALID_FILENAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
EXCLUDED_SUFFIXES = {
    ".part",
    ".ytdl",
    ".tmp",
    ".temp",
    ".download",
    ".json",
    ".description",
    ".vtt",
    ".srt",
    ".ass",
}
WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}
GALLERY_FIRST_DOMAINS = {
    "instagram.com",
    "x.com",
    "twitter.com",
    "tiktok.com",
    "pinterest.com",
    "pin.it",
    "tumblr.com",
    "flickr.com",
    "pixiv.net",
    "bsky.app",
    "deviantart.com",
    "artstation.com",
    "newgrounds.com",
    "weibo.com",
}

logger = logging.getLogger("any_media_downloader")

app = FastAPI(
    title="Any Media Downloader",
    version="1.0.0",
    description="Download video, audio, images, and posts from a public URL.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
    expose_headers=["X-Media-Count"],
)


class DownloadRequest(BaseModel):
    url: str = Field(min_length=3, max_length=2048)
    mode: Literal["audio", "video", "both"] = "both"

    @field_validator("url", mode="before")
    @classmethod
    def validate_url(cls, value: str) -> str:
        if not isinstance(value, str):
            return value
        value = value.strip()
        if value.startswith("//"):
            value = f"https:{value}"
        elif "://" not in value:
            value = f"https://{value}"
        parsed = urlparse(value)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            raise ValueError("A valid http(s) URL is required.")
        if parsed.username or parsed.password:
            raise ValueError("URLs containing credentials are not allowed.")
        try:
            port = parsed.port
        except ValueError as exc:
            raise ValueError("The URL contains an invalid port.") from exc
        if port not in {None, 80, 443}:
            raise ValueError("Only ports 80 and 443 are allowed.")
        return value


def _assert_public_url(url: str) -> None:
    hostname = urlparse(url).hostname
    if not hostname:
        raise HTTPException(status_code=400, detail="Invalid URL.")

    hostname = hostname.lower().rstrip(".")
    if (
        hostname == "localhost"
        or hostname.endswith(".localhost")
        or hostname.endswith(".local")
    ):
        raise HTTPException(
            status_code=400,
            detail="Private and local network URLs are not allowed.",
        )

    try:
        addresses = socket.getaddrinfo(hostname, None)
    except socket.gaierror as exc:
        raise HTTPException(
            status_code=400,
            detail="Could not resolve the URL host.",
        ) from exc

    for address_info in addresses:
        address = address_info[4][0].split("%", 1)[0]
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            continue
        if not ip.is_global:
            raise HTTPException(
                status_code=400,
                detail="Private and local network URLs are not allowed.",
            )


def _title_from_info(info: dict | None) -> str | None:
    if not isinstance(info, dict):
        return None
    entries = info.get("entries")
    if entries:
        for entry in entries:
            if entry:
                return entry.get("title") or entry.get("id") or info.get("title")
    return info.get("title") or info.get("id")


def _ytdlp_format(mode: str) -> str:
    return {
        "audio": "ba/b",
        "video": "bv/b",
    }.get(mode, "bv*+ba/b")


def _run_ytdlp(
    url: str,
    target: Path,
    merge_format: str,
    mode: str = "both",
) -> str | None:
    target.mkdir(parents=True, exist_ok=True)
    options = {
        "paths": {"home": str(target)},
        "outtmpl": "%(title).100s [%(id)s].%(ext)s",
        "format": _ytdlp_format(mode),
        "merge_output_format": merge_format,
        "noplaylist": True,
        "playlist_items": f"1-{MAX_FILES}",
        "max_downloads": MAX_FILES,
        "max_filesize": MAX_FILE_SIZE,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "windowsfilenames": True,
        "trim_file_name": 120,
        "retries": 3,
        "fragment_retries": 3,
        "socket_timeout": 30,
        "concurrent_fragment_downloads": 4,
    }
    if COOKIES_FILE:
        options["cookiefile"] = COOKIES_FILE
    if shutil.which("node"):
        options["js_runtimes"] = {"node": {}}
    if mode == "audio" and shutil.which("ffmpeg"):
        options["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ]

    with YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)
    return _title_from_info(info)


def _download_with_ytdlp(url: str, target: Path, mode: str = "both") -> str | None:
    try:
        return _run_ytdlp(url, target, "mp4", mode)
    except DownloadError as exc:
        message = str(exc).lower()
        if not any(
            marker in message
            for marker in ("merge", "postprocessing", "conversion", "ffmpeg")
        ):
            raise
        shutil.rmtree(target, ignore_errors=True)
        return _run_ytdlp(url, target, "mkv", mode)


def _download_with_gallery_dl(url: str, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        "-m",
        "gallery_dl",
        "--config-ignore",
        "--quiet",
        "--no-colors",
        "--windows-filenames",
        "--directory",
        str(target),
        "--filename",
        "{id}_{num:>03}_{title:[:80]}.{extension}",
        "--range",
        f"1-{MAX_FILES}",
        "--filesize-max",
        f"{MAX_FILE_SIZE_MB}M",
        "--http-timeout",
        "30",
        "--retries",
        "3",
        "--no-mtime",
    ]
    if COOKIES_FILE:
        command.extend(["--cookies", COOKIES_FILE])
    command.append(url)

    environment = os.environ.copy()
    environment["PYTHONUTF8"] = "1"
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=DOWNLOAD_TIMEOUT,
        env=environment,
        check=False,
    )
    if completed.returncode != 0:
        message = (completed.stderr or completed.stdout or "").strip()
        raise RuntimeError(
            message or f"gallery-dl exited with code {completed.returncode}."
        )


def _media_files(root: Path) -> list[Path]:
    if not root.exists():
        return []
    files = []
    for path in root.rglob("*"):
        if not path.is_file() or path.name.startswith("."):
            continue
        if path.suffix.lower() in EXCLUDED_SUFFIXES:
            continue
        files.append(path)
    return sorted(files)


def _is_gallery_first(url: str) -> bool:
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower().rstrip(".")
    if hostname == "instagram.com" or hostname.endswith(".instagram.com"):
        if re.search(r"/(?:reel|reels|tv)/", parsed.path):
            return False
    return any(
        hostname == domain or hostname.endswith(f".{domain}")
        for domain in GALLERY_FIRST_DOMAINS
    )


def _download_media(
    url: str,
    workdir: Path,
    mode: str = "both",
) -> tuple[str | None, list[Path], str]:
    title = None
    ytdlp_dir = workdir / "ytdlp"
    gallery_dir = workdir / "gallery"
    errors: list[str] = []

    def try_ytdlp() -> list[Path]:
        nonlocal title
        title = _download_with_ytdlp(url, ytdlp_dir, mode)
        return _media_files(ytdlp_dir)

    def try_gallery() -> list[Path]:
        _download_with_gallery_dl(url, gallery_dir)
        return _media_files(gallery_dir)

    attempts = (
        (("gallery-dl", try_gallery), ("yt-dlp", try_ytdlp))
        if _is_gallery_first(url)
        else (("yt-dlp", try_ytdlp), ("gallery-dl", try_gallery))
    )

    for name, attempt in attempts:
        try:
            files = attempt()
        except subprocess.TimeoutExpired:
            raise
        except Exception as exc:
            errors.append(_clean_error(exc))
            continue
        if files:
            return title, files, ""
        errors.append(f"{name} found no downloadable media.")

    return title, [], " | ".join(error for error in errors if error)


def _clean_error(message: object) -> str:
    text = ANSI_RE.sub("", str(message or ""))
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    text = " | ".join(lines[-3:]) if lines else ""
    return text[:900]


def _safe_name(value: str | None, fallback: str) -> str:
    value = INVALID_FILENAME_RE.sub("_", value or "")
    value = re.sub(r"\s+", " ", value).strip(" .")
    value = (value or fallback or "media")[:120].strip(" .")
    if value.upper() in WINDOWS_RESERVED_NAMES:
        value = f"_{value}"
    return value or "media"


def _unique_arcname(name: str, used: set[str]) -> str:
    candidate = name
    stem = Path(name).stem
    suffix = Path(name).suffix
    index = 2
    while candidate.lower() in used:
        candidate = f"{stem}_{index}{suffix}"
        index += 1
    used.add(candidate.lower())
    return candidate


def _create_archive(files: list[Path], target: Path, title: str | None) -> Path:
    archive = target / f"{_safe_name(title, files[0].stem)}.zip"
    used: set[str] = set()
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for file in files:
            zip_file.write(file, arcname=_unique_arcname(file.name, used))
    return archive


@app.get("/")
def index() -> dict:
    return {
        "service": "any-media-downloader",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post(
    "/download",
    response_class=FileResponse,
    responses={
        200: {
            "description": (
                "The downloaded media file, or a ZIP archive when the post "
                "contains multiple files."
            ),
            "content": {
                "application/octet-stream": {
                    "schema": {"type": "string", "format": "binary"}
                }
            },
        }
    },
)
def download(req: DownloadRequest, background_tasks: BackgroundTasks):
    _assert_public_url(req.url)
    workdir = Path(tempfile.mkdtemp(prefix="anydown-"))

    try:
        title, files, errors = _download_media(req.url, workdir, req.mode)

        if not files:
            raise HTTPException(
                status_code=422,
                detail=errors or "No downloadable media was found at this URL.",
            )

        if len(files) == 1:
            response = FileResponse(files[0], filename=files[0].name)
        else:
            archive = _create_archive(files, workdir, title)
            response = FileResponse(
                archive,
                media_type="application/zip",
                filename=archive.name,
            )

        response.headers["X-Media-Count"] = str(len(files))
        background_tasks.add_task(shutil.rmtree, workdir, ignore_errors=True)
        return response
    except subprocess.TimeoutExpired as exc:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(
            status_code=504,
            detail="The download timed out.",
        ) from exc
    except HTTPException:
        shutil.rmtree(workdir, ignore_errors=True)
        raise
    except Exception as exc:
        logger.exception("Unexpected download failure for %s", req.url)
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(
            status_code=500,
            detail="An internal error occurred while downloading the media.",
        ) from exc
