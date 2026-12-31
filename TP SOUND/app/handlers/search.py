import asyncio
import json
import logging
import os
import time

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, FSInputFile, Message

from app import cache
from app import database as db
from app import i18n, keyboards
from app.config import settings
from app.progress import MessageProgress
from app.services import shazam, youtube
from app.services.youtube import FileTooLargeError, RequestTimeoutError, YouTubeBlockedError
from app.utils import (
    cleanup,
    convert_voice_to_wav,
    esc,
    fmt_duration,
    new_temp_dir,
)

logger = logging.getLogger(__name__)

router = Router()

SEARCH_LIMIT = 12
PAGE_SIZE = 10
# Har qidiruvda oldindan yuklash YouTube so'rovlarini ko'paytirib, IP bloklanishiga
# olib keladi. Kerak bo'lsa PREFETCH_COUNT o'zgaruvchisi bilan yoqiladi.
PREFETCH_COUNT = int(os.getenv("PREFETCH_COUNT", "0") or 0)
_PREFETCH: dict[str, asyncio.Task] = {}
_PREFETCH_SEM = asyncio.Semaphore(2)


async def _lang(user_id: int) -> str:
    return await db.get_user_lang(user_id)


def _timeout_text(exc: RequestTimeoutError, kind: str, lang: str) -> str:
    return "⏳ " + i18n.t(f"timeout_{kind}", lang, seconds=exc.seconds)


def _prefetch_top(urls: list[str]) -> None:
    """Dastlabki natijalarni fon oldida keshga tayyorlaydi — tanlanganda bir zumda beriladi."""
    for url in urls:
        if not url or url in _PREFETCH or cache.audio_get(url) is not None:
            continue

        async def job(target_url: str = url) -> None:
            tmp = new_temp_dir()
            try:
                async with _PREFETCH_SEM:
                    await youtube.download_audio(
                        target_url,
                        tmp,
                        timeout=min(settings.request_timeout, 25),
                        prefetch=True,
                    )
            except Exception:
                pass
            finally:
                cleanup(tmp)
                _PREFETCH.pop(target_url, None)

        _PREFETCH[url] = asyncio.create_task(job())


def _audio_caption(info: dict) -> str:
    lines = [f"🎵 <b>{esc(info.get('title'))}</b>"]
    if info.get("uploader"):
        lines.append(f"👤 {esc(info['uploader'])}")
    if info.get("duration"):
        lines.append(f"⏱ {fmt_duration(info['duration'])}")
    return "\n".join(lines)


async def _send_audio(message: Message, info: dict, user_id: int, lang: str) -> None:
    duration = int(info.get("duration") or 0)
    await db.add_history(
        user_id,
        str(info.get("url") or ""),
        str(info.get("title") or ""),
        str(info.get("uploader") or "") or None,
        duration or None,
    )
    await message.answer_audio(
        audio=FSInputFile(info["file_path"]),
        title=str(info.get("title") or "Nomsiz")[:60],
        performer=str(info.get("uploader") or "")[:60] or None,
        duration=duration if duration > 0 else None,
        caption=_audio_caption(info),
    )
    token = cache.put(
        {
            "type": "video",
            "url": info.get("url"),
            "title": info.get("title"),
            "uploader": info.get("uploader"),
            "duration": info.get("duration"),
        }
    )
    await message.answer(
        i18n.t("mp4_prompt", lang),
        reply_markup=keyboards.mp4_prompt_keyboard(token, lang),
    )


async def _finish_progress(progress: MessageProgress, lang: str) -> None:
    await progress.set(100, i18n.t("ready_progress", lang))
    await progress.flush()
    await progress.stop()


