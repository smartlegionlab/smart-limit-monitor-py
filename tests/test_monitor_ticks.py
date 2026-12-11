# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import time

from smart_limit_monitor.api_client import KeyInfo
from smart_limit_monitor.monitor import MonitorWorker


class FakeClient:
    def __init__(self, info):
        self.info = info

    def fetch(self, key, timeout=None):
        return self.info


def test_worker_emits_countdown_ticks(qt_app):
    info = KeyInfo(limit=10, remaining=5, spent=5)
    worker = MonitorWorker(FakeClient(info), lambda: "sk-1", interval=10)
    ticks, snapshots = [], []
    worker.tick.connect(ticks.append)
    worker.snapshot_ready.connect(snapshots.append)
    worker.start()
    deadline = time.monotonic() + 6
    while len(ticks) < 3 and time.monotonic() < deadline:
        qt_app.processEvents()
        time.sleep(0.05)
    worker.stop()
    worker.wait(3000)
    assert snapshots
    assert len(ticks) >= 3
    assert ticks[0] <= 10
