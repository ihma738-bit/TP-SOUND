import json, logging, os
from contextlib import asynccontextmanager
from datetime import date
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from .config import get_settings
from .db import engine, session
from .models import Ad, Base, Broadcast, Favorite, ListeningEvent, SponsorChannel, Track, User
from .telegram_auth import telegram_user

logging.basicConfig(level=get_settings().log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")

@asynccontextmanager
async def lifespan(_: FastAPI):
    os.makedirs(get_settings().media_root, exist_ok=True)
    yield
    await engine.dispose()

app = FastAPI(title="TP SOUND API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[x for x in get_settings().cors_origins.split(",") if x], allow_methods=["*"], allow_headers=["*"])
app.mount("/media", StaticFiles(directory=get_settings().media_root, check_dir=False), name="media")

class Onboarding(BaseModel):
    fio: str = Field(min_length=3, max_length=160)
    gender: str
    birth_date: date
    phone: str = Field(min_length=7, max_length=32)

async def get_current_user(tg=Depends(telegram_user), db: AsyncSession = Depends(session)):
    user = await db.get(User, int(tg["id"]))
    if not user:
        user = User(telegram_id=int(tg["id"]), username=tg.get("username"))
        db.add(user); await db.commit(); await db.refresh(user)
    return user

async def require_ready(user=Depends(get_current_user)):
    if not user.fio or not user.phone_verified:
        raise HTTPException(403, "ONBOARDING_REQUIRED")
    return user

async def require_playback_access(user=Depends(require_ready), db: AsyncSession = Depends(session)):
    """The API deliberately re-checks every active sponsor channel before playback."""
    from aiogram import Bot
    required = (await db.execute(select(SponsorChannel).where(SponsorChannel.is_active))).scalars().all()
    if not required:
        return user
    bot = Bot(get_settings().bot_token)
    try:
        for channel in required:
            try:
                member = await bot.get_chat_member(channel.chat_id, user.telegram_id)
                if getattr(member.status, "value", member.status) in {"left", "kicked"}:
                    raise HTTPException(403, "SUBSCRIPTION_REQUIRED")
            except HTTPException:
                raise
            except Exception:
                raise HTTPException(503, "Subscription verification unavailable")
    finally:
        await bot.session.close()
    return user

@app.get("/healthz")
async def healthz(): return {"ok": True, "service": "tpsound-api"}

@app.get("/me")
async def me(user=Depends(get_current_user)):
    return {"telegram_id": user.telegram_id, "username": user.username, "fio": user.fio, "gender": user.gender, "birth_date": user.birth_date, "phone": user.phone, "phone_verified": user.phone_verified, "onboarding_complete": bool(user.fio and user.phone_verified)}

@app.post("/onboarding")
async def onboarding(body: Onboarding, user=Depends(get_current_user), db: AsyncSession = Depends(session)):
    if body.gender not in {"Erkak", "Ayol"}: raise HTTPException(422, "Gender must be Erkak or Ayol")
    if body.birth_date > date.today(): raise HTTPException(422, "Birth date cannot be in the future")
    user.fio, user.gender, user.birth_date, user.phone, user.phone_verified = body.fio.strip(), body.gender, body.birth_date, body.phone.strip(), True
    await db.commit(); return {"ok": True}

@app.get("/channels")
async def channels(user=Depends(get_current_user), db: AsyncSession = Depends(session)):
    rows = (await db.execute(select(SponsorChannel).where(SponsorChannel.is_active))).scalars().all()
    return [{"id": x.id, "title": x.title, "invite_url": x.invite_url} for x in rows]

@app.get("/tracks")
async def tracks(q: str = "", user=Depends(require_playback_access), db: AsyncSession = Depends(session)):
    stmt = select(Track).where(Track.is_published).limit(50)
    if q: stmt = stmt.where((Track.title.ilike(f"%{q}%")) | (Track.artist.ilike(f"%{q}%")) | (Track.genre.ilike(f"%{q}%")))
    rows = (await db.execute(stmt)).scalars().all()
    return [{"id": x.id, "title": x.title, "artist": x.artist, "genre": x.genre, "duration": x.duration_seconds, "cover": x.cover_path, "audio": f"/media/{x.audio_path}", "lyrics": x.lyrics_lrc} for x in rows]

@app.post("/tracks/{track_id}/play")
async def play(track_id: int, user=Depends(require_playback_access), db: AsyncSession = Depends(session)):
    track = await db.get(Track, track_id)
    if not track: raise HTTPException(404, "Track not found")
    track.play_count += 1; db.add(ListeningEvent(user_id=user.telegram_id, track_id=track_id)); await db.commit()
    return {"ok": True}

@app.get("/favorites")
async def favorites(user=Depends(require_ready), db: AsyncSession = Depends(session)):
    rows = (await db.execute(select(Track).join(Favorite, Favorite.track_id == Track.id).where(Favorite.user_id == user.telegram_id))).scalars().all()
    return [{"id": x.id, "title": x.title, "artist": x.artist} for x in rows]

@app.post("/favorites/{track_id}")
async def toggle_favorite(track_id: int, user=Depends(require_ready), db: AsyncSession = Depends(session)):
    item = await db.get(Favorite, {"user_id": user.telegram_id, "track_id": track_id})
    if item: await db.delete(item); saved = False
    else: db.add(Favorite(user_id=user.telegram_id, track_id=track_id)); saved = True
    await db.commit(); return {"saved": saved}

@app.get("/ads")
async def ads(user=Depends(require_ready), db: AsyncSession = Depends(session)):
    rows = (await db.execute(select(Ad).where(Ad.is_active).limit(3))).scalars().all()
    return [{"id": x.id, "title": x.title, "image_url": x.image_url, "target_url": x.target_url} for x in rows]

@app.get("/admin/stats")
async def stats(tg=Depends(telegram_user), db: AsyncSession = Depends(session)):
    if int(tg["id"]) not in get_settings().admins: raise HTTPException(403, "Admin only")
    total = await db.scalar(select(func.count()).select_from(User)); streams = await db.scalar(select(func.count()).select_from(ListeningEvent))
    return {"users": total or 0, "streams": streams or 0, "tracks": await db.scalar(select(func.count()).select_from(Track)) or 0, "ads": await db.scalar(select(func.count()).select_from(Ad)) or 0}

async def admin_user(tg=Depends(telegram_user), db: AsyncSession = Depends(session)):
    if int(tg["id"]) not in get_settings().admins: raise HTTPException(403, "Admin only")
    return tg

class ChannelInput(BaseModel):
    chat_id: str; title: str = Field(min_length=1, max_length=160); invite_url: str | None = None; is_active: bool = True
class AdInput(BaseModel):
    title: str; target_url: str; image_url: str | None = None; is_active: bool = True
class BroadcastInput(BaseModel):
    text: str = Field(min_length=1, max_length=4096); segment: str = "all"

@app.get("/admin/channels")
async def admin_channels(_: dict = Depends(admin_user), db: AsyncSession = Depends(session)):
    return [{"id": x.id, "chat_id": x.chat_id, "title": x.title, "invite_url": x.invite_url, "is_active": x.is_active} for x in (await db.execute(select(SponsorChannel))).scalars().all()]

@app.post("/admin/channels")
async def add_channel(body: ChannelInput, _: dict = Depends(admin_user), db: AsyncSession = Depends(session)):
    item = SponsorChannel(**body.model_dump()); db.add(item); await db.commit(); await db.refresh(item); return {"id": item.id}

@app.patch("/admin/channels/{channel_id}")
async def edit_channel(channel_id: int, body: ChannelInput, _: dict = Depends(admin_user), db: AsyncSession = Depends(session)):
    item = await db.get(SponsorChannel, channel_id)
    if not item: raise HTTPException(404, "Channel not found")
    for key, value in body.model_dump().items(): setattr(item, key, value)
    await db.commit(); return {"ok": True}

@app.delete("/admin/channels/{channel_id}")
async def delete_channel(channel_id: int, _: dict = Depends(admin_user), db: AsyncSession = Depends(session)):
    item = await db.get(SponsorChannel, channel_id)
    if item: await db.delete(item); await db.commit()
    return {"ok": True}

@app.post("/admin/ads")
async def create_ad(body: AdInput, _: dict = Depends(admin_user), db: AsyncSession = Depends(session)):
    item = Ad(**body.model_dump()); db.add(item); await db.commit(); await db.refresh(item); return {"id": item.id}

@app.post("/admin/broadcasts")
async def create_broadcast(body: BroadcastInput, _: dict = Depends(admin_user), db: AsyncSession = Depends(session)):
    if body.segment not in {"all", "Erkak", "Ayol"}: raise HTTPException(422, "Unsupported segment")
    item = Broadcast(**body.model_dump()); db.add(item); await db.commit(); await db.refresh(item)
    return {"id": item.id, "status": item.status}

@app.post("/admin/catalog")
async def upload_track(
    title: str = Form(...), artist: str = Form(...), genre: str = Form(""),
    duration_seconds: int = Form(0), lyrics_lrc: str = Form(""),
    audio: UploadFile = File(...), cover: UploadFile | None = File(None),
    _: dict = Depends(admin_user), db: AsyncSession = Depends(session),
):
    import pathlib, uuid
    extension = pathlib.Path(audio.filename or "").suffix.lower()
    if extension not in {".mp3", ".flac", ".m4a", ".wav"}: raise HTTPException(415, "Only audio files are accepted")
    root = pathlib.Path(get_settings().media_root); root.mkdir(parents=True, exist_ok=True)
    audio_name = f"{uuid.uuid4().hex}{extension}"
    (root / audio_name).write_bytes(await audio.read())
    cover_name = None
    if cover:
        cover_ext = pathlib.Path(cover.filename or "").suffix.lower()
        if cover_ext not in {".jpg", ".jpeg", ".png", ".webp"}: raise HTTPException(415, "Unsupported cover")
        cover_name = f"{uuid.uuid4().hex}{cover_ext}"; (root / cover_name).write_bytes(await cover.read())
    item = Track(title=title.strip(), artist=artist.strip(), genre=genre.strip() or None, duration_seconds=max(0, duration_seconds), audio_path=audio_name, cover_path=cover_name, lyrics_lrc=lyrics_lrc or None)
    db.add(item); await db.commit(); await db.refresh(item)
    return {"id": item.id, "audio": f"/media/{audio_name}", "cover": f"/media/{cover_name}" if cover_name else None}

