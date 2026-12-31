"""Tez YouTube MP3 yuklash: player API / Invidious + parallel Range + ffmpeg.

YouTube search sahifasi ~1 s ichida natija beradi, lekin ba'zi IP larda yt-dlp
sovuq yuklashda bot tekshiruviga tushib 25+ s kutishi mumkin. Bu modul avval
youtubei player API'dan, bo'lmasa sog'lom Invidious nusxasidan to'g'ridan-to'g'ri
audio havolasini oladi va uni parallel Range so'rovlari bilan yuklaydi.
"""

import asyncio
import logging
import re
import socket
import time
from http.cookiejar import MozillaCookieJar
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import aiohttp
from yarl import URL

from app import cache
from app.config import settings
from app.services import youtube_access
from app.utils import (
    compress_audio,
    convert_to_mp3,
    merge_video_audio,
    tag_mp3,
)

logger = logging.getLogger(__name__)

PLAYER_API = "https://www.youtube.com/youtubei/v1/player?prettyPrint=false"
INVIDIOUS_API = "https://api.invidious.io/instances.json?sort_by=health"
INVIDIOUS_FALLBACKS = (
    "https://yt.chocolatemoo53.com",
    "https://inv.nadeko.net",
    "https://invidious.tiekoetter.com",
)
CHUNK_SIZE = 256 * 1024
MAX_PARALLEL = 8

_CLIENTS: tuple[tuple[str, dict[str, Any], dict[str, str]], ...] = (
    (
        "ANDROID",
        {
            "clientName": "ANDROID",
            "clientVersion": "20.10.38",
            "androidSdkVersion": 30,
            "hl": "en",
            "gl": "US",
        },
        {"User-Agent": "com.google.android.youtube/20.10.38 (Linux; U; Android 11) gzip"},
    ),
    (
        "IOS",
        {
            "clientName": "IOS",
            "clientVersion": "20.10.4",
            "deviceModel": "iPhone16,2",
            "hl": "en",
            "gl": "US",
        },
        {
            "User-Agent": (
                "com.google.ios.youtube/20.10.4 (iPhone16,2; U; CPU iOS 18_3 like Mac OS X;)"
            )
        },
    ),
)

_ID_RE = re.compile(r"[A-Za-z0-9_-]{11}")
_invidious_hosts: tuple[str, ...] = ()
_invidious_hosts_loaded = 0.0


def _youtube_cookie_jar() -> aiohttp.CookieJar:
    """YTDLP_COOKIES faylidagi YouTube cookielarini player API so'rovlariga qo'shadi."""
    jar = aiohttp.CookieJar(unsafe=True)
    path = youtube_access.cookies_path()
    if not path or not Path(path).is_file():
        return jar
    try:
        mozilla = MozillaCookieJar(path)
        mozilla.load(ignore_discard=True, ignore_expires=True)
        cookies = {
            cookie.name: cookie.value
            for cookie in mozilla
            if "youtube.com" in cookie.domain
        }
        if cookies:
            jar.update_cookies(cookies, response_url=URL("https://www.youtube.com/"))
    except Exception as exc:
        logger.warning("YouTube cookies faylini o'qib bo'lmadi: %s", exc)
    return jar


class FastAudioError(RuntimeError):
    pass


def video_id_from_url(url: str) -> str | None:
    """YouTube havolasidan 11 belgili video ID sini ajratadi."""
    if not url:
        return None
    text = url.strip()
    if _ID_RE.fullmatch(text):
        return text
    parsed = urlparse(text)
    host = (parsed.hostname or "").lower()
    if host == "youtu.be":
        candidate = parsed.path.lstrip("/").split("/")[0]
        return candidate if _ID_RE.fullmatch(candidate) else None
    if "youtube.com" not in host and "youtube-nocookie.com" not in host:
        return None
    query = parse_qs(parsed.query)
    if "v" in query:
        candidate = query["v"][0]
        return candidate if _ID_RE.fullmatch(candidate) else None
    parts = [part for part in parsed.path.split("/") if part]
    if parts and parts[0] in ("shorts", "embed", "live", "v"):
        candidate = parts[1] if len(parts) > 1 else ""
        return candidate if _ID_RE.fullmatch(candidate) else None
    return None


