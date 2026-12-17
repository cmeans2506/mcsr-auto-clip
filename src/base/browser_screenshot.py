"""Render a cover with an isolated local Chromium session."""
import base64
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic, sleep

import websocket


def _browsers():
    for app in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
        for key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            if root := os.environ.get(key):
                path = Path(root) / app
                if path.is_file():
                    yield path
                    break


def _connect(process, profile):
    # Chromium publishes the ephemeral loopback port and browser endpoint here.
    endpoint = profile / "DevToolsActivePort"
    deadline = monotonic() + 12
    while process.poll() is None and monotonic() < deadline:
        try:
            lines = endpoint.read_text(encoding="ascii").splitlines()
            if len(lines) >= 2 and lines[1].startswith("/devtools/browser/"):
                return websocket.create_connection(
                    f"ws://127.0.0.1:{int(lines[0])}{lines[1]}",
                    timeout=5, suppress_origin=True, http_no_proxy=["127.0.0.1"]
                )
        except (FileNotFoundError, PermissionError, ConnectionRefusedError):
            pass
        sleep(0.1)
    raise RuntimeError("Browser exited or timed out during startup")


class _CDP:
    def __init__(self, socket):
        self.socket = socket
        self.sequence = 0
        self.session = None

    def call(self, method, **params):
        self.sequence += 1
        request = {"id": self.sequence, "method": method, "params": params}
        if self.session:
            request["sessionId"] = self.session
        deadline = monotonic() + 30
        self.socket.send(json.dumps(request, ensure_ascii=False))
        while True:
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise TimeoutError(method)
            self.socket.settimeout(remaining)
            reply = json.loads(self.socket.recv())
            if reply.get("id") != self.sequence:  # unsolicited events
                continue
            if "error" in reply:
                raise RuntimeError(f"{method}: {reply['error']['message']}")
            return reply["result"]


_READY = """
(async () => {
    const images = Array.from(document.images);
    const bg = document.querySelector('.background');
    if (bg) {
        const url = getComputedStyle(bg).backgroundImage;
        if (!url.startsWith('url("')) throw Error('Missing background');
        const image = new Image();
        image.src = url.slice(5, -2);
        images.push(image);
    }
    await Promise.all(images.map(image => image.decode()));
    await Promise.all(Array.from(document.fonts, font => font.load()));
    await document.fonts.ready;
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    return true;
})()
"""


def _render(socket, html):
    cdp = _CDP(socket)
    target = cdp.call("Target.createTarget", url="about:blank")["targetId"]
    cdp.session = cdp.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
    cdp.call("Emulation.setDeviceMetricsOverride", width=1920, height=1080,
             deviceScaleFactor=1, mobile=False)
    frame = cdp.call("Page.getFrameTree")["frameTree"]["frame"]["id"]
    cdp.call("Page.setDocumentContent", frameId=frame, html=html)
    ready = cdp.call("Runtime.evaluate", expression=_READY, awaitPromise=True, returnByValue=True)
    if ready.get("result", {}).get("value") is not True:
        raise ValueError("Cover image or font failed to load")
    shot = cdp.call("Page.captureScreenshot", format="jpeg", quality=95)
    return base64.b64decode(shot["data"], validate=True)


def _capture(browser, html):
    with TemporaryDirectory(prefix="mcsr-cover-", ignore_cleanup_errors=True) as profile:
        process = subprocess.Popen([
            str(browser), "--headless=new", "--no-first-run", "--no-default-browser-check",
            "--disable-background-networking", "--remote-debugging-port=0",
            f"--user-data-dir={profile}", "about:blank",
        ], creationflags=subprocess.CREATE_NO_WINDOW, stdout=subprocess.DEVNULL,
           stderr=subprocess.DEVNULL)
        try:
            socket = _connect(process, Path(profile))
            try:
                return _render(socket, html)
            finally:
                try:
                    socket.settimeout(1)
                    socket.send('{"id":0,"method":"Browser.close"}')
                except (OSError, websocket.WebSocketException):
                    pass
                socket.close(timeout=1)
        finally:
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def render_cover(html: str, output: Path) -> None:
    failures = []
    for browser in _browsers():
        try:
            jpeg = _capture(browser, html)
        except (OSError, RuntimeError, websocket.WebSocketException) as exc:
            failures.append(f"{browser.name}: {exc}")
            continue
        output.write_bytes(jpeg)
        return
    raise RuntimeError(" / ".join(failures) or "Chrome or Edge not found")
