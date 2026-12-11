# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from typing import Optional

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PyQt5.QtWidgets import QAction, QMenu, QSystemTrayIcon, QWidget

from . import icons
from .meta import __app_name__
from .theme import ModernStyle, ThemeManager

DEFAULT_TOOLTIP = "No data"
DEFAULT_STATE = "unknown"
STATE_ICONS = {"running": "running", "paused": "paused", "error": "error", "unknown": "unknown"}
STATE_LABELS = {
    "running": "LIVE",
    "paused": "PAUSED",
    "error": "ERROR",
    "unknown": "N/A",
}
STATUS_LABELS = {
    "running": "Monitoring",
    "paused": "Paused",
    "error": "Connection error",
    "unknown": "Waiting for data",
}
STATE_COLORS = {
    "running": "accent_green",
    "paused": "accent_yellow",
    "error": "danger",
    "unknown": "fg_medium",
}
MENU_ICON_WIDTH = 24
MENU_ICON_HEIGHT = 16


class TrayIcon(QSystemTrayIcon):
    show_requested = pyqtSignal()
    settings_requested = pyqtSignal()
    pause_requested = pyqtSignal()
    quit_requested = pyqtSignal()

    def __init__(self, parent: QWidget = None):
        super().__init__(parent)
        self._paused = False
        self._state = DEFAULT_STATE
        self._tooltip = DEFAULT_TOOLTIP
        self._countdown: Optional[int] = None
        self.setIcon(icons.state_icon("running"))
        self._build_menu()
        self._apply_tooltip()
        self.activated.connect(self._on_activated)

    def _build_menu(self):
        menu = QMenu()
        menu.setToolTipsVisible(True)
        self._title_action = menu.addAction(__app_name__)
        self._title_action.setEnabled(False)
        self._status_action = menu.addAction(STATUS_LABELS["unknown"])
        self._status_action.setEnabled(False)
        self._balance_action = menu.addAction("No data received yet")
        self._balance_action.setEnabled(False)
        self._interval_action = menu.addAction("")
        self._interval_action.setEnabled(False)
        menu.addSeparator()
        self._show_action = menu.addAction("Show")
        self._show_action.triggered.connect(self.show_requested.emit)
        self._settings_action = menu.addAction("Settings")
        self._settings_action.triggered.connect(self.settings_requested.emit)
        menu.addSeparator()
        self._pause_action = menu.addAction("Pause")
        self._pause_action.triggered.connect(self.pause_requested.emit)
        menu.addSeparator()
        self._quit_action = menu.addAction("Exit")
        self._quit_action.triggered.connect(self.quit_requested.emit)
        self._menu = menu
        self.setContextMenu(menu)
        self._apply_menu_icon()
        self._apply_title_style()
        self._apply_status_style()
        self._balance_action.setIcon(self._color_dot("fg_medium"))
        self._refresh_interval_line()

    def _color_dot(self, key: str) -> QIcon:
        colors = ThemeManager.colors()
        color = ModernStyle.DANGER if key == "danger" else colors[key]
        pixmap = QPixmap(MENU_ICON_WIDTH, MENU_ICON_HEIGHT)
        pixmap.fill(QColor(0, 0, 0, 0))
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(QColor(0, 0, 0, 0))
        painter.setBrush(QColor(color))
        diameter = 10
        painter.drawEllipse(
            int((MENU_ICON_WIDTH - diameter) / 2),
            int((MENU_ICON_HEIGHT - diameter) / 2),
            diameter,
            diameter,
        )
        painter.end()
        return QIcon(pixmap)

    def _apply_title_style(self):
        font = QFont(ModernStyle.FONT_FAMILY)
        font.setBold(True)
        font.setPointSize(ModernStyle.FONT_SIZE_NORMAL + 1)
        self._title_action.setFont(font)
        self._title_action.setText(__app_name__)

    def _apply_status_style(self):
        key = STATE_COLORS.get(self._state, "fg_medium")
        label = STATUS_LABELS.get(self._state, STATUS_LABELS["unknown"])
        font = QFont(ModernStyle.FONT_FAMILY)
        font.setBold(True)
        font.setPointSize(ModernStyle.FONT_SIZE_NORMAL)
        self._status_action.setFont(font)
        self._status_action.setIcon(self._color_dot(key))
        self._status_action.setText(label)
        self._status_action.setToolTip(
            f"{label} ({STATE_LABELS.get(self._state, 'N/A')})"
        )

    def _on_activated(self, reason):
        if reason in (
            QSystemTrayIcon.Trigger,
            QSystemTrayIcon.DoubleClick,
        ):
            self.show_requested.emit()

    def set_tooltip(self, text: str):
        self._tooltip = text or DEFAULT_TOOLTIP
        self._apply_tooltip()

    def _apply_tooltip(self):
        body = self._tooltip.strip() or DEFAULT_TOOLTIP
        lines = body.splitlines()
        state = STATE_LABELS.get(self._state, "N/A")
        head = f"{__app_name__} | {state}"
        if lines:
            head += "\n" + "\n".join(lines)
        self.setToolTip(head)

    def set_status_line(self, state: str):
        self._state = state if state in STATE_ICONS else DEFAULT_STATE
        self._apply_status_style()

    def set_state(self, state: str):
        self._state = state if state in STATE_ICONS else DEFAULT_STATE
        self.setIcon(icons.state_icon(self._state))
        self._refresh_status_line()
        self._apply_tooltip()

    def state(self) -> str:
        return "paused" if self._paused else self._state

    def set_balance_line(self, text: str):
        self._balance_action.setText(text or "No data received yet")

    def _apply_menu_icon(self):
        self._pause_action.setIcon(icons.control_icon(self._paused))

    def _refresh_status_line(self):
        self._apply_status_style()
        self._apply_title_style()

    def _refresh_interval_line(self):
        if self._paused:
            self._interval_action.setText("Polling: paused")
            return
        if self._countdown is None:
            self._interval_action.setText("Polling: scheduled")
            return
        self._interval_action.setText(f"Polling: next in {max(0, self._countdown)} s")

    def set_countdown(self, seconds: Optional[int]):
        self._countdown = None if seconds is None else max(0, int(seconds))
        self._refresh_interval_line()

    def tooltip_text(self) -> str:
        return self._tooltip

    def tooltip(self) -> str:
        return self.toolTip()

    def set_paused(self, paused: bool):
        self._paused = bool(paused)
        self._pause_action.setText("Resume monitoring" if self._paused else "Pause monitoring")
        self._apply_menu_icon()
        self._refresh_interval_line()
        if self._paused:
            self.set_state("paused")
        elif self._state == "paused":
            self.set_state("running")

    def notify(self, title: str, message: str):
        if not self.isVisible() or not self.supportsMessages():
            return
        self.showMessage(
            title,
            message,
            QSystemTrayIcon.Information,
            5000,
        )