async def _download_and_send(
    target: Message, user_id: int, item: dict, lang: str
) -> None:
    url = str(item.get("url") or "")
    cached = cache.audio_get(url) if url else None
    if cached is not None:
        # Keshdan bir zumda yuborish: ortiqcha status xabarisiz ~3 s ichida yetadi.
        await _send_audio(target, cached, user_id, lang)
        await db.log_download(user_id, "audio_pick", str(cached.get("title") or ""))
        return
    status = await target.answer(i18n.t("downloading", lang))
    progress = MessageProgress(status, "MP3")
    progress.start_tick(limit=80)
    tmp = new_temp_dir()
    try:
        info = await youtube.download_audio(url, tmp, progress=progress, lang=lang)
        await _finish_progress(progress, lang)
        await _send_audio(target, info, user_id, lang)
        await db.log_download(user_id, "audio_pick", str(info.get("title") or ""))
        await status.delete()
    except FileTooLargeError:
        await progress.fail(i18n.t("too_large_audio", lang))
    except YouTubeBlockedError:
        await progress.fail(i18n.t("audio_blocked", lang))
    except RequestTimeoutError as exc:
        await progress.fail(_timeout_text(exc, "audio", lang))
    except Exception:
        logger.exception("Tanlangan natijani yuklashda xatolik")
        await progress.fail(i18n.t("download_error", lang))
    finally:
        await progress.stop()
        cleanup(tmp)


async def _handle_link(message: Message, url: str) -> None:
    lang = await _lang(message.from_user.id)
    cached = cache.audio_get(url)
    if cached is not None:
        await _send_audio(message, cached, message.from_user.id, lang)
        await db.log_download(
            message.from_user.id, "audio", str(cached.get("title") or "")
        )
        return
    status = await message.answer(i18n.t("link_downloading", lang))
    progress = MessageProgress(status, "MP3")
    progress.start_tick(limit=80)
    tmp = new_temp_dir()
    try:
        info = await youtube.download_audio(url, tmp, progress=progress, lang=lang)
        await _finish_progress(progress, lang)
        await _send_audio(message, info, message.from_user.id, lang)
        await db.log_download(
            message.from_user.id, "audio", str(info.get("title") or "")
        )
        await status.delete()
    except FileTooLargeError:
        await progress.fail(i18n.t("too_large_audio", lang))
    except YouTubeBlockedError:
        await progress.fail(i18n.t("audio_blocked", lang))
    except RequestTimeoutError as exc:
        await progress.fail(_timeout_text(exc, "audio", lang))
    except Exception:
        logger.exception("Havoladan audio yuklashda xatolik: %s", url)
        await progress.fail(i18n.t("link_error", lang))
    finally:
        await progress.stop()
        cleanup(tmp)


