import asyncio
import json
import logging
import os
import re
import socket
import sys
import time
from collections import deque
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote

import aiohttp
import yt_dlp

from app import cache, i18n
from app.config import BASE_DIR, settings
from app.services import fast_audio, youtube_access
from app.utils import ffmpeg_location_for_ytdlp, find_file, tag_mp3

logger = logging.getLogger(__name__)

URL_RE = re.compile(r"https?://[^\s]+", re.IGNORECASE)
SUPPORTED_RE = re.compile(
    r"(?:youtube\.com|youtu\.be|music\.youtube\.com|instagram\.com)",
    re.IGNORECASE,
)

AUDIO_EXTENSIONS = ("mp3",)
VIDEO_EXTENSIONS = ("mp4",)
_url_locks: dict[str, asyncio.Lock] = {}
# Server (datacenter) IP'larida ba'zi clientlar "bot emasligingizni tasdiqlang" deydi.
# yt-dlp ro'yxatdagi hamma clientlardan format yig'adi: bittasi o'tsa, yuklash ishlaydi.
YOUTUBE_CLIENTS = ["visionos", "web_embedded", "mweb", "web_music"]
# Ko'p foydalanuvchi bir vaqtda yuklasa, CPU/RAM/Telegram limiteriga tiqilib qolmasligi uchun.
_DOWNLOAD_SEM = asyncio.Semaphore(settings.max_concurrent_downloads)
# Fon oldindan yuklash (prefetch) foydalanuvchi so'rovlariga slot va tarmoqni bosib qo'ymasin.
_prefetch_gate = asyncio.Event()
_prefetch_gate.set()
_active_user_downloads = 0


class PrefetchSkipped(RuntimeError):
    pass


class FileTooLargeError(RuntimeError):
    pass


class YouTubeBlockedError(RuntimeError):
    """YouTube 403 / bot tekshiruvi tufayli faylni bermadi."""

    pass


class RequestTimeoutError(RuntimeError):
    """Qattiq vaqt cheklovi xatosi."""

    def __init__(self, seconds: int, label: str = "") -> None:
        super().__init__(f"{label} {seconds} s dan oshdi")
        self.seconds = seconds
        self.label = label


async def _run_ytdlp_worker(
    kind: str,
    url: str,
    directory: Path,
    progress: Any | None,
    height: int = 720,
    timeout: int = 20,
) -> dict[str, Any]:
    """yt-dlp ni alohida processda ishga tushiradi; vaqt tugasa process o'chiriladi."""
    env = dict(os.environ)
    env["YTDLP_COOKIES"] = settings.ytdlp_cookies or ""
    env["PYTHONIOENCODING"] = "utf-8"
    cmd = [
        sys.executable,
        "-m",
        "app.services.ytdlp_worker",
        kind,
        url,
        str(directory),
        str(height),
        settings.ytdlp_cookies or "",
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env,
        cwd=str(BASE_DIR),
    )
    result_line: str | None = None
    stderr_text = ""

    async def read_stdout() -> None:
        nonlocal result_line
        assert proc.stdout is not None
        while True:
            line = await proc.stdout.readline()
            if not line:
                break
            try:
                payload = json.loads(line.decode("utf-8", "replace"))
            except ValueError:
                continue
            if "result" in payload:
                result_line = line.decode("utf-8", "replace")
            elif "error" in payload:
                result_line = line.decode("utf-8", "replace")
            elif "progress" in payload and progress is not None:
                try:
                    progress.report(payload["progress"])
                except Exception:
                    logger.debug("Worker progress xabarini uzatishda xatolik", exc_info=True)

    try:
        await asyncio.wait_for(read_stdout(), timeout=timeout)
        _, err = await asyncio.wait_for(proc.communicate(), timeout=2)
        stderr_text = err.decode("utf-8", "replace")[-400:]
    except asyncio.TimeoutError as exc:
        proc.kill()
        await proc.wait()
        logger.warning("yt-dlp %s worker %s s dan oshdi, o'chirildi", kind, timeout)
        await youtube_access.report_blocked()
        raise YouTubeBlockedError(
            "YouTube yuklash juda sekinlashdi yoki bot tekshiruvidan o'tmayapti"
        ) from exc
    if result_line is None:
        raise RuntimeError(f"yt-dlp javob bermadi: {stderr_text or 'javobsiz'}")
    payload = json.loads(result_line)
    if "error" in payload:
        logger.warning("yt-dlp %s worker xatoligi: %s", kind, payload["error"])
        if stderr_text:
            logger.debug("yt-dlp worker stderr: %s", stderr_text)
        if payload.get("blocked"):
            await youtube_access.report_blocked()
            raise YouTubeBlockedError("YouTube video faylni blokladi (403 / bot tekshiruvi)")
        raise RuntimeError(str(payload["error"]))
    info = payload["result"]
    info["file_path"] = Path(info["file_path"])
    return info


