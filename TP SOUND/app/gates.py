"""Dashboard shartlari: kunlik cheklov, viktorina va reklama."""

import json
import logging
import random
import time
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, F, Router
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    TelegramObject,
)

from app import database as db
from app import i18n, keyboards
from app.config import settings
from app.services import youtube
from app.utils import esc

logger = logging.getLogger(__name__)

router = Router()

DEFAULTS = {"quiz_every": 5, "ad_every": 3, "daily_limit": 20}
# Kunlik limit Toshkent vaqti (UTC+5) bo'yicha yarim tunda yangilanadi.
TZ_OFFSET = 5 * 3600
DOWNLOAD_CALLBACKS = ("res:", "pick:", "hist:", "fav:", "mp4:")


async def is_on(key: str) -> bool:
    return await db.get_setting(key, "0") == "1"


async def number(key: str) -> int:
    return int(await db.get_setting(key, str(DEFAULTS[key])))


async def get_buttons(kind: str) -> list:
    return json.loads(await db.get_setting(f"{kind}_buttons", "[]") or "[]")


def parse_buttons(raw: str) -> list | None:
    """'Matn - https://link | Matn2 - https://link2' qatorlarini o'qiydi."""
    rows = []
    for line in raw.strip().splitlines():
        row = []
        for part in line.split("|"):
            text, sep, url = part.strip().rpartition(" - ")
            url = url.strip()
            if not sep or not text.strip() or " " in url:
                return None
            if not url.startswith(("https://", "http://", "tg://")):
                return None
            row.append([text.strip()[:60], url])
        rows.append(row)
    return rows or None


def parse_quiz(raw: str) -> tuple[str, list[str], int] | None:
    question, options, correct = [], [], []
    for line in raw.strip().splitlines():
        line = line.strip()
        if line.startswith(("+", "-")):
            if line[0] == "+":
                correct.append(len(options))
            options.append(line[1:].strip())
        elif line and not options:
            question.append(line)
        elif line:
            return None
    if not question or not 2 <= len(options) <= 8 or len(correct) != 1 or not all(options):
        return None
    return "\n".join(question)[:1000], options, correct[0]


async def quiz_message(quiz: Any, lang: str) -> dict[str, Any]:
    rows = [
        [InlineKeyboardButton(text=option[:60], callback_data=f"quiz:{quiz['id']}:{index}")]
        for index, option in enumerate(json.loads(quiz["options"]))
    ]
    rows += keyboards.url_rows(await get_buttons("quiz"))
    return {
        "text": i18n.t("gate_quiz", lang, question=esc(quiz["question"])),
        "reply_markup": InlineKeyboardMarkup(inline_keyboard=rows),
    }


async def send_ad(bot, chat_id: int) -> bool:
    source = await db.get_setting("ad_source", "")
    if not source:
        return False
    from_chat, message_id = source.split(":")
    rows = keyboards.url_rows(await get_buttons("ad"))
    try:
        await bot.copy_message(
            chat_id,
            int(from_chat),
            int(message_id),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=rows) if rows else None,
        )
    except Exception:
        logger.warning("Reklamani yuborib bo'lmadi", exc_info=True)
        return False
    return True


def is_download_request(event: TelegramObject, raw_state: str | None) -> bool:
    if isinstance(event, CallbackQuery):
        return (event.data or "").startswith(DOWNLOAD_CALLBACKS)
    if isinstance(event, Message):
        if event.voice:
            return True
        text = (event.text or "").strip()
        # FSM holatida (masalan profil to'ldirishda) matn yuklash so'rovi emas.
        return bool(
            text
            and not raw_state
            and not text.startswith("/")
            and youtube.extract_url(text)
        )
    return False


class GateMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if (
            user is None
            or user.id in settings.admin_ids
            or not is_download_request(event, data.get("raw_state"))
        ):
            return await handler(event, data)

        lang = await db.get_user_lang(user.id)
        target = event.message if isinstance(event, CallbackQuery) else event

        if await is_on("limit_on"):
            limit = await number("daily_limit")
            day_start = (int(time.time()) + TZ_OFFSET) // 86400 * 86400 - TZ_OFFSET
            if await db.count_user_downloads_since(user.id, day_start) >= limit:
                text = i18n.t("gate_limit", lang, n=limit)
                if isinstance(event, CallbackQuery):
                    await event.answer(text, show_alert=True)
                else:
                    await event.answer(text)
                return None

        since_quiz, since_ad = await db.get_gate_state(user.id)

        if await is_on("quiz_on") and since_quiz >= await number("quiz_every"):
            quizzes = await db.get_quizzes()
            if quizzes and target:
                if isinstance(event, CallbackQuery):
                    await event.answer()
                await target.answer(**await quiz_message(random.choice(quizzes), lang))
                return None

        since_quiz += 1
        since_ad += 1
        show_ad = await is_on("ad_on") and since_ad >= await number("ad_every")
        if show_ad:
            since_ad = 0
        await db.set_gate_state(user.id, since_quiz, since_ad)

        result = await handler(event, data)
        if show_ad and target and await send_ad(data["bot"], target.chat.id):
            await db.increment_setting("ad_shown")
        return result


@router.callback_query(F.data.startswith("quiz:"))
async def answer_quiz(callback: CallbackQuery) -> None:
    lang = await db.get_user_lang(callback.from_user.id)
    _, quiz_id, index = callback.data.split(":")
    quiz = next((q for q in await db.get_quizzes() if str(q["id"]) == quiz_id), None)
    if quiz is not None and int(index) != quiz["correct"]:
        await db.increment_setting("quiz_wrong")
        await callback.answer(i18n.t("gate_wrong", lang), show_alert=True)
        return
    # Savol o'chirilgan bo'lsa ham foydalanuvchi bloklanib qolmaydi.
    _, since_ad = await db.get_gate_state(callback.from_user.id)
    await db.set_gate_state(callback.from_user.id, 0, since_ad)
    if quiz is not None:
        await db.increment_setting("quiz_right")
    await callback.answer()
    if callback.message:
        await callback.message.edit_text(i18n.t("gate_right", lang))
