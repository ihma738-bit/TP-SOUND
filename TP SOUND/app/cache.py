import hashlib
import json
import os
import shutil
import time
import uuid
from pathlib import Path
from typing import Any

from app.config import settings

_store: dict[str, tuple[float, Any]] = {}

DEFAULT_TTL = 3600
SEARCH_TTL = 600
AUDIO_TTL = 86400


def _prune(store: dict, now: float, limit: int = 5000) -> None:
    if len(store) <= limit:
        return
    for key, item in list(store.items()):
        if now > item[0]:
            store.pop(key, None)
    if len(store) > limit:
        for key in list(store)[: len(store) - limit]:
            store.pop(key, None)


def put(payload: Any, ttl: int = DEFAULT_TTL) -> str:
    token = uuid.uuid4().hex[:10]
    now = time.time()
    _prune(_store, now)
    _store[token] = (now + ttl, payload)
    return token


def get(token: str) -> Any | None:
    item = _store.get(token)
    if item is None:
        return None
    expires_at, payload = item
    if time.time() > expires_at:
        _store.pop(token, None)
        return None
    return payload


def drop(token: str) -> None:
    _store.pop(token, None)


_SEARCH: dict[str, tuple[float, list[dict[str, Any]]]] = {}


def _search_key(query: str, limit: int) -> str:
    return f"{query.strip().lower()}|{limit}"


def search_get(query: str, limit: int) -> list[dict[str, Any]] | None:
    item = _SEARCH.get(_search_key(query, limit))
    if item and time.time() <= item[0]:
        return item[1]
    return None


def search_put(query: str, limit: int, results: list[dict[str, Any]]) -> None:
    now = time.time()
    _prune(_SEARCH, now, limit=3000)
    _SEARCH[_search_key(query, limit)] = (now + SEARCH_TTL, results)


def _audio_paths(url: str) -> tuple[Path, Path]:
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()
    return (
        settings.cache_dir / f"{digest}.mp3",
        settings.cache_dir / f"{digest}.json",
    )


def audio_get(url: str) -> dict[str, Any] | None:
    mp3_path, meta_path = _audio_paths(url)
    if not mp3_path.is_file() or not meta_path.is_file():
        return None
    if time.time() - mp3_path.stat().st_mtime > AUDIO_TTL:
        return None
    try:
        with meta_path.open("r", encoding="utf-8") as file:
            info = json.load(file)
    except (OSError, ValueError):
        return None
    info["file_path"] = mp3_path
    return info


def audio_put(url: str, info: dict[str, Any]) -> dict[str, Any]:
    mp3_path, meta_path = _audio_paths(url)
    source = Path(info["file_path"])
    temp_mp3 = mp3_path.with_suffix(f".{uuid.uuid4().hex}.tmp")
    temp_meta = meta_path.with_suffix(f".{uuid.uuid4().hex}.tmp")
    try:
        shutil.copy2(source, temp_mp3)
        meta = {
            "id": info.get("id"),
            "title": info.get("title"),
            "uploader": info.get("uploader"),
            "duration": info.get("duration"),
            "url": info.get("url") or url,
        }
        with temp_meta.open("w", encoding="utf-8") as file:
            json.dump(meta, file, ensure_ascii=False)
        os.replace(temp_mp3, mp3_path)
        os.replace(temp_meta, meta_path)
    finally:
        temp_mp3.unlink(missing_ok=True)
        temp_meta.unlink(missing_ok=True)
    cached = dict(info)
    cached["file_path"] = mp3_path
    return cached


def cleanup_old_cache(max_age_seconds: int = AUDIO_TTL) -> int:
    now = time.time()
    removed = 0
    for entry in settings.cache_dir.iterdir():
        try:
            if entry.suffix in (".mp3", ".json") and now - entry.stat().st_mtime > max_age_seconds:
                entry.unlink(missing_ok=True)
                removed += 1
        except OSError:
            continue
    return removed