async def _bounded(coro: Any, label: str, timeout: int) -> Any:
    try:
        return await asyncio.wait_for(coro, timeout=timeout)
    except asyncio.TimeoutError as exc:
        logger.warning("%s %s s dan oshdi", label, timeout)
        raise RequestTimeoutError(timeout, label) from exc


def _lock_for(url: str) -> asyncio.Lock:
    key = url.strip()
    lock = _url_locks.get(key)
    if lock is None:
        if len(_url_locks) > 2000:
            for old_key, old_lock in list(_url_locks.items()):
                if not old_lock.locked():
                    _url_locks.pop(old_key, None)
        lock = asyncio.Lock()
        _url_locks[key] = lock
    return lock


def extract_url(text: str | None) -> str | None:
    if not text:
        return None
    match = URL_RE.search(text)
    if not match:
        return None
    url = match.group(0).rstrip(".,);]")
    return url if SUPPORTED_RE.search(url) else None


def _find_deno() -> str | None:
    try:
        import deno

        return deno.find_deno_bin()
    except (ImportError, FileNotFoundError):
        return None


def _base_opts(
    progress_hook: Callable[[dict[str, Any]], None] | None = None,
    use_cookies: bool = False,
    strict: bool = True,
) -> dict[str, Any]:
    opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
        "retries": 0 if strict else 1,
        "fragment_retries": 0 if strict else 1,
        "extractor_retries": 0 if strict else 1,
        "concurrent_fragment_downloads": 8,
        "socket_timeout": 3 if strict else min(8, max(3, settings.download_timeout // 3)),
        "restrictfilenames": False,
        "cachedir": str(settings.download_dir / ".ytcache"),
    }
    # Cookies bilan yt-dlp o'z standart clientlarini tanlaydi: ro'yxatdagilarning
    # ba'zilari cookie qabul qilmaydi.
    if strict and not use_cookies:
        opts["extractor_args"] = {"youtube": {"player_client": YOUTUBE_CLIENTS}}
    if youtube_access.proxy():
        opts["proxy"] = youtube_access.proxy()
    deno = _find_deno()
    if deno:
        # YouTube web clientlari JavaScript tekshiruvini yechishni talab qiladi.
        opts["js_runtimes"] = {"deno": {"path": deno}}
    if progress_hook is not None:
        opts["progress_hooks"] = [progress_hook]
    ffmpeg_location = ffmpeg_location_for_ytdlp()
    if ffmpeg_location:
        opts["ffmpeg_location"] = ffmpeg_location
    return opts


def _needs_cookie_retry(exc: Exception) -> bool:
    message = str(exc).lower()
    return any(
        needle in message
        for needle in ("403", "sign in to confirm", "requested format is not available")
    )


def _extract_with_retry(
    url: str, make_opts: Callable[[bool], dict[str, Any]]
) -> dict[str, Any] | None:
    """Avval cookiesiz (IP ga bog'liq emas), bloklansa cookies bilan qayta urinadi."""
    try:
        with yt_dlp.YoutubeDL(make_opts(False)) as ydl:
            return ydl.extract_info(url, download=True)
    except Exception as first_exc:
        if not youtube_access.cookies_path() or not _needs_cookie_retry(first_exc):
            raise
        logger.info("yt-dlp cookiesiz bloklandi, cookies bilan qayta uriniladi")
        try:
            with youtube_access.cookie_copy() as cookie_file:
                opts = make_opts(True)
                opts["cookiefile"] = cookie_file
                with yt_dlp.YoutubeDL(opts) as ydl:
                    return ydl.extract_info(url, download=True)
        except Exception as cookie_exc:
            logger.warning("Cookies bilan ham yuklanmadi: %s", cookie_exc)
            raise first_exc


def _search_sync(
    query: str,
    limit: int,
    progress_hook: Callable[[dict[str, Any]], None] | None = None,
) -> list[dict[str, Any]]:
    # Flat + retries=0: 3 soniya ichida natija qaytarish uchun eng tez yo'l.
    opts = _base_opts(progress_hook, strict=False)
    opts.update(
        {
            "skip_download": True,
            "extract_flat": True,
            "lazy_playlist": True,
            "playlistend": limit,
            "retries": 0,
            "extractor_retries": 0,
            "socket_timeout": min(3, max(2, settings.search_timeout)),
        }
    )
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"ytsearch{limit}:{query}", download=False)
    entries = (info or {}).get("entries") or []
    results: list[dict[str, Any]] = []
    for entry in entries:
        if not entry:
            continue
        video_id = entry.get("id")
        url = entry.get("webpage_url") or entry.get("url")
        if not url or not str(url).startswith("http"):
            if not video_id:
                continue
            url = f"https://www.youtube.com/watch?v={video_id}"
        results.append(
            {
                "id": video_id,
                "title": entry.get("title") or "Nomsiz",
                "uploader": entry.get("uploader") or entry.get("channel") or "",
                "duration": entry.get("duration"),
                "url": url,
                "thumbnail": entry.get("thumbnail"),
            }
        )
    return results


