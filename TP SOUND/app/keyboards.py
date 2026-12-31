from typing import Any

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

from app import cache
from app.config import settings
from app.i18n import LANGS, LANG_NAMES, t
from app.utils import fmt_duration

RESULTS_PAGE_SIZE = 10


def channel_link(chat_id: str, invite_link: str | None) -> str | None:
    if invite_link:
        return invite_link
    if chat_id.startswith("@"):
        return f"https://t.me/{chat_id.lstrip('@')}"
    return None


def webapp_keyboard(lang: str = "uz") -> InlineKeyboardMarkup | None:
    if not settings.webapp_url:
        return None
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=t("app_open_btn", lang),
                    web_app=WebAppInfo(url=settings.webapp_url),
                )
            ]
        ]
    )


def subscription_keyboard(channels: list[Any], lang: str = "uz") -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for channel in channels:
        link = channel_link(channel["chat_id"], channel["invite_link"])
        if not link:
            continue
        title = channel["title"] or channel["chat_id"]
        rows.append([InlineKeyboardButton(text=f"📡 {title}", url=link)])
    rows.append(
        [InlineKeyboardButton(text=t("sub_check", lang), callback_data="sub:check")]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def results_keyboard(results: list[dict[str, Any]], query: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for index, item in enumerate(results, start=1):
        token = cache.put(
            {
                "type": "audio",
                "url": item["url"],
                "title": item["title"],
                "uploader": item["uploader"],
                "duration": item["duration"],
                "query": query,
            }
        )
        title = item["title"]
        if len(title) > 42:
            title = title[:41] + "…"
        label = f"{index}. {title} • {fmt_duration(item['duration'])}"
        rows.append(
            [InlineKeyboardButton(text=label, callback_data=f"pick:{token}")]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def results_paged_keyboard(
    token: str, page: int, total_results: int, lang: str = "uz"
) -> InlineKeyboardMarkup:
    pages = max(1, (total_results + RESULTS_PAGE_SIZE - 1) // RESULTS_PAGE_SIZE)
    start = page * RESULTS_PAGE_SIZE
    numbers = [
        InlineKeyboardButton(
            text=str(index + 1), callback_data=f"res:{token}:{index}"
        )
        for index in range(start, min(start + RESULTS_PAGE_SIZE, total_results))
    ]
    rows: list[list[InlineKeyboardButton]] = [
        numbers[i : i + 5] for i in range(0, len(numbers), 5)
    ]
    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(
            InlineKeyboardButton(
                text=t("prev", lang), callback_data=f"rpage:{token}:{page - 1}"
            )
        )
    if page + 1 < pages:
        nav.append(
            InlineKeyboardButton(
                text=t("next", lang), callback_data=f"rpage:{token}:{page + 1}"
            )
        )
    if nav:
        rows.append(nav)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def profile_edit_keyboard(lang: str = "uz") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=t("profile_edit_btn", lang), callback_data="prof:edit"
                )
            ]
        ]
    )


def mp4_prompt_keyboard(token: str, lang: str = "uz") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🎬 360p", callback_data=f"mp4:{token}:360"),
                InlineKeyboardButton(text="🎬 480p", callback_data=f"mp4:{token}:480"),
                InlineKeyboardButton(text="🎬 720p", callback_data=f"mp4:{token}:720"),
            ],
            [
                InlineKeyboardButton(
                    text=t("favorite_add", lang), callback_data=f"favadd:{token}"
                ),
                InlineKeyboardButton(text=t("no_mp4", lang), callback_data=f"mp4no:{token}"),
            ],
        ]
    )


