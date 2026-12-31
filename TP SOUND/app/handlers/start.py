import asyncio
import re
from datetime import datetime, timezone

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import BotCommandScopeChat
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app import commands, database as db
from app import i18n, keyboards
from app.config import settings
from app.middlewares import is_user_subscribed, set_subscription_cache
from app.states import ProfileStates
from app.utils import esc

router = Router()


async def _lang(user_id: int) -> str:
    return await db.get_user_lang(user_id)


def _is_admin(user_id: int) -> bool:
    return user_id in settings.admin_ids


def welcome_text(name: str | None, lang: str = "uz") -> str:
    display = esc(name) if name else ("friend" if lang == "en" else "друг" if lang == "ru" else "do'stim")
    return i18n.t("start", lang, name=display)


async def _apply_user_commands(bot, user_id: int, lang: str, admin: bool) -> None:
    try:
        await bot.set_my_commands(
            commands.commands_for(lang, admin=admin),
            scope=BotCommandScopeChat(chat_id=user_id),
        )
    except Exception:
        pass


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, bot) -> None:
    await state.clear()
    user_id = message.from_user.id
    lang = await _lang(user_id)
    admin = _is_admin(user_id)
    await message.answer(
        welcome_text(message.from_user.full_name, lang),
        reply_markup=keyboards.main_menu_keyboard(admin, lang),
    )
    asyncio.create_task(_apply_user_commands(bot, user_id, lang, admin))


@router.message(Command("help"))
async def cmd_help(message: Message, state: FSMContext) -> None:
    await state.clear()
    user_id = message.from_user.id
    lang = await _lang(user_id)
    await message.answer(
        i18n.t("help", lang),
        reply_markup=keyboards.main_menu_keyboard(_is_admin(user_id), lang),
    )


@router.message(Command("lang"))
async def cmd_lang(message: Message) -> None:
    lang = await _lang(message.from_user.id)
    await message.answer(i18n.t("choose_lang", lang), reply_markup=keyboards.language_keyboard())


@router.callback_query(F.data.startswith("lang:"))
async def cb_lang(callback: CallbackQuery, state: FSMContext, bot) -> None:
    new_lang = callback.data.split(":", 1)[1]
    await db.set_user_lang(callback.from_user.id, new_lang)
    await state.clear()
    await callback.answer(i18n.t("lang_set", new_lang))
    if callback.message:
        try:
            await callback.message.edit_text(i18n.t("lang_set", new_lang))
        except Exception:
            pass
        admin = _is_admin(callback.from_user.id)
        await callback.message.answer(
            welcome_text(callback.from_user.full_name, new_lang),
            reply_markup=keyboards.main_menu_keyboard(admin, new_lang),
        )
        asyncio.create_task(
            _apply_user_commands(bot, callback.from_user.id, new_lang, admin)
        )


@router.message(Command("webapp"))
async def cmd_webapp(message: Message) -> None:
    lang = await _lang(message.from_user.id)
    keyboard = keyboards.webapp_keyboard(lang)
    if keyboard is None:
        await message.answer(i18n.t("webapp_not_set", lang))
        return
    await message.answer(i18n.t("webapp_ready", lang), reply_markup=keyboard)


@router.message(Command("me"))
async def cmd_me(message: Message) -> None:
    user_id = message.from_user.id
    lang = await _lang(user_id)
    record = await db.get_user(user_id)
    if record is None:
        await message.answer(i18n.t("profile_not_found", lang))
        return
    joined = datetime.fromtimestamp(record["joined_at"], timezone.utc).strftime("%d.%m.%Y")
    last_active = datetime.fromtimestamp(record["last_active"], timezone.utc).strftime(
        "%d.%m.%Y %H:%M"
    )
    username = f"@{record['username']}" if record["username"] else "—"
    status = i18n.t("status_blocked" if record["is_blocked"] else "status_active", lang)
    empty = "—"
    lines = [
        i18n.t("profile_title", lang),
        "",
        f"{i18n.t('profile_id', lang)}: <code>{user_id}</code>",
        f"{i18n.t('profile_name', lang)}: {esc(record['full_name'])}",
        f"{i18n.t('profile_username', lang)}: {esc(username)}",
        f"{i18n.t('profile_birth', lang)}: {esc(record['birth_date']) if record['birth_date'] else empty}",
        f"{i18n.t('profile_gender', lang)}: {esc(record['gender']) if record['gender'] else empty}",
        f"{i18n.t('profile_phone', lang)}: {esc(record['phone']) if record['phone'] else empty}",
        f"{i18n.t('profile_joined', lang)}: {joined}",
        f"{i18n.t('profile_last', lang)}: {last_active} (UTC)",
        f"{i18n.t('profile_downloads', lang)}: <b>{record['downloads']}</b>",
        f"{i18n.t('profile_status', lang)}: {status}",
    ]
    await message.answer(
        "\n".join(lines),
        reply_markup=keyboards.main_menu_keyboard(_is_admin(user_id), lang),
    )
    await message.answer(
        i18n.t("profile_edit_prompt", lang),
        reply_markup=keyboards.profile_edit_keyboard(lang),
    )


