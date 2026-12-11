# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from PyQt5.QtCore import QLockFile
from PyQt5.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

from . import icons
from .main_window import MainWindow
from .meta import __app_name__
from .storage import SettingsStore, cache_dir
from .theme import ThemeManager
from .tray_icon import TrayIcon


def _notify_running(application: QApplication) -> bool:
    if not QSystemTrayIcon.isSystemTrayAvailable() or not QSystemTrayIcon.supportsMessages():
        return False
    tray = QSystemTrayIcon(icons.state_icon("unknown"))
    tray.setToolTip(__app_name__)
    tray.show()
    tray.showMessage(
        __app_name__,
        "Already running. Use the tray icon to open the window.",
        QSystemTrayIcon.Information,
        4000,
    )
    application.processEvents()
    return True


def run(application, argv) -> int:
    minimized = "--minimized" in argv

    lock_path = cache_dir() / "smart-limit-monitor.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(lock_path))
    lock.setStaleLockTime(30000)
    if not lock.tryLock(100):
        if not _notify_running(application):
            QMessageBox.warning(
                None,
                __app_name__,
                f"{__app_name__} is already running.\n"
                "Use the tray icon to open the window.",
            )
        return 0
    application.lock_file = lock

    settings = SettingsStore().load()
    ThemeManager.apply(application, settings.theme)
    application.setWindowIcon(icons.app_icon())

    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.critical(
            None,
            __app_name__,
            "The system tray is not available in this session.",
        )
        return 1

    window = MainWindow()
    tray = TrayIcon()
    tray.show_requested.connect(window.show_and_raise)
    tray.settings_requested.connect(window.open_settings)
    tray.pause_requested.connect(window.toggle_pause)
    tray.quit_requested.connect(window.quit_application)
    window.tooltip_changed.connect(tray.set_tooltip)
    window.tooltip_state_changed.connect(tray.set_status_line)
    window.tooltip_balance_changed.connect(tray.set_balance_line)
    window.pause_changed.connect(tray.set_paused)
    window.notify_requested.connect(tray.notify)
    window.quit_requested.connect(application.quit)
    application.aboutToQuit.connect(window.shutdown)

    if settings.theme == "system":
        ThemeManager.watch_system(
            application,
            lambda resolved: window.apply_theme_change(resolved),
        )

    tray.show()
    tray.set_paused(window.paused)
    window.countdown_changed.connect(tray.set_countdown)
    window.refresh_tooltip()
    window.start_monitoring()

    if not minimized:
        window.show()

    return application.exec_()
