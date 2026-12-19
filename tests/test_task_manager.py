import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest import TestCase

from task_manager import TaskManager


class TaskManagerTests(TestCase):
    def setUp(self):
        self.manager = TaskManager()

    def test_same_name_and_snapshot(self):
        with self.manager.track_task("upload"):
            snapshot = self.manager.active_tasks
            with self.manager.track_task("upload"):
                self.assertEqual(self.manager.active_tasks, ("upload", "upload"))
                self.assertEqual(snapshot, ("upload",))
                self.assertTrue(TaskManager().wait_for_all_tasks(timeout=0))
            self.assertFalse(self.manager.wait_for_all_tasks(timeout=0))
        self.assertTrue(self.manager.wait_for_all_tasks(timeout=0))

    def test_wait_for_failed_worker(self):
        started = Event()
        release = Event()

        def worker():
            with self.manager.track_task("clip"):
                started.set()
                release.wait(3)
                raise ValueError("failed")

        with ThreadPoolExecutor(2) as pool:
            job = pool.submit(worker)
            self.assertTrue(started.wait(2))
            waiter = pool.submit(self.manager.wait_for_all_tasks, 2)
            self.assertFalse(self.manager.wait_for_all_tasks(timeout=0.01))
            release.set()
            self.assertTrue(waiter.result(3))
            with self.assertRaises(ValueError):
                job.result()
        self.assertEqual(self.manager.active_tasks, ())

    def test_process_output_and_exit_code(self):
        result = self.manager.run_process(
            [sys.executable, "-c", "print(42)"], capture_output=True, text=True, check=True
        )
        self.assertEqual(result.stdout.strip(), "42")
        with self.assertRaises(subprocess.CalledProcessError) as error:
            self.manager.run_process([sys.executable, "-c", "exit(3)"], check=True)
        self.assertEqual(error.exception.returncode, 3)

    def test_process_timeout(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            self.manager.run_process(
                [sys.executable, "-c", "import time; time.sleep(5)"],
                capture_output=True, timeout=0.1,
            )

    def test_force_exit_only_stops_registered_process(self):
        with subprocess.Popen([sys.executable, "-c", "import time; time.sleep(5)"]) as proc:
            try:
                with self.manager.track_process(proc) as tracked:
                    self.assertIs(tracked, proc)
                    TaskManager().terminate_child_processes()
                    self.assertIsNone(proc.poll())
                    self.manager.terminate_child_processes()
                    self.assertNotEqual(proc.wait(timeout=2), 0)
            finally:
                proc.kill()
