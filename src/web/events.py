"""Live dashboard updates over server-sent events."""
import asyncio
import json

from aiohttp import web

from auto_clip import auto_clip
from bilibili_uploader import bili_uploader
from config import Config, config
from .api import dashboard_status
from logger import subscribe_dashboard
from .middleware import dashboard


routes = web.RouteTableDef()


@routes.get("/api/events", allow_head=False)
async def stream(request):
    response = web.StreamResponse(
        headers={"Content-Type": "text/event-stream", "Cache-Control": "no-store"}
    )
    await response.prepare(request)
    loop = asyncio.get_running_loop()
    queue = asyncio.Queue(maxsize=1024)
    overflow = False

    def deliver(kind, data):
        nonlocal overflow
        if queue.full():
            overflow = True
        else:
            queue.put_nowait((kind, data))

    def post(kind, data):
        loop.call_soon_threadsafe(deliver, kind, data)

    async def send(kind, data):
        msg = json.dumps(data, ensure_ascii=False)
        await asyncio.wait_for(response.write(f"event: {kind}\ndata: {msg}\n\n".encode()), 10)

    request.app[dashboard].pages += 1
    with auto_clip.lock:
        settings = config.public_config()
        logs, disconnect = subscribe_dashboard(post)
    try:
        await send(
            "init",
            dict(
                logs=logs,
                config=settings,
                status=dashboard_status(),
                pb=auto_clip.rsg_pb.get_records(),
                uploads=bili_uploader.history(),
                ranges=Config.input_ranges(),
            ),
        )
        while not overflow:
            try:
                kind, data = await asyncio.wait_for(queue.get(), timeout=5)
            except asyncio.TimeoutError:
                kind, data = "status.updated", None
            if kind in ("log", "config.updated"):
                await send(kind, data)
            elif kind == "app.stopping":
                await send(kind, None)
                break
            elif kind == "pb.updated":
                await send(kind, auto_clip.rsg_pb.get_records())
            else:
                if kind == "service.error":
                    await send(kind, data)
                if kind in ("upload.completed", "upload.history"):
                    await send("uploads", bili_uploader.history())
                await send("status.updated", dashboard_status())
    except (ConnectionError, asyncio.TimeoutError):
        pass
    finally:
        request.app[dashboard].pages -= 1
        disconnect()
    return response
