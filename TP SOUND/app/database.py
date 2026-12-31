import time
from contextlib import asynccontextmanager

import aiosqlite

from app.config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    tg_id INTEGER PRIMARY KEY,
    username TEXT,
    full_name TEXT,
    joined_at INTEGER NOT NULL,
    last_active INTEGER NOT NULL,
    is_blocked INTEGER NOT NULL DEFAULT 0,
    downloads INTEGER NOT NULL DEFAULT 0,
    birth_date TEXT,
    gender TEXT,
    phone TEXT,
    lang TEXT NOT NULL DEFAULT 'uz'
);

CREATE TABLE IF NOT EXISTS channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id TEXT NOT NULL UNIQUE,
    title TEXT,
    invite_link TEXT,
    added_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS downloads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    title TEXT,
    created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    url TEXT NOT NULL,
    title TEXT,
    uploader TEXT,
    duration INTEGER,
    created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS favorites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    url TEXT NOT NULL,
    title TEXT,
    uploader TEXT,
    duration INTEGER,
    created_at INTEGER NOT NULL,
    UNIQUE(user_id, url)
);

CREATE TABLE IF NOT EXISTS quizzes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question TEXT NOT NULL,
    options TEXT NOT NULL,
    correct INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS gate_state (
    user_id INTEGER PRIMARY KEY,
    since_quiz INTEGER NOT NULL DEFAULT 0,
    since_ad INTEGER NOT NULL DEFAULT 0
);
"""


@asynccontextmanager
async def _connect():
    async with aiosqlite.connect(settings.db_path) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA journal_mode=WAL")
        await db.execute("PRAGMA busy_timeout=5000")
        await db.execute("PRAGMA synchronous=NORMAL")
        yield db


async def init_db() -> None:
    async with _connect() as db:
        await db.executescript(SCHEMA)
        cursor = await db.execute("PRAGMA table_info(users)")
        existing = {row["name"] for row in await cursor.fetchall()}
        for column in ("birth_date", "gender", "phone"):
            if column not in existing:
                await db.execute(f"ALTER TABLE users ADD COLUMN {column} TEXT")
        if "lang" not in existing:
            await db.execute("ALTER TABLE users ADD COLUMN lang TEXT NOT NULL DEFAULT 'uz'")
        await db.commit()


async def upsert_user(user_id: int, username: str | None, full_name: str | None) -> None:
    now = int(time.time())
    async with _connect() as db:
        await db.execute(
            """
            INSERT INTO users (tg_id, username, full_name, joined_at, last_active)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(tg_id) DO UPDATE SET
                username = excluded.username,
                full_name = excluded.full_name,
                last_active = excluded.last_active
            """,
            (user_id, username, full_name, now, now),
        )
        await db.commit()


async def get_user(user_id: int) -> aiosqlite.Row | None:
    async with _connect() as db:
        cursor = await db.execute("SELECT * FROM users WHERE tg_id = ?", (user_id,))
        return await cursor.fetchone()


async def count_users() -> int:
    async with _connect() as db:
        cursor = await db.execute("SELECT COUNT(*) AS c FROM users")
        row = await cursor.fetchone()
        return int(row["c"])


async def count_active_since(seconds: int) -> int:
    since = int(time.time()) - seconds
    async with _connect() as db:
        cursor = await db.execute(
            "SELECT COUNT(*) AS c FROM users WHERE last_active >= ?", (since,)
        )
        row = await cursor.fetchone()
        return int(row["c"])


async def count_blocked() -> int:
    async with _connect() as db:
        cursor = await db.execute("SELECT COUNT(*) AS c FROM users WHERE is_blocked = 1")
        row = await cursor.fetchone()
        return int(row["c"])


async def count_downloads() -> int:
    async with _connect() as db:
        cursor = await db.execute("SELECT COUNT(*) AS c FROM downloads")
        row = await cursor.fetchone()
        return int(row["c"])


async def get_user_ids(include_blocked: bool = False) -> list[int]:
    query = "SELECT tg_id FROM users"
    if not include_blocked:
        query += " WHERE is_blocked = 0"
    async with _connect() as db:
        cursor = await db.execute(query)
        rows = await cursor.fetchall()
        return [int(row["tg_id"]) for row in rows]


async def get_last_users(limit: int = 10) -> list[aiosqlite.Row]:
    async with _connect() as db:
        cursor = await db.execute(
            "SELECT * FROM users ORDER BY last_active DESC LIMIT ?", (limit,)
        )
        return list(await cursor.fetchall())


async def get_all_users() -> list[aiosqlite.Row]:
    async with _connect() as db:
        cursor = await db.execute("SELECT * FROM users ORDER BY joined_at DESC")
        return list(await cursor.fetchall())


async def update_profile(
    user_id: int, birth_date: str | None, gender: str | None, phone: str | None
) -> bool:
    async with _connect() as db:
        cursor = await db.execute(
            """
            UPDATE users SET birth_date = ?, gender = ?, phone = ?
            WHERE tg_id = ?
            """,
            (birth_date, gender, phone, user_id),
        )
        await db.commit()
        return cursor.rowcount > 0


async def get_user_lang(user_id: int) -> str:
    async with _connect() as db:
        cursor = await db.execute("SELECT lang FROM users WHERE tg_id = ?", (user_id,))
        row = await cursor.fetchone()
        lang = (row["lang"] if row else "uz") or "uz"
        return lang if lang in {"uz", "en", "ru"} else "uz"


async def set_user_lang(user_id: int, lang: str) -> None:
    if lang not in {"uz", "en", "ru"}:
        lang = "uz"
    async with _connect() as db:
        await db.execute("UPDATE users SET lang = ? WHERE tg_id = ?", (lang, user_id))
        await db.commit()


async def set_user_blocked(user_id: int, blocked: bool) -> bool:
    async with _connect() as db:
        cursor = await db.execute(
            "UPDATE users SET is_blocked = ? WHERE tg_id = ?",
            (1 if blocked else 0, user_id),
        )
        await db.commit()
        return cursor.rowcount > 0


async def log_download(user_id: int, kind: str, title: str) -> None:
    now = int(time.time())
    async with _connect() as db:
        await db.execute(
            "INSERT INTO downloads (user_id, kind, title, created_at) VALUES (?, ?, ?, ?)",
            (user_id, kind, title, now),
        )
        await db.execute(
            "UPDATE users SET downloads = downloads + 1 WHERE tg_id = ?", (user_id,)
        )
        await db.commit()


async def add_history(
    user_id: int,
    url: str,
    title: str | None,
    uploader: str | None = None,
    duration: int | None = None,
) -> None:
    now = int(time.time())
    async with _connect() as db:
        await db.execute(
            """
            INSERT INTO history (user_id, url, title, uploader, duration, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, url, title, uploader, duration, now),
        )
        await db.commit()


