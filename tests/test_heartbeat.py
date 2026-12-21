# Copyright (c) 2026 Jhunu Fernandes. All rights reserved.
"""Tests for the generic, fixed-grid heartbeat scheduler."""

import threading
import time
import typing
import unittest
from unittest import mock

import cronos

if typing.TYPE_CHECKING:
    import collections.abc

MIN_CYCLES = 2
GRID_CYCLES = 3


class HeartbeatTests(unittest.TestCase):
    """Tests for :class:`cronos.Heartbeat`."""

    def setUp(self) -> None:
        """Create a generic job without folders or pipeline objects."""
        self.calls = 0

        def job() -> None:
            self.calls += 1

        self.job = job

    def make_heartbeat(
        self,
        interval_seconds: float = 300.0,
        *,
        job: collections.abc.Callable[[], None] | None = None,
        name: str = "test-heartbeat",
    ) -> cronos.Heartbeat:
        """Build a heartbeat with the test job and supplied schedule."""
        return cronos.Heartbeat(
            job or self.job,
            name=name,
            interval_seconds=interval_seconds,
        )

    def test_init_rejects_non_positive_interval(self) -> None:
        """A non-positive interval is refused."""
        with self.assertRaises(ValueError):
            self.make_heartbeat(interval_seconds=0.0)

    def test_run_once_calls_generic_job_and_updates_status(self) -> None:
        """A manual cycle runs the job and updates its complete status."""
        hb = self.make_heartbeat()
        run_result = hb.run_once()
        self.assertEqual(self.calls, 1)
        self.assertIsNone(run_result)
        status = hb.status
        self.assertEqual(
            set(status),
            {"name", "running", "last_run_at", "last_duration_seconds", "runs", "last_error"},
        )
        self.assertEqual(status["name"], "test-heartbeat")
        self.assertFalse(status["running"])
        self.assertEqual(status["runs"], 1)
        self.assertIsNone(status["last_error"])
        self.assertIsNotNone(status["last_run_at"])
        self.assertIsInstance(status["last_duration_seconds"], float)

    def test_job_exception_is_stored_and_next_cycle_survives(self) -> None:
        """A job exception populates last_error and does not escape."""
        job = mock.Mock(side_effect=[FileNotFoundError("gone"), None])
        hb = self.make_heartbeat(job=job, name="nightly")
        with self.assertLogs("cronos.heartbeat", level="ERROR") as logs:
            failed_result = hb.run_once()
        self.assertIsNone(failed_result)
        self.assertEqual(hb.status["last_error"], "gone")
        self.assertIn("FileNotFoundError: gone", logs.output[0])

        successful_result = hb.run_once()
        self.assertIsNone(successful_result)
        self.assertEqual(hb.status["runs"], 2)
        self.assertIsNone(hb.status["last_error"])

    def test_status_is_a_safe_snapshot(self) -> None:
        """Mutating returned status dictionaries never mutates heartbeat state."""
        hb = self.make_heartbeat()
        hb.run_once()
        snapshot = hb.status
        snapshot["runs"] = 99
        snapshot["last_error"] = "injected"

        fresh = hb.status
        self.assertEqual(fresh["runs"], 1)
        self.assertIsNone(fresh["last_error"])

    def test_start_is_immediate_idempotent_and_uses_named_daemon_thread(self) -> None:
        """The first cycle is immediate and repeated starts create one named daemon."""
        started = threading.Event()

        def job() -> None:
            started.set()

        hb = self.make_heartbeat(interval_seconds=3600.0, job=job, name="nightly")
        try:
            with mock.patch("cronos.heartbeat.threading.Thread", wraps=threading.Thread) as factory:
                hb.start()
                hb.start()
                self.assertTrue(started.wait(timeout=2.0))
                self.assertEqual(factory.call_count, 1)
                self.assertEqual(factory.call_args.kwargs["name"], "nightly")
                self.assertTrue(factory.call_args.kwargs["daemon"])
            self.assertTrue(hb.running)
        finally:
            hb.stop(timeout=5.0)
        self.assertFalse(hb.running)

    def test_start_repeats_and_stop_joins(self) -> None:
        """The loop repeats on schedule and stop() terminates cleanly."""
        hb = self.make_heartbeat(interval_seconds=0.05)
        hb.start()
        try:
            deadline = time.monotonic() + 5.0
            while typing.cast("int", hb.status["runs"]) < MIN_CYCLES and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertGreaterEqual(typing.cast("int", hb.status["runs"]), MIN_CYCLES)
        finally:
            hb.stop(timeout=5.0)
        self.assertFalse(hb.running)
        self.assertGreaterEqual(self.calls, MIN_CYCLES)

    def test_stop_before_start_is_safe(self) -> None:
        """Stopping without a running thread does not raise."""
        hb = self.make_heartbeat()
        hb.stop()
        self.assertFalse(hb.running)

    def test_slow_cycle_does_not_drift_schedule(self) -> None:
        """A slow cycle shortens the pause instead of postponing the grid."""
        interval = 0.2
        hb = self.make_heartbeat(interval_seconds=interval)
        original_run_once = hb.run_once
        cycle_started_at: list[float] = []

        def timed_run_once() -> None:
            cycle_started_at.append(time.monotonic())
            original_run_once()
            time.sleep(0.1)

        with mock.patch.object(hb, "run_once", timed_run_once):
            started = time.monotonic()
            hb.start()
            try:
                deadline = started + 5.0
                while len(cycle_started_at) < GRID_CYCLES and time.monotonic() < deadline:
                    time.sleep(0.01)
            finally:
                hb.stop(timeout=5.0)

        self.assertEqual(len(cycle_started_at), GRID_CYCLES)
        self.assertLess(time.monotonic() - started, 3 * interval)


if __name__ == "__main__":
    unittest.main()
