"""Regression tests for synchronous Blinker dispatch and worker lifecycle."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import TestCase
from unittest.mock import Mock, patch

import logger
from web.api import dashboard_status
import signals
from task_manager import task_manager


class SignalTests(TestCase):
    def test_log_handoff_during_concurrent_writes(self):
        barrier = Barrier(5)
        received = []
        logger.publish_log({"message": "anchor"})

        def write():
            barrier.wait(timeout=5)
            for _ in range(100):
                logger.publish_log({"message": "worker"})

        with ThreadPoolExecutor(4) as pool:
            jobs = [pool.submit(write) for _ in range(4)]
            barrier.wait(timeout=5)
            snapshot, disconnect = logger.subscribe_dashboard(
                lambda name, entry: received.append(entry) if name == "log" else None
            )
            self.addCleanup(disconnect)
            for job in jobs:
                job.result(timeout=5)

        records = snapshot + received
        anchor = next(i for i, r in enumerate(records) if r["message"] == "anchor")
        ids = [r["id"] for r in records[anchor:]]
        self.assertEqual(ids, list(range(ids[0], ids[0] + 401)))
        disconnect()
        before = len(received)
        logger.publish_log({"message": "after"})
        self.assertEqual(len(received), before)

    def test_ui_failure_and_cleanup(self):
        bad = Mock(side_effect=RuntimeError("disconnected"))
        good = Mock()
        release_bad = signals.connect_ui(bad)
        release_good = signals.connect_ui(good)
        self.addCleanup(release_bad)
        self.addCleanup(release_good)
        logger.publish_log({"message": "skip tray"})
        good.assert_not_called()
        with patch("signals.traceback.print_exc"):
            signals.login_ready.send()
        good.assert_called_once_with("login.ready", None)
        release_bad()
        signals.login_updated.send()
        bad.assert_called_once()
        good.assert_called_with("login.updated", None)

    def test_worker_counts(self):
        with patch.object(task_manager, "_counts", {"clip": 0, "upload": 0}):
            def publish(i):
                signals.clip_completed.send(data=str(i))
                signals.upload_completed.send(data=str(i))

            with ThreadPoolExecutor(4) as pool:
                list(pool.map(publish, range(200)))
            self.assertEqual(dashboard_status()["counts"], {"clip": 200, "upload": 200})

    def test_failed_task_is_removed(self):
        with self.assertRaises(ValueError):
            with task_manager.track_task("upload"):
                self.assertIn("upload", dashboard_status()["tasks"])
                raise ValueError
        self.assertNotIn("upload", dashboard_status()["tasks"])
