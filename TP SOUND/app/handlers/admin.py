import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path

from aiogram import F, Router
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.exceptions import (
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.filters import BaseFilter, Command
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, FSInputFile, Message

from app import database as db
from app import i18n, keyboards
from app.config import settings
from app.middlewares import clear_subscription_cache
from app.services.excel import build_users_excel
from app.states import AdminStates
from app.utils import cleanup, esc, new_temp_dir

logger = logging.getLogger(__name__)

router = Router()


class IsAdmin(BaseFilter):
    async def __call__(self, event: Message | CallbackQuery) -> bool:
        user = event.from_user
        return bool(user and user.id in settings.admin_ids)


router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


async def _lang(user_id: int) -> str:
    return await db.get_user_lang(user_id)


@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext) -> None:
    await state.clear()
    lang = await _lang(message.from_user.id)
    await message.answer(
        i18n.t("admin_title", lang), reply_markup=keyboards.admin_menu_keyboard(lang)
    )


@router.callback_query(F.data == "adm:menu")
async def cb_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer()
    lang = await _lang(callback.from_user.id)
    if callback.message:
        await callback.message.edit_text(
            i18n.t("admin_title", lang),
            reply_markup=keyboards.admin_menu_keyboard(lang),
        )


@router.callback_query(F.data == "adm:stats")
async def cb_stats(callback: CallbackQuery) -> None:
    lang = await _lang(callback.from_user.id)
    total, day, week, downloads, blocked, channels = await asyncio.gather(
        db.count_users(),
        db.count_active_since(86400),
        db.count_active_since(7 * 86400),
        db.count_downloads(),
        db.count_blocked(),
        db.get_channels(),
    )
    enabled = (await db.get_setting("force_sub", "1")) == "1"
    state_label = i18n.t("adm_on" if enabled else "adm_off", lang)
    text = (
        f"{i18n.t('adm_stats_title', lang)}\n\n"
        f"{i18n.t('adm_stat_users', lang)}: <b>{total}</b>\n"
        f"{i18n.t('adm_stat_day', lang)}: <b>{day}</b>\n"
        f"{i18n.t('adm_stat_week', lang)}: <b>{week}</b>\n"
        f"{i18n.t('adm_stat_downloads', lang)}: <b>{downloads}</b>\n"
        f"{i18n.t('adm_stat_blocked', lang)}: <b>{blocked}</b>\n"
        f"{i18n.t('adm_stat_channels', lang)}: <b>{len(channels)}</b> ({state_label})"
    )
    await callback.answer()
    if callback.message:
        await callback.message.edit_text(
            text, reply_markup=keyboards.admin_stats_keyboard(lang)
        )


@router.callback_query(F.data == "adm:export")
async def cb_export_excel(callback: CallbackQuery) -> None:
    lang = await _lang(callback.from_user.id)
    await callback.answer(i18n.t("adm_excel_wait", lang))
    rows = await db.get_all_users()
    content = build_users_excel(rows)
    filename = "tp_sound_users_{:%Y%m%d_%H%M}.xlsx".format(
        datetime.now(timezone.utc)
    )
    if callback.message:
        await callback.message.answer_document(
            BufferedInputFile(content, filename=filename),
            caption=i18n.t("adm_excel_caption", lang, total=len(rows)),
        )


async def _users_view(callback: CallbackQuery) -> None:
    lang = await _lang(callback.from_user.id)
    total = await db.count_users()
    users = await db.get_last_users(15)
    lines = [i18n.t("adm_users_title", lang, total=total)]
    if not users:
        lines.append(i18n.t("adm_users_empty", lang))
    for index, user in enumerate(users, start=1):
        username = (
            f"@{user['username']}"
            if user["username"]
            else i18n.t("adm_no_username", lang)
        )
        mark = "🚫" if user["is_blocked"] else "🟢"
        lines.append(
            f"{index}. {mark} {esc(user['full_name'])} ({esc(username)})\n"
            f"    ID: <code>{user['tg_id']}</code> • "
            f"{i18n.t('adm_downloads_short', lang)}: {user['downloads']}"
        )
    if callback.message:
        await callback.message.edit_text(
            "\n".join(lines), reply_markup=keyboards.admin_users_keyboard(users, lang)
        )


@router.callback_query(F.data == "adm:users")
async def cb_users(callback: CallbackQuery) -> None:
    await callback.answer()
    await _users_view(callback)


