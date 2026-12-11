# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def isolated_dirs(tmp_path, monkeypatch):
    config = tmp_path / "config"
    cache = tmp_path / "cache"
    config.mkdir()
    cache.mkdir()
    monkeypatch.setenv("SMART_LIMIT_MONITOR_CONFIG_DIR", str(config))
    monkeypatch.setenv("SMART_LIMIT_MONITOR_CACHE_DIR", str(cache))
    monkeypatch.setenv("HOME", str(tmp_path))
    return config, cache


@pytest.fixture(scope="session")
def qt_app():
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app
