import queue
import re
import subprocess
import sys
import threading
from datetime import datetime

PROGRESS_RE = re.compile(r"Generating page (\d+)/(\d+)")
ACTIVE_STATUSES = ("queued", "running")


class JobBusy(Exception):
    """Raised when a second job is submitted while one is active."""


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class JobManager:
    """Single-worker job queue: one subprocess at a time, live log and progress."""

    def __init__(self, run_cmd=None, cwd: str | None = None, log_limit: int = 200):
        self._run_cmd = run_cmd or self._run_subprocess
        self._cwd = cwd
        self._log_limit = log_limit
        self._lock = threading.Lock()
        self._job: dict | None = None
        self._queue: queue.Queue = queue.Queue()
        self._worker = threading.Thread(target=self._work, daemon=True)
        self._worker.start()

    # -- public API ------------------------------------------------------

    def submit(self, kind: str, argv: list[str], label: str) -> dict:
        with self._lock:
            if self._job is not None and self._job["status"] in ACTIVE_STATUSES:
                raise JobBusy()
            job = {
                "kind": kind,
                "label": label,
                "argv": argv,
                "status": "queued",
                "current": 0,
                "total": 0,
                "log": [],
                "started_at": None,
                "finished_at": None,
                "exit_code": None,
            }
            self._job = job
        self._queue.put(job)
        return job

    def snapshot(self) -> dict:
        with self._lock:
            if self._job is None:
                return {"busy": False, "job": None}
            job = dict(self._job)
            job["log"] = list(self._job["log"])
            busy = job["status"] in ACTIVE_STATUSES
        job.pop("argv", None)
        return {"busy": busy, "job": job}

    # -- worker ----------------------------------------------------------

    def _work(self) -> None:
        while True:
            job = self._queue.get()
            with self._lock:
                job["status"] = "running"
                job["started_at"] = _now()

            def on_line(line: str) -> None:
                with self._lock:
                    job["log"].append(line.rstrip())
                    if len(job["log"]) > self._log_limit:
                        del job["log"][: -self._log_limit]
                    match = PROGRESS_RE.search(line)
                    if match:
                        job["current"] = int(match.group(1))
                        job["total"] = int(match.group(2))

            try:
                exit_code = self._run_cmd(job["argv"], on_line)
            except Exception as exc:  # noqa: BLE001 - surfaced to the UI log
                on_line(f"ERROR: {exc}")
                exit_code = 1

            with self._lock:
                job["exit_code"] = exit_code
                job["status"] = "done" if exit_code == 0 else "error"
                job["finished_at"] = _now()

    def _run_subprocess(self, argv: list[str], on_line) -> int:
        proc = subprocess.Popen(
            argv,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
            cwd=self._cwd,
        )
        assert proc.stdout is not None
        for line in proc.stdout:
            on_line(line)
        return proc.wait()