async def _load_invidious_hosts(session: aiohttp.ClientSession) -> tuple[str, ...]:
    global _invidious_hosts, _invidious_hosts_loaded
    now = time.monotonic()
    if _invidious_hosts and now - _invidious_hosts_loaded < 600:
        return _invidious_hosts
    hosts: list[str] = []
    try:
        async with session.get(
            INVIDIOUS_API, timeout=aiohttp.ClientTimeout(total=3)
        ) as response:
            if response.status == 200:
                data = await response.json(content_type=None)
                for name, meta in data:
                    if (
                        isinstance(meta, dict)
                        and meta.get("api")
                        and meta.get("type") == "https"
                        and meta.get("uri")
                        and "corrupt" not in str(meta.get("monitor") or "").lower()
                    ):
                        hosts.append(str(meta["uri"]).rstrip("/"))
    except Exception:
        pass
    merged = tuple(dict.fromkeys((*hosts, *INVIDIOUS_FALLBACKS)))
    if merged:
        _invidious_hosts = merged
        _invidious_hosts_loaded = now
    return _invidious_hosts


def _format_from_player(data: dict[str, Any]) -> dict[str, Any] | None:
    items = _formats_from_player(data)
    return items[0] if items else None


def _formats_from_player(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Barcha mos audio formatlari: biri 403 bersa, keyingisi tezda sinab ko'riladi."""
    streaming = data.get("streamingData") or {}
    formats = streaming.get("adaptiveFormats") or []
    candidates = [
        f
        for f in formats
        if f.get("url")
        and ("audio/" in (f.get("mimeType") or ""))
        and f.get("itag") in (140, 251, 250, 249, 139)
    ]
    if not candidates:
        candidates = [
            f
            for f in formats
            if f.get("url") and "audio/" in (f.get("mimeType") or "")
        ]
    if not candidates:
        candidates = [f for f in streaming.get("formats") or [] if f.get("url")]
    priority = {140: 0, 251: 1, 250: 2, 249: 3, 18: 4, 139: 5}
    candidates.sort(key=lambda f: priority.get(f.get("itag"), 9))
    details = data.get("videoDetails") or {}
    thumbs = (details.get("thumbnail") or {}).get("thumbnails") or []
    try:
        duration = int(details.get("lengthSeconds")) if details.get("lengthSeconds") else None
    except (TypeError, ValueError):
        duration = None
    meta = {
        "title": details.get("title") or "Nomsiz",
        "uploader": details.get("author") or "",
        "duration": duration,
        "thumbnail": thumbs[-1].get("url") if thumbs else None,
    }
    return [
        {
            "url": str(f["url"]),
            "size": f.get("contentLength"),
            "ext": "webm" if "webm" in str(f.get("mimeType") or "") else "m4a",
            **meta,
        }
        for f in candidates
    ]


async def _player_data(
    session: aiohttp.ClientSession, video_id: str
) -> dict[str, Any] | None:
    # YouTube ba'zan birinchi so'rovda bot tekshiruvi qaytaradi — qisqa qayta urinish yordam beradi.
    for _attempt in range(2):
        for _name, client, headers in _CLIENTS:
            body = {
                "videoId": video_id,
                "context": {"client": client},
                "contentCheckOk": True,
                "racyCheckOk": True,
            }
            try:
                async with session.post(
                    PLAYER_API,
                    json=body,
                    headers={**headers, "Content-Type": "application/json"},
                    timeout=aiohttp.ClientTimeout(total=3),
                ) as response:
                    if response.status != 200:
                        continue
                    data = await response.json(content_type=None)
                streaming = data.get("streamingData") or {}
                if (data.get("playabilityStatus") or {}).get("status") == "OK" and (
                    streaming.get("formats") or streaming.get("adaptiveFormats")
                ):
                    return data
            except Exception as exc:
                logger.debug("YouTube player client xatoligi: %s", exc)
    return None


async def _player_source(
    session: aiohttp.ClientSession, video_id: str
) -> dict[str, Any] | None:
    data = await _player_data(session, video_id)
    return _format_from_player(data) if data else None


def _format_from_invidious(data: dict[str, Any]) -> dict[str, Any] | None:
    formats = [
        f
        for f in (data.get("adaptiveFormats") or [])
        if f.get("url") and "audio" in str(f.get("type") or "")
    ]
    priority = {140: 0, 251: 1, 250: 2, 249: 3, 139: 5}
    formats.sort(key=lambda f: priority.get(f.get("itag"), 9))
    fmt = formats[0] if formats else None
    if fmt is None:
        return None
    thumbs = data.get("videoThumbnails") or []
    try:
        duration = int(data.get("lengthSeconds")) if data.get("lengthSeconds") else None
    except (TypeError, ValueError):
        duration = None
    mime = str(fmt.get("type") or "")
    return {
        "url": str(fmt["url"]),
        "size": fmt.get("clen") or fmt.get("contentLength"),
        "ext": "webm" if "webm" in mime else "m4a",
        "title": data.get("title") or "Nomsiz",
        "uploader": data.get("author") or "",
        "duration": duration,
        "thumbnail": thumbs[-1].get("url") if thumbs else None,
    }


async def _invidious_source(
    session: aiohttp.ClientSession, video_id: str
) -> dict[str, Any] | None:
    hosts = await _load_invidious_hosts(session)
    tasks = [
        asyncio.create_task(
            _fetch_invidious(session, host, video_id)
        )
        for host in hosts[:4]
    ]
    try:
        for task in asyncio.as_completed(tasks, timeout=3.5):
            try:
                source = await task
            except Exception:
                source = None
            if source:
                return source
    except asyncio.TimeoutError:
        pass
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    return None


async def _fetch_invidious(
    session: aiohttp.ClientSession, host: str, video_id: str
) -> dict[str, Any] | None:
    try:
        async with session.get(
            f"{host}/api/v1/videos/{video_id}",
            timeout=aiohttp.ClientTimeout(total=3),
        ) as response:
            if response.status != 200:
                return None
            data = await response.json(content_type=None)
        return _format_from_invidious(data)
    except Exception as exc:
        logger.debug("Invidious %s ishlamadi: %s", host, exc)
        return None


async def _content_length(session: aiohttp.ClientSession, url: str) -> int | None:
    try:
        async with session.get(
            url, headers={"Range": "bytes=0-0"}, timeout=aiohttp.ClientTimeout(total=3)
        ) as response:
            content_range = response.headers.get("Content-Range", "")
            if "/" in content_range:
                return int(content_range.rsplit("/", 1)[1])
            length = response.headers.get("Content-Length")
            return int(length) if length else None
    except (ValueError, aiohttp.ClientError, asyncio.TimeoutError):
        return None


async def _range_fetch(
    session: aiohttp.ClientSession,
    url: str,
    start: int,
    end: int,
    sem: asyncio.Semaphore,
) -> bytes:
    async with sem:
        async with session.get(
            url,
            headers={"Range": f"bytes={start}-{end}"},
            timeout=aiohttp.ClientTimeout(total=4),
        ) as response:
            response.raise_for_status()
            data = await response.read()
            # Ba'zi serverlar Range ni e'tiborsiz qoldirib butun faylni qaytaradi —
            # bunday bo'laklarni birlashtirish buzilgan MP3/MP4 hosil qiladi.
            if response.status != 206 or len(data) != end - start + 1:
                raise FastAudioError("Range javobi noto'g'ri")
            return data


async def _download_parallel(
    session: aiohttp.ClientSession, url: str, size: int
) -> bytes:
    sem = asyncio.Semaphore(MAX_PARALLEL)
    ranges = [
        (start, min(start + CHUNK_SIZE - 1, size - 1))
        for start in range(0, size, CHUNK_SIZE)
    ]
    parts = await asyncio.gather(
        *(_range_fetch(session, url, start, end, sem) for start, end in ranges)
    )
    return b"".join(parts)


async def _download_stream(session: aiohttp.ClientSession, url: str) -> bytes:
    async with session.get(url, timeout=aiohttp.ClientTimeout(total=8)) as response:
        response.raise_for_status()
        data = await response.read()
        length = response.headers.get("Content-Length")
        if length and len(data) != int(length):
            raise FastAudioError("Oqim to'liq yuklanmadi")
        return data


async def _fetch_media(
    session: aiohttp.ClientSession, fmt: dict[str, Any]
) -> bytes:
    url = str(fmt["url"])
    try:
        size = int(fmt["size"]) if fmt.get("size") else None
    except (TypeError, ValueError):
        size = None
    if not size:
        size = await _content_length(session, url)
    try:
        if size and 0 < size <= 80 * 1024 * 1024:
            return await _download_parallel(session, url, size)
        return await _download_stream(session, url)
    except Exception as exc:
        if "403" in str(exc) or "Forbidden" in str(exc):
            raise
        logger.debug("Parallel Range ishlamadi, oqimga o'tiladi: %s", exc)
        return await _download_stream(session, url)


def _media_format(
    data: dict[str, Any], target_height: int, audio: bool = False
) -> dict[str, Any] | None:
    details = data.get("videoDetails") or {}
    thumbs = (details.get("thumbnail") or {}).get("thumbnails") or []
    try:
        duration = int(details.get("lengthSeconds")) if details.get("lengthSeconds") else None
    except (TypeError, ValueError):
        duration = None
    meta = {
        "title": details.get("title") or "Nomsiz",
        "uploader": details.get("author") or "",
        "duration": duration,
        "thumbnail": thumbs[-1].get("url") if thumbs else None,
    }
    streaming = data.get("streamingData") or {}
    if audio:
        candidates = [
            f
            for f in streaming.get("adaptiveFormats") or []
            if f.get("url") and "audio/" in str(f.get("mimeType") or "")
        ]
        priority = {140: 0, 251: 1, 250: 2, 249: 3, 139: 4}
        candidates.sort(key=lambda f: priority.get(f.get("itag"), 9))
    else:
        # Oddiy (video+audio) format: bir fayl, birlashish shart emas.
        muxed = [
            f
            for f in streaming.get("formats") or []
            if f.get("url")
            and (f.get("height") or 0) <= target_height
            and f.get("height")
        ]
        if muxed:
            fmt = max(muxed, key=lambda f: int(f.get("height") or 0))
            return {
                "url": str(fmt["url"]),
                "size": fmt.get("contentLength"),
                "muxed": True,
                **meta,
            }
        candidates = [
            f
            for f in streaming.get("adaptiveFormats") or []
            if f.get("url")
            and "video/" in str(f.get("mimeType") or "")
            and (f.get("height") or 0) <= target_height
            and f.get("height")
        ]
        candidates.sort(
            key=lambda f: (0 if "mp4" in str(f.get("mimeType") or "") else 1, -int(f.get("height") or 0))
        )
    if not candidates:
        return None
    fmt = candidates[0]
    return {
        "url": str(fmt["url"]),
        "size": fmt.get("contentLength"),
        "muxed": False,
        **meta,
    }


def _session(cookies: bool = False) -> aiohttp.ClientSession:
    """Cookie'siz sessiya asosiy: cookie'lar boshqa IP'da 403 bergani kuzatilgan."""
    # IPv4 ga majbur qilish: YouTube imzolangan URL ni IP oilasiga bog'laydi,
    # IPv4/IPv6 aralash chiqish 403 Forbidden berib, yuklashni 35 s ga cho'zardi.
    connector = aiohttp.TCPConnector(
        limit=16, ttl_dns_cache=300, family=socket.AF_INET
    )
    kwargs: dict[str, Any] = {"connector": connector}
    if cookies and youtube_access.cookies_path():
        kwargs["cookie_jar"] = _youtube_cookie_jar()
    return aiohttp.ClientSession(proxy=youtube_access.proxy(), **kwargs)


class _SourcePool:
    """Player API (bir necha marta) va Invidious havolalarini navbat orqali beradi."""

    def __init__(self, session: aiohttp.ClientSession, video_id: str) -> None:
        self.queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self.done = asyncio.Event()
        self._pending = 2
        self.tasks = [
            asyncio.create_task(self._run(self._produce_player(session, video_id))),
            asyncio.create_task(self._run(self._produce_invidious(session, video_id))),
        ]

    async def _run(self, coro: Any) -> None:
        try:
            await coro
        except asyncio.CancelledError:
            raise
        except Exception:
            pass
        finally:
            self._pending -= 1
            if self._pending <= 0:
                self.done.set()

    async def _produce_player(
        self, session: aiohttp.ClientSession, video_id: str
    ) -> None:
        for _attempt in range(3):
            data = await _player_data(session, video_id)
            if data:
                for fmt in _formats_from_player(data):
                    self.queue.put_nowait(fmt)

    async def _produce_invidious(
        self, session: aiohttp.ClientSession, video_id: str
    ) -> None:
        source = await _invidious_source(session, video_id)
        if source:
            self.queue.put_nowait(source)

    async def next_source(self, timeout: float) -> dict[str, Any] | None:
        if self.queue.empty() and self.done.is_set():
            return None
        try:
            return await asyncio.wait_for(self.queue.get(), timeout=timeout)
        except asyncio.TimeoutError:
            return None

    async def close(self) -> None:
        for task in self.tasks:
            if not task.done():
                task.cancel()
        if self.tasks:
            await asyncio.gather(*self.tasks, return_exceptions=True)


async def _try_fetch_one(
    session: aiohttp.ClientSession, fmt: dict[str, Any]
) -> bytes | None:
    try:
        raw = await _fetch_media(session, fmt)
        expected = fmt.get("size")
        if expected and abs(len(raw) - int(expected)) > 4096:
            logger.debug(
                "Fayl hajmi mos kelmadi: %d != %s", len(raw), expected
            )
            return None
        return raw
    except Exception as exc:
        logger.debug(
            "Manba ishlamadi (%s), keyingisiga o'tiladi: %s",
            fmt.get("ext"),
            str(exc).split(", url=")[0][:120],
        )
        return None


async def download_fast_video(
    url: str,
    directory: Path,
    progress: Any | None = None,
    height: int = 720,
) -> dict[str, Any] | None:
    """YouTube MP4 ni parallel Range orqali tez yuklaydi; bo'lmasa None."""
    video_id = video_id_from_url(url)
    if not video_id:
        return None
    started = time.monotonic()
    for use_cookies in (False, True):
        session = _session(use_cookies)
        try:
            data = await _player_data(session, video_id)
            if data is None:
                continue
            video_fmt = _media_format(data, height)
            if video_fmt is None:
                continue
            audio_fmt = (
                None if video_fmt["muxed"] else _media_format(data, height, audio=True)
            )
            if progress is not None:
                await progress.set(25, f"MP4 {height}p")
            tasks = [_fetch_media(session, video_fmt)]
            if audio_fmt:
                tasks.append(_fetch_media(session, audio_fmt))
            try:
                raws = await asyncio.gather(*tasks)
            except Exception as exc:
                logger.debug(
                    "Tez MP4 manbasi (cookies=%s) ishlamadi: %s",
                    use_cookies,
                    str(exc).split(", url=")[0][:120],
                )
                continue
            video_raw = raws[0]
            audio_raw = raws[1] if len(raws) > 1 else b""
            expected_video = video_fmt.get("size")
            if expected_video and abs(len(video_raw) - int(expected_video)) > 4096:
                continue
            if progress is not None:
                await progress.set(70, f"MP4 {height}p")
            video_path = directory / f"{video_id}_v.mp4"
            video_path.write_bytes(video_raw)
            target = directory / f"{video_id}.mp4"
            if video_fmt["muxed"]:
                target.write_bytes(video_raw)
            else:
                if not audio_raw:
                    continue
                audio_path = directory / f"{video_id}_a.m4a"
                audio_path.write_bytes(audio_raw)
                await merge_video_audio(video_path, audio_path, target)
                audio_path.unlink(missing_ok=True)
            video_path.unlink(missing_ok=True)
            if target.stat().st_size > settings.max_upload_bytes:
                return None
            result = {
                "id": video_id,
                "title": video_fmt["title"],
                "uploader": video_fmt["uploader"],
                "duration": video_fmt.get("duration"),
                "url": f"https://www.youtube.com/watch?v={video_id}",
                "file_path": target,
            }
            logger.info(
                "Tez MP4 tayyor: %s %sp (%.2f s, %d bayt)",
                video_id,
                height,
                time.monotonic() - started,
                target.stat().st_size,
            )
            return result
        except Exception as exc:
            logger.warning(
                "Tez MP4 yuklashda xatolik, yt-dlp ga o'tiladi: %s",
                str(exc).split(", url=")[0][:200],
            )
        finally:
            await session.close()
    return None


async def download_fast(
    url: str,
    directory: Path,
    progress: Any | None = None,
    lang: str = "uz",
) -> dict[str, Any] | None:
    """YouTube uchun tez MP3 yuklaydi; imkonsiz bo'lsa None qaytaradi (yt-dlp zaxira)."""
    video_id = video_id_from_url(url)
    if not video_id:
        return None
    started = time.monotonic()
    # Cookies yo'q bo'lsa ikkinchi (cookie'li) urinish bir xil ishni takrorlaydi.
    for use_cookies in (False, True) if youtube_access.cookies_path() else (False,):
        session = _session(use_cookies)
        try:
            pool = _SourcePool(session, video_id)
            try:
                source = None
                raw = None
                # Manba 1 s ichida keladi; uzoq kutish xatoda 30+ s cho'zilishiga olib keladi.
                waits = (1.0,) + (1.5,) * 2
                for wait_seconds in waits:
                    candidate = await pool.next_source(wait_seconds)
                    if candidate is None:
                        continue
                    if progress is not None:
                        await progress.set(25, "MP3")
                    raw = await _try_fetch_one(session, candidate)
                    if raw is not None:
                        source = candidate
                        break
                if raw is None:
                    continue
            finally:
                await pool.close()
            source_path = directory / f"{video_id}.{source['ext']}"
            source_path.write_bytes(raw)
            if progress is not None:
                await progress.set(70, "MP3")

            target = directory / f"{video_id}.mp3"
            await convert_to_mp3(source_path, target, "128k")
            source_path.unlink(missing_ok=True)
            if progress is not None:
                await progress.set(88, "MP3")

            result = {
                "id": video_id,
                "title": source["title"],
                "uploader": source["uploader"],
                "duration": source.get("duration"),
                "url": f"https://www.youtube.com/watch?v={video_id}",
                "file_path": target,
                "thumbnail": source.get("thumbnail"),
            }
            if target.stat().st_size > settings.max_upload_bytes:
                compressed = directory / f"{video_id}_compressed.mp3"
                await compress_audio(target, compressed, "64k")
                if compressed.stat().st_size > settings.max_upload_bytes:
                    raise RuntimeError("Audio fayl 49 MB dan katta")
                target.unlink(missing_ok=True)
                result["file_path"] = compressed
            await tag_mp3(
                result["file_path"],
                result["title"],
                result["uploader"],
                result.get("thumbnail"),
            )
            logger.info(
                "Tez MP3 tayyor: %s (%.2f s, cookies=%s, %d bayt)",
                video_id,
                time.monotonic() - started,
                use_cookies,
                result["file_path"].stat().st_size,
            )
            cached = cache.audio_put(url, result)
            canonical = result["url"]
            if canonical != url:
                cache.audio_put(canonical, result)
            return cached
        except Exception as exc:
            logger.warning(
                "Tez MP3 yuklashda xatolik, yt-dlp ga o'tiladi: %s",
                str(exc).split(", url=")[0][:200],
            )
        finally:
            await session.close()
    return None

