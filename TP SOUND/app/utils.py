import asyncio
import html
import os
import shutil
import socket
import time
import uuid
from pathlib import Path

import aiohttp

from app.config import settings


def esc(value: object) -> str:
    return html.escape(str(value or ""))


def fmt_duration(seconds: int | float | None) -> str:
    if not seconds:
        return "0:00"
    seconds = int(seconds)
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def human_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def new_temp_dir() -> Path:
    path = settings.download_dir / uuid.uuid4().hex
    path.mkdir(parents=True, exist_ok=True)
    return path


def cleanup(path: Path | None) -> None:
    if path is not None:
        shutil.rmtree(path, ignore_errors=True)


def cleanup_old_temp(max_age_seconds: int = 3600) -> int:
    now = time.time()
    removed = 0
    for entry in settings.download_dir.iterdir():
        try:
            if entry.is_dir() and now - entry.stat().st_mtime > max_age_seconds:
                shutil.rmtree(entry, ignore_errors=True)
                removed += 1
        except OSError:
            continue
    return removed


def _find_ffmpeg_binary() -> str | None:
    configured = settings.ffmpeg_location
    if configured:
        path = Path(configured)
        if path.is_file():
            return str(path)
        if path.is_dir():
            for name in ("ffmpeg.exe", "ffmpeg"):
                candidate = path / name
                if candidate.is_file():
                    return str(candidate)
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def get_ffmpeg_path() -> str:
    return _find_ffmpeg_binary() or "ffmpeg"


def ffmpeg_location_for_ytdlp() -> str | None:
    return _find_ffmpeg_binary()


async def _run_ffmpeg(args: list[str]) -> None:
    process = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr = await process.communicate()
    if process.returncode != 0:
        message = stderr.decode("utf-8", errors="ignore").strip()
        raise RuntimeError(f"ffmpeg xatoligi: {message[-400:]}")


async def convert_to_mp3(source: Path, target: Path, bitrate: str = "192k") -> None:
    await _run_ffmpeg(
        [
            get_ffmpeg_path(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(source),
            "-vn",
            "-ac",
            "2",
            "-b:a",
            bitrate,
            str(target),
        ]
    )


async def convert_voice_to_wav(source: Path, target: Path) -> None:
    await _run_ffmpeg(
        [
            get_ffmpeg_path(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(source),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "44100",
            str(target),
        ]
    )


async def merge_video_audio(video: Path, audio: Path, target: Path) -> None:
    await _run_ffmpeg(
        [
            get_ffmpeg_path(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(video),
            "-i",
            str(audio),
            "-c",
            "copy",
            "-shortest",
            "-movflags",
            "+faststart",
            str(target),
        ]
    )


async def compress_audio(source: Path, target: Path, bitrate: str = "64k") -> None:
    await _run_ffmpeg(
        [
            get_ffmpeg_path(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(source),
            "-vn",
            "-ac",
            "1",
            "-b:a",
            bitrate,
            str(target),
        ]
    )


async def tag_mp3(
    path: Path,
    title: str | None,
    artist: str | None,
    thumbnail_url: str | None = None,
) -> Path:
    """Write ID3 title/artist and cover art. Never breaks the download."""
    cover_path: Path | None = None
    tagged = path.with_name(f"{path.stem}_tagged.mp3")
    try:
        if thumbnail_url:
            try:
                cover_timeout = min(1.5, max(1.0, settings.request_timeout / 30.0))
                timeout = aiohttp.ClientTimeout(total=cover_timeout)
                connector = aiohttp.TCPConnector(family=socket.AF_INET)
                async with aiohttp.ClientSession(
                    timeout=timeout, connector=connector
                ) as session:
                    async with session.get(thumbnail_url) as response:
                        if response.status == 200:
                            data = await response.read()
                            if data:
                                cover_path = path.with_suffix(".cover.jpg")
                                cover_path.write_bytes(data)
            except Exception:
                cover_path = None

        args = [get_ffmpeg_path(), "-hide_banner", "-loglevel", "error", "-y", "-i", str(path)]
        if cover_path and cover_path.is_file():
            args += [
                "-i", str(cover_path),
                "-map", "0:a", "-map", "1:v",
                "-c", "copy", "-id3v2_version", "3",
                "-metadata:s:v", "title=Cover",
                "-metadata:s:v", "comment=Cover (front)",
            ]
        else:
            args += ["-map", "0:a", "-c", "copy", "-id3v2_version", "3"]
        if title:
            args += ["-metadata", f"title={str(title)[:200]}"]
        if artist:
            args += ["-metadata", f"artist={str(artist)[:200]}"]
        args.append(str(tagged))
        await _run_ffmpeg(args)
        os.replace(tagged, path)
    except Exception:
        tagged.unlink(missing_ok=True)
    finally:
        if cover_path is not None:
            cover_path.unlink(missing_ok=True)
    return path


def find_file(directory: Path, stem: str, extensions: tuple[str, ...]) -> Path | None:
    for extension in extensions:
        candidate = directory / f"{stem}.{extension}"
        if candidate.exists():
            return candidate
    matches = sorted(directory.glob(f"{stem}.*"))
    for match in matches:
        if match.suffix.lower().lstrip(".") in extensions:
            return match
    return None

