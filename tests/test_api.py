# Copyright (c) 2026 Jhunu Fernandes. All rights reserved.
"""Tests for public API introspection."""

import inspect
import unittest

import cronos


class PublicApiTests(unittest.TestCase):
    """Public annotations must be resolvable by Python 3.14 introspection."""

    def test_signatures_are_runtime_resolvable(self) -> None:
        """Signatures do not raise NameError when annotations are evaluated."""
        callables = (
            cronos.Heartbeat,
            cronos.Heartbeat.run_once,
            cronos.HeartbeatScheduler,
            cronos.HeartbeatScheduler.run_once,
        )
        for callable_object in callables:
            with self.subTest(callable=callable_object.__qualname__):
                self.assertIsNotNone(inspect.signature(callable_object))


if __name__ == "__main__":
    unittest.main()
