import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from auto_clip import AutoClip, config


class RankedJobTests(unittest.TestCase):
    @patch("auto_clip.time.time", return_value=1007)
    @patch("auto_clip.time.sleep")
    def test_wait_only_for_missing_tail(self, sleep, now):
        AutoClip._wait_for_tail(1000, 15)
        AutoClip._wait_for_tail(980, 15)
        AutoClip._wait_for_tail(1000, 0)
        sleep.assert_called_once_with(8)

    def test_death_clip_without_full_match_clip(self):
        job = AutoClip.__new__(AutoClip)
        match_data = SimpleNamespace(id_=123, timelines=[])
        replay_path = Path("replay.mkv")
        job.ranked_service = Mock()
        job.ranked_service.get_latest_match.return_value = None
        job.ranked_service.get_latest_death_match.return_value = match_data
        job.obs_controller = Mock()
        job.obs_controller.save_replay.return_value = replay_path
        job.ranked_any = Mock()

        with patch.object(config, "clean_raw_file", False), patch("auto_clip.clip_deaths") as death_clip:
            job._ranked_job()

        job.obs_controller.save_replay.assert_called_once_with()
        death_clip.assert_called_once_with(match_data=match_data, video_path=replay_path)
        job.ranked_any.assert_not_called()


class ServiceTests(unittest.TestCase):
    def setUp(self):
        from threading import RLock
        self.clip = AutoClip.__new__(AutoClip)
        self.clip.lock = RLock()
        self.clip.closing = False
        self.clip.phase = "stopped"
        self.clip.service_thread = None
        self.clip.background_scheduler = Mock(state=0, running=False)
        self.clip.obs_controller = Mock()

    def test_disconnect(self):
        self.clip.background_scheduler.state = 1
        self.clip.phase = "running"
        with patch("signals.obs_disconnected.send") as send:
            self.clip.on_obs_disconnect(None)
            send.assert_called_once()
        self.clip.background_scheduler.pause.assert_called_once()
        self.assertEqual(self.clip.phase, "error")

    def test_failed_start(self):
        self.clip._start = Mock(side_effect=RuntimeError("test"))
        with patch("signals.service_error.send") as send, patch("auto_clip.logger.exception"):
            self.clip.start()
            self.clip.service_thread.join(3)
            send.assert_called_once_with(data="test")
        self.assertEqual(self.clip.phase, "error")
        self.clip.obs_controller.stop.assert_called_once()

    def test_shutdown(self):
        from main import shutdown
        self.clip.background_scheduler.state = 1
        self.clip.background_scheduler.running = True
        with patch("bili_login.login", worker=None) as auth, patch(
            "signals.app_stopping.send"
        ), patch("task_manager.task_manager") as tasks:
            shutdown(self.clip)
            auth.cancel.assert_called_once_with(shutdown=True)
            self.clip.background_scheduler.shutdown.assert_called_once_with(wait=True)
            self.clip.obs_controller.stop.assert_called_once()
            self.assertTrue(self.clip.closing)
            self.clip.stop()
            self.assertIsNone(self.clip.service_thread)
            shutdown(self.clip, force=True)
            tasks.terminate_child_processes.assert_called_once()
