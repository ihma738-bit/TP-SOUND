"""Broadcast worker. Telegram Bot API is intentionally throttled below 30 msg/s."""
import asyncio
from aiogram import Bot
from sqlalchemy import select
from .config import get_settings
from .db import SessionLocal
from .models import Broadcast, User

async def run():
    bot = Bot(get_settings().bot_token)
    try:
        while True:
            async with SessionLocal() as db:
                job = (await db.execute(select(Broadcast).where(Broadcast.status == "queued").order_by(Broadcast.id).with_for_update(skip_locked=True))).scalars().first()
                if not job:
                    await asyncio.sleep(2); continue
                job.status = "running"; await db.commit()
                stmt = select(User.telegram_id).where(User.phone_verified)
                if job.segment in {"Erkak", "Ayol"}: stmt = stmt.where(User.gender == job.segment)
                ids = (await db.execute(stmt)).scalars().all()
                for idx, user_id in enumerate(ids):
                    try:
                        await bot.send_message(user_id, job.text); job.sent += 1
                    except Exception:
                        job.failed += 1
                    if idx % 25 == 0: await asyncio.sleep(1)
                job.status = "done"; await db.commit()
    finally: await bot.session.close()

if __name__ == "__main__": asyncio.run(run())

