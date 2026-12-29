from aiogram.types import BotCommand

COMMAND_LABELS = {
    "start": {"uz": "Botni ishga tushirish", "en": "Start the bot", "ru": "Запустить бота"},
    "help": {"uz": "Yordam", "en": "Help", "ru": "Помощь"},
    "lang": {"uz": "Tilni tanlash", "en": "Change language", "ru": "Сменить язык"},
    "me": {"uz": "Mening profilim", "en": "My profile", "ru": "Мой профиль"},
    "profile": {"uz": "Ma'lumotlarni to'ldirish", "en": "Edit profile data", "ru": "Заполнить данные"},
    "history": {"uz": "Yuklash tarixi", "en": "Download history", "ru": "История загрузок"},
    "favorites": {"uz": "Sevimlilar", "en": "Favorites", "ru": "Избранное"},
    "webapp": {"uz": "Mini App ni ochish", "en": "Open Mini App", "ru": "Открыть Mini App"},
    "admin": {"uz": "Admin panel", "en": "Admin panel", "ru": "Админ панель"},
}
COMMANDS = ("start", "help", "lang", "me", "profile", "history", "favorites", "webapp")


def commands_for(lang: str, admin: bool = False) -> list[BotCommand]:
    names = list(COMMANDS) + (["admin"] if admin else [])
    return [
        BotCommand(
            command=name,
            description=COMMAND_LABELS[name].get(
                lang, COMMAND_LABELS[name]["uz"]
            ),
        )
        for name in names
    ]

