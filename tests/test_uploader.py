"""Offline uploader checks with isolated files and no real account."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch, Mock

import bilibili_uploader as app
import bili_login


class UploadTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        settings = SimpleNamespace(base_dir=self.root, use_cover=True)
        mock = patch.object(app, "config", settings)
        mock.start()
        self.addCleanup(mock.stop)
        self.enterContext(patch.object(bili_login, "config", settings))
        self.auth = bili_login.Login()
        self.service = app.BiliUploader(self.root)
        self.info = app.UploadInfo(
            7,
            "RSG",
            self.root / "图.jpg",
            "标题",
            "简介",
            ["a", "b"],
            self.root / "视频.mp4",
        )

    def test_upload(self):
        ext = Mock()
        ext.upload.return_value = ("123", "BV1234567890")
        with (
            patch.object(app, "load_extension", return_value=ext),
            patch.object(app.signals.upload_completed, "send") as emit,
        ):
            self.assertEqual(self.service._upload_task(self.info), "BV1234567890")
            ext.upload.assert_called_once_with(
                cookies=self.root / "cookies.json",
                video=self.info.video_path,
                title="标题",
                desc="简介",
                tag="a,b",
                cover=self.info.cover_path,
            )
            emit.assert_called_once_with(data="标题 | BV1234567890")
        self.assertEqual(app.BiliUploader(self.root).history()[0]["aid"], "123")

    def test_failure(self):
        ext = Mock()
        ext.upload.side_effect = RuntimeError("rejected")
        app.config.use_cover = False
        with (
            patch.object(app, "load_extension", return_value=ext),
            patch.object(app.signals.upload_completed, "send") as emit,
        ):
            with self.assertRaises(app.BiliupUploadError):
                self.service._upload_task(self.info)
            self.assertIsNone(ext.upload.call_args.kwargs["cover"])
            emit.assert_not_called()
        self.assertFalse((self.root / "up_history.json").exists())

    def test_login(self):
        ext = Mock()

        def login(path, display, cancelled):
            display(b"image")
            path.write_text("{}")

        ext.login.side_effect = login
        with (
            patch.object(bili_login, "load_extension", return_value=ext),
            patch.object(self.auth, "show", wraps=self.auth.show) as show,
        ):
            self.auth.check()
            self.auth.check()
            show.assert_called_once_with(b"image")
            ext.login.assert_called_once()
        self.assertFalse((self.root / "qrcode.png").exists())

    def test_login_error(self):
        ext = Mock()
        ext.login.side_effect = RuntimeError("timeout")
        with patch.object(bili_login, "load_extension", return_value=ext):
            with self.assertRaises(bili_login.BiliupLogInError):
                self.auth.check()
        self.assertFalse((self.root / "cookies.json").exists())

    def test_invalid_session_requires_scan_but_preserves_file_on_cancel(self):
        class LoginInvalid(RuntimeError):
            pass

        ext = Mock()
        ext.LoginInvalid = LoginInvalid
        ext.needs_refresh.side_effect = LoginInvalid("61000")
        ext.login.side_effect = RuntimeError("cancelled")
        cookies = self.root / "cookies.json"
        cookies.write_text("old")
        with patch.object(bili_login, "load_extension", return_value=ext):
            with self.assertRaises(bili_login.BiliupLogInError):
                self.auth.check()
        ext.login.assert_called_once()
        self.assertEqual(cookies.read_text(), "old")

    def test_network_failure_does_not_prompt_or_overwrite(self):
        ext = Mock()
        ext.LoginInvalid = type("LoginInvalid", (RuntimeError,), {})
        ext.needs_refresh.side_effect = TimeoutError("timeout")
        cookies = self.root / "cookies.json"
        cookies.write_text("old")
        with patch.object(bili_login, "load_extension", return_value=ext):
            with self.assertRaises(bili_login.BiliupLogInError):
                self.auth.check()
        ext.login.assert_not_called()
        self.assertEqual(cookies.read_text(), "old")

    def test_valid_or_renewable_credentials_skip_login(self):
        ext = Mock()
        ext.needs_refresh.side_effect = [False, True]
        cookies = self.root / "cookies.json"
        cookies.write_text("old")
        with patch.object(bili_login, "load_extension", return_value=ext):
            self.auth.check()
            self.auth.check()
        ext.login.assert_not_called()
        self.assertEqual(ext.needs_refresh.call_count, 2)
