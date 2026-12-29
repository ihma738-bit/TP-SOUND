import logging
from pathlib import Path

from aiohttp import web

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
WEBAPP_DIR = BASE_DIR / "webapp"


async def _index(_: web.Request) -> web.Response:
    page = WEBAPP_DIR / "index.html"
    if not page.is_file():
        raise web.HTTPNotFound(text="Mini App fayli topilmadi.")
    return web.FileResponse(page, headers={"Cache-Control": "no-cache"})


async def _health(_: web.Request) -> web.Response:
    return web.json_response({"ok": True, "service": "tp-sound-webapp"})


def create_app() -> web.Application:
    application = web.Application()
    application.router.add_get("/", _index)
    application.router.add_get("/index.html", _index)
    application.router.add_get("/health", _health)
    application.router.add_get("/webapp", _index)
    application.router.add_get("/webapp/", _index)
    return application


async def start_webapp_server(port: int) -> web.AppRunner | None:
    """Serve the Mini App on Railway's PORT so one service handles both."""
    runner = web.AppRunner(create_app())
    try:
        await runner.setup()
        site = web.TCPSite(runner, "0.0.0.0", port)
        await site.start()
    except OSError as exc:
        logger.warning("Mini App HTTP server ishga tushmadi (port %s): %s", port, exc)
        await runner.cleanup()
        return None
    logger.info("Mini App server: http://0.0.0.0:%s", port)
    return runner

