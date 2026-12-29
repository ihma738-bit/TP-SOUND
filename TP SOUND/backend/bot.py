"""Small aiogram gateway for the production API.

The existing legacy downloader remains available in run.py. This worker owns
TP SOUND onboarding/contact capture and the Mini App entry point.
"""
import asyncio
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart
from aiogram.types import KeyboardButton, Message, ReplyKeyboardMarkup, WebAppInfo
from sqlalchemy import select
from .config import get_settings
from .db import SessionLocal
from .models import User

router = Router()

@router.message(CommandStart())
async def start(message: Message):
    url = get_settings().webapp_url
    if not url:
        await message.answer("TP SOUND Mini App URL is not configured.")
        return
    await message.answer("TP SOUND — TECHPRO music platform", reply_markup=ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🎵 TP SOUND", web_app=WebAppInfo(url=url))]],
        resize_keyboard=True,
    ))

@router.message(F.contact)
async def contact(message: Message):
    if message.contact.user_id != message.from_user.id:
        await message.answer("Please share your own Telegram contact.")
        return
    async with SessionLocal() as db:
        user = await db.get(User, message.from_user.id)
        if user:
            user.phone = message.contact.phone_number
            user.phone_verified = True
            await db.commit()
    await message.answer("Telefon raqamingiz tasdiqlandi. TP SOUND ilovasiga qayting.")

async def main():
    bot = Bot(get_settings().bot_token)
    dp = Dispatcher(); dp.include_router(router)
    try:
        await bot.delete_webhook(drop_pending_updates=False)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())

