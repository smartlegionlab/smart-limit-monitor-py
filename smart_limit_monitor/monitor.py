# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import threading
import time
from typing import Callable

from PyQt5.QtCore import QThread, pyqtSignal

from .api_client import API, BACKOFF, NETWORK, ApiClient, ApiError
from .storage import DEFAULT_POLL_INTERVAL

POLLING = "polling"
WAITING = "waiting"
PAUSED = "paused"
STOPPED = "stopped"


class MonitorWorker(QThread):
    snapshot_ready = pyqtSignal(object)
    error_ready = pyqtSignal(str, str)
    state_changed = pyqtSignal(str)
    next_poll_changed = pyqtSignal(int)
    tick = pyqtSignal(int)

    def __init__(
        self,
        client: ApiClient,
        key_provider: Callable[[], str],
        interval: int = DEFAULT_POLL_INTERVAL,
        parent=None,
    ):
        super().__init__(parent)
        self._client = client
        self._key_provider = key_provider
        self._interval = max(1, int(interval))
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._paused = threading.Event()
        self._refresh = threading.Event()
        self._state = ""

    def set_interval(self, seconds: int):
        self._interval = max(1, int(seconds))
        self._wake.set()

    def set_paused(self, paused: bool):
        if paused:
            self._paused.set()
        else:
            self._paused.clear()
        self._wake.set()

    def request_refresh(self):
        self._refresh.set()
        self._wake.set()

    def stop(self):
        self._stop.set()
        self._wake.set()

    def run(self):
        while not self._stop.is_set():
            if self._paused.is_set():
                self._emit_state(PAUSED)
                self._sleep(0.5)
                continue
            self._refresh.clear()
            self._emit_state(POLLING)
            delay = self._cycle()
            if self._stop.is_set():
                break
            self.next_poll_changed.emit(int(delay))
            self._emit_state(WAITING)
            if not self._wait(delay):
                self.tick.emit(0)
                continue
        self._emit_state(STOPPED)

    def _cycle(self) -> int:
        try:
            key = self._key_provider() or ""
        except Exception:
            key = ""
        try:
            info = self._client.fetch(key)
        except ApiError as error:
            self.error_ready.emit(error.kind, error.message)
            return BACKOFF.get(error.kind, 120)
        except Exception as error:
            self.error_ready.emit(API, f"Unexpected error: {error}")
            return BACKOFF.get(NETWORK, 120)
        self.snapshot_ready.emit(info)
        return self._interval

    def _sleep(self, seconds: float):
        deadline = time.monotonic() + max(0.0, float(seconds))
        while not self._stop.is_set():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return
            self._wake.wait(min(0.25, remaining))
            self._wake.clear()

    def _wait(self, seconds: float) -> bool:
        deadline = time.monotonic() + max(0.0, float(seconds))
        last_second = None
        while not self._stop.is_set():
            if self._paused.is_set() or self._refresh.is_set():
                return False
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return True
            second = int(remaining)
            if second != last_second:
                last_second = second
                self.tick.emit(second)
            self._wake.wait(min(0.2, remaining))
            self._wake.clear()
        return False

    def _emit_state(self, state: str):
        if state == self._state:
            return
        self._state = state
        self.state_changed.emit(state)
