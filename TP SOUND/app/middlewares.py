import logging
import time
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, Bot
from aiogram.enums import ChatMemberStatus
from aiogram.types import CallbackQuery, Message, TelegramObject

from app import database as db
from app import gates, i18n, keyboards
from app.config import settings
from app.utils import esc

logger = logging.getLogger(__name__)

_sub_cache: dict[int, tuple[float, bool]] = {}
SUB_CACHE_TTL = 60.0
# Bot kanal administratori bo'lmasa, get_chat_member har safar sekin xatolik qaytaradi.
_uncheckable_channels: dict[str, float] = {}
UNCHECKABLE_TTL = 300.0


def _prune_expired(store: dict, now: float, ttl: float, limit: int = 10000) -> None:
    if len(store) <= limit:
        return
    for key, item in list(store.items()):
        timestamp = item[0] if isinstance(item, tuple) else item
        if now - timestamp >= ttl:
            store.pop(key, None)
    if len(store) > limit:
        for key in list(store)[: len(store) - limit]:
            store.pop(key, None)


def set_subscription_cache(user_id: int, subscribed: bool) -> None:
    now = time.time()
    _prune_expired(_sub_cache, now, SUB_CACHE_TTL)
    _sub_cache[user_id] = (now, subscribed)


def invalidate_subscription_cache(user_id: int) -> None:
    _sub_cache.pop(user_id, None)


def clear_subscription_cache() -> None:
    _sub_cache.clear()
    _uncheckable_channels.clear()


def _api_chat_id(chat_id: Any) -> Any:
    if isinstance(chat_id, str) and chat_id.lstrip("-").isdigit():
        return int(chat_id)
    return chat_id


async def is_user_subscribed(bot: Bot, user_id: int, channels: list[Any]) -> bool:
    now = time.time()
    for channel in channels:
        chat_key = str(channel["chat_id"])
        if now - _uncheckable_channels.get(chat_key, 0.0) < UNCHECKABLE_TTL:
            continue
        try:
            member = await bot.get_chat_member(
                _api_chat_id(channel["chat_id"]), user_id
            )
        except Exception as exc:
            _uncheckable_channels[chat_key] = now
            logger.warning(
                "Obunani tekshirib bo'lmadi (%s). Botni kanalga administrator qilib qo'ying: %s",
                channel["chat_id"],
                exc,
            )
            continue
        status = member.status
        if status in (
            ChatMemberStatus.CREATOR,
            ChatMemberStatus.ADMINISTRATOR,
            ChatMemberStatus.MEMBER,
        ):
            continue
        if status == ChatMemberStatus.RESTRICTED and getattr(member, "is_member", False):
            continue
        return False
    return True


async def _subscription_prompt(channels: list[Any], lang: str) -> dict[str, Any]:
    text = _subscription_text(channels, lang)
    custom = await db.get_setting("sub_text", "")
    if custom:
        text += "\n\n" + custom
    return {
        "text": text,
        "reply_markup": keyboards.subscription_keyboard(
            channels, lang, await gates.get_buttons("sub")
        ),
    }


def _subscription_text(channels: list[Any], lang: str = "uz") -> str:
    names = "\n".join(
        f"• {esc(channel['title'] or channel['chat_id'])}" for channel in channels
    )
    return i18n.t("sub_required", lang, channels=names)


class ForceSubMiddleware(BaseMiddleware):
    def __init__(self, bot: Bot) -> None:
        self.bot = bot

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is None or user.is_bot:
            return await handler(event, data)

        await db.upsert_user(user.id, user.username, user.full_name)
        lang = await db.get_user_lang(user.id)

        if user.id in settings.admin_ids:
            return await handler(event, data)

        record = await db.get_user(user.id)
        if record and record["is_blocked"]:
            text = i18n.t("blocked", lang)
            if isinstance(event, CallbackQuery):
                await event.answer(text, show_alert=True)
            elif isinstance(event, Message):
                await event.answer(text)
            return None

        if isinstance(event, CallbackQuery) and event.data == "sub:check":
            return await handler(event, data)

        channels = await db.get_channels()
        enabled = (await db.get_setting("force_sub", "1")) == "1"
        if not enabled or not channels:
            return await handler(event, data)

        cached = _sub_cache.get(user.id)
        if cached and cached[1] and time.time() - cached[0] < SUB_CACHE_TTL:
            subscribed = True
        else:
            subscribed = await is_user_subscribed(self.bot, user.id, channels)
            if subscribed:
                set_subscription_cache(user.id, True)

        if subscribed:
            return await handler(event, data)

        if isinstance(event, CallbackQuery):
            await event.answer(i18n.t("sub_need_first", lang), show_alert=True)
            if event.message:
                await event.message.answer(**await _subscription_prompt(channels, lang))
        elif isinstance(event, Message):
            await event.answer(**await _subscription_prompt(channels, lang))
        return None


class ThrottlingMiddleware(BaseMiddleware):
    def __init__(self, rate: float = 0.35) -> None:
        self.rate = rate
        self._last: dict[int, float] = {}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is not None and user.id not in settings.admin_ids:
            # Komandalar hech qachon jim qoldirilmasligi kerak.
            if isinstance(event, Message) and (event.text or "").startswith("/"):
                return await handler(event, data)
            now = time.monotonic()
            last = self._last.get(user.id, 0.0)
            if now - last < self.rate:
                # Ilgari xabarlar jim tashlab yuborilar edi — endi foydalanuvchi
                # har doim qisqa javob oladi.
                try:
                    wait_text = i18n.t("wait", await db.get_user_lang(user.id))
                    if isinstance(event, CallbackQuery):
                        await event.answer(wait_text)
                    elif isinstance(event, Message):
                        await event.answer(wait_text)
                except Exception:
                    pass
                return None
            _prune_expired(self._last, now, 3600.0)
            self._last[user.id] = now
        return await handler(event, data)

