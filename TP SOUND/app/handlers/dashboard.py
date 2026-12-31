"""Admin Dashboard: majburiy obuna, viktorina, reklama va kunlik cheklov."""

import json
from datetime import datetime, timedelta, timezone

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app import database as db
from app import gates, i18n, keyboards
from app.handlers.admin import IsAdmin
from app.middlewares import clear_subscription_cache
from app.services import youtube_access
from app.states import AdminStates
from app.utils import esc

router = Router()
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())

SECTIONS = ("sub", "quiz", "ad", "limit")
TOGGLES = {"sub": "force_sub", "quiz": "quiz_on", "ad": "ad_on", "limit": "limit_on"}
NUMBERS = {"quiz": "quiz_every", "ad": "ad_every", "limit": "daily_limit"}


def _button(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data)


async def _enabled(section: str) -> bool:
    default = "1" if section == "sub" else "0"
    return await db.get_setting(TOGGLES[section], default) == "1"


async def main_view(lang: str) -> dict:
    rows = []
    for section in SECTIONS:
        mark = "🟢" if await _enabled(section) else "🔴"
        rows.append([_button(f"{mark} {i18n.t(f'dash_{section}', lang)}", f"dash:open:{section}")])
    rows.append([_button(i18n.t("dash_youtube", lang), "dash:yt")])
    rows.append([_button(i18n.t("adm_back_btn", lang), "adm:menu")])
    return {
        "text": i18n.t("dash_title", lang),
        "reply_markup": InlineKeyboardMarkup(inline_keyboard=rows),
    }


async def section_view(section: str, lang: str) -> dict:
    state = i18n.t("adm_on" if await _enabled(section) else "adm_off", lang)
    rows = [[_button(state, f"dash:toggle:{section}")]]
    buttons_row = None
    if section != "limit":
        count = sum(len(row) for row in await gates.get_buttons(section))
        buttons_row = [_button(i18n.t("dash_buttons", lang, count=count), f"dash:ask:{section}:buttons")]

    if section == "sub":
        custom = await db.get_setting("sub_text", "")
        text = i18n.t(
            "dash_sub_info", lang, state=state,
            count=len(await db.get_channels()), text=custom or "—",
        )
        rows.append([_button(i18n.t("dash_channels", lang), "adm:channels")])
        rows.append([_button(i18n.t("dash_text", lang), "dash:ask:sub:text")])
    else:
        n = await gates.number(NUMBERS[section])
        label = "dash_set_limit" if section == "limit" else "dash_every"
        rows.append([_button(i18n.t(label, lang, n=n), f"dash:ask:{section}:number")])

    if section == "quiz":
        quizzes = await db.get_quizzes()
        # Telegram xabari 4096 belgidan oshmasligi uchun oxirgi 10 ta savol.
        recent = quizzes[-10:]
        listing = "\n".join(f"#{q['id']} {esc(q['question'][:80])}" for q in recent)
        text = i18n.t(
            "dash_quiz_info", lang, state=state, n=n, count=len(quizzes),
            right=await db.get_setting("quiz_right", "0"),
            wrong=await db.get_setting("quiz_wrong", "0"), list=listing or "—",
        )
        rows.append([_button(i18n.t("dash_add_quiz", lang), "dash:ask:quiz:quiz")])
        rows += [[_button(f"🗑 #{q['id']}", f"dash:qdel:{q['id']}")] for q in recent]
    elif section == "ad":
        has = "✅" if await db.get_setting("ad_source", "") else "—"
        text = i18n.t(
            "dash_ad_info", lang, state=state, n=n, has=has,
            shown=await db.get_setting("ad_shown", "0"),
        )
        rows.append([_button(i18n.t("dash_set_ad", lang), "dash:ask:ad:ad")])
    elif section == "limit":
        text = i18n.t("dash_limit_info", lang, state=state, n=n)

    if buttons_row:
        rows.append(buttons_row)
    if section != "limit":
        rows.append([_button(i18n.t("dash_preview", lang), f"dash:preview:{section}")])
    rows.append([_button(i18n.t("adm_back_btn", lang), "adm:dash")])
    return {"text": text, "reply_markup": InlineKeyboardMarkup(inline_keyboard=rows)}


def youtube_view(lang: str) -> dict:
    cookies = youtube_access.cookies_path()
    blocked = "—"
    if youtube_access.last_blocked:
        tashkent = timezone(timedelta(hours=5))
        blocked = datetime.fromtimestamp(youtube_access.last_blocked, tashkent).strftime(
            "%d.%m %H:%M"
        )
    rows = [[_button(i18n.t("yt_upload_btn", lang), "dash:ytup")]]
    if youtube_access.UPLOADED.is_file():
        rows.append([_button(i18n.t("yt_delete_btn", lang), "dash:ytdel")])
    rows.append([_button(i18n.t("adm_back_btn", lang), "adm:dash")])
    text = i18n.t(
        "yt_info", lang,
        cookies="✅" if cookies else "—",
        proxy="✅" if youtube_access.proxy() else "—",
        blocked=blocked,
    )
    return {"text": text, "reply_markup": InlineKeyboardMarkup(inline_keyboard=rows)}


@router.callback_query(F.data.in_({"dash:yt", "dash:ytdel"}))
async def cb_youtube(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if callback.data == "dash:ytdel":
        youtube_access.UPLOADED.unlink(missing_ok=True)
    await callback.answer()
    lang = await db.get_user_lang(callback.from_user.id)
    await callback.message.edit_text(**youtube_view(lang))


@router.callback_query(F.data == "dash:ytup")
async def cb_youtube_upload(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await db.get_user_lang(callback.from_user.id)
    await state.set_state(AdminStates.waiting_cookies)
    await callback.answer()
    await callback.message.edit_text(
        i18n.t("yt_ask", lang),
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[_button(i18n.t("adm_back_btn", lang), "dash:yt")]]
        ),
    )