async def get_history(user_id: int, limit: int = 20) -> list[aiosqlite.Row]:
    async with _connect() as db:
        cursor = await db.execute(
            "SELECT * FROM history WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        )
        return list(await cursor.fetchall())


async def add_favorite(
    user_id: int,
    url: str,
    title: str | None,
    uploader: str | None = None,
    duration: int | None = None,
) -> bool:
    now = int(time.time())
    async with _connect() as db:
        try:
            await db.execute(
                """
                INSERT INTO favorites
                    (user_id, url, title, uploader, duration, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, url, title, uploader, duration, now),
            )
            await db.commit()
            return True
        except aiosqlite.IntegrityError:
            return False


async def remove_favorite(favorite_id: int, user_id: int) -> bool:
    async with _connect() as db:
        cursor = await db.execute(
            "DELETE FROM favorites WHERE id = ? AND user_id = ?",
            (favorite_id, user_id),
        )
        await db.commit()
        return cursor.rowcount > 0


async def get_favorites(user_id: int, limit: int = 20) -> list[aiosqlite.Row]:
    async with _connect() as db:
        cursor = await db.execute(
            "SELECT * FROM favorites WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        )
        return list(await cursor.fetchall())


async def get_channels() -> list[aiosqlite.Row]:
    async with _connect() as db:
        cursor = await db.execute("SELECT * FROM channels ORDER BY id")
        return list(await cursor.fetchall())


async def add_channel(chat_id: str, title: str, invite_link: str | None) -> bool:
    now = int(time.time())
    async with _connect() as db:
        try:
            await db.execute(
                "INSERT INTO channels (chat_id, title, invite_link, added_at) VALUES (?, ?, ?, ?)",
                (chat_id, title, invite_link, now),
            )
            await db.commit()
            return True
        except aiosqlite.IntegrityError:
            return False


async def remove_channel(channel_id: int) -> None:
    async with _connect() as db:
        await db.execute("DELETE FROM channels WHERE id = ?", (channel_id,))
        await db.commit()


async def get_setting(key: str, default: str = "") -> str:
    async with _connect() as db:
        cursor = await db.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = await cursor.fetchone()
        return row["value"] if row else default


async def set_setting(key: str, value: str) -> None:
    async with _connect() as db:
        await db.execute(
            """
            INSERT INTO settings (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (key, value),
        )
        await db.commit()



async def count_user_downloads_since(user_id: int, since: int) -> int:
    async with _connect() as db:
        cursor = await db.execute(
            "SELECT COUNT(*) AS c FROM downloads WHERE user_id = ? AND created_at >= ?",
            (user_id, since),
        )
        row = await cursor.fetchone()
        return int(row["c"])


async def get_quizzes() -> list[aiosqlite.Row]:
    async with _connect() as db:
        cursor = await db.execute("SELECT * FROM quizzes ORDER BY id")
        return list(await cursor.fetchall())


async def add_quiz(question: str, options: str, correct: int) -> None:
    async with _connect() as db:
        await db.execute(
            "INSERT INTO quizzes (question, options, correct) VALUES (?, ?, ?)",
            (question, options, correct),
        )
        await db.commit()


async def remove_quiz(quiz_id: int) -> None:
    async with _connect() as db:
        await db.execute("DELETE FROM quizzes WHERE id = ?", (quiz_id,))
        await db.commit()


async def get_gate_state(user_id: int) -> tuple[int, int]:
    async with _connect() as db:
        cursor = await db.execute(
            "SELECT since_quiz, since_ad FROM gate_state WHERE user_id = ?", (user_id,)
        )
        row = await cursor.fetchone()
        return (row["since_quiz"], row["since_ad"]) if row else (0, 0)


async def set_gate_state(user_id: int, since_quiz: int, since_ad: int) -> None:
    async with _connect() as db:
        await db.execute(
            """
            INSERT INTO gate_state (user_id, since_quiz, since_ad) VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                since_quiz = excluded.since_quiz, since_ad = excluded.since_ad
            """,
            (user_id, since_quiz, since_ad),
        )
        await db.commit()


async def increment_setting(key: str) -> None:
    async with _connect() as db:
        await db.execute(
            """
            INSERT INTO settings (key, value) VALUES (?, '1')
            ON CONFLICT(key) DO UPDATE SET value = CAST(value AS INTEGER) + 1
            """,
            (key,),
        )
        await db.commit()