def saved_list_keyboard(
    rows: list[Any], prefix: str, with_remove: bool = False, lang: str = "uz"
) -> InlineKeyboardMarkup:
    buttons = [
        InlineKeyboardButton(
            text=f"{index}. {str(row['title'])[:34]}",
            callback_data=f"{prefix}:{row['id']}",
        )
        for index, row in enumerate(rows, start=1)
    ]
    keyboard = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    if with_remove:
        keyboard.append(
            [
                InlineKeyboardButton(
                    text=f"{t('adm_fav_del', lang)}: {row['id']}",
                    callback_data=f"favdel:{row['id']}",
                )
                for row in rows[:3]
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def admin_menu_keyboard(lang: str = "uz") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=t("adm_stats_btn", lang), callback_data="adm:stats"),
                InlineKeyboardButton(text=t("adm_users_btn", lang), callback_data="adm:users"),
            ],
            [InlineKeyboardButton(text=t("adm_broadcast_btn", lang), callback_data="adm:broadcast")],
            [InlineKeyboardButton(text=t("adm_channels_btn", lang), callback_data="adm:channels")],
            [
                InlineKeyboardButton(text=t("adm_find_btn", lang), callback_data="adm:find"),
                InlineKeyboardButton(text=t("adm_top_btn", lang), callback_data="adm:top"),
            ],
            [InlineKeyboardButton(text=t("adm_backup_btn", lang), callback_data="adm:backup")],
        ]
    )


def admin_stats_keyboard(lang: str = "uz") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=t("adm_excel_btn", lang), callback_data="adm:export"
                )
            ],
            [InlineKeyboardButton(text=t("adm_back_btn", lang), callback_data="adm:menu")],
        ]
    )


def admin_back_keyboard(lang: str = "uz") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t("adm_back_btn", lang), callback_data="adm:menu")]
        ]
    )


def admin_channels_keyboard(
    channels: list[Any], enabled: bool, lang: str = "uz"
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for channel in channels:
        title = channel["title"] or channel["chat_id"]
        if len(title) > 30:
            title = title[:29] + "…"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"🗑 {title}", callback_data=f"adm:chdel:{channel['id']}"
                )
            ]
        )
    state_label = t("adm_on" if enabled else "adm_off", lang)
    rows.append(
        [InlineKeyboardButton(text=state_label, callback_data="adm:chtoggle")]
    )
    rows.append(
        [InlineKeyboardButton(text=t("adm_add_channel_btn", lang), callback_data="adm:chadd")]
    )
    rows.append(
        [InlineKeyboardButton(text=t("adm_back_btn", lang), callback_data="adm:menu")]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def main_menu_keyboard(admin: bool = False, lang: str = "uz") -> ReplyKeyboardMarkup:
    keyboard = [
        [
            KeyboardButton(text=t("help_btn", lang)),
            KeyboardButton(text=t("profile_btn", lang)),
        ],
        [
            KeyboardButton(text=t("history_btn", lang)),
            KeyboardButton(text=t("fav_btn", lang)),
        ],
    ]
    if settings.webapp_url:
        keyboard.append(
            [
                KeyboardButton(
                    text=t("app_btn", lang),
                    web_app=WebAppInfo(url=settings.webapp_url),
                )
            ]
        )
    if admin:
        keyboard.append([KeyboardButton(text=t("admin_btn", lang))])
    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        persistent=True,
    )


def language_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=LANG_NAMES[lang], callback_data=f"lang:{lang}"
                )
                for lang in LANGS
            ]
        ]
    )


def admin_users_keyboard(users: list[Any], lang: str = "uz") -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for user in users:
        blocked = bool(user["is_blocked"])
        action = "✅ Unban" if blocked else "🚫 Ban"
        callback_data = (
            f"adm:unban:{user['tg_id']}" if blocked else f"adm:ban:{user['tg_id']}"
        )
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{action} • {user['tg_id']}",
                    callback_data=callback_data,
                )
            ]
        )
    rows.append(
        [InlineKeyboardButton(text=t("adm_back_btn", lang), callback_data="adm:menu")]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_user_card_keyboard(user: Any, lang: str = "uz") -> InlineKeyboardMarkup:
    user_id = user["tg_id"]
    action = "unban" if user["is_blocked"] else "ban"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Unban" if user["is_blocked"] else "🚫 Ban",
                    callback_data=f"adm:u{action}:{user_id}",
                ),
                InlineKeyboardButton(
                    text=t("adm_message_btn", lang), callback_data=f"adm:dm:{user_id}"
                ),
            ],
            [InlineKeyboardButton(text=t("adm_back_btn", lang), callback_data="adm:menu")],
        ]
    )


def broadcast_confirm_keyboard(lang: str = "uz") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=t("adm_send_btn", lang), callback_data="adm:bc:send"),
                InlineKeyboardButton(text=t("adm_cancel_btn", lang), callback_data="adm:bc:cancel"),
            ]
        ]
    )