@router.message(AdminStates.waiting_cookies, F.document)
async def receive_cookies(message: Message, state: FSMContext, bot) -> None:
    lang = await db.get_user_lang(message.from_user.id)
    ok = False
    if (message.document.file_size or 0) <= 1024 * 1024:
        content = await bot.download(message.document.file_id)
        ok = youtube_access.save_cookies(content.read())
    # Cookies — akkaunt kaliti: chatda qoldirmaymiz.
    try:
        await message.delete()
    except Exception:
        pass
    if not ok:
        await message.answer(i18n.t("yt_bad_file", lang))
        return
    await state.clear()
    await message.answer(i18n.t("dash_saved", lang))
    await message.answer(**youtube_view(lang))


@router.callback_query(F.data == "adm:dash")
async def cb_dashboard(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer()
    lang = await db.get_user_lang(callback.from_user.id)
    await callback.message.edit_text(**await main_view(lang))


@router.callback_query(F.data.startswith("dash:open:"))
async def cb_open(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer()
    lang = await db.get_user_lang(callback.from_user.id)
    section = callback.data.split(":")[2]
    await callback.message.edit_text(**await section_view(section, lang))


@router.callback_query(F.data.startswith("dash:toggle:"))
async def cb_toggle(callback: CallbackQuery) -> None:
    lang = await db.get_user_lang(callback.from_user.id)
    section = callback.data.split(":")[2]
    enable = not await _enabled(section)
    empty = (section == "quiz" and not await db.get_quizzes()) or (
        section == "ad" and not await db.get_setting("ad_source", "")
    )
    if enable and empty:
        await callback.answer(i18n.t("dash_need_content", lang), show_alert=True)
        return
    await db.set_setting(TOGGLES[section], "1" if enable else "0")
    clear_subscription_cache()
    await callback.answer()
    await callback.message.edit_text(**await section_view(section, lang))


@router.callback_query(F.data.startswith("dash:qdel:"))
async def cb_quiz_delete(callback: CallbackQuery) -> None:
    lang = await db.get_user_lang(callback.from_user.id)
    await db.remove_quiz(int(callback.data.split(":")[2]))
    await callback.answer()
    await callback.message.edit_text(**await section_view("quiz", lang))


@router.callback_query(F.data.startswith("dash:preview:"))
async def cb_preview(callback: CallbackQuery, bot) -> None:
    lang = await db.get_user_lang(callback.from_user.id)
    section = callback.data.split(":")[2]
    if section == "ad":
        ok = await gates.send_ad(bot, callback.message.chat.id)
    elif section == "quiz":
        quizzes = await db.get_quizzes()
        ok = bool(quizzes)
        if ok:
            await callback.message.answer(**await gates.quiz_message(quizzes[-1], lang))
    else:
        ok = True
        channels = await db.get_channels()
        custom = await db.get_setting("sub_text", "")
        names = "\n".join(f"• {esc(c['title'] or c['chat_id'])}" for c in channels) or "—"
        await callback.message.answer(
            i18n.t("sub_required", lang, channels=names) + (f"\n\n{custom}" if custom else ""),
            reply_markup=keyboards.subscription_keyboard(
                channels, lang, await gates.get_buttons("sub")
            ),
        )
    await callback.answer(None if ok else i18n.t("dash_need_content", lang), show_alert=not ok)


@router.callback_query(F.data.startswith("dash:ask:"))
async def cb_ask(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await db.get_user_lang(callback.from_user.id)
    _, _, section, field = callback.data.split(":")
    await state.set_state(AdminStates.waiting_gate_input)
    await state.update_data(section=section, field=field)
    await callback.answer()
    await callback.message.edit_text(
        i18n.t(f"dash_ask_{field}", lang),
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[_button(i18n.t("adm_back_btn", lang), f"dash:open:{section}")]]
        ),
    )


async def _save(message: Message, section: str, field: str) -> bool:
    raw = (message.text or "").strip()
    if field == "ad":
        await db.set_setting("ad_source", f"{message.chat.id}:{message.message_id}")
    elif field == "text":
        if not raw or len(raw) > 1000:
            return False
        await db.set_setting("sub_text", "" if raw == "-" else message.html_text)
    elif field == "buttons":
        rows = [] if raw == "-" else gates.parse_buttons(raw)
        if rows is None:
            return False
        await db.set_setting(f"{section}_buttons", json.dumps(rows, ensure_ascii=False))
    elif field == "number":
        if not (raw.isascii() and raw.isdigit() and 1 <= int(raw) <= 1000):
            return False
        await db.set_setting(NUMBERS[section], str(int(raw)))
    elif field == "quiz":
        quiz = gates.parse_quiz(raw)
        if quiz is None:
            return False
        question, options, correct = quiz
        await db.add_quiz(question, json.dumps(options, ensure_ascii=False), correct)
    return True


@router.message(
    AdminStates.waiting_gate_input, lambda message: not (message.text or "").startswith("/")
)
async def receive_input(message: Message, state: FSMContext) -> None:
    lang = await db.get_user_lang(message.from_user.id)
    data = await state.get_data()
    if not await _save(message, data["section"], data["field"]):
        await message.answer(i18n.t("dash_bad_input", lang))
        return
    await state.clear()
    await message.answer(i18n.t("dash_saved", lang))
    await message.answer(**await section_view(data["section"], lang))
