"""YouTube'ga kirish: cookies fayli, proxy va blok haqida adminga xabar."""

import logging
import os
import shutil
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Awaitable, Callable, Iterator

from app.config import settings

logger = logging.getLogger(__name__)

# Admin botga yuborgan fayl; DB bilan bir papkada turadi (volume bo'lsa saqlanib qoladi).
UPLOADED = settings.db_path.parent / "youtube_cookies.txt"
ALERT_EVERY = 6 * 3600

on_blocked: Callable[[], Awaitable[None]] | None = None
last_blocked = 0.0
_last_alert = 0.0


def cookies_path() -> str | None:
    if UPLOADED.is_file():
        return str(UPLOADED)
    return settings.ytdlp_cookies


def proxy() -> str | None:
    return os.getenv("YTDLP_PROXY", "").strip() or None


def save_cookies(content: bytes) -> bool:
    """Netscape formatidagi YouTube cookies faylini tekshirib saqlaydi."""
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return False
    rows = [line.removeprefix("#HttpOnly_").split("\t") for line in text.splitlines()]
    if not any(len(row) == 7 and row[0].endswith("youtube.com") for row in rows):
        return False
    if not text.startswith("# "):
        text = "# Netscape HTTP Cookie File\n" + text
    UPLOADED.write_text(text, encoding="utf-8")
    UPLOADED.chmod(0o600)
    return True


@contextmanager
def cookie_copy() -> Iterator[str | None]:
    """yt-dlp'ga nusxa beradi va muvaffaqiyatdan keyin yangilangan cookie'larni saqlaydi.

    YouTube sessiya cookie'larini almashtirib turadi, yt-dlp ularni faylga yozadi.
    Nusxa orqali ishlash parallel yuklashlar faylni buzib qo'yishining oldini oladi.
    """
    source = cookies_path()
    if not source or not Path(source).is_file():
        yield None
        return
    before = os.stat(source).st_mtime_ns
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / "cookies.txt"
        shutil.copyfile(source, copy)
        yield str(copy)
        # Shu orada admin yangi fayl yuklagan bo'lsa, ustidan yozmaymiz.
        if os.path.exists(source) and os.stat(source).st_mtime_ns == before:
            staged = f"{source}.{os.getpid()}.tmp"
            shutil.copyfile(copy, staged)
            os.chmod(staged, 0o600)
            os.replace(staged, source)


async def report_blocked() -> None:
    global last_blocked, _last_alert
    last_blocked = time.time()
    if on_blocked is None or last_blocked - _last_alert < ALERT_EVERY:
        return
    _last_alert = last_blocked
    try:
        await on_blocked()
    except Exception:
        logger.warning("Adminga blok haqida xabar yuborib bo'lmadi", exc_info=True)