@router.callback_query(
    F.data.startswith("adm:ban:") | F.data.startswith("adm:unban:")
)
async def cb_toggle_ban(callback: CallbackQuery) -> None:
    lang = await _lang(callback.from_user.id)
    unban = callback.data.startswith("adm:unban:")
    prefix = "adm:unban:" if unban else "adm:ban:"
    try:
        user_id = int(callback.data[len(prefix) :])
    except ValueError:
        await callback.answer(i18n.t("adm_bad_id", lang), show_alert=True)
        return
    updated = await db.set_user_blocked(user_id, not unban)
    if not updated:
        await callback.answer(i18n.t("adm_user_not_found", lang), show_alert=True)
        return
    await callback.answer(i18n.t("adm_unbanned" if unban else "adm_banned", lang))
    await _users_view(callback)


@router.callback_query(F.data == "adm:broadcast")
async def cb_broadcast(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _lang(callback.from_user.id)
    await state.set_state(AdminStates.waiting_broadcast)
    await callback.answer()
    if callback.message:
        await callback.message.edit_text(
            i18n.t("adm_broadcast_title", lang),
            reply_markup=keyboards.admin_back_keyboard(lang),
        )


@router.message(AdminStates.waiting_broadcast)
async def broadcast_content(message: Message, state: FSMContext) -> None:
    await state.update_data(
        bc_chat_id=message.chat.id, bc_message_id=message.message_id
    )
    await state.set_state(AdminStates.confirm_broadcast)
    lang = await _lang(message.from_user.id)
    total = await db.count_users()
    await message.answer(
        i18n.t("adm_broadcast_confirm", lang, total=total),
        reply_markup=keyboards.broadcast_confirm_keyboard(lang),
    )


@router.message(AdminStates.confirm_broadcast)
async def broadcast_wait_confirm(message: Message) -> None:
    lang = await _lang(message.from_user.id)
    await message.answer(i18n.t("adm_broadcast_ready", lang))


async def _broadcast(bot, chat_id: int, message_id: int) -> tuple[int, int]:
    user_ids = await db.get_user_ids()
    sent = 0
    failed = 0
    for user_id in user_ids:
        try:
            await bot.copy_message(user_id, chat_id, message_id)
            sent += 1
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after + 1)
            try:
                await bot.copy_message(user_id, chat_id, message_id)
                sent += 1
            except Exception:
                failed += 1
        except TelegramForbiddenError:
            failed += 1
            await db.set_user_blocked(user_id, True)
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)
    return sent, failed


@router.callback_query(F.data == "adm:bc:send")
async def cb_broadcast_send(callback: CallbackQuery, state: FSMContext, bot) -> None:
    lang = await _lang(callback.from_user.id)
    data = await state.get_data()
    chat_id = data.get("bc_chat_id")
    message_id = data.get("bc_message_id")
    await state.clear()
    if not chat_id or not message_id:
        await callback.answer(i18n.t("stale", lang), show_alert=True)
        return
    await callback.answer(i18n.t("adm_broadcast_start", lang))
    if callback.message:
        await callback.message.edit_text(i18n.t("adm_broadcast_progress", lang))
    sent, failed = await _broadcast(bot, int(chat_id), int(message_id))
    if callback.message:
        await callback.message.edit_text(
            i18n.t("adm_broadcast_done", lang, sent=sent, failed=failed),
            reply_markup=keyboards.admin_back_keyboard(lang),
        )


@router.callback_query(F.data == "adm:bc:cancel")
async def cb_broadcast_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _lang(callback.from_user.id)
    await state.clear()
    await callback.answer(i18n.t("adm_broadcast_cancelled", lang))
    if callback.message:
        await callback.message.edit_text(
            i18n.t("admin_title", lang),
            reply_markup=keyboards.admin_menu_keyboard(lang),
        )


