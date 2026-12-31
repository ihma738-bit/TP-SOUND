from typing import Any

LANGS = ("uz", "en", "ru")
LANG_NAMES = {"uz": "🇺🇿 O'zbekcha", "en": "🇬🇧 English", "ru": "🇷🇺 Русский"}

TEXTS: dict[str, dict[str, str]] = {
    "start": {
        "uz": "👋 Assalomu alaykum, <b>{name}</b>!\n\n🎵 <b>TP SOUND</b> botiga xush kelibsiz!\n\n<b>Qanday foydalanaman?</b>\n1. Qo'shiq yoki ijrochi nomini yozing — bot natijalarni ko'rsatadi.\n2. YouTube yoki Instagram havolasini yuboring — bot MP3 qiladi.\n3. Ovozli xabar yuboring — bot musiqani aniqlaydi.\n\nMP3 tayyor bo'lgach, <b>MP4 klip</b> ham taklif qilaman.\n\n/help — yordam  /me — profil  /profile — ma'lumotlar\n\nTilni o'zgartirish: /lang",
        "en": "👋 Hi, <b>{name}</b>!\n\n🎵 Welcome to <b>TP SOUND</b>!\n\n<b>How to use:</b>\n1. Send a song or artist name — I'll show results.\n2. Send a YouTube or Instagram link — I'll make an MP3.\n3. Send a voice message — I'll recognize the song.\n\nAfter MP3, I can also offer an <b>MP4 clip</b>.\n\n/help — help  /me — profile  /profile — info\n\nChange language: /lang",
        "ru": "👋 Здравствуйте, <b>{name}</b>!\n\n🎵 Добро пожаловать в <b>TP SOUND</b>!\n\n<b>Как пользоваться:</b>\n1. Напишите название песни или исполнителя — я покажу результаты.\n2. Отправьте ссылку YouTube или Instagram — я сделаю MP3.\n3. Отправьте голосовое — я распознаю музыку.\n\nПосле MP3 предложу также <b>MP4 клип</b>.\n\n/help — помощь  /me — профиль  /profile — данные\n\nСменить язык: /lang",
    },
    "help": {
        "uz": "ℹ️ <b>Yordam</b>\n\n🎵 Qo'shiq nomini yozing — 10 ta natija, raqam bilan tanlang.\n🔗 YouTube/Instagram havolasini yuboring — MP3 olinadi.\n🎤 Ovozli xabar yuboring — Shazam aniqlaydi.\n🎬 MP3 dan keyin 360p/480p/720p MP4 tanlash mumkin.\n⭐ /history va /favorites orqali qayta yuklang.\n\nNatijalar keshdan tez beriladi. Fayl 49 MB dan oshsa yuborilmaydi.",
        "en": "ℹ️ <b>Help</b>\n\n🎵 Send a song name — get 10 results, pick by number.\n🔗 Send a YouTube/Instagram link — get MP3.\n🎤 Send a voice message — Shazam will recognize it.\n🎬 After MP3 choose 360p/480p/720p MP4.\n⭐ Use /history and /favorites to download again.\n\nCached results are fast. Files over 49 MB cannot be sent.",
        "ru": "ℹ️ <b>Помощь</b>\n\n🎵 Напишите название песни — 10 результатов, выберите номером.\n🔗 Отправьте ссылку YouTube/Instagram — получите MP3.\n🎤 Отправьте голосовое — Shazam распознает.\n🎬 После MP3 можно выбрать 360p/480p/720p MP4.\n⭐ /history и /favorites для повторной загрузки.\n\nКэш делает ответы быстрее. Файлы больше 49 МБ не отправляются.",
    },
    "choose_lang": {
        "uz": "🌐 Tilni tanlang:",
        "en": "🌐 Choose language:",
        "ru": "🌐 Выберите язык:",
    },
    "lang_set": {
        "uz": "✅ Til o'zgartirildi: O'zbekcha",
        "en": "✅ Language changed: English",
        "ru": "✅ Язык изменён: Русский",
    },
    "searching": {
        "uz": "🔎 <b>{query}</b> qidirilmoqda...",
        "en": "🔎 Searching for <b>{query}</b>...",
        "ru": "🔎 Ищу <b>{query}</b>...",
    },
    "not_found": {
        "uz": "😔 Hech narsa topilmadi. Boshqacha yozib ko'ring.",
        "en": "😔 Nothing found. Try another query.",
        "ru": "😔 Ничего не найдено. Попробуйте другой запрос.",
    },
    "downloading": {"uz": "⏳ MP3 yuklanmoqda...", "en": "⏳ Downloading MP3...", "ru": "⏳ Загружаю MP3..."},
    "link_downloading": {
        "uz": "⏳ Havoladan audio yuklanmoqda...",
        "en": "⏳ Downloading audio from link...",
        "ru": "⏳ Загружаю аудио по ссылке...",
    },
    "voice_processing": {
        "uz": "🎤 Ovoz tahlil qilinmoqda...",
        "en": "🎤 Processing voice...",
        "ru": "🎤 Обрабатываю голос...",
    },
    "results_title": {
        "uz": "🎵 <b>{query}</b> bo'yicha natijalar:",
        "en": "🎵 Results for <b>{query}</b>:",
        "ru": "🎵 Результаты по <b>{query}</b>:",
    },
    "page": {"uz": "📄 Sahifa {page}/{pages}", "en": "📄 Page {page}/{pages}", "ru": "📄 Страница {page}/{pages}"},
    "pick_number": {"uz": "👇 Tanlash uchun raqamni bosing:", "en": "👇 Tap a number to choose:", "ru": "👇 Нажмите номер для выбора:"},
    "mp4_prompt": {
        "uz": "🎬 <b>Ushbu qo'shiqning MP4 klipini ham yuklab beraymi?</b>",
        "en": "🎬 <b>Do you also want the MP4 video for this track?</b>",
        "ru": "🎬 <b>Скачать также MP4 клип этой песни?</b>",
    },
    "mp4_downloading": {
        "uz": "🎬 MP4 ({height}p) yuklanmoqda...",
        "en": "🎬 Downloading MP4 ({height}p)...",
        "ru": "🎬 Загружаю MP4 ({height}p)...",
    },
    "timeout": {
        "uz": "⏳ {message}\n\nQayta urinib ko'ring.",
        "en": "⏳ {message}\n\nPlease try again.",
        "ru": "⏳ {message}\n\nПопробуйте ещё раз.",
    },
    "timeout_search": {
        "uz": "Qidiruv {seconds} s ichida tugamadi. Qisqaroq nom bilan urinib ko'ring.",
        "en": "Search timed out after {seconds}s. Try a shorter query.",
        "ru": "Поиск не завершился за {seconds} с. Попробуйте короче.",
    },
    "timeout_audio": {
        "uz": "YouTube'dan MP3 yuklash {seconds} s ichida tugamadi (server sekin yoki bot tekshiruvi). Bir oz kutib qayta bosing: tayyor qism keshdan olinadi.",
        "en": "YouTube MP3 download exceeded {seconds}s (slow server or bot check). Wait a bit and tap again: the completed download is served from cache.",
        "ru": "Загрузка MP3 с YouTube не уложилась в {seconds} с (медленный сервер или проверка бота). Подождите и повторите: завершённая загрузка возьмётся из кэша.",
    },
    "timeout_video": {
        "uz": "MP4 yuklash {seconds} s dan oshdi. Boshqa sifatni tanlang.",
        "en": "MP4 download took more than {seconds}s. Try another quality.",
        "ru": "Загрузка MP4 заняла больше {seconds} с. Выберите другое качество.",
    },
    "timeout_voice": {
        "uz": "Ovoz qidiruvi {seconds} s ichida tugamadi. Qo'shiq nomini yozib yuboring.",
        "en": "Voice search timed out after {seconds}s. Please type the song name.",
        "ru": "Голосовой поиск не завершился за {seconds} с. Напишите название песни.",
    },
    "error_generic": {
        "uz": "❌ Xatolik yuz berdi. Keyinroq urinib ko'ring.",
        "en": "❌ An error occurred. Please try again later.",
        "ru": "❌ Произошла ошибка. Попробуйте позже.",
    },
    "download_error": {
        "uz": "❌ MP3 ni yuklab bo'lmadi. Boshqa natijani tanlab ko'ring.",
        "en": "❌ Couldn't download MP3. Try another result.",
        "ru": "❌ Не удалось скачать MP3. Попробуйте другой результат.",
    },
    "link_error": {
        "uz": "❌ Audioni yuklab bo'lmadi. Havola noto'g'ri, video yopiq yoki login talab qilinishi mumkin.",
        "en": "❌ Couldn't download audio. The link may be invalid, private, or require login.",
        "ru": "❌ Не удалось скачать аудио. Ссылка неверна, видео закрыто или требует входа.",
    },
    "voice_not_found": {
        "uz": "😔 Musiqa aniqlanmadi. Aniqroq parcha yuboring yoki nomini yozing.",
        "en": "😔 Couldn't recognize the song. Send a clearer clip or type the name.",
        "ru": "😔 Не удалось распознать музыку. Отправьте более чёткий фрагмент или напишите название.",
    },
    "only_links": {
        "uz": "❗️ Faqat YouTube va Instagram havolalari qo'llab-quvvatlanadi.",
        "en": "❗️ Only YouTube and Instagram links are supported.",
        "ru": "❗️ Поддерживаются только ссылки YouTube и Instagram.",
    },
    "too_short": {
        "uz": "✍️ Kamida 2 ta belgidan iborat qo'shiq nomini yozing.",
        "en": "✍️ Please type at least 2 characters.",
        "ru": "✍️ Введите минимум 2 символа.",
    },
    "wait": {"uz": "⏳ Biroz kuting...", "en": "⏳ Please wait...", "ru": "⏳ Подождите..."},
    "prev": {"uz": "⬅️ Oldingi", "en": "⬅️ Previous", "ru": "⬅️ Назад"},
    "next": {"uz": "➡️ Keyingi", "en": "➡️ Next", "ru": "➡️ Вперёд"},
    "no_mp4": {"uz": "❌ Yo'q", "en": "❌ No", "ru": "❌ Нет"},
    "favorite_add": {"uz": "⭐ Sevimli qilish", "en": "⭐ Add to favorites", "ru": "⭐ В избранное"},
    "webapp_not_set": {
        "uz": "🚀 Mini App hali sozlanmagan. Admin <code>WEBAPP_URL=https://...</code> qo'shishi kerak.",
        "en": "🚀 Mini App isn't configured yet. Admin must set <code>WEBAPP_URL=https://...</code>.",
        "ru": "🚀 Mini App ещё не настроен. Админ должен указать <code>WEBAPP_URL=https://...</code>.",
    },
    "webapp_ready": {
        "uz": "🚀 <b>TP SOUND ilovasi</b>\n\nQidiruv, tarix va sevimlilar bir oynada.",
        "en": "🚀 <b>TP SOUND App</b>\n\nSearch, history and favorites in one window.",
        "ru": "🚀 <b>Приложение TP SOUND</b>\n\nПоиск, история и избранное в одном окне.",
    },
    "profile_title": {"uz": "👤 <b>Profiling</b>", "en": "👤 <b>My profile</b>", "ru": "👤 <b>Мой профиль</b>"},
    "profile_not_found": {
        "uz": "👤 Profil ma'lumotlari topilmadi. /start ni bosing.",
        "en": "👤 Profile not found. Please press /start.",
        "ru": "👤 Профиль не найден. Нажмите /start.",
    },
    "profile_id": {"uz": "🆔 ID", "en": "🆔 ID", "ru": "🆔 ID"},
    "profile_name": {"uz": "👤 Ism", "en": "👤 Name", "ru": "👤 Имя"},
    "profile_username": {"uz": "🔗 Username", "en": "🔗 Username", "ru": "🔗 Username"},
    "profile_birth": {"uz": "🎂 Tug'ilgan sana", "en": "🎂 Birth date", "ru": "🎂 Дата рождения"},
    "profile_gender": {"uz": "⚧ Jins", "en": "⚧ Gender", "ru": "⚧ Пол"},
    "profile_phone": {"uz": "📞 Telefon", "en": "📞 Phone", "ru": "📞 Телефон"},
    "profile_joined": {"uz": "📅 Qo'shilgan", "en": "📅 Joined", "ru": "📅 Регистрация"},
    "profile_last": {"uz": "🕒 Oxirgi faollik", "en": "🕒 Last active", "ru": "🕒 Последняя активность"},
    "profile_downloads": {"uz": "⬇️ Yuklab olishlar", "en": "⬇️ Downloads", "ru": "⬇️ Загрузки"},
    "profile_status": {"uz": "Holat", "en": "Status", "ru": "Статус"},
    "status_active": {"uz": "🟢 faol", "en": "🟢 active", "ru": "🟢 активен"},
    "status_blocked": {"uz": "🔴 bloklangan", "en": "🔴 blocked", "ru": "🔴 заблокирован"},
    "profile_edit_prompt": {
        "uz": "✏️ Tug'ilgan sana, jins va telefon raqamini qo'shish uchun:",
        "en": "✏️ Add birth date, gender and phone number:",
        "ru": "✏️ Указать дату рождения, пол и телефон:",
    },
    "profile_edit_btn": {"uz": "✏️ Ma'lumotlarni to'ldirish", "en": "✏️ Edit data", "ru": "✏️ Заполнить данные"},
    "profile_edit_title": {
        "uz": "✏️ <b>Profil ma'lumotlarini to'ldirish</b>",
        "en": "✏️ <b>Edit your profile</b>",
        "ru": "✏️ <b>Заполнить профиль</b>",
    },
    "birth_prompt": {
        "uz": "🎂 Tug'ilgan sanani yuboring (masalan: <code>01.01.2000</code>) yoki <code>/skip</code>:",
        "en": "🎂 Send birth date (e.g. <code>01.01.2000</code>) or <code>/skip</code>:",
        "ru": "🎂 Отправьте дату рождения (например <code>01.01.2000</code>) или <code>/skip</code>:",
    },
    "birth_wrong": {
        "uz": "❌ Format: <code>01.01.2000</code> yoki /skip",
        "en": "❌ Format: <code>01.01.2000</code> or /skip",
        "ru": "❌ Формат: <code>01.01.2000</code> или /skip",
    },
    "gender_prompt": {
        "uz": "⚧ Jins: <code>erkak</code> yoki <code>ayol</code> (/skip):",
        "en": "⚧ Gender: <code>male</code> or <code>female</code> (/skip):",
        "ru": "⚧ Пол: <code>мужской</code> или <code>женский</code> (/skip):",
    },
    "gender_wrong": {
        "uz": "❌ <code>erkak</code>, <code>ayol</code> yoki /skip yuboring.",
        "en": "❌ Send <code>male</code>, <code>female</code> or /skip.",
        "ru": "❌ Укажите <code>мужской</code>, <code>женский</code> или /skip.",
    },
    "phone_prompt": {
        "uz": "📞 Telefon raqamini yuboring (masalan: <code>+998901234567</code>) yoki <code>/skip</code>:",
        "en": "📞 Send phone number (e.g. <code>+998901234567</code>) or <code>/skip</code>:",
        "ru": "📞 Отправьте номер телефона (например <code>+998901234567</code>) или <code>/skip</code>:",
    },
    "profile_saved": {"uz": "✅ Ma'lumotlar saqlandi.", "en": "✅ Saved.", "ru": "✅ Данные сохранены."},
    "admin_only": {
        "uz": "🛠 Bu tugma faqat adminlar uchun.",
        "en": "🛠 This button is for admins only.",
        "ru": "🛠 Эта кнопка только для администраторов.",
    },
    "admin_title": {
        "uz": "🛠 <b>TP SOUND — Admin panel</b>\n\nKerakli bo'limni tanlang:",
        "en": "🛠 <b>TP SOUND — Admin panel</b>\n\nChoose a section:",
        "ru": "🛠 <b>TP SOUND — Админ панель</b>\n\nВыберите раздел:",
    },
    "adm_dash_btn": {"uz": "🎛 Dashboard", "en": "🎛 Dashboard", "ru": "🎛 Дашборд"},
    "dash_title": {"uz": "🎛 <b>Dashboard</b>\n\nBo'limni tanlang. Adminlarga shart va cheklovlar qo'llanmaydi.", "en": "🎛 <b>Dashboard</b>\n\nChoose a section. Conditions and limits don't apply to admins.", "ru": "🎛 <b>Дашборд</b>\n\nВыберите раздел. Условия и лимиты не действуют на админов."},
    "dash_sub": {"uz": "📡 Majburiy obuna", "en": "📡 Forced subscription", "ru": "📡 Обязательная подписка"},
    "dash_quiz": {"uz": "❓ Viktorina", "en": "❓ Quiz", "ru": "❓ Викторина"},
    "dash_ad": {"uz": "📣 Reklama", "en": "📣 Advertisement", "ru": "📣 Реклама"},
    "dash_limit": {"uz": "⛔️ Kunlik cheklov", "en": "⛔️ Daily limit", "ru": "⛔️ Дневной лимит"},
    "dash_channels": {"uz": "📋 Kanallar", "en": "📋 Channels", "ru": "📋 Каналы"},
    "dash_text": {"uz": "✏️ Qo'shimcha matn", "en": "✏️ Extra text", "ru": "✏️ Доп. текст"},
    "dash_buttons": {"uz": "⌨️ Tugmalar ({count})", "en": "⌨️ Buttons ({count})", "ru": "⌨️ Кнопки ({count})"},
    "dash_every": {"uz": "🔁 Har {n} yuklashda", "en": "🔁 Every {n} downloads", "ru": "🔁 Каждые {n} загрузок"},
    "dash_add_quiz": {"uz": "➕ Savol qo'shish", "en": "➕ Add question", "ru": "➕ Добавить вопрос"},
    "dash_set_ad": {"uz": "✏️ Reklama xabari", "en": "✏️ Ad message", "ru": "✏️ Рекламное сообщение"},
    "dash_preview": {"uz": "👁 Ko'rib chiqish", "en": "👁 Preview", "ru": "👁 Предпросмотр"},
    "dash_set_limit": {"uz": "✏️ Limit: {n}", "en": "✏️ Limit: {n}", "ru": "✏️ Лимит: {n}"},
    "dash_sub_info": {"uz": "📡 <b>Majburiy obuna</b>\nHolat: {state}\nKanallar: {count}\nQo'shimcha matn: {text}", "en": "📡 <b>Forced subscription</b>\nStatus: {state}\nChannels: {count}\nExtra text: {text}", "ru": "📡 <b>Обязательная подписка</b>\nСтатус: {state}\nКаналов: {count}\nДоп. текст: {text}"},
    "dash_quiz_info": {"uz": "❓ <b>Viktorina</b>\nHolat: {state}\nHar {n} ta yuklashdan keyin foydalanuvchi savolga to'g'ri javob berishi kerak.\nSavollar: {count}\n✅ {right}  ❌ {wrong}\n\n{list}", "en": "❓ <b>Quiz</b>\nStatus: {state}\nAfter every {n} downloads the user must answer correctly.\nQuestions: {count}\n✅ {right}  ❌ {wrong}\n\n{list}", "ru": "❓ <b>Викторина</b>\nСтатус: {state}\nПосле каждых {n} загрузок нужно правильно ответить.\nВопросов: {count}\n✅ {right}  ❌ {wrong}\n\n{list}"},
    "dash_ad_info": {"uz": "📣 <b>Reklama</b>\nHolat: {state}\nHar {n} ta yuklashda bir marta chiqadi.\nXabar: {has}\nKo'rsatildi: {shown}", "en": "📣 <b>Advertisement</b>\nStatus: {state}\nShown once every {n} downloads.\nMessage: {has}\nShown: {shown}", "ru": "📣 <b>Реклама</b>\nСтатус: {state}\nПоказывается раз в {n} загрузок.\nСообщение: {has}\nПоказов: {shown}"},
    "dash_limit_info": {"uz": "⛔️ <b>Kunlik cheklov</b>\nHolat: {state}\nBir foydalanuvchiga kuniga {n} ta yuklash.", "en": "⛔️ <b>Daily limit</b>\nStatus: {state}\n{n} downloads per user per day.", "ru": "⛔️ <b>Дневной лимит</b>\nСтатус: {state}\n{n} загрузок на пользователя в день."},
    "dash_ask_text": {"uz": "Obuna xabariga qo'shiladigan matnni yuboring. O'chirish uchun: -", "en": "Send the text to add to the subscription message. To remove: -", "ru": "Отправьте текст для сообщения о подписке. Удалить: -"},
    "dash_ask_buttons": {"uz": "Tugmalarni yuboring, har qator bitta qator tugma:\n<code>Kanalimiz - https://t.me/kanal\nSayt - https://example.com | Instagram - https://instagram.com/x</code>\n<code>|</code> tugmalarni yonma-yon qo'yadi. O'chirish uchun: -", "en": "Send buttons, one row per line:\n<code>Our channel - https://t.me/channel\nSite - https://example.com | Instagram - https://instagram.com/x</code>\n<code>|</code> puts buttons side by side. To remove: -", "ru": "Отправьте кнопки, каждая строка — ряд:\n<code>Наш канал - https://t.me/channel\nСайт - https://example.com | Instagram - https://instagram.com/x</code>\n<code>|</code> ставит кнопки рядом. Удалить: -"},
    "dash_ask_quiz": {"uz": "Savolni yuboring. To'g'ri javob oldiga +, noto'g'rilar oldiga -:\n<code>O'zbekiston poytaxti?\n+ Toshkent\n- Samarqand\n- Buxoro</code>", "en": "Send the question. Mark the right answer with +, wrong ones with -:\n<code>Capital of Uzbekistan?\n+ Tashkent\n- Samarkand\n- Bukhara</code>", "ru": "Отправьте вопрос. + правильный ответ, - неправильные:\n<code>Столица Узбекистана?\n+ Ташкент\n- Самарканд\n- Бухара</code>"},
    "dash_ask_ad": {"uz": "Reklama xabarini yuboring (matn, rasm, video...). Uni chatdan o'chirmang.", "en": "Send the ad message (text, photo, video...). Don't delete it from the chat.", "ru": "Отправьте рекламное сообщение (текст, фото, видео...). Не удаляйте его из чата."},
    "dash_ask_number": {"uz": "1 dan 1000 gacha son yuboring.", "en": "Send a number from 1 to 1000.", "ru": "Отправьте число от 1 до 1000."},
    "dash_bad_input": {"uz": "❌ Format noto'g'ri, qayta yuboring.", "en": "❌ Wrong format, send again.", "ru": "❌ Неверный формат, отправьте ещё раз."},
    "dash_saved": {"uz": "✅ Saqlandi", "en": "✅ Saved", "ru": "✅ Сохранено"},
    "dash_need_content": {"uz": "Avval savol yoki reklama xabarini qo'shing.", "en": "Add a question or ad message first.", "ru": "Сначала добавьте вопрос или рекламу."},
    "gate_limit": {"uz": "⛔️ Bugungi limit tugadi ({n} ta yuklash). Ertaga qayta urinib ko'ring.", "en": "⛔️ Daily limit reached ({n} downloads). Try again tomorrow.", "ru": "⛔️ Дневной лимит исчерпан ({n} загрузок). Попробуйте завтра."},
    "gate_quiz": {"uz": "❓ <b>Davom etish uchun savolga javob bering:</b>\n\n{question}", "en": "❓ <b>Answer to continue:</b>\n\n{question}", "ru": "❓ <b>Ответьте, чтобы продолжить:</b>\n\n{question}"},
    "gate_right": {"uz": "✅ To'g'ri! Endi so'rovingizni qayta yuboring.", "en": "✅ Correct! Now repeat your request.", "ru": "✅ Верно! Теперь повторите запрос."},
    "gate_wrong": {"uz": "❌ Noto'g'ri, yana urinib ko'ring.", "en": "❌ Wrong, try again.", "ru": "❌ Неверно, попробуйте ещё."},
    "adm_stats_btn": {"uz": "📊 Statistika", "en": "📊 Statistics", "ru": "📊 Статистика"},
    "adm_users_btn": {"uz": "👥 Foydalanuvchilar", "en": "👥 Users", "ru": "👥 Пользователи"},
    "adm_broadcast_btn": {"uz": "📢 Xabar yuborish", "en": "📢 Broadcast", "ru": "📢 Рассылка"},
    "adm_channels_btn": {"uz": "📡 Majburiy obuna", "en": "📡 Forced subscription", "ru": "📡 Обязательная подписка"},
    "adm_excel_btn": {"uz": "📥 Excel yuklash", "en": "📥 Download Excel", "ru": "📥 Скачать Excel"},
    "adm_back_btn": {"uz": "⬅️ Orqaga", "en": "⬅️ Back", "ru": "⬅️ Назад"},
    "adm_add_channel_btn": {"uz": "➕ Kanal qo'shish", "en": "➕ Add channel", "ru": "➕ Добавить канал"},
    "adm_on": {"uz": "🟢 Yoqilgan", "en": "🟢 Enabled", "ru": "🟢 Включено"},
    "adm_off": {"uz": "🔴 O'chirilgan", "en": "🔴 Disabled", "ru": "🔴 Выключено"},
    "adm_send_btn": {"uz": "✅ Yuborish", "en": "✅ Send", "ru": "✅ Отправить"},
    "adm_cancel_btn": {"uz": "❌ Bekor", "en": "❌ Cancel", "ru": "❌ Отмена"},
    "adm_fav_del": {"uz": "🗑 O'chirish", "en": "🗑 Remove", "ru": "🗑 Удалить"},
    "app_open_btn": {
        "uz": "🚀 TP SOUND ilovasini ochish",
        "en": "🚀 Open TP SOUND App",
        "ru": "🚀 Открыть приложение TP SOUND",
    },
    "adm_stats_title": {"uz": "📊 <b>Statistika</b>", "en": "📊 <b>Statistics</b>", "ru": "📊 <b>Статистика</b>"},
    "adm_stat_users": {"uz": "👥 Jami foydalanuvchilar", "en": "👥 Total users", "ru": "👥 Всего пользователей"},
    "adm_stat_day": {"uz": "🟢 Oxirgi 24 soatda faol", "en": "🟢 Active in last 24h", "ru": "🟢 Активны за 24 ч"},
    "adm_stat_week": {"uz": "🟢 Oxirgi 7 kunda faol", "en": "🟢 Active in last 7 days", "ru": "🟢 Активны за 7 дней"},
    "adm_stat_downloads": {"uz": "⬇️ Jami yuklab olishlar", "en": "⬇️ Total downloads", "ru": "⬇️ Всего загрузок"},
    "adm_stat_blocked": {"uz": "🚫 Bloklangan (botni bloklagan)", "en": "🚫 Blocked the bot", "ru": "🚫 Заблокировали бота"},
    "adm_stat_channels": {"uz": "📡 Majburiy obuna kanallari", "en": "📡 Forced sub channels", "ru": "📡 Каналы подписки"},
    "adm_excel_wait": {"uz": "⏳ Excel tayyorlanmoqda...", "en": "⏳ Preparing Excel...", "ru": "⏳ Подготовка Excel..."},
    "adm_excel_caption": {
        "uz": "📥 <b>Foydalanuvchilar jadvali</b>\nJami: <b>{total}</b> ta foydalanuvchi",
        "en": "📥 <b>Users table</b>\nTotal: <b>{total}</b> users",
        "ru": "📥 <b>Таблица пользователей</b>\nВсего: <b>{total}</b> пользователей",
    },
    "adm_users_title": {"uz": "👥 <b>Foydalanuvchilar</b> (jami: {total})\n", "en": "👥 <b>Users</b> (total: {total})\n", "ru": "👥 <b>Пользователи</b> (всего: {total})\n"},
    "adm_users_empty": {"uz": "Hozircha foydalanuvchi yo'q.", "en": "No users yet.", "ru": "Пока нет пользователей."},
    "adm_no_username": {"uz": "username yo'q", "en": "no username", "ru": "без username"},
    "adm_downloads_short": {"uz": "yuklashlar", "en": "downloads", "ru": "загрузок"},
    "adm_bad_id": {"uz": "❌ Noto'g'ri ID", "en": "❌ Invalid ID", "ru": "❌ Неверный ID"},
    "adm_user_not_found": {"uz": "❌ Foydalanuvchi topilmadi", "en": "❌ User not found", "ru": "❌ Пользователь не найден"},
    "adm_unbanned": {"uz": "✅ Blokdan chiqarildi", "en": "✅ Unblocked", "ru": "✅ Разблокирован"},
    "adm_banned": {"uz": "🚫 Bloklandi", "en": "🚫 Blocked", "ru": "🚫 Заблокирован"},
    "adm_broadcast_title": {
        "uz": "📢 <b>Xabar yuborish</b>\n\nBarcha foydalanuvchilarga yubormoqchi bo'lgan xabaringizni yuboring.\nMatn, rasm, video, audio, GIF yoki hujjat bo'lishi mumkin.\n\n❗️ Bekor qilish uchun /admin buyrug'ini yuboring.",
        "en": "📢 <b>Broadcast</b>\n\nSend the message you want to deliver to all users.\nText, photo, video, audio, GIF or document is supported.\n\n❗️ Send /admin to cancel.",
        "ru": "📢 <b>Рассылка</b>\n\nОтправьте сообщение для всех пользователей.\nПоддерживаются текст, фото, видео, аудио, GIF и документы.\n\n❗️ Отправьте /admin для отмены.",
    },
    "adm_broadcast_confirm": {
        "uz": "📢 Ushbu xabarni <b>{total}</b> ta foydalanuvchiga yuboraymi?",
        "en": "📢 Send this message to <b>{total}</b> users?",
        "ru": "📢 Отправить это сообщение <b>{total}</b> пользователям?",
    },
    "adm_broadcast_ready": {
        "uz": "📢 Xabar tayyor. Yuborish yoki bekor qilish uchun tugmalardan foydalaning.",
        "en": "📢 Message ready. Use the buttons to send or cancel.",
        "ru": "📢 Сообщение готово. Используйте кнопки для отправки или отмены.",
    },
    "adm_broadcast_start": {"uz": "🚀 Yuborish boshlandi...", "en": "🚀 Sending started...", "ru": "🚀 Рассылка началась..."},
    "adm_broadcast_progress": {"uz": "⏳ Xabar yuborilmoqda, kuting...", "en": "⏳ Sending, please wait...", "ru": "⏳ Отправка, подождите..."},
    "adm_broadcast_done": {
        "uz": "✅ <b>Xabar yuborildi</b>\n\n✔️ Yetkazildi: <b>{sent}</b>\n✖️ Yetkazilmadi: <b>{failed}</b>",
        "en": "✅ <b>Broadcast sent</b>\n\n✔️ Delivered: <b>{sent}</b>\n✖️ Failed: <b>{failed}</b>",
        "ru": "✅ <b>Рассылка отправлена</b>\n\n✔️ Доставлено: <b>{sent}</b>\n✖️ Не доставлено: <b>{failed}</b>",
    },
    "adm_broadcast_cancelled": {"uz": "Bekor qilindi", "en": "Cancelled", "ru": "Отменено"},
    "adm_channels_title": {
        "uz": "📡 <b>Majburiy obuna</b>\n\nHolat: <b>{state}</b>\nKanallar soni: <b>{count}</b>\n\n{names}\n\n⚠️ Bot har bir kanalda <b>admin</b> bo'lishi shart.",
        "en": "📡 <b>Forced subscription</b>\n\nStatus: <b>{state}</b>\nChannels: <b>{count}</b>\n\n{names}\n\n⚠️ The bot must be an <b>admin</b> in every channel.",
        "ru": "📡 <b>Обязательная подписка</b>\n\nСтатус: <b>{state}</b>\nКаналов: <b>{count}</b>\n\n{names}\n\n⚠️ Бот должен быть <b>администратором</b> в каждом канале.",
    },
    "adm_channels_empty": {
        "uz": "<i>Hozircha kanal qo'shilmagan.</i>",
        "en": "<i>No channels added yet.</i>",
        "ru": "<i>Каналы пока не добавлены.</i>",
    },
    "adm_channel_add_title": {
        "uz": "➕ <b>Kanal qo'shish</b>\n\nKanal username yoki ID sini yuboring:\n<code>@mychannel</code> yoki <code>-1001234567890</code>\n\nYopiq kanal uchun taklif havolasini ham qo'shing:\n<code>@mychannel https://t.me/+AbCdEfGh</code>\n\n⚠️ Bot kanalga <b>admin</b> qilib qo'shilgan bo'lishi kerak.",
        "en": "➕ <b>Add channel</b>\n\nSend channel username or ID:\n<code>@mychannel</code> or <code>-1001234567890</code>\n\nFor a private channel also add an invite link:\n<code>@mychannel https://t.me/+AbCdEfGh</code>\n\n⚠️ The bot must be added as an <b>admin</b> to the channel.",
        "ru": "➕ <b>Добавить канал</b>\n\nОтправьте username или ID канала:\n<code>@mychannel</code> или <code>-1001234567890</code>\n\nДля закрытого канала добавьте ссылку-приглашение:\n<code>@mychannel https://t.me/+AbCdEfGh</code>\n\n⚠️ Бот должен быть <b>администратором</b> канала.",
    },
    "adm_channel_need_ref": {"uz": "❗️ Kanal username yoki ID sini yuboring. Masalan: @mychannel", "en": "❗️ Send a channel username or ID. E.g. @mychannel", "ru": "❗️ Отправьте username или ID канала. Например: @mychannel"},
    "adm_channel_not_found": {"uz": "❌ Kanal topilmadi. Username to'g'riligini va bot kanalga qo'shilganini tekshiring.", "en": "❌ Channel not found. Check the username and that the bot is in the channel.", "ru": "❌ Канал не найден. Проверьте username и добавляйте бота в канал."},
    "adm_channel_need_invite": {"uz": "❗️ Yopiq kanal uchun taklif havolasini ham yuboring:\n<code>-1001234567890 https://t.me/+AbCdEfGh</code>", "en": "❗️ Also send an invite link for the private channel:\n<code>-1001234567890 https://t.me/+AbCdEfGh</code>", "ru": "❗️ Также отправьте ссылку-приглашение:\n<code>-1001234567890 https://t.me/+AbCdEfGh</code>"},
    "adm_channel_exists": {"uz": "ℹ️ Bu kanal allaqachon ro'yxatda bor.", "en": "ℹ️ This channel is already in the list.", "ru": "ℹ️ Этот канал уже в списке."},
    "adm_channel_added": {"uz": "✅ Kanal qo'shildi: <b>{title}</b>{note}", "en": "✅ Channel added: <b>{title}</b>{note}", "ru": "✅ Канал добавлен: <b>{title}</b>{note}"},
    "adm_channel_not_admin": {"uz": "\n\n⚠️ Bot bu kanalda admin emas! Obunani tekshirish ishlamasligi mumkin.", "en": "\n\n⚠️ The bot isn't an admin here! Subscription check may fail.", "ru": "\n\n⚠️ Бот не администратор! Проверка подписки может не работать."},
    "adm_channel_deleted": {"uz": "🗑 Kanal o'chirildi", "en": "🗑 Channel removed", "ru": "🗑 Канал удалён"},
    "adm_channels_short": {
        "uz": "📡 <b>Majburiy obuna</b>",
        "en": "📡 <b>Forced subscription</b>",
        "ru": "📡 <b>Обязательная подписка</b>",
    },
    "cached_progress": {
        "uz": "Keshdan olindi",
        "en": "From cache",
        "ru": "Из кэша",
    },
    "search_cached_progress": {
        "uz": "Keshdan topildi",
        "en": "Found in cache",
        "ru": "Найдено в кэше",
    },
    "ready_progress": {
        "uz": "Tayyor",
        "en": "Ready",
        "ru": "Готово",
    },
    "search_progress": {
        "uz": "Qidiruv",
        "en": "Search",
        "ru": "Поиск",
    },
    "voice_progress": {
        "uz": "Ovoz",
        "en": "Voice",
        "ru": "Голос",
    },
    "detect_progress": {
        "uz": "Musiqa aniqlanmoqda",
        "en": "Recognizing music",
        "ru": "Распознавание",
    },
    "searching_more_progress": {
        "uz": "Qidirilmoqda",
        "en": "Looking up",
        "ru": "Поиск",
    },
    "sub_required": {
        "uz": "🔐 <b>Botdan foydalanish uchun obuna bo'ling</b>\n\n{channels}\n\nObuna bo'lgach, <b>✅ Tekshirish</b> tugmasini bosing.",
        "en": "🔐 <b>Subscribe to use this bot</b>\n\n{channels}\n\nThen tap <b>✅ Check</b>.",
        "ru": "🔐 <b>Подпишитесь, чтобы пользоваться ботом</b>\n\n{channels}\n\nЗатем нажмите <b>✅ Проверить</b>.",
    },
    "sub_check": {"uz": "✅ Tekshirish", "en": "✅ Check", "ru": "✅ Проверить"},
    "sub_need_first": {"uz": "❗️ Avval kanallarga obuna bo'ling.", "en": "❗️ Please subscribe first.", "ru": "❗️ Сначала подпишитесь на каналы."},
    "sub_ok": {"uz": "✅ Rahmat, obuna tasdiqlandi!", "en": "✅ Thanks, subscription confirmed!", "ru": "✅ Спасибо, подписка подтверждена!"},
    "sub_not_yet": {"uz": "❗ Siz hali barcha kanallarga obuna bo'lmadingiz.", "en": "❗ You haven't subscribed to all channels yet.", "ru": "❗ Вы не подписались на все каналы."},
    "sub_no_need": {"uz": "✅ Obuna talab qilinmaydi.", "en": "✅ No subscription required.", "ru": "✅ Подписка не требуется."},
    "sub_can_use": {"uz": "✅ Endi botdan foydalanishingiz mumkin.", "en": "✅ You can use the bot now.", "ru": "✅ Теперь вы можете пользоваться ботом."},
    "blocked": {
        "uz": "🚫 Siz botdan foydalanish uchun admin tomonidan bloklangansiz.",
        "en": "🚫 You are blocked by an admin.",
        "ru": "🚫 Вы заблокированы администратором.",
    },
    "history_title": {"uz": "📜 <b>Yuklash tarixi</b>", "en": "📜 <b>Download history</b>", "ru": "📜 <b>История загрузок</b>"},
    "history_empty": {"uz": "Hozircha tarix yo'q.", "en": "No history yet.", "ru": "История пуста."},
    "fav_title": {"uz": "⭐ <b>Sevimlilar</b>", "en": "⭐ <b>Favorites</b>", "ru": "⭐ <b>Избранное</b>"},
    "fav_empty": {"uz": "Hozircha sevimli qo'shiq yo'q.", "en": "No favorites yet.", "ru": "Избранное пусто."},
    "fav_pick": {"uz": "\n👇 Qo'shiqni tanlab qayta yuklang:", "en": "\n👇 Tap a song to download again:", "ru": "\n👇 Выберите песню для повторной загрузки:"},
    "too_large_audio": {
        "uz": "❌ Audio fayl 49 MB dan katta, yuborib bo'lmaydi.",
        "en": "❌ The audio file is over 49 MB and cannot be sent.",
        "ru": "❌ Аудиофайл больше 49 МБ и не может быть отправлен.",
    },
    "too_large_video": {
        "uz": "❌ Video fayl 49 MB dan katta. Qisqaroq video yuboring.",
        "en": "❌ The video file is over 49 MB. Try a shorter video.",
        "ru": "❌ Видеофайл больше 49 МБ. Попробуйте короче.",
    },
    "mp4_error": {
        "uz": "❌ MP4 klipni yuklab bo'lmadi. Keyinroq urinib ko'ring.",
        "en": "❌ Couldn't download the MP4 clip. Try again later.",
        "ru": "❌ Не удалось скачать MP4. Попробуйте позже.",
    },
    "mp4_blocked": {
        "uz": "🛜Boshqa sifatni tanlang yoki keyinroq urining",
        "en": "❌ YouTube blocked this clip's download (IP bot check / 403). Try another quality or later; adding YTDLP_COOKIES on the server fixes it.",
        "ru": "❌ YouTube заблокировал скачивание клипа (проверка бота по IP / 403). Выберите другое качество или повторите позже; добавьте YTDLP_COOKIES на сервере.",
    },
    "audio_blocked": {
        "uz": "❌ YouTube bu IP'dan qo'shiq yuklashni blokladi (bot tekshiruvi / 403). Internet IP'sini almashtiring (Railway yoki boshqa tarmoq) yoki aynan shu IP'dan yangi YouTube cookies olib YTDLP_COOKIES ga qo'ying.",
        "en": "❌ YouTube blocked downloads from this IP (bot check / 403). Switch the server/network IP (e.g. Railway) or get fresh YouTube cookies from this exact IP and set YTDLP_COOKIES.",
        "ru": "❌ YouTube заблокировал загрузку с этого IP (проверка бота / 403). Смените IP сервера/сети (например Railway) или получите свежие cookies YouTube именно с этого IP и задайте YTDLP_COOKIES.",
    },
    "voice_error": {
        "uz": "❌ Ovozni tahlil qilib bo'lmadi. Keyinroq urinib ko'ring.",
        "en": "❌ Couldn't process the voice message. Try again later.",
        "ru": "❌ Не удалось обработать голосовое. Попробуйте позже.",
    },
    "voice_found_no_video": {
        "uz": "🎤 Aniqlangan: <b>{artist} — {title}</b>, lekin YouTube'dan topib bo'lmadi.",
        "en": "🎤 Recognized: <b>{artist} — {title}</b>, but couldn't find it on YouTube.",
        "ru": "🎤 Распознано: <b>{artist} — {title}</b>, но не найдено на YouTube.",
    },
    "webapp_bad_data": {
        "uz": "❌ Ilovadan noto'g'ri ma'lumot keldi.",
        "en": "❌ Invalid data received from the app.",
        "ru": "❌ Неверные данные из приложения.",
    },
    "webapp_profile": {
        "uz": "👤 Profilingizni ko'rish uchun /me buyrug'ini bosing.",
        "en": "👤 Use /me to see your profile.",
        "ru": "👤 Нажмите /me, чтобы увидеть профиль.",
    },
    "webapp_prompt": {
        "uz": "🎵 Ilovadan qo'shiq nomini yuboring.",
        "en": "🎵 Send a song name from the app.",
        "ru": "🎵 Отправьте название песни из приложения.",
    },
    "stale": {
        "uz": "⌛️ Natija eskirgan, qaytadan qidiring.",
        "en": "⌛️ Result expired, please search again.",
        "ru": "⌛️ Результат устарел, повторите поиск.",
    },
    "stale_link": {
        "uz": "⌛️ Havola eskirgan.",
        "en": "⌛️ Link expired.",
        "ru": "⌛️ Ссылка устарела.",
    },
    "bad_data": {
        "uz": "❌ Noto'g'ri ma'lumot",
        "en": "❌ Invalid data",
        "ru": "❌ Неверные данные",
    },
    "not_found_item": {
        "uz": "❌ Natija topilmadi",
        "en": "❌ Result not found",
        "ru": "❌ Результат не найден",
    },
    "loading": {
        "uz": "⏳ Yuklanmoqda...",
        "en": "⏳ Loading...",
        "ru": "⏳ Загрузка...",
    },
    "fav_added": {"uz": "⭐ Sevimlilarga qo'shildi", "en": "⭐ Added to favorites", "ru": "⭐ Добавлено в избранное"},
    "fav_exists": {"uz": "ℹ️ Allaqachon bor", "en": "ℹ️ Already in favorites", "ru": "ℹ️ Уже в избранном"},
    "fav_deleted": {"uz": "🗑 O'chirildi", "en": "🗑 Removed", "ru": "🗑 Удалено"},
    "mp4_no": {"uz": "Yaxshi, faqat MP3 yetarli 🙂", "en": "Okay, MP3 is enough 🙂", "ru": "Хорошо, достаточно MP3 🙂"},
    "unknown": {
        "uz": "🎵 Menga qo'shiq nomini, YouTube/Instagram havolasini yoki ovozli xabar yuboring.\n\nℹ️ Yordam uchun /help",
        "en": "🎵 Send me a song name, YouTube/Instagram link, or voice message.\n\nℹ️ /help for help",
        "ru": "🎵 Отправьте название песни, ссылку YouTube/Instagram или голосовое.\n\nℹ️ /help для помощи",
    },
    "profile_btn": {"uz": "👤 Profilim", "en": "👤 My profile", "ru": "👤 Профиль"},
    "help_btn": {"uz": "ℹ️ Yordam", "en": "ℹ️ Help", "ru": "ℹ️ Помощь"},
    "history_btn": {"uz": "📜 Tarix", "en": "📜 History", "ru": "📜 История"},
    "fav_btn": {"uz": "⭐ Sevimlilar", "en": "⭐ Favorites", "ru": "⭐ Избранное"},
    "app_btn": {"uz": "🚀 Ilova", "en": "🚀 App", "ru": "🚀 Приложение"},
    "admin_btn": {"uz": "🛠 Admin panel", "en": "🛠 Admin panel", "ru": "🛠 Админ панель"},
}


def normalize_lang(lang: str | None) -> str:
    return lang if lang in LANGS else "uz"


def t(key: str, lang: str | None = "uz", **kwargs: Any) -> str:
    lang = normalize_lang(lang)
    text = TEXTS.get(key, {}).get(lang) or TEXTS.get(key, {}).get("uz") or key
    return text.format(**kwargs) if kwargs else text


def texts_for(key: str) -> list[str]:
    return [TEXTS[key][lang] for lang in LANGS if key in TEXTS and lang in TEXTS[key]]


def menu_texts() -> set[str]:
    keys = ("help_btn", "profile_btn", "history_btn", "fav_btn", "admin_btn", "app_btn")
    return {TEXTS[key][lang] for key in keys for lang in LANGS}