def _audio_path(directory: Path, video_id: str) -> Path | None:
    found = find_file(directory, video_id, AUDIO_EXTENSIONS)
    if found:
        return found
    candidates = sorted(directory.glob("*.mp3"))
    return candidates[0] if candidates else None


def _download_audio_sync(
    url: str,
    directory: Path,
    progress_hook: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    outtmpl = str(directory / "%(id)s.%(ext)s")

    def make_opts(use_cookies: bool) -> dict[str, Any]:
        opts = _base_opts(progress_hook, use_cookies=use_cookies)
        opts.update(
            {
                "format": "bestaudio[ext=m4a]/bestaudio/18/best[height<=480]/best",
                "outtmpl": outtmpl,
                "postprocessors": [
                    {
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": "128",
                    }
                ],
            }
        )
        return opts

    info = _extract_with_retry(url, make_opts)
    if not info:
        raise RuntimeError("Audio ma'lumotlarini olishning iloji bo'lmadi.")
    video_id = str(info.get("id") or "audio")
    path = _audio_path(directory, video_id)
    if path is None:
        raise RuntimeError("MP3 fayl yaratilmadi. ffmpeg o'rnatilganini tekshiring.")
    return {
        "id": video_id,
        "title": info.get("title") or "Nomsiz",
        "uploader": info.get("uploader") or info.get("channel") or "",
        "duration": info.get("duration"),
        "url": info.get("webpage_url") or url,
        "file_path": path,
        "thumbnail": info.get("thumbnail"),
    }


def _download_video_sync(
    url: str,
    directory: Path,
    progress_hook: Callable[[dict[str, Any]], None] | None = None,
    height: int = 720,
) -> dict[str, Any]:
    outtmpl = str(directory / "%(id)s.%(ext)s")
    limit = max(144, min(1080, int(height)))

    def make_opts(use_cookies: bool) -> dict[str, Any]:
        opts = _base_opts(progress_hook, use_cookies=use_cookies)
        opts.update(
            {
                "format": (
                    # HLS (m3u8) sekin: avval to'g'ridan-to'g'ri (https) formatlar,
                    # ular bo'lmasa 18 (360p, bitta fayl).
                    f"bv*[ext=mp4][height<={limit}][protocol=https]+ba[ext=m4a]/"
                    f"b[ext=mp4][height<={limit}][protocol=https]/18/"
                    f"b[height<={limit}]/b"
                ),
                "merge_output_format": "mp4",
                "outtmpl": outtmpl,
            }
        )
        return opts

    try:
        info = _extract_with_retry(url, make_opts)
    except Exception as exc:
        message = str(exc)
        if "403" in message or "Sign in to confirm" in message:
            raise YouTubeBlockedError("YouTube video faylni 403 bilan blokladi") from exc
        raise
    if not info:
        raise RuntimeError("Video ma'lumotlarini olishning iloji bo'lmadi.")
    video_id = str(info.get("id") or "video")
    path = find_file(directory, video_id, VIDEO_EXTENSIONS)
    if path is None:
        candidates = sorted(directory.glob("*.mp4"))
        path = candidates[0] if candidates else None
    if path is None:
        raise RuntimeError("MP4 fayl yaratilmadi. ffmpeg o'rnatilganini tekshiring.")
    return {
        "id": video_id,
        "title": info.get("title") or "Nomsiz",
        "uploader": info.get("uploader") or info.get("channel") or "",
        "duration": info.get("duration"),
        "url": info.get("webpage_url") or url,
        "file_path": path,
    }


def _runs_text(node: Any) -> str:
    if isinstance(node, dict):
        if "simpleText" in node:
            return str(node["simpleText"])
        return "".join(str(run.get("text") or "") for run in node.get("runs") or [])
    return ""


def _parse_length(raw: str | None) -> int | None:
    if not raw:
        return None
    try:
        parts = [int(part) for part in raw.split(":")]
    except ValueError:
        return None
    total = 0
    for part in parts:
        total = total * 60 + part
    return total


async def _html_search(query: str, limit: int) -> list[dict[str, Any]]:
    """YouTube search sahifasidan bir HTTP so'rovda natijalarni oladi (~1 s)."""
    url = f"https://www.youtube.com/results?search_query={quote(query)}&hl=en"
    timeout = aiohttp.ClientTimeout(total=max(2, settings.search_timeout))
    connector = aiohttp.TCPConnector(family=socket.AF_INET)
    async with aiohttp.ClientSession(
        timeout=timeout, connector=connector, proxy=youtube_access.proxy()
    ) as session:
        async with session.get(
            url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        ) as response:
            response.raise_for_status()
            html = await response.text()
    match = re.search(r"var ytInitialData = (\{.*?\});</script>", html, re.S)
    if not match:
        raise RuntimeError("ytInitialData topilmadi")
    data = json.loads(match.group(1))
    results: list[dict[str, Any]] = []
    queue: deque[Any] = deque([data])
    while queue and len(results) < limit:
        node = queue.popleft()
        if isinstance(node, dict):
            renderer = node.get("videoRenderer")
            if renderer:
                video_id = renderer.get("videoId")
                title = _runs_text(renderer.get("title"))
                if video_id and title:
                    thumbnails = (renderer.get("thumbnail") or {}).get("thumbnails") or []
                    length = (renderer.get("lengthText") or {}).get("simpleText")
                    results.append(
                        {
                            "id": video_id,
                            "title": title,
                            "uploader": _runs_text(
                                renderer.get("ownerText")
                                or renderer.get("longBylineText")
                            ),
                            "duration": _parse_length(length),
                            "url": f"https://www.youtube.com/watch?v={video_id}",
                            "thumbnail": thumbnails[-1].get("url") if thumbnails else None,
                        }
                    )
            queue.extend(node.values())
        elif isinstance(node, list):
            queue.extend(node)
    return results


async def search(
    query: str,
    limit: int = 5,
    progress: Any | None = None,
    lang: str = "uz",
) -> list[dict[str, Any]]:
    cached = cache.search_get(query, limit)
    if cached is not None:
        if progress is not None:
            await progress.set(100, i18n.t("search_cached_progress", lang))
        return cached
    started = time.monotonic()
    try:
        results = await _bounded(_html_search(query, limit), "search", settings.search_timeout)
        if results:
            cache.search_put(query, limit, results)
            return results
    except RequestTimeoutError:
        raise
    except Exception as exc:
        logger.warning("Tez qidiruv ishlamadi, yt-dlp zaxira usul: %s", exc)
    remaining = max(1, settings.search_timeout - int(time.monotonic() - started))
    hook = progress.ytdlp_hook if progress is not None else None
    results = await _bounded(
        asyncio.to_thread(_search_sync, query, limit, hook),
        "search",
        remaining,
    )
    cache.search_put(query, limit, results)
    return results


async def download_audio(
    url: str,
    directory: Path,
    progress: Any | None = None,
    lang: str = "uz",
    timeout: int | None = None,
    prefetch: bool = False,
) -> dict[str, Any]:
    cached = cache.audio_get(url)
    if cached is not None:
        if progress is not None:
            await progress.set(100, i18n.t("cached_progress", lang))
        return cached
    hook = progress.ytdlp_hook if progress is not None else None

    async def work() -> dict[str, Any]:
        global _active_user_downloads
        if prefetch:
            await _prefetch_gate.wait()
        if not prefetch:
            _active_user_downloads += 1
            _prefetch_gate.clear()
        try:
            async with _DOWNLOAD_SEM:
                if prefetch and _active_user_downloads > 0:
                    raise PrefetchSkipped()
                return await _download_audio_locked(url, directory, progress, lang, hook)
        finally:
            if not prefetch:
                _active_user_downloads -= 1
                if _active_user_downloads == 0:
                    _prefetch_gate.set()

    return await _bounded(work(), "audio", timeout or settings.download_timeout)


async def _download_audio_locked(
    url: str,
    directory: Path,
    progress: Any | None,
    lang: str,
    hook: Callable[[dict[str, Any]], None] | None,
) -> dict[str, Any]:
    # Lock bir xil havolani bir vaqtda ikki marta yuklab olishning oldini oladi.
    async with _lock_for(url):
        cached_now = cache.audio_get(url)
        if cached_now is not None:
            return cached_now
        # YouTube uchun avval tez player + parallel Range usuli (~2 s).
        if fast_audio.video_id_from_url(url):
            try:
                fast_result = await fast_audio.download_fast(
                    url, directory, progress, lang
                )
            except RequestTimeoutError:
                raise
            except Exception:
                logger.exception("Tez audio xatoligi, yt-dlp ga o'tiladi")
                fast_result = None
            if fast_result is not None:
                return fast_result
            cached_now = cache.audio_get(url)
            if cached_now is not None:
                return cached_now
        result = await _run_ytdlp_worker(
            "audio", url, directory, progress, timeout=min(45, settings.download_timeout)
        )
        path: Path = result["file_path"]
        if path.stat().st_size > settings.max_upload_bytes:
            from app.utils import compress_audio

            compressed = directory / f"{path.stem}_compressed.mp3"
            await compress_audio(path, compressed, "64k")
            if compressed.stat().st_size > settings.max_upload_bytes:
                raise FileTooLargeError(
                    "Audio fayl 49 MB dan katta, uni yuborishning iloji yo'q."
                )
            result["file_path"] = compressed
        await tag_mp3(
            result["file_path"],
            result.get("title"),
            result.get("uploader"),
            result.get("thumbnail"),
        )
        return cache.audio_put(url, result)


async def download_video(
    url: str,
    directory: Path,
    progress: Any | None = None,
    height: int = 720,
) -> dict[str, Any]:
    hook = progress.ytdlp_hook if progress is not None else None

    async def work() -> dict[str, Any]:
        async with _DOWNLOAD_SEM:
            if fast_audio.video_id_from_url(url):
                try:
                    fast_result = await fast_audio.download_fast_video(
                        url, directory, progress, height
                    )
                except RequestTimeoutError:
                    raise
                except Exception:
                    logger.exception("Tez video xatoligi, yt-dlp ga o'tiladi")
                    fast_result = None
                if fast_result is not None:
                    return fast_result
            result = await _run_ytdlp_worker(
                "video", url, directory, progress, height=height,
                timeout=min(60, settings.request_timeout),
            )
        path: Path = result["file_path"]
        if path.stat().st_size > settings.max_upload_bytes:
            raise FileTooLargeError(
                "Video fayl 49 MB dan katta. Qisqaroq video yoki boshqa havola yuboring."
            )
        return result

    return await _bounded(work(), "video", settings.request_timeout)

