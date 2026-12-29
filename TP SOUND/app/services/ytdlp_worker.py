"""Alohida jarayonda yt-dlp yuklash: vaqt tugasa jarayonni to'xtatish mumkin.

ThreadPoolExecutor ichidagi yt-dlp thread'ini bekor qilib bo'lmaydi — u fonorda
ishlab qolib, keyingi foydalanuvchi so'rovlariga xalaqit berardi (80% da qotib
qolishning asosiy sababi). Bu worker alohida process bo'lgani uchun wait_for
bilan to'liq o'chiriladi.
"""

import json
import os
import sys
import traceback
from pathlib import Path

# app.config import qilinishidan oldin cookie yo'lini o'rnatish kerak.
if len(sys.argv) > 5 and sys.argv[5]:
    os.environ["YTDLP_COOKIES"] = sys.argv[5]

from app.services.youtube import _download_audio_sync, _download_video_sync  # noqa: E402


def main() -> None:
    kind, url = sys.argv[1], sys.argv[2]
    directory = Path(sys.argv[3])
    height = int(sys.argv[4]) if len(sys.argv) > 4 else 720

    def on_progress(data: dict) -> None:
        status = data.get("status")
        if status == "downloading":
            raw = str(data.get("_percent_str") or "")
            import re

            match = re.search(r"(\d+(?:\.\d+)?)", raw)
            pct = float(match.group(1)) if match else 0.0
            try:
                total = int(data.get("total_bytes") or data.get("total_bytes_estimate") or 0)
                done = int(data.get("downloaded_bytes") or 0)
            except (TypeError, ValueError):
                total, done = 0, 0
            if not match and total:
                pct = done / total * 100
            print(json.dumps({"progress": int(max(1, min(85, pct * 0.85)))}), flush=True)
        elif status == "pre_processing":
            print(json.dumps({"progress": 90}), flush=True)
        elif status == "post_processing":
            print(json.dumps({"progress": 96}), flush=True)

    try:
        if kind == "audio":
            info = _download_audio_sync(url, directory, on_progress)
        else:
            info = _download_video_sync(url, directory, on_progress, height)
        info["file_path"] = str(info["file_path"])
        print(json.dumps({"result": info}, ensure_ascii=False, default=str), flush=True)
    except Exception as exc:
        detail = traceback.format_exc()
        message = str(exc).lower()
        blocked = any(
            needle in message
            for needle in ("403", "sign in to confirm", "requested format is not available")
        )
        print(detail, file=sys.stderr, flush=True)
        print(
            json.dumps(
                {"error": str(exc)[:300], "traceback": detail[-1200:], "blocked": blocked},
                ensure_ascii=False,
            ),
            flush=True,
        )
        sys.exit(1)


if __name__ == "__main__":
    main()

