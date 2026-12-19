"""System tray controls and notifications."""
import os
import queue
import threading
import time

from PIL import Image
from pystray import Icon, Menu, MenuItem

from auto_clip import auto_clip
import signals
from bili_login import login
from logger import setup_logger
from config import config
from desktop.dialogs import confirm_exit
from task_manager import task_manager
from translator import tr

log = setup_logger(__name__)

notices = {
    "upload.completed": ("notify_upload_success", "Upload complete"),
    "upload.failed": ("notify_upload_failed", "Upload failed"),
    "clip.completed": ("notify_clip_success", "Clip complete"),
    "clip.failed": ("notify_clip_failed", "Clip failed"),
    "pb.updated": ("notify_new_pb", "New PB"),
    "obs.disconnected": ("notify_obs_disconnected", "OBS disconnected"),
    "service.error": (None, "Service error"),
}


class Tray:
    def __init__(self, server):
        self.server = server
        self.messages = queue.SimpleQueue()
        self.last = {}
        self.force = False
        self.opened = 0
        self.icons = {}
        for name in ("running", "stopped", "starting", "error"):
            with Image.open(config.working_dir / "webui" / f"{name}.ico") as image:
                self.icons[name] = image.copy()
        self.icon = Icon("MCSR Auto Clip", self.icons["stopped"], menu=self._menu())
        self.disconnect_signals = signals.connect_ui(self.event)

    def _menu(self):
        def available(start):
            return auto_clip.phase not in ("starting", "stopping") and start != auto_clip.is_running

        return Menu(
            MenuItem(lambda _: "MCSR Auto Clip  |  " + tr(auto_clip.phase.title()), None, enabled=False),
            MenuItem(lambda _: tr("Open dashboard"), self.open, default=True),
            Menu.SEPARATOR,
            MenuItem(lambda _: tr("Start"), lambda: auto_clip.start(), enabled=lambda _: available(True)),
            MenuItem(lambda _: tr("Stop"), lambda: auto_clip.stop(), enabled=lambda _: available(False)),
            Menu.SEPARATOR,
            MenuItem(lambda _: tr("Videos"), lambda: os.startfile(config.base_dir)),
            MenuItem(lambda _: tr("Logs"), lambda: os.startfile(config.log_dir)),
            Menu.SEPARATOR,
            MenuItem(
                lambda _: tr("Notifications"),
                self.toggle_notifications,
                checked=lambda _: config.notification_enabled,
            ),
            Menu.SEPARATOR,
            MenuItem(lambda _: tr("Exit"), self.exit),
        )

    def toggle_notifications(self):
        with auto_clip.lock:
            if not auto_clip.closing:
                config.update({"notification_enabled": not config.notification_enabled})

    def refresh(self):
        phase = auto_clip.phase
        image = self.icons["starting" if phase == "stopping" else phase]
        if self.icon.icon is not image:
            self.icon.icon = image
        title = "MCSR Auto Clip\n" + tr(phase.title()) + "\n" + ", ".join(task_manager.active_tasks)[:64]
        if self.icon.title != title:
            self.icon.title = title
            self.icon.update_menu()

    def event(self, kind, data):
        self.messages.put((kind, data))

    def _handle(self, kind, data):
        if kind == "login.ready" and not self.server.pages and login.status()["phase"] == "waiting":
            self.open()
        if kind == "config.updated":
            self.icon.update_menu()
        if kind not in notices or not config.notification_enabled or (kind == "pb.updated" and not data):
            return
        flag, title = notices[kind]
        if flag and not getattr(config, flag):
            return
        now = time.monotonic()
        if kind.endswith(("failed", "error", "disconnected")) and now - self.last.get(kind, -100) < 60:
            return
        self.last[kind] = now
        message = tr(title)
        if data:
            message += "\n" + str(data)
        # Windows limits notification text to 255 UTF-16 code units.
        message = message.encode("utf-16-le")[:510].decode("utf-16-le", errors="ignore")
        self.icon.notify(message, "MCSR Auto Clip")

    def open(self):
        if time.monotonic() - self.opened > 1:
            self.opened = time.monotonic()
            threading.Thread(target=self.server.open, daemon=True).start()

    def exit(self):
        if task_manager.active_tasks or auto_clip.phase in ("starting", "stopping"):
            answer = confirm_exit()
            if answer is None:
                return
            self.force = not answer
        self.messages.put(None)

    def _setup(self, icon):
        # pystray runs setup on its own thread. Serialize UI events here.
        try:
            self.refresh()
            icon.visible = True
            while (event := self.messages.get()) is not None:
                try:
                    self.refresh()
                    self._handle(*event)
                except Exception:
                    log.exception("Tray operation failed")
        finally:
            icon.stop()

    def run(self):
        try:
            self.icon.run(setup=self._setup)
        finally:
            self.disconnect_signals()
            self.messages.put(None)
            for image in self.icons.values():
                image.close()
        return self.force
