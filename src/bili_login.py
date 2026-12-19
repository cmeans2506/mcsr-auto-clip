"""One in-memory Bilibili QR challenge shared by dashboard pages."""
import threading

import signals
from bilibili_uploader import load_extension
from config import config
from my_exceptions import BiliupLogInError
from logger import setup_logger
from task_manager import task_manager

log = setup_logger(__name__)


class Login:
    def __init__(self):
        self.lock = threading.Lock()
        self.cancelled = threading.Event()
        self.phase = "idle"
        self.generation = 0
        self.image = None
        self.closed = False
        self.worker = None

    @property
    def is_busy(self):
        with self.lock:
            return self.phase in ("requesting", "waiting", "cancelling")

    def start(self):
        def worker():
            with task_manager.track_task("login"):
                try:
                    self.scan()
                except Exception:
                    if not self.cancelled.is_set():
                        log.warning("Bilibili web login failed")

        self.begin()
        self.worker = threading.Thread(target=worker, name="bili-login", daemon=True)
        try:
            self.worker.start()
        except Exception:
            self.worker = None
            self.finish("failed")
            raise

    def status(self):
        with self.lock:
            return dict(phase=self.phase, generation=self.generation)

    def begin(self):
        with self.lock:
            if self.closed or self.phase in ("requesting", "waiting", "cancelling"):
                raise RuntimeError("Login unavailable")
            self.cancelled.clear()
            self.generation += 1
            self.phase = "requesting"
        signals.login_updated.send()

    def show(self, image):
        with self.lock:
            if self.cancelled.is_set():
                return
            self.image = bytes(image)
            self.phase = "waiting"
        signals.login_ready.send()

    def read(self, generation):
        with self.lock:
            if self.phase == "waiting" and str(self.generation) == generation:
                return self.image

    def cancel(self, generation=None, *, shutdown=False):
        with self.lock:
            if shutdown:
                self.closed = True
            elif generation != self.generation:
                return
            if self.phase not in ("requesting", "waiting"):
                return
            self.phase = "cancelling"
            self.cancelled.set()
            self.image = None
        signals.login_updated.send()

    def finish(self, phase):
        with self.lock:
            self.image = None
            self.phase = phase
        signals.login_updated.send()

    def check(self):
        extension = load_extension()
        cookies = config.base_dir / "cookies.json"
        if cookies.exists():
            try:
                if extension.needs_refresh(cookies):
                    log.info("Bilibili requested token renewal on the next upload.")
                return
            except extension.LoginInvalid:
                log.warning("Bilibili rejected the saved login (61000). Please scan again.")
            except Exception as exc:
                raise BiliupLogInError(str(exc)) from exc

        self.begin()
        self.scan()

    def scan(self):
        cookies = config.base_dir / "cookies.json"
        try:
            extension = load_extension()
            cookies.parent.mkdir(parents=True, exist_ok=True)
            extension.login(cookies, self.show, self.cancelled.is_set)
        except Exception as exc:
            if self.cancelled.is_set():
                self.finish("cancelled")
            else:
                self.finish("expired" if isinstance(exc, TimeoutError) else "failed")
            raise BiliupLogInError(str(exc)) from exc
        self.finish("success")


login = Login()