@router.message(F.text.in_(i18n.texts_for("help_btn")))
async def help_button(message: Message, state: FSMContext) -> None:
    await cmd_help(message, state)


@router.message(F.text.in_(i18n.texts_for("profile_btn")))
async def profile_button(message: Message) -> None:
    await cmd_me(message)


@router.message(F.text.in_(i18n.texts_for("admin_btn")))
async def admin_button(message: Message, state: FSMContext) -> None:
    lang = await _lang(message.from_user.id)
    if not _is_admin(message.from_user.id):
        await message.answer(i18n.t("admin_only", lang))
        return
    await state.clear()
    await message.answer(
        i18n.t("admin_title", lang), reply_markup=keyboards.admin_menu_keyboard(lang)
    )


@router.message(Command("profile"))
async def cmd_profile(message: Message, state: FSMContext) -> None:
    lang = await _lang(message.from_user.id)
    await state.set_state(ProfileStates.birth_date)
    await message.answer(i18n.t("profile_edit_title", lang) + "\n\n" + i18n.t("birth_prompt", lang))


@router.callback_query(F.data == "prof:edit")
async def cb_profile_edit(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _lang(callback.from_user.id)
    await state.set_state(ProfileStates.birth_date)
    await callback.answer()
    if callback.message:
        await callback.message.answer(i18n.t("birth_prompt", lang))


@router.message(ProfileStates.birth_date)
async def profile_birth_date(message: Message, state: FSMContext) -> None:
    lang = await _lang(message.from_user.id)
    text = (message.text or "").strip()
    if text.lower() in ("/skip", "skip", "-"):
        birth = ""
    else:
        if not re.fullmatch(r"\d{2}\.\d{2}\.\d{4}", text):
            await message.answer(i18n.t("birth_wrong", lang))
            return
        birth = text
    await state.update_data(birth=birth)
    await state.set_state(ProfileStates.gender)
    await message.answer(i18n.t("gender_prompt", lang))


@router.message(ProfileStates.gender)
async def profile_gender(message: Message, state: FSMContext) -> None:
    lang = await _lang(message.from_user.id)
    text = (message.text or "").strip().lower()
    if text in ("/skip", "skip", "-"):
        gender = ""
    elif text in ("erkak", "o'g'il", "ogil", "m", "1", "male", "мужской", "муж"):
        gender = "Erkak" if lang == "uz" else "Male" if lang == "en" else "Мужской"
    elif text in ("ayol", "qiz", "f", "2", "female", "женский", "жен"):
        gender = "Ayol" if lang == "uz" else "Female" if lang == "en" else "Женский"
    else:
        await message.answer(i18n.t("gender_wrong", lang))
        return
    await state.update_data(gender=gender)
    await state.set_state(ProfileStates.phone)
    await message.answer(i18n.t("phone_prompt", lang))


@router.message(ProfileStates.phone)
async def profile_phone(message: Message, state: FSMContext) -> None:
    lang = await _lang(message.from_user.id)
    text = (message.text or "").strip()
    phone = "" if text.lower() in ("/skip", "skip", "-") else text
    data = await state.get_data()
    await db.update_profile(
        message.from_user.id,
        data.get("birth") or None,
        data.get("gender") or None,
        phone or None,
    )
    await state.clear()
    await message.answer(i18n.t("profile_saved", lang))
    await cmd_me(message)


@router.callback_query(F.data == "sub:check")
async def check_subscription(callback: CallbackQuery, bot) -> None:
    user_id = callback.from_user.id
    lang = await _lang(user_id)
    channels = await db.get_channels()
    enabled = (await db.get_setting("force_sub", "1")) == "1"
    if not enabled or not channels:
        await callback.answer(i18n.t("sub_no_need", lang), show_alert=True)
        return
    ok = await is_user_subscribed(bot, user_id, channels)
    if ok:
        set_subscription_cache(user_id, True)
        await callback.answer(i18n.t("sub_ok", lang))
        if callback.message:
            admin = _is_admin(user_id)
            try:
                await callback.message.edit_text(welcome_text(callback.from_user.full_name, lang))
                await callback.message.answer(
                    i18n.t("sub_can_use", lang),
                    reply_markup=keyboards.main_menu_keyboard(admin, lang),
                )
            except Exception:
                pass
    else:
        await callback.answer(i18n.t("sub_not_yet", lang), show_alert=True)

