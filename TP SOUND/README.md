# TP SOUND

> **TP SOUND production platform:** the `backend/`, `frontend/`, `migrations/`,
> `docker-compose.yml`, and `deploy/` paths are the production TMA stack.
> The original downloader remains in `run.py` for backwards compatibility.

## TP SOUND production quick start

Requirements: Docker Desktop (Windows) or Docker Engine + Compose v2 (Ubuntu
24.04), and Node 22/Python 3.12 only for non-container development.

```powershell
cd C:\Users\Acer\tp_sound
Copy-Item .env.example .env
notepad .env                 # set BOT_TOKEN, ADMIN_IDS, strong passwords/JWT_SECRET
docker compose up -d --build
curl http://localhost/healthz
docker compose logs -f --tail=200
```

The compose stack is PostgreSQL 16, Redis 7, FastAPI, aiogram gateway,
broadcast worker, React/Vite static web, and Nginx. All services restart unless
stopped and database migrations run before the API starts. No secrets are in
the repository; Compose's `${VAR:?set VAR}` checks fail fast.

### Ubuntu 24.04 / HTTPS

```bash
sudo apt update && sudo apt install -y docker.io docker-compose-plugin nginx certbot
sudo mkdir -p /opt/tpsound && sudo chown "$USER" /opt/tpsound
git clone <YOUR_PRIVATE_REPOSITORY> /opt/tpsound
cd /opt/tpsound
cp .env.example .env && nano .env
docker compose up -d --build
sudo cp deploy/tpsound.service /etc/systemd/system/tpsound.service
sudo systemctl daemon-reload && sudo systemctl enable --now tpsound
sudo certbot certonly --webroot -w deploy/certbot/www -d sound.example.com
docker compose restart nginx
```

Point `sound.example.com` to the VPS and set `PUBLIC_URL`, `WEBAPP_URL`, and
`CORS_ORIGINS` to the HTTPS origin. For production, replace the generated
Nginx `server_name _` with the real domain and add the standard Let's Encrypt
443 certificate/key directives. The Nginx media route supports HTTP Range
requests and `Accept-Ranges: bytes`.

### Security and access contract

Every API request except `/healthz` carries `X-Telegram-Init-Data`; the backend
verifies Telegram's HMAC-SHA256 `initData` against `BOT_TOKEN`, rejects stale
payloads, and derives the user from the signed payload. Onboarding requires
validated F.I.O., `Erkak`/`Ayol`, birth date, and verified phone. Track search
and playback additionally call `getChatMember` for every active sponsor
channel, so the gate cannot be bypassed by the browser.

### Repository tree (production)

```text
backend/
  main.py              REST API, onboarding, playback gate, admin routes
  bot.py               aiogram 3.25 TMA entry point/contact capture
  worker.py            <=25 msg/s broadcast worker
  models.py            PostgreSQL schema models
  telegram_auth.py     initData HMAC verification
frontend/src/
  main.tsx             TMA screens, player, MediaSession-ready audio UI
  style.css            TECHPRO obsidian/crimson/gold glassmorphism theme
migrations/             Alembic initial schema
deploy/                 API/web Dockerfiles, Nginx, systemd unit
docker-compose.yml      24/7 service topology and health checks
```

### Smoke checklist

1. `docker compose ps` shows postgres/redis/api/bot/worker/web/nginx healthy or
   running.
2. `curl -f http://localhost/healthz` returns `{"ok":true}`.
3. Open `/start` in `@TPSoundBot`; Mini App opens over HTTPS.
4. Submit F.I.O., gender, DOB, and Telegram contact; `/me` reports
   `onboarding_complete: true` and `phone_verified: true`.
5. Add a sponsor channel via `/admin/channels`, verify an unsubscribed user
   receives `SUBSCRIPTION_REQUIRED`, then verify playback after joining.
6. Upload a catalog track into `MEDIA_ROOT`, insert its metadata, and test
   seek/range playback plus LRC rendering.
7. Create an admin broadcast and confirm delivery report/status in
   `/admin/stats` and the `broadcasts` table.

Telegram bot: musiqa qidirish (matn, YouTube/Instagram havolasi, ovozli xabar), MP3 va MP4 yuklab berish hamda to'liq admin panel.

