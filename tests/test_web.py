"""Run with unittest discovery from src. Never read or write live app settings."""
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from aiohttp import ClientSession

import config
from task_manager import task_manager
from logger import publish_log
from auto_clip import auto_clip
from rsg.rsg_pb import Record
from web.server import Server

pb = auto_clip.rsg_pb


class DashboardTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        (folder / "config.json").write_text('{"port":4456}', encoding="utf8")
        settings = config.Config.from_config_dir(folder)
        for obj, key, value in [
            (config, "config_dir", folder),
            (config.config, "__dict__", settings.__dict__.copy()),
            (pb, "pb_file_path", folder / "pb.json"),
            (pb, "pb_info", {name: Record() for name in pb.pb_info}),
        ]:
            mock = patch.object(obj, key, value)
            mock.start()
            self.addCleanup(mock.stop)
        self.server = Server()
        self.server.start()
        self.addCleanup(self.server.stop)
        self.client = ClientSession(base_url=self.server.origin)
        self.addAsyncCleanup(self.client.close)

    async def test_routes_and_write_middleware(self):
        for method, path, status in [
            ("GET", "/api/missing", 404),
            ("PUT", "/api/config", 405),
            ("GET", "/api/start", 405),
            ("HEAD", "/api/events", 405),
            ("GET", "/stopped.ico", 404),
            ("GET", "/app.js", 200),
        ]:
            async with self.client.request(method, path) as res:
                self.assertEqual(res.status, status, path)
        for body in ("[]", "{"):
            async with self.client.patch("/api/config", data=body, headers={"Content-Type": "application/json"}) as res:
                self.assertEqual(res.status, 400)
        with patch.object(auto_clip, "closing", True):
            async with self.client.post("/api/start", json={}) as res:
                self.assertEqual(res.status, 503)

    async def test_direct_access(self):
        with patch("web.server.webbrowser.open") as opened:
            self.server.open()
            opened.assert_called_once_with(self.server.origin + "/")
        async with self.client.get("/api/config") as res:
            self.assertEqual(res.status, 200)

    async def test_validation_and_origin(self):
        async with self.client.get("/api/config", headers={"Origin": "https://example.org"}) as res:
            self.assertEqual(res.status, 403)
        for body in ({"port": 65536}, {"host": "invalid/path"}, {"unknown": True},
                     {"player": {"uuid": "edited"}}, {"base_dir": "C:\\"},
                     {"clip_setting": {"rsg": {"rsg.credits": -1}}}):
            async with self.client.patch("/api/config", json=body) as res:
                self.assertEqual(res.status, 400)
        async with self.client.patch("/api/config", json={"password": "test-value"}) as res:
            self.assertEqual(res.status, 200)
        async with self.client.get("/api/config") as res:
            data = await res.json()
            self.assertNotIn("password", data)
            self.assertTrue(data["password_set"])
            self.assertEqual(data["port"], 4456)
            self.assertFalse(data["open_web_on_start"])

    async def read_event(self, response, name):
        async with asyncio.timeout(4):
            while True:
                line = await response.content.readline()
                self.assertTrue(line)
                if line == f"event: {name}\n".encode():
                    return json.loads((await response.content.readline())[6:])

    async def test_snapshot_and_broadcast(self):
        for i in range(1100):
            publish_log({"message": str(i)})
        async with self.client.get("/api/events") as a, self.client.get("/api/events") as b:
            for client in (a, b):
                data = await self.read_event(client, "init")
                self.assertEqual(len(data["logs"]), 1000)
                self.assertEqual(data["logs"][0]["message"], "100")
            for port in (4457, 4458):
                async with self.client.patch("/api/config", json={"port": port}) as res:
                    self.assertEqual(res.status, 200)
                for client in (a, b):
                    self.assertEqual((await self.read_event(client, "config.updated"))["port"], port)

    async def test_pb_and_reset(self):
        key = "rsg.first_portal"
        for invalid in ({"date": "2024-02-29"}, {"time": -1}, {"time": True},
                        {"time": "1709164800"}, {"time": 1709164800000}, {"bvid": ""}, {"id": 1}):
            async with self.client.patch("/api/pb", json={"key": key, **invalid}) as res:
                self.assertEqual(res.status, 400)
        data = {"key": key, "time": 1709164800, "igt": 12000, "bvid": "BV1234567890"}
        async with self.client.patch("/api/pb", json=data) as res:
            self.assertEqual(res.status, 200)
        self.assertEqual(pb.pb_info[key].bvid, data["bvid"])
        async with self.client.patch("/api/pb", json={"key": key, "bvid": None}) as res:
            self.assertEqual(res.status, 200)
        self.assertIsNone(pb.pb_info[key].bvid)
        self.assertEqual(pb.pb_info[key].time, data["time"])
        self.assertEqual(pb.pb_info[key].igt, 12000)
        async with self.client.get("/api/pb") as res:
            self.assertEqual((await res.json())[key], pb.pb_info[key].model_dump())
        async with self.client.post("/api/pb/reset", json={}) as res:
            self.assertEqual(res.status, 200)
        self.assertEqual(pb.pb_info[key].igt, 0)
        async with self.client.get("/api/pb") as res:
            self.assertEqual((await res.json())[key], Record().model_dump())


    async def test_duplicate_start_and_stop(self):
        import threading
        from unittest.mock import Mock

        started = threading.Event()
        release = threading.Event()
        scheduler = Mock(state=0)

        def start():
            started.set()
            release.wait(3)
            scheduler.state = 1

        def stop():
            scheduler.state = 0

        with (
            patch.object(auto_clip, "background_scheduler", scheduler),
            patch.object(auto_clip, "_start", side_effect=start) as start_mock,
            patch.object(auto_clip, "_stop", side_effect=stop) as stop_mock,
            patch.object(auto_clip, "phase", "stopped"),
        ):
            async with self.client.post("/api/start", json={}) as res:
                self.assertEqual(res.status, 200)
            self.assertTrue(await asyncio.to_thread(started.wait, 1))
            # The tray uses the same entry point while the Web request is starting.
            auto_clip.start()
            async with self.client.post("/api/login", json={}) as res:
                self.assertEqual(res.status, 409)
            async with self.client.patch("/api/config", json={"port": 5555}) as res:
                self.assertEqual(res.status, 409)
            async with self.client.post("/api/start", json={}) as res:
                self.assertEqual(res.status, 200)
            release.set()
            await asyncio.wait_for(asyncio.to_thread(task_manager.wait_for_all_tasks), 3)
            self.assertEqual(auto_clip.phase, "running")
            start_mock.assert_called_once()
            async with self.client.post("/api/stop", json={}) as res:
                self.assertEqual(res.status, 200)
            async with asyncio.timeout(3):
                while auto_clip.phase != "stopped":
                    await asyncio.sleep(0.01)
            stop_mock.assert_called_once()

    async def test_folder_change_preserves_history_on_failure(self):
        from bilibili_uploader import BiliUploader
        from bili_login import Login

        old = config.config_dir
        config.config.base_dir = old
        new = old / "new"
        new.mkdir()
        entry = dict(id=1, type="RSG", aid="123", bvid="BV1234567890", title="old", upload_time="today")
        (old / "up_history.json").write_text(json.dumps([entry]))
        history = new / "up_history.json"
        history.write_text("{")
        uploader = BiliUploader(old)
        auth = Login()
        auth.finish("success")
        with (
            patch("desktop.dialogs.choose_folder", return_value=str(new)),
            patch("web.api.bili_uploader", uploader),
            patch("web.api.login", auth),
        ):
            async with self.client.post("/api/folder/select", json={}) as res:
                self.assertEqual(res.status, 400)
            self.assertEqual(config.config.base_dir, old)
            self.assertEqual(uploader.history(), [entry])
            history.write_text(json.dumps([{**entry, "title": "new"}]))
            with patch.object(config.Config, "save", side_effect=OSError("disk full")):
                async with self.client.post("/api/folder/select", json={}) as res:
                    self.assertEqual(res.status, 409)
            self.assertEqual(config.config.base_dir, old)
            self.assertEqual(uploader.history(), [entry])
            self.assertEqual(auth.status()["phase"], "success")
            async with self.client.post("/api/folder/select", json={}) as res:
                self.assertEqual(res.status, 200)
            self.assertEqual(config.Config.from_config_dir(old).base_dir, new)
            self.assertEqual(auth.status()["phase"], "idle")
            async with self.client.get("/api/uploads") as res:
                self.assertEqual(await res.json(), [{**entry, "title": "new"}])

    async def test_web_login_qr_and_cancellation(self):
        import threading
        from unittest.mock import Mock
        from bili_login import Login

        auth = Login()
        ready = threading.Event()
        fake = Mock()

        def scan(path, show, cancelled):
            show(b"png-fixture")
            ready.set()
            for _ in range(200):
                if cancelled():
                    raise RuntimeError("cancelled")
                threading.Event().wait(0.01)
            raise TimeoutError()

        fake.login.side_effect = scan
        config.config.base_dir = config.config_dir
        with (
            patch("web.api.login", auth),
            patch("auto_clip.login", auth),
            patch("bili_login.load_extension", return_value=fake),
        ):
            try:
                async with self.client.post("/api/login", json={}) as res:
                    self.assertEqual(res.status, 200)
                self.assertTrue(await asyncio.to_thread(ready.wait, 1))
                url = "/api/login/qr?generation=1"
                async with self.client.get(url) as res:
                    self.assertEqual(res.headers["Cache-Control"], "no-store")
                    self.assertEqual(await res.read(), b"png-fixture")
                async with self.client.post("/api/login", json={}) as res:
                    self.assertEqual(res.status, 409)
                async with self.client.post("/api/login/cancel",json={"generation":0}):
                    self.assertEqual(auth.status()["phase"],"waiting")
                async with self.client.post("/api/login/cancel",json={"generation":1}):
                    await asyncio.wait_for(asyncio.to_thread(task_manager.wait_for_all_tasks), 3)
                self.assertEqual(auth.status()["phase"],"cancelled")
                async with self.client.get(url) as res:
                    self.assertEqual(res.status,404)
                self.assertFalse((config.config_dir / "qrcode.png").exists())
            finally:
                auth.cancel(shutdown=True)
