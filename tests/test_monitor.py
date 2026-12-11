# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import time

from smart_limit_monitor.api_client import ApiError, KeyInfo
from smart_limit_monitor.monitor import MonitorWorker


class FakeClient:
    def __init__(self, info=None, error=None):
        self.info = info
        self.error = error
        self.calls = 0

    def fetch(self, key, timeout=None):
        self.calls += 1
        if self.error:
            raise self.error
        return self.info


def test_worker_emits_snapshot(qt_app):
    info = KeyInfo(limit=10, remaining=5, spent=5)
    worker = MonitorWorker(FakeClient(info), lambda: "sk-1", interval=10)
    snapshots, errors = [], []
    worker.snapshot_ready.connect(snapshots.append)
    worker.error_ready.connect(lambda kind, message: errors.append(kind))
    worker.start()
    deadline = time.monotonic() + 5
    while not snapshots and time.monotonic() < deadline:
        qt_app.processEvents()
        time.sleep(0.05)
    worker.stop()
    worker.wait(3000)
    assert snapshots and snapshots[0].remaining == 5
    assert not errors


def test_worker_reports_errors_and_pauses(qt_app):
    worker = MonitorWorker(FakeClient(error=ApiError("net", "down")), lambda: "", interval=10)
    errors, states = [], []
    worker.error_ready.connect(lambda kind, message: errors.append(kind))
    worker.state_changed.connect(states.append)
    worker.set_paused(True)
    worker.start()
    deadline = time.monotonic() + 3
    while "paused" not in states and time.monotonic() < deadline:
        qt_app.processEvents()
        time.sleep(0.05)
    worker.set_paused(False)
    deadline = time.monotonic() + 5
    while not errors and time.monotonic() < deadline:
        qt_app.processEvents()
        time.sleep(0.05)
    worker.stop()
    worker.wait(3000)
    assert errors == ["net"]
    assert "paused" in states
    assert "polling" in states


def test_interval_change(qt_app):
    worker = MonitorWorker(FakeClient(), lambda: "", interval=10)
    worker.set_interval(120)
    assert worker._interval == 120