## Imkoniyatlar

- **3 tilda ishlaydi** — O'zbekcha, English, Русский. `/lang` bilan til tanlanadi (profilda saqlanadi); menyu, xabarlar, komandalar tavsifi, admin panel va Mini App tanlangan tilga o'tadi.
- **Qulay menyu** — `/start` dan keyin pastda doimiy **ℹ️ Yordam**, **👤 Profilim**, **📜 Tarix**, **⭐ Sevimlilar** va adminlar uchun **🛠 Admin panel** tugmalari chiqadi.
- **Profil** — `/me` yoki **👤 Profilim** tugmasi: qo'shilgan sana, oxirgi faollik va yuklab olishlar soni.
- **Matn orqali qidiruv** — qo'shiq/ijrochi nomi yoziladi, bot natijalarni **10 talik ro'yxat** qilib ko'rsatadi. Pastdagi **1–10** raqamlar bilan tanlanadi, **⬅️ / ➡️** bilan keyingi sahifaga o'tiladi.
- **Foizli progress** — qidirish va yuklash paytida status xabari `▓░░░ 30%` ko'rinishida yangilanadi.
- **Profil ma'lumotlari** — `/profile` yoki profildagi tugma orqali tug'ilgan sana, jins va telefon raqami kiritiladi (Telegram ularni o'zi bermaydi).
- **Havola orqali qidiruv** — YouTube (`youtube.com`, `youtu.be`, `music.youtube.com`) va Instagram havolalaridan audio ajratib MP3 qiladi.
- **Ovoz orqali qidiruv** — ovozli xabar Shazam orqali aniqlanadi va MP3 yuboriladi.
- **Kesh** — takroriy qidiruv va yuklash 1–2 soniyada yuboriladi (`CACHE_DIR`, 24 soatlik MP3 kesh).
- **MP3 bezaklari** — faylga ijrochi/nom (ID3) va muqova rasmi yoziladi.
- **MP4 sifat tanlovi** — MP3 dan keyin **360p / 480p / 720p** tugmalari chiqadi.
- **Tarix va sevimlilar** — har yuklash tarixga qo'shiladi; **⭐ Sevimli qilish** tugmasi bilan saqlanadi, `/history` va `/favorites` bilan qayta yuklanadi.
- **MP4 taklifi** — har safar MP3 yuborilgach, foydalanuvchiga MP4 klipini ham yuklab olish taklif etiladi (inline tugmalar).
- **Admin panel** (`/admin`):
  - 📊 Statistika: jami foydalanuvchilar, 24 soat / 7 kun faollik, yuklab olishlar soni, bloklanganlar. **📥 Excel yuklash** tugmasi bilan `.xlsx` jadval olinadi (ID, FIO, username, tug'ilgan sana, jins, telefon, qo'shilgan vaqt, blok/onlayn holati; yuqorida oxirgi yangilangan vaqt yoziladi).
  - 👥 Foydalanuvchilar ro'yxati va **Ban / Unban** tugmalari (bloklangan foydalanuvchi botdan foydalan olmaydi va broadcast olmaydi).
  - 📢 Xabar yuborish: matn, rasm, video, audio, GIF, hujjat — barcha foydalanuvchilarga.
  - 📡 Majburiy obuna: kanal qo'shish/o'chirish va yoqish/o'chirish. Foydalanuvchi barcha kanallarga obuna bo'lmaguncha bot ishlamaydi.
  - 🎛 Dashboard: majburiy obuna (qo'shimcha matn), viktorina, reklama va kunlik yuklash cheklovi; xabarlar ostiga havolali tugmalar qo'shiladi.
  - 🍪 Dashboard → YouTube: cookies.txt yuklash va blok haqida adminga xabar. Ixtiyoriy `YTDLP_PROXY=http://user:pass@host:port` — YouTube server IP'sini bloklaganda. `PREFETCH_COUNT` (standart 0) — qidiruv natijalarini oldindan yuklash.
- **Himoya:** flood cheklovi, HTML escape, fayl hajmi nazorati, xatolarni logga yozish.

## Talablar

- Python **3.10+** (3.12 tavsiya etiladi)
- Telegram bot tokeni ([@BotFather](https://t.me/BotFather))
- Admin Telegram ID (masalan, [@userinfobot](https://t.me/userinfobot) orqali)

> **ffmpeg:** `requirements.txt` tarkibiga `imageio-ffmpeg` kiradi — u ffmpeg'ning tayyor binary'sini avtomatik o'rnatadi, alohida o'rnatish shart emas. Agar tizimda o'z ffmpeg'ingiz bo'lsa, `.env` orqali `FFMPEG_LOCATION` ko'rsatishingiz mumkin.

## O'rnatish

### 1. Ixtiyoriy: tizim ffmpeg'i

Standart holatda ffmpeg `imageio-ffmpeg` orqali keladi. Alohida o'rnatishni xohlasangiz:

**Windows (winget):**

```powershell
winget install --id Gyan.FFmpeg -e
```

**Chocolatey:**

```powershell
choco install ffmpeg
```

**Qo'lda:** [ffmpeg.org/download.html](https://ffmpeg.org/download.html) dan yuklab olib, `bin` papkasini `PATH` ga qo'shing. Yoki `.env` faylda ko'rsating:

```env
FFMPEG_LOCATION=C:\ffmpeg\bin
```

### 2. Loyihani sozlash

```powershell
cd C:\Users\Acer\tp_sound
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

`.env` faylini to'ldiring:

```env
BOT_TOKEN=123456789:AA...
ADMIN_IDS=123456789
DB_PATH=data/bot.db
DOWNLOAD_DIR=tmp
MAX_UPLOAD_MB=49
FFMPEG_LOCATION=
YTDLP_COOKIES=
REQUEST_TIMEOUT=90
SEARCH_TIMEOUT=3
DOWNLOAD_TIMEOUT=75
MAX_CONCURRENT_DOWNLOADS=4
```

- `BOT_TOKEN` — @BotFather bergan token.
- `ADMIN_IDS` — bir nechta admin uchun vergul bilan: `111111111,222222222`.
- `YTDLP_COOKIES` — YouTube/Instagram bloklanishi uchun `cookies.txt` yo'li yoki cookie matni.
- `REQUEST_TIMEOUT` — umumiy vaqt cheklovi (sekund).
- `SEARCH_TIMEOUT=3` — qidiruv natijasi **3 soniya** ichida qaytadi (keshdan esa ~0.01 s).
- `DOWNLOAD_TIMEOUT=75` — yangi MP3/MP4 yuklash limiti; dastlabki 3 natija fon oldida oldindan keshlanadi, shuning uchun tanlangan qo'shiq ko'pincha bir zumda beriladi. Takroriy yuklash keshdan ~0.03 s.
- `MAX_CONCURRENT_DOWNLOADS=4` — bir vaqtda og'ir yuklashlar soni (qolganlari navbatda kutadi).

## Tillar: O'zbekcha / English / Русский

Bot va Mini App uch tilda ishlaydi. Foydalanuvchi `/lang` buyrug'i yoki Mini App'dagi til tugmalari bilan tilni tanlaydi (tanlov profilda saqlanadi). Menyu tugmalari, xabarlar, xatoliklar va profil tanlangancha tilga mos keladi.

### 3. Ishga tushirish

```powershell
python run.py
```

## Majburiy obunani sozlash

1. Botni kanalga qo'shing va **administrator** qilib tayinlang (foydalanuvchilarni tekshirish uchun shart).
2. Botda `/admin` → **📡 Majburiy obuna** → **➕ Kanal qo'shish**.
3. Kanalni yuboring:
   - ochiq kanal: `@kanal_username`
   - yopiq kanal: `-1001234567890 https://t.me/+TaklifHavolasi`
4. Holatni yoqish/o'chirish uchun **🟢/🔴** tugmasidan foydalaning.

Foydalanuvchi barcha kanallarga obuna bo'lmaguncha bot javob bermaydi. **✅ Tekshirish** tugmasi obunani qayta tekshiradi.

## Telegram Mini App (ilova)

Loyihada tayyor veb-sahifa bor: `webapp/index.html`. Uni istalgan HTTPS hostingga yuklang (GitHub Pages, Netlify, Vercel va h.k.), so'ngra `.env` ga manzilni yozing.

GitHub Pages ishlatish uchun `.github/workflows/deploy-webapp.yml` fayli tayyor: kodni GitHub'ga yuklab, repository sozlamalarida **Pages → Source: GitHub Actions** qiling. Manzil ko'rinishi: `https://<username>.github.io/<repo>/`.

```env
WEBAPP_URL=https://sizning-manzingiz.github.io/tp-sound/
```

BotFather'da ilovani ro'yxatdan o'tkazish:

1. [@BotFather](https://t.me/BotFather) ga `/newapp` yuboring.
2. Botni tanlang: **TP SOUND**.
3. Ilova nomi, tavsifi va 512×512 rasm yuklang.
4. **Web App URL** sifatida hosting manzilini kiriting (HTTP emas, faqat HTTPS).
5. Tayyor bo'lgach botda `/webapp` yoki menyudagi **🚀 Ilova** tugmasi bilan ochiladi.

Ilovadan yuborilgan qidiruv, tarix va sevimlilar so'rovlarini bot qabul qilib, javobni chatteda ko'rsatadi.

## Xabar yuborish (broadcast)

`/admin` → **📢 Xabar yuborish** → istalgan xabar (matn/rasm/video/audio/GIF/hujjat) yuboriladi → **✅ Yuborish**. Botni bloklagan foydalanuvchilar avtomatik bloklangan deb belgilanadi.

## Cheklovlar

- Telegram Bot API orqali yuboriladigan fayl hajmi odatda **50 MB** (shu sababli `MAX_UPLOAD_MB=49`). Katta audiolar avtomatik 64 kbps ga siqiladi; agar baribir 49 MB dan oshsa, yuborilmaydi.
- Instagram ba'zi videolar uchun login/cookies talab qiladi (`YTDLP_COOKIES`).
- YouTube/Instagram kontentini yuklab olishda mualliflik huquqi qonunlariga rioya qiling.

### Nega ba'zan sekin yoki yuklanmaydi?

- **Qidiruv 3 soniya:** YouTube qidiruv sahifasidan bitta tez HTTP so'rov orqali natijalar odatda **1–2 s** ichida keladi (`SEARCH_TIMEOUT=3`). Agar tarmoq juda sekin bo'lsa, 3 s da aniq xabar qaytariladi. Takroriy qidiruv keshdan ~0.01 s.
- **Tanlangan MP3 tez beriladi:** qidiruv natijasi chiqishi bilan dastlabki **3 ta qo'shiq fon oldida oldindan yuklab keshlanadi**. Foydalanuvchi ularni tanlaganda MP3 keshdan darhol (Telegram yuklash vaqti ~1–2 s) yuboriladi. Birinchi marta butunlay yangi havola (yoki keshga kirmagan 4–10-qo'shiq) YouTube serveriga bog'liq: bunday hollarda `DOWNLOAD_TIMEOUT=75` ichida aniq sabab bilan xabar beriladi, qayta urinib ko'rganda esa keshdan bir zumda chiqadi. Tez yo'l ishlamasa, `yt-dlp` zaxira jarayoni alohida o'chiriladigan processda ishlaydi.
- MP3 ga o'tkazish ffmpeg bilan amalga oshiriladi — katta fayllarda bu bir necha soniya oladi.
- 49 MB dan katta fayl avtomatik 64 kbps ga siqiladi; bu ham vaqt oladi.
- Yopiq/yosh cheklangan video va ba'zi Instagram videolari `YTDLP_COOKIES` talab qiladi.
- Botni past tezlikdagi kompyuterda yoki cheklangan internetda ishga tushirsangiz, yuklash sekinlashadi.

## Loyiha tuzilishi

```
tp_sound/
├── run.py
├── requirements.txt
├── .env.example
├── README.md
├── webapp/
│   └── index.html      # Telegram Mini App sahifasi
└── app/
    ├── config.py          # .env sozlamalari
    ├── database.py        # SQLite (foydalanuvchilar, kanallar, statistika)
    ├── i18n.py            # O'zbekcha / English / Русский matnlar
    ├── commands.py        # tillar bo'yicha /komandalar tavsifi
    ├── keyboards.py       # inline klaviaturalar
    ├── middlewares.py     # majburiy obuna, flood himoyasi
    ├── states.py          # FSM holatlari
    ├── progress.py        # foizli progress xabarlari
    ├── utils.py           # ffmpeg, formatlash, vaqtinchalik papkalar
    ├── cache.py           # natija/MP3/MP4 uchun vaqtinchalik havolalar
    ├── webapp_server.py   # Mini App HTTP serveri ($PORT, /health)
    ├── services/
    │   ├── fast_audio.py  # player API / Invidious + parallel Range + ffmpeg
    │   ├── youtube.py     # qidiruv va yuklash orkestratsiyasi
    │   ├── ytdlp_worker.py # zaxira yt-dlp jarayoni
    │   ├── shazam.py      # ovoz orqali aniqlash
    │   └── excel.py       # foydalanuvchilar jadvalini .xlsx qilish
    └── handlers/
        ├── start.py       # /start, /help, obuna tekshirish
        ├── search.py      # matn, havola, ovoz, MP4
        └── admin.py       # admin panel
```

## Railway'ga 24/7 deploy qilish

Loyihada `Procfile`, `railway.json` va `runtime.txt` tayyor. Bitta Railway service ham botni (long polling), ham Mini App sahifasini (`$PORT` orqali) ishga tushiradi.

1. Kodingizni GitHub repository'ga yuklang (`.env` yuborilmaydi — `.gitignore` da bor).
2. [Railway](https://railway.app) → **New Project** → **Deploy from GitHub repo** → repository'ni tanlang.
3. Service sozlamalarida **Volume** qo'shing va uni `/data` ga mount qiling (DB va kesh saqlanishi uchun).
4. **Variables** bo'limiga quyidagilarni kiriting:

```env
BOT_TOKEN=123456789:AA...
ADMIN_IDS=123456789
DB_PATH=/data/bot.db
DOWNLOAD_DIR=/data/tmp
CACHE_DIR=/data/cache
MAX_UPLOAD_MB=49
REQUEST_TIMEOUT=90
SEARCH_TIMEOUT=3
DOWNLOAD_TIMEOUT=75
MAX_CONCURRENT_DOWNLOADS=4
WEBAPP_URL=https://<sizning-service-domainingiz>.railway.app/
```

`PORT` ni qo'lda yozish shart emas — Railway uni o'zi beradi.

5. **Settings → Networking → Generate Domain** bilan domen oling va uni `WEBAPP_URL` ga yozing.
6. BotFather'da `/newapp` qilib, Web App URL sifatida shu domenni kiriting.

> Agar Volume mount qilinmasa, har deployda foydalanuvchilar bazasi va kesh o'chadi. Shuning uchun `/data` majburiy.

## Muammolarni bartaraf etish

| Muammo | Yechim |
| --- | --- |
| `BOT_TOKEN topilmadi` | `.env` fayl mavjudligini va tokenni tekshiring |
| Bot umuman javob bermayapti | Bir vaqtda ikki `run.py` ishlamayotganini tekshiring: `Get-CimInstance Win32_Process -Filter "name='python.exe'"` — bitta jarayon qoldiring. Shuningdek eski webhook avtomatik o'chiriladi; bot @username bilan `getMe` orqali tasdiqlanadi. |
| Xatolik yuz berganda jim turadi | Endi kutilmagan xatoliklar ham foydalanuvchiga qisqa xabar bilan qaytariladi (`on_error`). Tez-tez bosishda ham "⏳ Biroz kuting" javobi keladi, xabar jim tashlab yuborilmaydi. |
| MP3 yaratilmayapti | `pip install imageio-ffmpeg` ni qayta bajaring yoki tizim ffmpeg'ini `FFMPEG_LOCATION` orqali ko'rsating |
| Obuna tekshirilmayapti | Bot kanalda admin ekanini va kanal ID to'g'riligini tekshiring |
| Instagram yuklanmayapti | `YTDLP_COOKIES=cookies.txt` qo'shing yoki ochiq videoni sinab ko'ring |
| `Unauthorized` | Token noto'g'ri yoki bot o'chirilgan |

