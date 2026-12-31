import asyncio
import logging
import os
from logging.handlers import RotatingFileHandler

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommandScopeChat, ErrorEvent

from app import cache, commands, database, gates, i18n
from app.config import settings
from app.handlers import admin, dashboard, search, start
from app.middlewares import ForceSubMiddleware, ThrottlingMiddleware
from app.services import shazam, youtube_access
from app.utils import cleanup_old_temp, get_ffmpeg_path
from app.webapp_server import start_webapp_server

LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)
try:
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    _file_handler = RotatingFileHandler(
        settings.db_path.parent / "bot.log",
        maxBytes=2 * 1024 * 1024,
        backupCount=2,
        encoding="utf-8",
    )
    _file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logging.getLogger().addHandler(_file_handler)
except Exception:
    logging.exception("Log faylini ochib bo'lmadi")
logger = logging.getLogger("tp_sound")


async def check_ffmpeg() -> bool:
    try:
        process = await asyncio.create_subprocess_exec(
            get_ffmpeg_path(),
            "-version",
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        await process.wait()
        return process.returncode == 0
    except FileNotFoundError:
        return False


async def set_commands(bot: Bot) -> None:
    await bot.set_my_commands(commands.commands_for("uz"))
    for admin_id in settings.admin_ids:
        try:
            await bot.set_my_commands(
                commands.commands_for("uz", admin=True),
                scope=BotCommandScopeChat(chat_id=admin_id),
            )
        except Exception:
            logger.warning("Admin %s uchun komandalar o'rnatilmadi", admin_id)


async def _alert_blocked(bot: Bot) -> None:
    for admin_id in settings.admin_ids:
        lang = await database.get_user_lang(admin_id)
        await bot.send_message(admin_id, i18n.t("yt_alert", lang))


async def _periodic_cleanup() -> None:
    while True:
        await asyncio.sleep(1800)
        try:
            removed_temp = cleanup_old_temp()
            removed_cache = cache.cleanup_old_cache()
            if removed_temp or removed_cache:
                logger.info(
                    "Tozalash: %s eski tmp, %s eski kesh", removed_temp, removed_cache
                )
        except Exception:
            logger.exception("Davriy tozalashda xatolik")


async def on_error(event: ErrorEvent) -> bool:
    logger.error("Update xatoligi: %r", event.exception, exc_info=event.exception)
    update = event.event
    callback = getattr(update, "callback_query", None)
    message = getattr(update, "message", None) or getattr(
        update, "edited_message", None
    )
    if message is None and callback is not None:
        message = getattr(callback, "message", None)
    from_user = getattr(update, "from_user", None) or (
        getattr(callback, "from_user", None) if callback else None
    )
    lang = (
        await database.get_user_lang(from_user.id)
        if from_user is not None
        else "uz"
    )
    text = i18n.t("error_generic", lang)
    try:
        if message is not None:
            await message.answer(text)
        elif callback is not None:
            await callback.answer(text, show_alert=True)
    except Exception:
        logger.warning("Xatolik xabarini yuborib bo'lmadi")
    return True


async def main() -> None:
    await database.init_db()
    removed = cleanup_old_temp()
    if removed:
        logger.info("Eski vaqtinchalik papkalar tozalandi: %s", removed)
    removed_cache = cache.cleanup_old_cache()
    if removed_cache:
        logger.info("Eski kesh fayllari tozalandi: %s", removed_cache)

    if not await check_ffmpeg():
        logger.warning(
            "ffmpeg topilmadi! MP3/MP4 yaratish uchun ffmpeg o'rnatilishi shart. "
            "README.md faylidagi ko'rsatmalarga qarang."
        )

    webapp_runner = await start_webapp_server(int(os.getenv("PORT", "8080")))
    if not settings.webapp_url:
        logger.info(
            "WEBAPP_URL ko'rsatilmadi — Railway domaini bilan .env/.env var to'ldiring."
        )

    bot = Bot(
        settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    youtube_access.on_blocked = lambda: _alert_blocked(bot)

    throttling = ThrottlingMiddleware()
    force_sub = ForceSubMiddleware(bot)
    dp.message.outer_middleware(throttling)
    dp.callback_query.outer_middleware(throttling)
    dp.message.outer_middleware(force_sub)
    dp.callback_query.outer_middleware(force_sub)

    gate = gates.GateMiddleware()
    dp.message.outer_middleware(gate)
    dp.callback_query.outer_middleware(gate)

    dp.include_router(admin.router)
    dp.include_router(dashboard.router)
    dp.include_router(gates.router)
    dp.include_router(start.router)
    dp.include_router(search.router)

    dp.errors.register(on_error)

    try:
        # Telegram bilan aloqani tasdiqlaymiz va eski webhook bo'lsa o'chiramiz.
        # Webhook turib qolsa, polling hech qanday xabarni olmaydi.
        for attempt in range(1, 4):
            try:
                me = await bot.get_me()
                logger.info("Bot tasdiqlandi: @%s (%s)", me.username, me.first_name)
                await bot.delete_webhook(drop_pending_updates=False)
                break
            except Exception as exc:
                logger.warning(
                    "Telegram API bilan bog'lanishda xatolik (%s/3): %s",
                    attempt,
                    exc,
                )
                if attempt == 3:
                    raise
                await asyncio.sleep(2**attempt)
        await set_commands(bot)

        cleanup_task = asyncio.create_task(_periodic_cleanup())
        logger.info(
            "TP SOUND bot ishga tushdi (bir vaqtda maksimal %s yuklash)",
            settings.max_concurrent_downloads,
        )
        try:
            await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
        finally:
            cleanup_task.cancel()
            await asyncio.gather(cleanup_task, return_exceptions=True)
    finally:
        await shazam.close()
        await bot.session.close()
        if webapp_runner is not None:
            await webapp_runner.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot to'xtatildi")

