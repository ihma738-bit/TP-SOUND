import logging
from pathlib import Path
from typing import Any

from shazamio import Shazam

logger = logging.getLogger(__name__)

_shazam: Shazam | None = None


def _client() -> Shazam:
    global _shazam
    if _shazam is None:
        _shazam = Shazam()
    return _shazam


async def recognize(path: Path) -> dict[str, Any] | None:
    try:
        result = await _client().recognize(str(path))
    except Exception:
        logger.exception("Shazam orqali aniqlashda xatolik")
        return None
    if not result:
        return None
    track = result.get("track")
    if not track:
        return None
    title = (track.get("title") or "").strip()
    artist = (track.get("subtitle") or "").strip()
    if not title:
        return None
    query = f"{artist} {title}".strip() if artist else title
    return {
        "title": title,
        "artist": artist,
        "query": query,
        "url": track.get("url"),
    }


async def close() -> None:
    global _shazam
    if _shazam is not None:
        try:
            await _shazam.close()
        except Exception:
            logger.exception("Shazam klientini yopishda xatolik")
        _shazam = None

