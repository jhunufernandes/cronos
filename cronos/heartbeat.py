# Copyright (c) 2026 Jhunu Fernandes. All rights reserved.
"""Heartbeat: repeats a zero-argument job on a fixed schedule."""

import collections.abc  # noqa: TC003 -- annotations are resolved by inspect.signature
import datetime
import logging
import threading
import time

_LOGGER = logging.getLogger(__name__)


class Heartbeat:
    """Run a zero-argument job immediately and then on a fixed interval.

    The loop lives in a daemon thread. A failing cycle never kills the loop:
    its error is recorded in the thread-safe :attr:`status` snapshot, and the
    next cycle starts on schedule.
    """

    def __init__(
        self,
        job: collections.abc.Callable[[], None],
        *,
        name: str = "heartbeat",
        interval_seconds: float = 300.0,
    ) -> None:
        """Store the job and schedule; :meth:`start` runs the loop.

        Args:
            job: Zero-argument callable returning ``None``.
            name: Identifier used in status and the thread name.
            interval_seconds: Pause between the *start* of consecutive cycles;
                a slow cycle shortens the pause instead of delaying the grid.

        Raises:
            ValueError: When *interval_seconds* is not positive.
        """
        if interval_seconds <= 0:
            message = f"interval_seconds must be positive, got {interval_seconds}"
            raise ValueError(message)
        self._job = job
        self._name = name
        self._interval_seconds = float(interval_seconds)
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._last_run_at: str | None = None
        self._last_duration_seconds: float | None = None
        self._runs = 0
        self._last_error: str | None = None

    @property
    def running(self) -> bool:
        """Whether the background loop thread is alive."""
        with self._lock:
            thread = self._thread
        return thread is not None and thread.is_alive()

    @property
    def status(self) -> dict[str, object]:
        """Return a safe, consistent snapshot of the current cycle status."""
        with self._lock:
            thread = self._thread
            return {
                "name": self._name,
                "running": thread is not None and thread.is_alive(),
                "last_run_at": self._last_run_at,
                "last_duration_seconds": self._last_duration_seconds,
                "runs": self._runs,
                "last_error": self._last_error,
            }

    def run_once(self) -> None:
        """Perform one job cycle, catching and recording job exceptions."""
        started = time.monotonic()
        last_error: str | None = None
        try:
            self._job()
        except Exception as exception:
            _LOGGER.exception("Heartbeat cycle failed")
            last_error = str(exception)

        duration = round(time.monotonic() - started, 3)
        last_run_at = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
        with self._lock:
            self._last_error = last_error
            self._runs += 1
            self._last_duration_seconds = duration
            self._last_run_at = last_run_at

    def start(self) -> None:
        """Start the background loop (no-op when already running)."""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(target=self._loop, name=self._name, daemon=True)
            self._thread.start()

    def stop(self, *, timeout: float | None = None) -> None:
        """Signal the loop to stop and wait for the thread to finish.

        A cycle already in progress finishes before the thread exits.

        Args:
            timeout: Maximum seconds to wait for the current cycle;
                ``None`` waits indefinitely.
        """
        self._stop_event.set()
        with self._lock:
            thread = self._thread
        if thread is not None:
            thread.join(timeout)

    def _loop(self) -> None:
        """Repeat :meth:`run_once` on a fixed grid until stopped."""
        while not self._stop_event.is_set():
            started = time.monotonic()
            self.run_once()
            remaining = self._interval_seconds - (time.monotonic() - started)
            self._stop_event.wait(max(remaining, 0.0))
