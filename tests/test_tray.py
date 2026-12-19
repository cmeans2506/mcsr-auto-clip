from unittest import TestCase
from unittest.mock import Mock, patch

from desktop import tray


class TrayTests(TestCase):
    def setUp(self):
        self.clip = self.enterContext(patch.object(tray, "auto_clip"))
        self.clip.phase = "stopped"
        self.clip.is_running = False
        self.config = self.enterContext(patch.object(tray, "config"))
        self.config.notification_enabled = True
        self.config.notify_upload_failed = True
        self.enterContext(patch.object(tray.Image, "open"))
        self.enterContext(patch.object(tray, "Icon"))
        self.tray = tray.Tray(Mock())
        self.addCleanup(self.tray.disconnect_signals)

    def test_menu(self):
        items = self.tray._menu().items
        self.assertTrue(items[1].default)
        start, stop = items[3:5]
        self.assertTrue(start.enabled)
        self.assertFalse(stop.enabled)
        start(self.tray.icon)
        self.clip.start.assert_called_once_with()
        self.clip.phase = "running"
        self.clip.is_running = True
        self.assertFalse(start.enabled)
        self.assertTrue(stop.enabled)
        self.clip.phase = "stopping"
        self.assertFalse(stop.enabled)

    def test_notification_settings_and_rate_limit(self):
        notify = self.tray.icon.notify
        self.config.notify_upload_failed = False
        self.tray._handle("upload.failed", "disabled")
        notify.assert_not_called()
        self.config.notify_upload_failed = True
        self.tray._handle("upload.failed", "test")
        self.tray._handle("upload.failed", "duplicate")
        notify.assert_called_once()
        self.assertIn("test", notify.call_args.args[0])

    def test_wait_and_exit(self):
        self.clip.phase = "starting"
        with patch.object(tray, "confirm_exit", return_value=True):
            self.tray.exit()
        self.assertFalse(self.tray.force)
        self.assertIsNone(self.tray.messages.get_nowait())

    def test_cancel_then_force_exit(self):
        self.clip.phase = "starting"
        with patch.object(tray, "confirm_exit", side_effect=[None, False]):
            self.tray.exit()
            self.assertTrue(self.tray.messages.empty())
            self.tray.exit()
        self.assertTrue(self.tray.force)
        with patch.object(self.tray, "open") as open_page:
            self.tray._setup(self.tray.icon)
            open_page.assert_not_called()
        self.tray.icon.stop.assert_called_once()
