"""Render a cover with an isolated local Chromium session."""
import base64
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic, sleep

import websocket

if __name__ == "__main__" and not __package__:
    # 直接运行本文件时，让 Python 能找到 src 下的 task_manager。
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from task_manager import task_manager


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
            with task_manager.track_process(process):
                return _capture_page(process, profile, html)
        finally:
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def _capture_page(process, profile, html):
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


if __name__ == "__main__":
    # 在 _capture_page 的第一行打断点，查看 profile 和 process.pid。
    html = """
    <!doctype html>
    <meta charset="utf-8">
    <style>
        body {
            margin: 0;
            height: 100vh;
            display: grid;
            place-content: center;
            text-align: center;
            background: linear-gradient(135deg, #102039, #09655e);
            color: white;
            font: bold 180px 'Segoe UI', sans-serif;
        }
        small { color: #88f5cf; font-size: 48px; letter-spacing: 10px; }
    </style>
    <body>
        <small>MCSR RANKED</small>
        <div>09:51</div>
    </body>
    """
    output = Path(__file__).resolve().parents[1] / "build" / "demo-cover.jpg"
    output.parent.mkdir(parents=True, exist_ok=True)
    render_cover(html, output)
    print(f"截图已保存到 {output}")
