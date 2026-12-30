import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _parse_admin_ids(raw: str) -> tuple[int, ...]:
    ids: list[int] = []
    for part in raw.replace(";", ",").split(","):
        part = part.strip()
        if part.lstrip("-").isdigit():
            ids.append(int(part))
    return tuple(ids)


@dataclass(frozen=True)
class Config:
    bot_token: str
    admin_ids: tuple[int, ...]
    db_path: Path
    download_dir: Path
    cache_dir: Path
    max_upload_bytes: int
    ffmpeg_location: str | None
    ytdlp_cookies: str | None
    webapp_url: str | None
    request_timeout: int
    search_timeout: int
    download_timeout: int
    max_concurrent_downloads: int


def _load_config() -> Config:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token or ":" not in token:
        raise RuntimeError(
            "BOT_TOKEN topilmadi. .env faylini .env.example asosida to'ldiring."
        )

    db_path = Path(os.getenv("DB_PATH", "data/bot.db"))
    if not db_path.is_absolute():
        db_path = BASE_DIR / db_path

    download_dir = Path(os.getenv("DOWNLOAD_DIR", "tmp"))
    if not download_dir.is_absolute():
        download_dir = BASE_DIR / download_dir

    db_path.parent.mkdir(parents=True, exist_ok=True)
    download_dir.mkdir(parents=True, exist_ok=True)

    cache_dir = Path(os.getenv("CACHE_DIR", "data/cache"))
    if not cache_dir.is_absolute():
        cache_dir = BASE_DIR / cache_dir
    cache_dir.mkdir(parents=True, exist_ok=True)

    ffmpeg_location = os.getenv("FFMPEG_LOCATION", "").strip() or None
    ytdlp_cookies = os.getenv("YTDLP_COOKIES", "").strip() or None
    if ytdlp_cookies and ("\t" in ytdlp_cookies or "Netscape HTTP Cookie File" in ytdlp_cookies):
        # Railway kabi muhitda fayl o'rniga to'g'ridan-to'g'ri cookie matni berilishi mumkin.
        cookie_file = BASE_DIR / "cookies_from_env.txt"
        cookie_file.write_text(ytdlp_cookies, encoding="utf-8")
        ytdlp_cookies = str(cookie_file)
    elif ytdlp_cookies and not Path(ytdlp_cookies).is_absolute():
        ytdlp_cookies = str(BASE_DIR / ytdlp_cookies)
    webapp_url = os.getenv("WEBAPP_URL", "").strip().rstrip("/") or None
    # Foydalanuvchi so'roviga tez javob: qidiruv va tanlangan yuklash alohida limitda.
    def _int_env(name: str, default: int, lo: int, hi: int) -> int:
        try:
            value = int(os.getenv(name, str(default)))
        except ValueError:
            value = default
        return max(lo, min(hi, value))

    request_timeout = _int_env("REQUEST_TIMEOUT", 90, 5, 120)
    search_timeout = _int_env("SEARCH_TIMEOUT", 3, 2, 30)
    download_timeout = _int_env("DOWNLOAD_TIMEOUT", 75, 3, 120)
    max_concurrent_downloads = _int_env("MAX_CONCURRENT_DOWNLOADS", 4, 1, 16)

    return Config(
        bot_token=token,
        admin_ids=_parse_admin_ids(os.getenv("ADMIN_IDS", "")),
        db_path=db_path,
        download_dir=download_dir,
        cache_dir=cache_dir,
        max_upload_bytes=int(os.getenv("MAX_UPLOAD_MB", "49")) * 1024 * 1024,
        ffmpeg_location=ffmpeg_location,
        ytdlp_cookies=ytdlp_cookies,
        webapp_url=webapp_url,
        request_timeout=request_timeout,
        search_timeout=search_timeout,
        download_timeout=download_timeout,
        max_concurrent_downloads=max_concurrent_downloads,
    )


settings = _load_config()

