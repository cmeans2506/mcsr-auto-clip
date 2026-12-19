"""Track active jobs and application-owned subprocesses."""
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from threading import Condition

import signals


class TaskManager:
    def __init__(self):
        self._condition = Condition()
        self._counts = {"clip": 0, "upload": 0}
        self._active_tasks: list[str] = []
        self._child_processes: set[subprocess.Popen] = set()

    @property
    def counts(self):
        with self._condition:
            return self._counts.copy()

    def count_clip(self, sender, **kwargs):
        with self._condition:
            self._counts["clip"] += 1

    def count_upload(self, sender, **kwargs):
        with self._condition:
            self._counts["upload"] += 1

    @property
    def active_tasks(self) -> tuple[str, ...]:
        """Return a consistent snapshot, including concurrent jobs of the same name."""
        with self._condition:
            return tuple(self._active_tasks)

    @contextmanager
    def track_task(self, name: str) -> Iterator[None]:
        with self._condition:
            self._active_tasks.append(name)
        try:
            signals.status_updated.send()
            yield
        finally:
            with self._condition:
                self._active_tasks.remove(name)
                if not self._active_tasks:
                    self._condition.notify_all()
            signals.status_updated.send()

    def wait_for_all_tasks(self, timeout: float | None = None) -> bool:
        """Return False if the timeout expires while jobs are still active."""
        with self._condition:
            return self._condition.wait_for(lambda: not self._active_tasks, timeout)

    @contextmanager
    def track_process(self, proc: subprocess.Popen) -> Iterator[subprocess.Popen]:
        with self._condition:
            self._child_processes.add(proc)
        try:
            yield proc
        finally:
            with self._condition:
                self._child_processes.discard(proc)

    def run_process(
        self, args, *, check=False, capture_output=False, timeout=None, **kwargs
    ) -> subprocess.CompletedProcess:
        """Run a tracked subprocess and collect its output."""
        if capture_output:
            if kwargs.get("stdout") is not None or kwargs.get("stderr") is not None:
                raise ValueError("capture_output conflicts with stdout or stderr")
            kwargs.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        with subprocess.Popen(args, **kwargs) as proc, self.track_process(proc):
            try:
                out, err = proc.communicate(timeout=timeout)
            except subprocess.TimeoutExpired as exc:
                proc.kill()
                exc.output, exc.stderr = proc.communicate()
                raise
            result = subprocess.CompletedProcess(proc.args, proc.returncode, out, err)
            if check:
                result.check_returncode()
            return result

    def terminate_child_processes(self) -> None:
        """Stop only the processes registered at the time of forced exit."""
        with self._condition:
            children = tuple(self._child_processes)
        for child in children:
            if child.poll() is None:
                child.kill()


task_manager = TaskManager()

signals.clip_completed.connect(task_manager.count_clip)
signals.upload_completed.connect(task_manager.count_upload)
