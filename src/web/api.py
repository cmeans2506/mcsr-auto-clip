import asyncio
import os
import time
from pathlib import Path

from aiohttp import web

import signals
from auto_clip import auto_clip
from bili_login import login
from bilibili_uploader import bili_uploader
from config import VERSION, Config, config
from task_manager import task_manager
from .middleware import json_body

routes = web.RouteTableDef()
pb = auto_clip.rsg_pb
started = time.monotonic()
restart_fields = Config.launch_fields | {"host", "port", "password", "use_upload"}


def require_idle():
    if (auto_clip.closing or auto_clip.phase not in ("stopped", "error")
            or task_manager.active_tasks or login.is_busy):
        raise RuntimeError("Stop the service before changing settings or signing in")


def apply_settings(patch):
    if "base_dir" in patch:
        raise ValueError("Use the folder picker")
    with auto_clip.lock:
        if auto_clip.closing or any(key in patch and patch[key] != getattr(config, key) for key in restart_fields):
            require_idle()
        config.update(patch)



def dashboard_status():
    return dict(
        login=login.status(),
        version=VERSION,
        phase=auto_clip.phase,
        connected=auto_clip.is_running,
        uptime=int(time.monotonic() - started),
        tasks=list(task_manager.active_tasks),
        counts=task_manager.counts,
        closing=auto_clip.closing,
    )


@routes.get("/api/status")
async def status(request):
    return web.json_response(dashboard_status())


@routes.get("/api/config")
async def get_config(request):
    with auto_clip.lock:
        return web.json_response(config.public_config())


@routes.get("/api/pb")
async def get_pb(request):
    return web.json_response(pb.get_records())


@routes.get("/api/uploads")
async def uploads(request):
    return web.json_response(bili_uploader.history())


@routes.get("/api/login/qr")
async def login_qr(request):
    image = login.read(request.query.get("generation"))
    if image is None:
        raise web.HTTPNotFound()
    return web.Response(body=image, content_type="image/png", headers={"Cache-Control": "no-store"})


@routes.patch("/api/config")
async def update_config(request):
    apply_settings(request[json_body])
    return web.json_response({"ok": True})


@routes.patch("/api/pb")
async def update_pb(request):
    pb.update_record(**request[json_body])
    return web.json_response({"ok": True})


@routes.post("/api/login")
async def request_login(request):
    with auto_clip.lock:
        require_idle()
        login.start()
    return web.json_response({"ok": True})


@routes.post("/api/login/cancel")
async def cancel_login(request):
    login.cancel(request[json_body]["generation"])
    return web.json_response({"ok": True})


@routes.post("/api/start")
async def start(request):
    auto_clip.start()
    return web.json_response({"ok": True})


@routes.post("/api/stop")
async def stop(request):
    auto_clip.stop()
    return web.json_response({"ok": True})


@routes.post("/api/pb/reset")
async def reset_pb(request):
    pb.reset_records()
    return web.json_response({"ok": True})


@routes.post("/api/config/reset")
async def reset_config(request):
    apply_settings(Config.section_defaults(request[json_body]["section"]))
    return web.json_response({"ok": True})


@routes.post("/api/folder/open")
async def open_folder(request):
    os.startfile(config.base_dir)
    return web.json_response({"ok": True})


@routes.post("/api/folder/select")
async def select_folder(request):
    from desktop.dialogs import choose_folder

    folder = await asyncio.to_thread(choose_folder)
    if folder:
        with auto_clip.lock:
            require_idle()
            directory = Path(folder)
            history = bili_uploader.read_history(directory)
            config.update({"base_dir": folder})
            bili_uploader.reload(directory, history)
            login.finish("idle")
            signals.upload_history.send()
    return web.json_response({"ok": True})