@router.callback_query(F.data == "adm:channels")
async def cb_channels(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _lang(callback.from_user.id)
    await state.clear()
    channels = await db.get_channels()
    enabled = (await db.get_setting("force_sub", "1")) == "1"
    state_label = i18n.t("adm_on" if enabled else "adm_off", lang)
    if channels:
        names = "\n".join(
            f"• {esc(channel['title'] or channel['chat_id'])} — "
            f"<code>{esc(channel['chat_id'])}</code>"
            for channel in channels
        )
    else:
        names = i18n.t("adm_channels_empty", lang)
    await callback.answer()
    if callback.message:
        await callback.message.edit_text(
            i18n.t(
                "adm_channels_title",
                lang,
                state=state_label,
                count=len(channels),
                names=names,
            ),
            reply_markup=keyboards.admin_channels_keyboard(channels, enabled, lang),
        )


@router.callback_query(F.data == "adm:chtoggle")
async def cb_channels_toggle(callback: CallbackQuery, state: FSMContext) -> None:
    enabled = (await db.get_setting("force_sub", "1")) == "1"
    await db.set_setting("force_sub", "0" if enabled else "1")
    clear_subscription_cache()
    await cb_channels(callback, state)


@router.callback_query(F.data == "adm:chadd")
async def cb_channel_add(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _lang(callback.from_user.id)
    await state.set_state(AdminStates.waiting_channel)
    await callback.answer()
    if callback.message:
        await callback.message.edit_text(
            i18n.t("adm_channel_add_title", lang),
            reply_markup=keyboards.admin_back_keyboard(lang),
        )


@router.message(AdminStates.waiting_channel)
async def channel_add_receive(message: Message, state: FSMContext, bot) -> None:
    lang = await _lang(message.from_user.id)
    parts = (message.text or "").split()
    if not parts:
        await message.answer(i18n.t("adm_channel_need_ref", lang))
        return
    raw = parts[0]
    invite_link = parts[1] if len(parts) > 1 else None
    chat_ref = int(raw) if raw.lstrip("-").isdigit() else raw
    try:
        chat = await bot.get_chat(chat_ref)
    except Exception:
        logger.exception("Kanal topilmadi: %s", raw)
        await message.answer(i18n.t("adm_channel_not_found", lang))
        return

    try:
        member = await bot.get_chat_member(chat.id, bot.id)
        is_admin = member.status in ("administrator", "creator")
    except Exception:
        is_admin = False

    link = invite_link or (
        f"https://t.me/{chat.username}" if chat.username else None
    )
    if not link and getattr(chat, "invite_link", None):
        link = chat.invite_link
    if not link:
        await message.answer(i18n.t("adm_channel_need_invite", lang))
        return

    added = await db.add_channel(str(chat.id), chat.title or str(chat.id), link)
    await state.clear()
    clear_subscription_cache()
    if not added:
        await message.answer(i18n.t("adm_channel_exists", lang))
    else:
        note = "" if is_admin else i18n.t("adm_channel_not_admin", lang)
        await message.answer(
            i18n.t("adm_channel_added", lang, title=esc(chat.title), note=note)
        )

    channels = await db.get_channels()
    enabled = (await db.get_setting("force_sub", "1")) == "1"
    await message.answer(
        i18n.t("adm_channels_short", lang),
        reply_markup=keyboards.admin_channels_keyboard(channels, enabled, lang),
    )


@router.callback_query(F.data.startswith("adm:chdel:"))
async def cb_channel_delete(callback: CallbackQuery) -> None:
    lang = await _lang(callback.from_user.id)
    try:
        channel_id = int(callback.data.rsplit(":", 1)[1])
    except (ValueError, IndexError):
        await callback.answer(i18n.t("bad_data", lang), show_alert=True)
        return
    await db.remove_channel(channel_id)
    clear_subscription_cache()
    await callback.answer(i18n.t("adm_channel_deleted", lang))
    channels = await db.get_channels()
    enabled = (await db.get_setting("force_sub", "1")) == "1"
    if callback.message:
        names = "\n".join(
            f"• {esc(channel['title'] or channel['chat_id'])}"
            for channel in channels
        )
        await callback.message.edit_text(
            i18n.t("adm_channels_short", lang)
            + "\n\n"
            + f"{i18n.t('adm_stat_channels', lang)}: <b>{len(channels)}</b>\n\n"
            + (names or i18n.t("adm_channels_empty", lang)),
            reply_markup=keyboards.admin_channels_keyboard(channels, enabled, lang),
        )


async def _user_card(user_id: int, lang: str) -> tuple[str, object] | None:
    user = await db.get_user(user_id)
    if user is None:
        return None
    username = f"@{user['username']}" if user["username"] else "—"
    status = i18n.t("status_blocked" if user["is_blocked"] else "status_active", lang)
    last_active = datetime.fromtimestamp(user["last_active"], timezone.utc)
    joined = datetime.fromtimestamp(user["joined_at"], timezone.utc)
    lines = [
        i18n.t("adm_user_card", lang),
        "",
        f"{i18n.t('profile_id', lang)}: <code>{user['tg_id']}</code>",
        f"{i18n.t('profile_name', lang)}: {esc(user['full_name'])}",
        f"{i18n.t('profile_username', lang)}: {esc(username)}",
        f"{i18n.t('profile_birth', lang)}: {esc(user['birth_date'] or '—')}",
        f"{i18n.t('profile_gender', lang)}: {esc(user['gender'] or '—')}",
        f"{i18n.t('profile_phone', lang)}: {esc(user['phone'] or '—')}",
        f"{i18n.t('profile_joined', lang)}: {joined:%d.%m.%Y}",
        f"{i18n.t('profile_last', lang)}: {last_active:%d.%m.%Y %H:%M} (UTC)",
        f"{i18n.t('profile_downloads', lang)}: <b>{user['downloads']}</b>",
        f"{i18n.t('profile_status', lang)}: {status}",
    ]
    return "\n".join(lines), keyboards.admin_user_card_keyboard(user, lang)


@router.callback_query(F.data == "adm:find")
async def cb_find(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _lang(callback.from_user.id)
    await state.set_state(AdminStates.waiting_user_query)
    await callback.answer()
    if callback.message:
        await callback.message.edit_text(
            i18n.t("adm_find_title", lang),
            reply_markup=keyboards.admin_back_keyboard(lang),
        )


async def _leave_on_command(message: Message, state: FSMContext) -> None:
    """Komanda yoki menyu tugmasi bosilsa, kutish holatidan chiqib ketamiz."""
    text = message.text or ""
    if text.startswith("/") or text in i18n.menu_texts():
        await state.clear()
        raise SkipHandler


@router.message(AdminStates.waiting_user_query)
async def find_user_receive(message: Message, state: FSMContext) -> None:
    await _leave_on_command(message, state)
    lang = await _lang(message.from_user.id)
    user = await db.find_user(message.text or "")
    if user is None:
        await message.answer(
            i18n.t("adm_user_not_found", lang),
            reply_markup=keyboards.admin_back_keyboard(lang),
        )
        return
    await state.clear()
    text, markup = await _user_card(user["tg_id"], lang)
    await message.answer(text, reply_markup=markup)


@router.callback_query(
    F.data.startswith("adm:uban:") | F.data.startswith("adm:uunban:")
)
async def cb_card_toggle_ban(callback: CallbackQuery) -> None:
    lang = await _lang(callback.from_user.id)
    _, action, raw_id = callback.data.split(":", 2)
    unban = action == "uunban"
    if not await db.set_user_blocked(int(raw_id), not unban):
        await callback.answer(i18n.t("adm_user_not_found", lang), show_alert=True)
        return
    await callback.answer(i18n.t("adm_unbanned" if unban else "adm_banned", lang))
    card = await _user_card(int(raw_id), lang)
    if card and callback.message:
        await callback.message.edit_text(card[0], reply_markup=card[1])


@router.callback_query(F.data.startswith("adm:dm:"))
async def cb_direct_message(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _lang(callback.from_user.id)
    user_id = int(callback.data.rsplit(":", 1)[1])
    await state.set_state(AdminStates.waiting_direct_message)
    await state.update_data(dm_user_id=user_id)
    await callback.answer()
    if callback.message:
        await callback.message.edit_text(
            i18n.t("adm_dm_title", lang, user_id=user_id),
            reply_markup=keyboards.admin_back_keyboard(lang),
        )


@router.message(AdminStates.waiting_direct_message)
async def direct_message_send(message: Message, state: FSMContext, bot) -> None:
    await _leave_on_command(message, state)
    lang = await _lang(message.from_user.id)
    user_id = (await state.get_data()).get("dm_user_id")
    await state.clear()
    try:
        await bot.copy_message(user_id, message.chat.id, message.message_id)
        result = "adm_dm_sent"
    except Exception:
        logger.warning("Shaxsiy xabar yuborilmadi: %s", user_id, exc_info=True)
        result = "adm_dm_failed"
    await message.answer(
        i18n.t(result, lang), reply_markup=keyboards.admin_back_keyboard(lang)
    )


@router.callback_query(F.data == "adm:top")
async def cb_top(callback: CallbackQuery) -> None:
    lang = await _lang(callback.from_user.id)
    tracks, users = await asyncio.gather(db.get_top_tracks(), db.get_top_users())
    empty = i18n.t("adm_top_empty", lang)
    # Nomlar qisqartiriladi: Telegram xabari 4096 belgidan oshmasligi kerak.
    track_lines = [
        f"{index}. {esc(row['title'][:60])} — <b>{row['c']}</b>"
        for index, row in enumerate(tracks, start=1)
    ] or [empty]
    user_lines = [
        f"{index}. {esc((row['full_name'] or '—')[:40])} "
        f"(<code>{row['tg_id']}</code>) — <b>{row['downloads']}</b>"
        for index, row in enumerate(users, start=1)
    ] or [empty]
    text = "\n".join(
        [i18n.t("adm_top_tracks", lang), *track_lines, "",
         i18n.t("adm_top_users", lang), *user_lines]
    )
    await callback.answer()
    if callback.message:
        await callback.message.edit_text(
            text, reply_markup=keyboards.admin_back_keyboard(lang)
        )


@router.callback_query(F.data == "adm:backup")
async def cb_backup(callback: CallbackQuery) -> None:
    lang = await _lang(callback.from_user.id)
    await callback.answer(i18n.t("adm_backup_wait", lang))
    if not callback.message:
        return
    folder: Path = new_temp_dir()
    try:
        filename = "tp_sound_backup_{:%Y%m%d_%H%M}.db".format(datetime.now(timezone.utc))
        target = folder / filename
        await db.backup_to(target)
        await callback.message.answer_document(
            FSInputFile(target), caption=i18n.t("adm_backup_caption", lang)
        )
    finally:
        cleanup(folder)
