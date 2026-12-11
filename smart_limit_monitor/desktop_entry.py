# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List

from . import icons
from .storage import write_text

APP_ID = "smart-limit-monitor"
APP_NAME = "Smart Limit Monitor"
APP_COMMENT = "API balance monitor"
GENERATED_FIELD = "X-Smart-Limit-Monitor-Generated"
CATEGORIES = "Utility;Network;"


def is_supported() -> bool:
    return sys.platform.startswith("linux")


def app_data_dir() -> Path:
    return Path.home() / ".local" / "share" / APP_ID


def applications_dir() -> Path:
    return Path.home() / ".local" / "share" / "applications"


def menu_entry_path() -> Path:
    return applications_dir() / f"{APP_ID}.desktop"


def desktop_entry_path() -> Path:
    return _desktop_dir() / f"{APP_ID}.desktop"


def autostart_path() -> Path:
    return Path.home() / ".config" / "autostart" / f"{APP_ID}.desktop"


def _desktop_dir() -> Path:
    override = os.environ.get("XDG_DESKTOP_DIR")
    if override:
        return Path(override).expanduser()
    tool = shutil.which("xdg-user-dir")
    if tool:
        try:
            result = subprocess.run(
                [tool, "DESKTOP"],
                check=False,
                timeout=3,
                capture_output=True,
                text=True,
            )
            value = (result.stdout or "").strip()
            if value and value != str(Path.home()):
                return Path(value)
        except (OSError, subprocess.SubprocessError):
            pass
    return Path.home() / "Desktop"


def launcher_command() -> str:
    script = Path(sys.argv[0]).expanduser()
    python = Path(sys.executable).resolve()
    try:
        script = script.resolve()
    except OSError:
        pass
    if script.name.endswith(".py") and script.exists():
        return f'"{python}" "{script}"'
    if script.exists():
        return f'"{script}"'
    return f'"{python}"'


def icon_path() -> str:
    project_icon = icons.PROJECT_ICON
    if project_icon.exists():
        return str(project_icon)
    target = app_data_dir() / "icon.png"
    if not target.exists():
        icons.write_icon_file(target)
    if target.exists():
        return str(target)
    return "applications-utilities"


def _render_entry(exec_command: str, icon: str, extra_lines: List[str] = None,
                  hidden: bool = False) -> str:
    lines = [
        "[Desktop Entry]",
        f"{GENERATED_FIELD}=true",
        "Type=Application",
        "Version=1.0",
        f"Name={APP_NAME}",
        f"Comment={APP_COMMENT}",
        f"Exec={exec_command}",
        f"Icon={icon}",
        "Terminal=false",
        f"Categories={CATEGORIES}",
        "StartupNotify=false",
    ]
    if hidden:
        lines.append("NoDisplay=true")
    for line in extra_lines or []:
        lines.append(line)
    return "\n".join(lines) + "\n"


def create_menu_entry() -> bool:
    return write_text(
        menu_entry_path(),
        _render_entry(launcher_command(), icon_path()),
        mode=0o755,
    )


def create_desktop_entry() -> bool:
    if not _desktop_dir().is_dir():
        return False
    written = write_text(
        desktop_entry_path(),
        _render_entry(launcher_command(), icon_path()),
        mode=0o755,
    )
    if written:
        refresh_menu_database()
    return written


def remove_entry(path: Path) -> bool:
    path = Path(path)
    try:
        if not path.exists():
            return False
        content = path.read_text(encoding="utf-8", errors="ignore")
        if GENERATED_FIELD not in content:
            return False
        path.unlink()
    except OSError:
        return False
    refresh_menu_database()
    return True


def remove_menu_entry() -> bool:
    return remove_entry(menu_entry_path())


def remove_desktop_entry() -> bool:
    return remove_entry(desktop_entry_path())


def existing_entries() -> List[str]:
    found = []
    for path in (menu_entry_path(), desktop_entry_path()):
        if path.exists():
            found.append(str(path))
    return found


def set_autostart(enabled: bool) -> bool:
    path = autostart_path()
    if not enabled:
        return remove_entry(path) or not path.exists()
    command = f"{launcher_command()} --minimized"
    return write_text(
        path,
        _render_entry(
            command,
            icon_path(),
            extra_lines=["X-GNOME-Autostart-enabled=true"],
            hidden=True,
        ),
        mode=0o755,
    )


def is_autostart_enabled() -> bool:
    return autostart_path().exists()


def refresh_menu_database() -> bool:
    tool = shutil.which("update-desktop-database")
    if not tool:
        return False
    directory = applications_dir()
    if not directory.is_dir():
        return False
    try:
        subprocess.run(
            [tool, str(directory)],
            check=False,
            timeout=10,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return True
