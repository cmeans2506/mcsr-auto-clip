import asyncio
import threading
import webbrowser

from aiohttp import web

from config import config
from logger import setup_logger
from . import api, events
from .middleware import dashboard, check_origin, validate_write

log = setup_logger("web")
files = config.working_dir / "webui"
STATIC_FILES = {
    "index.html": "text/html; charset=utf-8",
    "app.js": "text/javascript",
    "style.css": "text/css",
    "running.ico": "image/x-icon",
}


class Server:
    def __init__(self):
        self.pages = 0
        self.origin = ""
        self.ready = threading.Event()
        self.failure = None

    def open(self):
        webbrowser.open(self.origin + "/")

    async def static(self, request):
        name = request.path.lstrip("/") or "index.html"
        return web.FileResponse(
            files / name,
            headers={
                "Cache-Control": "no-store",
                "Content-Type": STATIC_FILES[name],
                "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": "default-src 'self'; img-src 'self' blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
            },
        )

    async def run(self):
        self.loop = asyncio.get_running_loop()
        self.done = asyncio.Event()
        app = web.Application(middlewares=[check_origin, validate_write], client_max_size=65536)
        app[dashboard] = self
        app.add_routes(api.routes)
        app.add_routes(events.routes)
        app.router.add_get("/", self.static)
        for name in STATIC_FILES:
            app.router.add_get("/" + name, self.static)
        runner = web.AppRunner(app, access_log=None, shutdown_timeout=1, handler_cancellation=True)
        await runner.setup()
        try:
            try:
                await web.TCPSite(runner, "127.0.0.1", 18765).start()
            except OSError:
                await web.TCPSite(runner, "127.0.0.1", 0).start()
            self.origin = f"http://127.0.0.1:{runner.addresses[0][1]}"
            log.info("Dashboard %s", self.origin)
            self.ready.set()
            await self.done.wait()
        finally:
            await runner.cleanup()

    def start(self):
        def serve():
            try:
                asyncio.run(self.run())
            except Exception as exc:
                self.failure = exc
                self.ready.set()
                log.exception("Web service failed")

        self.thread = threading.Thread(target=serve, daemon=True)
        self.thread.start()
        if not self.ready.wait(10):
            raise TimeoutError("Web startup")
        if self.failure:
            raise self.failure

    def stop(self):
        self.loop.call_soon_threadsafe(self.done.set)
        self.thread.join(4)
