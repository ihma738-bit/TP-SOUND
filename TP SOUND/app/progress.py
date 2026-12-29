import asyncio
import logging
import re
import threading
import time
from typing import Any

from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message

from app.utils import esc

logger = logging.getLogger(__name__)

PERCENT_RE = re.compile(r"(\d+(?:\.\d+)?)")


class MessageProgress:
    """Thread-safe progress reporter that edits one Telegram status message."""

    def __init__(self, message: Message, label: str) -> None:
        self.message = message
        self.base_label = label
        self.loop = asyncio.get_running_loop()
        self.queue: asyncio.Queue[tuple[int, str]] = asyncio.Queue()
        self._worker = asyncio.create_task(self._run())
        self._tick_task: asyncio.Task | None = None
        self._last_text = ""
        self._shown_pct = 0
        self._lock = threading.Lock()
        self._last_pct = -1
        self._last_report = 0.0

    @staticmethod
    def render(percent: int, label: str) -> str:
        value = max(0, min(100, int(percent)))
        filled = round(value / 10)
        bar = "▓" * filled + "░" * (10 - filled)
        return f"{label}\n\n<b>{bar} {value}%</b>"

    async def set(self, percent: int, label: str | None = None) -> None:
        await self.queue.put((int(percent), label or self.base_label))

    def report(self, percent: int, label: str | None = None) -> None:
        """Called from a worker thread (yt-dlp progress hook)."""
        now = time.monotonic()
        with self._lock:
            if (
                percent < 100
                and percent - self._last_pct < 3
                and now - self._last_report < 0.5
            ):
                return
            self._last_pct = percent
            self._last_report = now
        name = label or self.base_label
        self.loop.call_soon_threadsafe(self.queue.put_nowait, (int(percent), name))

    def ytdlp_hook(self, data: dict[str, Any]) -> None:
        status = data.get("status")
        if status == "downloading":
            raw = str(data.get("_percent_str") or "")
            match = PERCENT_RE.search(raw)
            if match:
                pct = float(match.group(1))
            else:
                try:
                    total = float(
                        data.get("total_bytes") or data.get("total_bytes_estimate") or 0
                    )
                    done = float(data.get("downloaded_bytes") or 0)
                except (TypeError, ValueError):
                    total, done = 0.0, 0.0
                pct = (done / total * 100) if total else 0
            self.report(int(max(1, min(85, pct * 0.85))), "Yuklanmoqda")
        elif status == "pre_processing":
            self.report(90, "Qayta ishlanmoqda")
        elif status == "post_processing":
            self.report(96, "Tayyorlanmoqda")
        elif status == "finished":
            self.report(100, "Tayyor")

    def start_tick(self, limit: int = 80, step: int = 5, interval: float = 1.5) -> None:
        if self._tick_task and not self._tick_task.done():
            return
        self._tick_task = asyncio.create_task(self._tick(limit, step, interval))

    async def _tick(self, limit: int, step: int, interval: float) -> None:
        value = 5
        await self.set(value)
        while True:
            await asyncio.sleep(interval)
            if self._shown_pct >= limit:
                return
            value = min(limit, value + step)
            await self.set(value)
            if value >= limit:
                return

    def stop_tick(self) -> None:
        if self._tick_task and not self._tick_task.done():
            self._tick_task.cancel()

    async def flush(self) -> None:
        await self.queue.join()

    async def stop(self) -> None:
        self.stop_tick()
        if self._worker.done():
            return
        self._worker.cancel()
        await asyncio.gather(self._worker, return_exceptions=True)

    async def fail(self, reason: str) -> None:
        """Xatoni aniq ko'rsatadi: 80% da 'qotib qolgan' ko'rinishini bermaydi."""
        await self.stop()
        text = f"❌ <b>{esc(self.base_label)}</b>\n\n{reason}"
        try:
            await self.message.edit_text(text)
            self._last_text = text
        except TelegramAPIError:
            pass

    async def _run(self) -> None:
        while True:
            percent, label = await self.queue.get()
            try:
                # Orqaga qaytmaydi: fon tick 80% ni qayta yozib, haqiqiy 88% ni bosib ketmasin.
                if percent < self._shown_pct:
                    continue
                text = self.render(percent, label)
                if text != self._last_text:
                    await self.message.edit_text(text)
                    self._last_text = text
                    self._shown_pct = percent
            except TelegramAPIError:
                pass
            except Exception:
                logger.exception("Progress xabarini yangilashda xatolik")
            finally:
                self.queue.task_done()