def _render_page(query: str, results: list[dict], page: int, lang: str) -> str:
    pages = max(1, (len(results) + PAGE_SIZE - 1) // PAGE_SIZE)
    start = page * PAGE_SIZE
    lines = [i18n.t("results_title", lang, query=esc(query[:120])) + "\n"]
    for index in range(start, min(start + PAGE_SIZE, len(results))):
        item = results[index]
        uploader = item.get("uploader") or "—"
        lines.append(
            f"{index + 1}. {esc(item['title'])} — {esc(uploader)} "
            f"<i>({fmt_duration(item.get('duration'))})</i>"
        )
    lines.append("\n" + i18n.t("page", lang, page=page + 1, pages=pages))
    lines.append(i18n.t("pick_number", lang))
    return "\n".join(lines)


async def _handle_text(message: Message, query: str) -> None:
    lang = await _lang(message.from_user.id)
    status = await message.answer(i18n.t("searching", lang, query=esc(query[:120])))
    progress = MessageProgress(status, i18n.t("search_progress", lang))
    progress.start_tick(limit=85, step=12, interval=0.35)
    try:
        results = await youtube.search(
            query, limit=SEARCH_LIMIT, progress=progress, lang=lang
        )
        await _finish_progress(progress, lang)
        if not results:
            await status.edit_text(i18n.t("not_found", lang))
            return
        token = cache.put(
            {"type": "results", "query": query, "results": results}, ttl=1800
        )
        await status.edit_text(
            _render_page(query, results, 0, lang),
            reply_markup=keyboards.results_paged_keyboard(token, 0, len(results), lang),
        )
        _prefetch_top([item["url"] for item in results[:PREFETCH_COUNT] if item.get("url")])
    except RequestTimeoutError as exc:
        await progress.fail(_timeout_text(exc, "search", lang))
    except Exception:
        logger.exception("Qidiruvda xatolik: %s", query)
        await progress.fail(i18n.t("error_generic", lang))
    finally:
        await progress.stop()


@router.message(F.voice)
async def voice_search(message: Message, bot) -> None:
    lang = await _lang(message.from_user.id)
    started = time.monotonic()

    def remaining() -> int:
        return max(5, int(settings.request_timeout - (time.monotonic() - started)))

    status = await message.answer(i18n.t("voice_processing", lang))
    progress = MessageProgress(status, i18n.t("voice_progress", lang))
    progress.start_tick(limit=60, step=8)
    tmp = new_temp_dir()
    try:
        file = await asyncio.wait_for(
            bot.get_file(message.voice.file_id), timeout=remaining()
        )
        ogg_path = tmp / "voice.ogg"
        await asyncio.wait_for(
            bot.download_file(file.file_path, ogg_path), timeout=remaining()
        )
        wav_path = tmp / "voice.wav"
        await asyncio.wait_for(
            convert_voice_to_wav(ogg_path, wav_path), timeout=remaining()
        )

        await progress.set(70, i18n.t("detect_progress", lang))
        found = await asyncio.wait_for(
            shazam.recognize(wav_path), timeout=min(15, remaining())
        )
        if not found:
            await progress.stop()
            await status.edit_text(i18n.t("voice_not_found", lang))
            return

        await progress.stop_tick()
        await progress.set(80, i18n.t("searching_more_progress", lang))
        results = await asyncio.wait_for(
            youtube.search(found["query"], limit=1, progress=progress, lang=lang),
            timeout=remaining(),
        )
        if not results:
            await progress.stop()
            await status.edit_text(
                i18n.t(
                    "voice_found_no_video",
                    lang,
                    artist=esc(found["artist"]),
                    title=esc(found["title"]),
                )
            )
            return
        await progress.set(88, "MP3")
        info = await asyncio.wait_for(
            youtube.download_audio(
                results[0]["url"], tmp, progress=progress, lang=lang
            ),
            timeout=remaining(),
        )
        await _finish_progress(progress, lang)
        await _send_audio(message, info, message.from_user.id, lang)
        await db.log_download(
            message.from_user.id, "audio_voice", str(info.get("title") or "")
        )
        await status.delete()
    except FileTooLargeError:
        await progress.fail(i18n.t("too_large_audio", lang))
    except asyncio.TimeoutError:
        await progress.fail(
            "⏳ "
            + i18n.t("timeout_voice", lang, seconds=settings.request_timeout)
        )
    except RequestTimeoutError as exc:
        await progress.fail(_timeout_text(exc, "voice", lang))
    except YouTubeBlockedError:
        await progress.fail(i18n.t("audio_blocked", lang))
    except Exception:
        logger.exception("Ovoz orqali qidiruvda xatolik")
        await progress.fail(i18n.t("voice_error", lang))
    finally:
        await progress.stop()
        cleanup(tmp)


@router.message(F.web_app_data)
async def web_app_data_received(message: Message) -> None:
    lang = await _lang(message.from_user.id)
    try:
        data = json.loads(message.web_app_data.data)
    except (TypeError, ValueError):
        await message.answer(i18n.t("webapp_bad_data", lang))
        return
    action = data.get("action")
    if action == "search":
        query = str(data.get("query") or "").strip()
        if len(query) < 2:
            await message.answer(i18n.t("too_short", lang))
            return
        await _handle_text(message, query)
    elif action == "history":
        await cmd_history(message)
    elif action == "favorites":
        await cmd_favorites(message)
    elif action == "profile":
        await message.answer(i18n.t("webapp_profile", lang))
    else:
        await message.answer(i18n.t("webapp_prompt", lang))


@router.message(
    F.text & ~F.text.startswith("/"),
    lambda message: (message.text or "").strip() not in i18n.menu_texts(),
)
async def text_or_link_search(message: Message) -> None:
    lang = await _lang(message.from_user.id)
    text = (message.text or "").strip()
    if not text:
        return
    url = youtube.extract_url(text)
    if url:
        await _handle_link(message, url)
        return
    if "http://" in text or "https://" in text:
        await message.answer(i18n.t("only_links", lang))
        return
    if len(text) < 2:
        await message.answer(i18n.t("too_short", lang))
        return
    await _handle_text(message, text)


@router.callback_query(F.data.startswith("res:"))
async def pick_paged_result(callback: CallbackQuery) -> None:
    lang = await _lang(callback.from_user.id)
    try:
        _, token, raw_index = callback.data.split(":")
        index = int(raw_index)
    except (ValueError, IndexError):
        await callback.answer(i18n.t("bad_data", lang), show_alert=True)
        return
    payload = cache.get(token)
    if not payload or payload.get("type") != "results" or not callback.message:
        await callback.answer(i18n.t("stale", lang), show_alert=True)
        return
    results = payload["results"]
    if not 0 <= index < len(results):
        await callback.answer(i18n.t("not_found_item", lang), show_alert=True)
        return
    await callback.answer(i18n.t("loading", lang))
    await _download_and_send(
        callback.message, callback.from_user.id, results[index], lang
    )


@router.callback_query(F.data.startswith("rpage:"))
async def change_results_page(callback: CallbackQuery) -> None:
    lang = await _lang(callback.from_user.id)
    try:
        _, token, raw_page = callback.data.split(":")
        page = int(raw_page)
    except (ValueError, IndexError):
        await callback.answer(i18n.t("bad_data", lang), show_alert=True)
        return
    payload = cache.get(token)
    if not payload or payload.get("type") != "results" or not callback.message:
        await callback.answer(i18n.t("stale", lang), show_alert=True)
        return
    results = payload["results"]
    pages = max(1, (len(results) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(pages - 1, page))
    await callback.answer()
    await callback.message.edit_text(
        _render_page(payload.get("query") or "", results, page, lang),
        reply_markup=keyboards.results_paged_keyboard(token, page, len(results), lang),
    )


@router.callback_query(F.data.startswith("pick:"))
async def pick_result(callback: CallbackQuery) -> None:
    lang = await _lang(callback.from_user.id)
    token = callback.data.split(":", 1)[1]
    payload = cache.get(token)
    if not payload or not callback.message:
        await callback.answer(i18n.t("stale", lang), show_alert=True)
        return
    await callback.answer(i18n.t("loading", lang))
    await _download_and_send(
        callback.message, callback.from_user.id, payload, lang
    )


def _saved_text(title: str, rows: list, empty: str, lang: str) -> str:
    lines = [f"{title}\n"]
    if not rows:
        lines.append(empty)
    else:
        for index, row in enumerate(rows, start=1):
            uploader = row["uploader"] or "—"
            lines.append(
                f"{index}. {esc(row['title'])} — {esc(uploader)} "
                f"<i>({fmt_duration(row['duration'])})</i>"
            )
    lines.append(i18n.t("fav_pick", lang))
    return "\n".join(lines)


@router.message(Command("history"))
@router.message(F.text.in_(i18n.texts_for("history_btn")))
async def cmd_history(message: Message) -> None:
    lang = await _lang(message.from_user.id)
    rows = await db.get_history(message.from_user.id)
    await message.answer(
        _saved_text(
            i18n.t("history_title", lang), rows, i18n.t("history_empty", lang), lang
        ),
        reply_markup=keyboards.saved_list_keyboard(rows, "hist", lang=lang),
    )


@router.message(Command("favorites"))
@router.message(F.text.in_(i18n.texts_for("fav_btn")))
async def cmd_favorites(message: Message) -> None:
    lang = await _lang(message.from_user.id)
    rows = await db.get_favorites(message.from_user.id)
    await message.answer(
        _saved_text(
            i18n.t("fav_title", lang), rows, i18n.t("fav_empty", lang), lang
        ),
        reply_markup=keyboards.saved_list_keyboard(
            rows, "fav", with_remove=True, lang=lang
        ),
    )


@router.callback_query(F.data.startswith("favadd:"))
async def add_to_favorites(callback: CallbackQuery) -> None:
    lang = await _lang(callback.from_user.id)
    token = callback.data.split(":", 1)[1]
    payload = cache.get(token)
    if not payload or not payload.get("url"):
        await callback.answer(i18n.t("stale_link", lang), show_alert=True)
        return
    added = await db.add_favorite(
        callback.from_user.id,
        str(payload["url"]),
        payload.get("title"),
        payload.get("uploader"),
        int(payload.get("duration") or 0) or None,
    )
    await callback.answer(i18n.t("fav_added" if added else "fav_exists", lang))


@router.callback_query(F.data.startswith("favdel:"))
async def delete_favorite(callback: CallbackQuery) -> None:
    lang = await _lang(callback.from_user.id)
    try:
        favorite_id = int(callback.data.split(":", 1)[1])
    except ValueError:
        await callback.answer(i18n.t("bad_data", lang), show_alert=True)
        return
    removed = await db.remove_favorite(favorite_id, callback.from_user.id)
    await callback.answer(i18n.t("fav_deleted" if removed else "not_found_item", lang))
    if not callback.message:
        return
    rows = await db.get_favorites(callback.from_user.id)
    await callback.message.edit_text(
        _saved_text(i18n.t("fav_title", lang), rows, i18n.t("fav_empty", lang), lang),
        reply_markup=keyboards.saved_list_keyboard(
            rows, "fav", with_remove=True, lang=lang
        ),
    )


@router.callback_query(F.data.startswith("hist:"))
async def download_from_history(callback: CallbackQuery) -> None:
    await _download_saved(callback, "hist")


@router.callback_query(F.data.startswith("fav:"))
async def download_from_favorites(callback: CallbackQuery) -> None:
    await _download_saved(callback, "fav")


async def _download_saved(callback: CallbackQuery, kind: str) -> None:
    lang = await _lang(callback.from_user.id)
    try:
        row_id = int(callback.data.split(":", 1)[1])
    except ValueError:
        await callback.answer(i18n.t("bad_data", lang), show_alert=True)
        return
    rows = (
        await db.get_history(callback.from_user.id)
        if kind == "hist"
        else await db.get_favorites(callback.from_user.id)
    )
    match = next((row for row in rows if row["id"] == row_id), None)
    if match is None or not callback.message:
        await callback.answer(i18n.t("stale", lang), show_alert=True)
        return
    await callback.answer(i18n.t("loading", lang))
    await _download_and_send(callback.message, callback.from_user.id, dict(match), lang)


@router.callback_query(F.data.startswith("mp4no:"))
async def reject_mp4(callback: CallbackQuery) -> None:
    lang = await _lang(callback.from_user.id)
    token = callback.data.split(":", 1)[1]
    cache.drop(token)
    await callback.answer(i18n.t("mp4_no", lang))
    if callback.message:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass


@router.callback_query(F.data.startswith("mp4:"))
async def send_mp4(callback: CallbackQuery) -> None:
    lang = await _lang(callback.from_user.id)
    parts = callback.data.split(":")
    token = parts[1] if len(parts) > 1 else ""
    try:
        height = int(parts[2]) if len(parts) > 2 else 720
    except ValueError:
        height = 720
    payload = cache.get(token)
    if not payload or not callback.message:
        await callback.answer(i18n.t("stale_link", lang), show_alert=True)
        return
    await callback.answer(i18n.t("loading", lang))
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    status = await callback.message.answer(i18n.t("mp4_downloading", lang, height=height))
    progress = MessageProgress(status, f"MP4 {height}p")
    progress.start_tick(limit=80)
    tmp = new_temp_dir()
    try:
        attempts = [height] if height <= 360 else [height, 360]
        for attempt_index, quality in enumerate(attempts):
            try:
                info = await youtube.download_video(
                    payload["url"], tmp, progress=progress, height=quality
                )
                break
            except (YouTubeBlockedError, FileTooLargeError) as exc:
                if attempt_index == len(attempts) - 1:
                    raise
                logger.info("MP4 %sp ishlamadi (%s), 360p ga o'tiladi", quality, exc)
                await progress.set(40, f"MP4 360p")
        await _finish_progress(progress, lang)
        duration = int(info.get("duration") or 0)
        await callback.message.answer_video(
            video=FSInputFile(info["file_path"]),
            caption=f"🎬 <b>{esc(info.get('title'))}</b>",
            duration=duration if duration > 0 else None,
        )
        await db.log_download(
            callback.from_user.id, "video", str(info.get("title") or "")
        )
        await status.delete()
    except FileTooLargeError:
        await progress.fail(i18n.t("too_large_video", lang))
    except YouTubeBlockedError:
        await progress.fail(i18n.t("mp4_blocked", lang))
    except RequestTimeoutError as exc:
        await progress.fail(_timeout_text(exc, "video", lang))
    except Exception:
        logger.exception("MP4 yuklashda xatolik")
        await progress.fail(i18n.t("mp4_error", lang))
    finally:
        await progress.stop()
        cleanup(tmp)


@router.message()
async def fallback(message: Message) -> None:
    lang = await _lang(message.from_user.id)
    await message.answer(i18n.t("unknown", lang))

