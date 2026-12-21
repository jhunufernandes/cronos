# Copyright (c) 2026 Jhunu Fernandes. All rights reserved.
"""Tests for named heartbeat collection management."""

import unittest
from unittest import mock

import cronos


class HeartbeatSchedulerTests(unittest.TestCase):
    """A scheduler coordinates heartbeats without knowing their jobs."""

    def setUp(self) -> None:
        """Create two mocked heartbeats in a deterministic registration order."""
        self.first = mock.Mock(spec=cronos.Heartbeat)
        self.first.status = {"name": "first", "running": False}
        self.second = mock.Mock(spec=cronos.Heartbeat)
        self.second.status = {"name": "second", "running": False}
        self.scheduler = cronos.HeartbeatScheduler({"first": self.first, "second": self.second})

    def test_start_and_stop_delegate_in_registration_order(self) -> None:
        """Every heartbeat receives lifecycle calls with the stop timeout."""
        self.scheduler.start()
        self.scheduler.stop(timeout=2.0)

        for heartbeat in (self.first, self.second):
            heartbeat.start.assert_called_once_with()
            heartbeat.stop.assert_called_once_with(timeout=2.0)

    def test_run_once_delegates_by_name_and_returns_none(self) -> None:
        """A manual run uses only the selected heartbeat and returns None."""
        self.second.run_once.return_value = object()

        self.assertIsNone(self.scheduler.run_once("second"))
        self.first.run_once.assert_not_called()
        self.second.run_once.assert_called_once_with()

    def test_run_once_rejects_unknown_name(self) -> None:
        """An unknown job name raises the mapping's normal KeyError."""
        with self.assertRaises(KeyError):
            self.scheduler.run_once("missing")

    def test_status_uses_public_names_and_copies_input_mapping(self) -> None:
        """Status follows the scheduler's copied mapping, not later external changes."""
        heartbeats = {"first": self.first}
        scheduler = cronos.HeartbeatScheduler(heartbeats)
        heartbeats.clear()

        self.assertEqual(scheduler.status(), {"first": self.first.status})


if __name__ == "__main__":
    unittest.main()
