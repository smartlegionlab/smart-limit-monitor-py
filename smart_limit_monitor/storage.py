# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import hashlib
import json
import os
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

APP_ID = "smart-limit-monitor"
DEFAULT_POLL_INTERVAL = 60
MIN_POLL_INTERVAL = 10
MAX_POLL_INTERVAL = 3600
DEFAULT_HISTORY_LIMIT = 500
MIN_HISTORY_LIMIT = 10
MAX_HISTORY_LIMIT = 100000
DEFAULT_HISTORY_MIN_INTERVAL = 0
MIN_HISTORY_MIN_INTERVAL = 0
MAX_HISTORY_MIN_INTERVAL = 1440
HISTORY_MODES = ("limit", "keep", "off")
DEFAULT_HISTORY_MODE = "limit"
THEMES = ("system", "light", "dark")
DEFAULT_THEME = "dark"


def config_dir() -> Path:
    override = os.environ.get("SMART_LIMIT_MONITOR_CONFIG_DIR")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".config" / APP_ID


def cache_dir() -> Path:
    override = os.environ.get("SMART_LIMIT_MONITOR_CACHE_DIR")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".cache" / APP_ID


def key_path() -> Path:
    return config_dir() / "key"


def settings_path() -> Path:
    return config_dir() / "settings.json"


def profiles_dir() -> Path:
    return cache_dir() / "profiles"


def key_fingerprint(key: str) -> str:
    key = (key or "").strip()
    if not key:
        return ""
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def history_path(fingerprint: str = "") -> Path:
    name = fingerprint if fingerprint else ""
    if not name:
        return cache_dir() / "history.json"
    return profiles_dir() / name / "history.json"


def state_path() -> Path:
    return cache_dir() / "state.json"


def write_json(path: Path, data, mode: int = 0o600) -> bool:
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(
            dir=str(path.parent), prefix=f"{path.name}.", suffix=".tmp"
        )
    except OSError:
        return False
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    except (OSError, TypeError, ValueError):
        try:
            os.unlink(temporary)
        except OSError:
            pass
        return False
    return True


def read_json(path: Path, default):
    try:
        with Path(path).open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return default


def write_text(path: Path, text: str, mode: int = 0o600) -> bool:
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(
            dir=str(path.parent), prefix=f"{path.name}.", suffix=".tmp"
        )
    except OSError:
        return False
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    except OSError:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        return False
    return True


def read_text(path: Path) -> str:
    try:
        with Path(path).open("r", encoding="utf-8") as handle:
            return handle.read().strip()
    except (OSError, ValueError):
        return ""


def clamp(value, minimum, maximum, fallback):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return fallback
    return max(minimum, min(maximum, number))


@dataclass
class Settings:
    poll_interval: int = DEFAULT_POLL_INTERVAL
    save_history: bool = True
    history_mode: str = DEFAULT_HISTORY_MODE
    history_limit: int = DEFAULT_HISTORY_LIMIT
    history_min_interval: int = DEFAULT_HISTORY_MIN_INTERVAL
    notifications: bool = True
    autostart: bool = False
    theme: str = DEFAULT_THEME

    @classmethod
    def from_dict(cls, data) -> "Settings":
        defaults = cls()
        if not isinstance(data, dict):
            return defaults
        theme = str(data.get("theme", defaults.theme)).lower()
        if theme not in THEMES:
            theme = defaults.theme
        mode = str(data.get("history_mode", "")).lower()
        if mode not in HISTORY_MODES:
            mode = "off" if data.get("save_history") is False else DEFAULT_HISTORY_MODE
        return cls(
            poll_interval=clamp(
                data.get("poll_interval"),
                MIN_POLL_INTERVAL,
                MAX_POLL_INTERVAL,
                defaults.poll_interval,
            ),
            save_history=mode != "off",
            history_mode=mode,
            history_limit=clamp(
                data.get("history_limit"),
                MIN_HISTORY_LIMIT,
                MAX_HISTORY_LIMIT,
                defaults.history_limit,
            ),
            history_min_interval=clamp(
                data.get("history_min_interval"),
                MIN_HISTORY_MIN_INTERVAL,
                MAX_HISTORY_MIN_INTERVAL,
                defaults.history_min_interval,
            ),
            notifications=bool(data.get("notifications", defaults.notifications)),
            autostart=bool(data.get("autostart", defaults.autostart)),
            theme=theme,
        )

    def to_dict(self) -> dict:
        return asdict(self)

    def normalized(self) -> "Settings":
        return Settings.from_dict(self.to_dict())


class SettingsStore:
    def __init__(self, path: Path = None):
        self.path = Path(path) if path else settings_path()

    def load(self) -> Settings:
        return Settings.from_dict(read_json(self.path, {}))

    def save(self, settings: Settings) -> bool:
        return write_json(self.path, settings.normalized().to_dict())


class KeyStore:
    def __init__(self, path: Path = None):
        self.path = Path(path) if path else key_path()

    def load(self) -> str:
        key = read_text(self.path)
        return key.splitlines()[0].strip() if key else ""

    def save(self, key: str) -> bool:
        key = (key or "").strip()
        if not key:
            return self.clear()
        return write_text(self.path, key, mode=0o600)

    def clear(self) -> bool:
        try:
            if self.path.exists():
                self.path.unlink()
        except OSError:
            return False
        return True


class HistoryStore:
    def __init__(self, path: Path = None):
        self.path = Path(path) if path else history_path()

    @classmethod
    def for_key(cls, key: str) -> "HistoryStore":
        return cls(history_path(key_fingerprint(key)))

    def load(self) -> list:
        data = read_json(self.path, [])
        return data if isinstance(data, list) else []

    def save(self, entries: list) -> bool:
        return write_json(self.path, entries)

    def clear(self) -> bool:
        try:
            if self.path.exists():
                self.path.unlink()
        except OSError:
            return False
        return True


class StateStore:
    def __init__(self, path: Path = None):
        self.path = Path(path) if path else state_path()

    def load(self) -> dict:
        data = read_json(self.path, {})
        return data if isinstance(data, dict) else {}

    def save(self, state: dict) -> bool:
        return write_json(self.path, state or {})
