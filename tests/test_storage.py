# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import json
import os
import stat

from smart_limit_monitor.storage import (
    HistoryStore,
    KeyStore,
    key_fingerprint,
    Settings,
    SettingsStore,
    StateStore,
    read_json,
)


def test_settings_roundtrip_invalid_values():
    settings = Settings.from_dict({
        "poll_interval": 5,
        "history_limit": "bad",
        "theme": "neon",
        "notifications": False,
    })
    assert settings.poll_interval == 10
    assert settings.history_limit == 500
    assert settings.theme == "dark"
    assert settings.notifications is False


def test_settings_save_and_load(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    assert store.save(Settings(poll_interval=120, theme="light")) is True
    loaded = store.load()
    assert loaded.poll_interval == 120
    assert loaded.theme == "light"


def test_key_store_permissions(tmp_path):
    store = KeyStore(tmp_path / "key")
    assert store.save("  sk-test-key  ") is True
    assert store.load() == "sk-test-key"
    mode = stat.S_IMODE(os.stat(tmp_path / "key").st_mode)
    assert mode == 0o600
    assert store.clear() is True
    assert store.load() == ""


def test_key_store_empty_save_clears(tmp_path):
    store = KeyStore(tmp_path / "key")
    store.save("sk-abc")
    assert store.save("   ") is True
    assert not (tmp_path / "key").exists()


def test_history_store_invalid_json(tmp_path):
    path = tmp_path / "history.json"
    path.write_text("{not json", encoding="utf-8")
    store = HistoryStore(path)
    assert store.load() == []
    assert store.save([{"timestamp": "x"}]) is True
    assert json.loads(path.read_text(encoding="utf-8")) == [{"timestamp": "x"}]


def test_state_store_roundtrip(tmp_path):
    store = StateStore(tmp_path / "state.json")
    assert store.load() == {}
    assert store.save({"paused": True}) is True
    assert store.load() == {"paused": True}


def test_read_json_missing_file(tmp_path):
    assert read_json(tmp_path / "missing.json", {"a": 1}) == {"a": 1}


def test_history_path_by_key():
    from smart_limit_monitor.storage import history_path
    first = history_path(key_fingerprint("sk-one"))
    second = history_path(key_fingerprint("sk-two"))
    assert first != second
    assert key_fingerprint("sk-one") in str(first)
    assert history_path("") == history_path()


def test_settings_history_modes():
    assert Settings().history_mode == "limit"
    assert Settings().history_limit == 500
    assert Settings.from_dict({"save_history": False}).history_mode == "off"
    assert Settings.from_dict({"history_mode": "keep"}).history_mode == "keep"
    assert Settings.from_dict({"history_mode": "bogus"}).history_mode == "limit"
    assert Settings.from_dict({"history_limit": 10 ** 9}).history_limit == 100000
    assert Settings.from_dict({"history_min_interval": -5}).history_min_interval == 0
