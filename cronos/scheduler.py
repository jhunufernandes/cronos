# Copyright (c) 2026 Jhunu Fernandes. All rights reserved.
"""Lifecycle management for a named collection of heartbeats."""

import collections.abc  # noqa: TC003 -- annotations are resolved by inspect.signature

from cronos.heartbeat import Heartbeat  # noqa: TC001 -- resolved by inspect.signature


class HeartbeatScheduler:
    """Start, stop, inspect, and manually run named heartbeats as one unit."""

    def __init__(self, heartbeats: collections.abc.Mapping[str, Heartbeat]) -> None:
        """Store a copy of the named heartbeat mapping.

        Args:
            heartbeats: Heartbeats keyed by their public job names. The mapping
                is copied, so later changes to the input do not alter the scheduler.
        """
        self._heartbeats = dict(heartbeats)

    def start(self) -> None:
        """Start every heartbeat in registration order."""
        for heartbeat in self._heartbeats.values():
            heartbeat.start()

    def stop(self, *, timeout: float | None = None) -> None:
        """Stop every heartbeat in registration order.

        Args:
            timeout: Maximum seconds to wait for each heartbeat thread; ``None``
                waits indefinitely, matching :meth:`Heartbeat.stop`.
        """
        for heartbeat in self._heartbeats.values():
            heartbeat.stop(timeout=timeout)

    def run_once(self, name: str) -> None:
        """Run one named cycle without starting its background thread.

        Args:
            name: Key of the heartbeat to run.

        Raises:
            KeyError: When *name* is not registered.
        """
        self._heartbeats[name].run_once()

    def status(self) -> dict[str, dict[str, object]]:
        """Return the status snapshot of every heartbeat, keyed by job name."""
        return {name: heartbeat.status for name, heartbeat in self._heartbeats.items()}
