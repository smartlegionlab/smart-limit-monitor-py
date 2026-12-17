# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from typing import Optional

from PyQt5.QtCore import QSize, QTimer, Qt, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QFont
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QAction,
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import desktop_entry
from . import icons
from .api_client import ApiClient, KeyInfo, snapshot_is_current
from .dialogs import about_dialog, help_dialog
from .history_tracker import HistoryTracker
from .meta import __app_name__
from .monitor import PAUSED, POLLING, WAITING, MonitorWorker
from .settings_dialog import CLEAR_KEY, SET_KEY, SettingsDialog
from .storage import (
    HistoryStore,
    KeyStore,
    SettingsStore,
    StateStore,
    key_fingerprint,
)
from .theme import ModernStyle, ThemeManager
from .widgets import PanelHeader, StatsBar, apply_button_variant, make_button
from .utils import (
    format_datetime_text,
    format_money,
    format_percent,
    format_rate,
    format_signed_money,
    format_timestamp,
    humanize_duration,
    humanize_period,
    mask_key,
    shorten_hash,
)


DEFAULT_TOOLTIP = "No data"
STATE_LABELS = {
    "running": "LIVE",
    "paused": "PAUSED",
    "error": "ERROR",
    "unknown": "N/A",
}
HISTORY_HEADERS = ("Time", "Previous", "Current", "Difference")
DEFER_REFRESH_MS = 5000


def _usage_color(percent: Optional[float]) -> str:
    colors = ThemeManager.colors()
    if percent is None:
        return colors["selection"]
    if percent >= 90:
        return ModernStyle.DANGER
    if percent >= 70:
        return colors["accent_yellow"]
    return colors["selection"]


class ApiKeyLoader:
    def __init__(self, store: KeyStore):
        self._store = store
        self._cached = store.load()

    @property
    def cached(self) -> str:
        return self._cached

    def load(self) -> str:
        return self._cached

    def replace(self, key: str) -> bool:
        key = (key or "").strip()
        if key == self._cached:
            return False
        self._cached = key
        return True


def _status_color(state: str, percent: Optional[float]) -> str:
    colors = ThemeManager.colors()
    if state == "paused":
        return colors["accent_yellow"]
    if state == "error":
        return ModernStyle.DANGER
    if state == "running":
        warning = colors["accent_yellow"]
        if percent is not None and percent >= 85:
            return warning
        if 0.0 <= percent:
            return colors["accent_green"]
    return colors["fg_medium"]


class MainWindow(QMainWindow):
    tooltip_changed = pyqtSignal(str)
    tooltip_state_changed = pyqtSignal(str)
    tooltip_balance_changed = pyqtSignal(str)
    countdown_changed = pyqtSignal(int)
    pause_changed = pyqtSignal(bool)
    notify_requested = pyqtSignal(str, str)
    quit_requested = pyqtSignal()
    theme_changed = pyqtSignal(str)

    def __init__(self, parent: QWidget = None):
        super().__init__(parent)
        self.settings_store = SettingsStore()
        self.settings = self.settings_store.load()
        self.key_store = KeyStore()
        self.state_store = StateStore()
        self._loader = ApiKeyLoader(self.key_store)
        self._adopt_legacy_history()
        self.tracker = HistoryTracker(
            HistoryStore.for_key(self._loader.cached),
            limit=self.settings.history_limit,
            persist=self.settings.save_history,
            mode=self.settings.history_mode,
            min_interval=self.settings.history_min_interval,
        )
        self.client = ApiClient()
        self.worker: Optional[MonitorWorker] = None
        self.last_info: Optional[KeyInfo] = None
        self.paused = False
        self._quitting = False
        self._refresh_pending = False
        self._applied_theme = None
        self._tray_hint_shown = False
        self._last_error = ""
        self._countdown = 0
        self._metric_values = {}
        self._metric_captions = {}
        self._metric_colors = {}

        self.setWindowTitle(__app_name__)
        self.setWindowIcon(icons.app_icon())
        self.setMinimumSize(640, 480)
        self.resize(1040, 720)

        self._build_ui()
        self._build_menu()
        self._restore_state()
        self._center_window()

        self._pending_timer = QTimer(self)
        self._pending_timer.setSingleShot(True)
        self._pending_timer.setInterval(DEFER_REFRESH_MS)
        self._pending_timer.timeout.connect(self._flush_pending)

        self.refresh_all()

    def _build_ui(self):
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(10, 8, 10, 6)
        layout.setSpacing(8)

        self.stats_bar = StatsBar(self)
        self.balance_label = self.stats_bar.values["balance"]
        layout.addWidget(self._build_header())
        layout.addWidget(self.stats_bar.widget)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._scrollable(self._build_overview()), "Overview")
        self.tabs.addTab(self._scrollable(self._build_history()), "History")
        self.tabs.addTab(self._scrollable(self._build_statistics()), "Statistics")
        self.tabs.addTab(self._scrollable(self._build_key_info()), "Key")
        layout.addWidget(self.tabs, 1)
        layout.addWidget(self._build_controls())

        self.setCentralWidget(central)
        self.statusBar().showMessage("Ready")

    def _build_header(self) -> QWidget:
        header = QFrame()
        header.setObjectName("card")
        row = QHBoxLayout(header)
        row.setContentsMargins(14, 8, 14, 8)
        row.setSpacing(12)

        box = QVBoxLayout()
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(2)
        title = QLabel(__app_name__)
        font = QFont(ModernStyle.FONT_FAMILY, 12)
        font.setBold(True)
        title.setFont(font)
        title.setStyleSheet(
            f"QLabel {{ color: {ThemeManager.colors()['fg_light']}; background: transparent; }}"
        )
        box.addWidget(title)
        self.key_name_label = QLabel("No key")
        self.key_name_label.setObjectName("muted")
        self.key_name_label.setWordWrap(True)
        self.key_name_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.key_name_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)
        box.addWidget(self.key_name_label)
        row.addLayout(box, 1)
        row.addStretch(0)

        status_box = QHBoxLayout()
        status_box.setContentsMargins(0, 0, 0, 0)
        status_box.setSpacing(8)
        status_box.addStretch(1)
        self.status_badge = QLabel("LIVE")
        status_box.addWidget(self.status_badge)
        self.status_dot = QLabel()
        self.status_dot.setFixedSize(10, 10)
        self.status_dot.setStyleSheet(ThemeManager.dot_style(ThemeManager.colors()["fg_medium"]))
        status_box.addWidget(self.status_dot)
        self.status_label = QLabel("Waiting")
        self.status_label.setObjectName("muted")
        self.status_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.status_label.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
        status_box.addWidget(self.status_label)
        row.addLayout(status_box)
        return header

    def _build_status_bar(self):
        bar = QStatusBar()
        self.setStatusBar(bar)
        bar.showMessage("Ready", 3000)
        return bar

    def _build_overview(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        header = PanelHeader("OVERVIEW")
        self.overview_period = self._muted_label("")
        header.add_widget(self.overview_period)
        layout.addWidget(header.widget)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        grid.addWidget(self._metric_card("LIMIT", "accent_blue"), 0, 0)
        grid.addWidget(self._metric_card("SPENT", "accent_yellow"), 0, 1)
        grid.addWidget(self._metric_card("REMAINING", "accent_green"), 1, 0)
        grid.addWidget(self._metric_card("USAGE", "accent_purple"), 1, 1)
        self.usage_progress = QProgressBar()
        self.usage_progress.setRange(0, 100)
        self.usage_progress.setValue(0)
        self.usage_progress.setFormat("--")
        self.usage_progress.setStyleSheet(
            ThemeManager.progress_style(ThemeManager.colors()["selection"])
        )
        self.usage_card.layout().addWidget(self.usage_progress)
        layout.addLayout(grid)

        self.notice_label = QLabel("")
        self.notice_label.setWordWrap(True)
        self.notice_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)
        self.notice_label.setVisible(False)
        layout.addWidget(self.notice_label)

        layout.addStretch(1)

        self.overview_panel, self.overview_note = self._info_panel(
            "No data yet. Add an API key in Settings."
        )
        self.overview_panel.setVisible(False)
        layout.addWidget(self.overview_panel)
        return page

    def _metric_card(self, title: str, color_key: str) -> QFrame:
        c = ThemeManager.colors()
        frame = QFrame()
        frame.setObjectName("card")
        frame.setMinimumHeight(96)
        box = QVBoxLayout(frame)
        box.setContentsMargins(14, 10, 14, 12)
        box.setSpacing(6)
        caption = QLabel(title)
        font = QFont(ModernStyle.FONT_FAMILY, 9)
        font.setBold(True)
        font.setLetterSpacing(QFont.AbsoluteSpacing, 1.2)
        caption.setFont(font)
        caption.setStyleSheet(f"QLabel {{ color: {c[color_key]}; background: transparent; }}")
        box.addWidget(caption)
        value = QLabel("--")
        value.setStyleSheet(
            f"QLabel {{ color: {c['fg_light']}; font-size: 22px;"
            f" font-weight: bold; background: transparent; }}"
        )
        box.addWidget(value)
        key = title.lower().replace(" ", "_")
        self._metric_values[key] = value
        self._metric_captions[key] = caption
        self._metric_colors[key] = color_key
        setattr(self, f"{key}_value", value)
        if key == "usage":
            self.usage_card = frame
        return frame

    @staticmethod
    def _scrollable(page: QWidget) -> QScrollArea:
        page.setMinimumHeight(page.minimumSizeHint().height())
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(page)
        return scroll

    @staticmethod
    def _muted_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("muted")
        return label

    @classmethod
    def _info_panel(cls, text: str):
        panel = QFrame()
        panel.setObjectName("card")
        box = QVBoxLayout(panel)
        box.setContentsMargins(12, 8, 12, 8)
        box.setSpacing(6)
        label = cls._info_label(text)
        box.addWidget(label)
        return panel, label

    @staticmethod
    def _info_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("muted")
        label.setWordWrap(True)
        label.setTextFormat(Qt.PlainText)
        label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)
        return label

    @staticmethod
    def _key_hint_path() -> str:
        return "~/.config/smart-limit-monitor/key"

    def _build_history(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        header = PanelHeader("HISTORY")
        self.history_count = self._muted_label("0 records")
        header.add_widget(self.history_count)
        self.clear_history_button = make_button("Clear history", "danger", parent=self)
        self.clear_history_button.clicked.connect(self.clear_history)
        header.add_widget(self.clear_history_button)
        layout.addWidget(header.widget)

        self.history_table = QTableWidget(0, len(HISTORY_HEADERS))
        self.history_table.setHorizontalHeaderLabels(list(HISTORY_HEADERS))
        self.history_table.verticalHeader().setVisible(False)
        self.history_table.verticalHeader().setDefaultSectionSize(26)
        self.history_table.setAlternatingRowColors(True)
        self.history_table.setShowGrid(False)
        self.history_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.history_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.history_table.setSelectionMode(QAbstractItemView.SingleSelection)
        header_view = self.history_table.horizontalHeader()
        header_view.setSectionResizeMode(0, QHeaderView.Stretch)
        for column in range(1, len(HISTORY_HEADERS)):
            header_view.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        layout.addWidget(self.history_table, 1)

        self.history_panel, self.history_note = self._info_panel("")
        self.history_hint = self._info_label(
            "Difference is the change of the remaining balance between two polls. "
            "Negative values are spending, positive values are a limit reset or a top up. "
            "Records are approximate: they show the change between polls, not single requests. "
            "The window and the averages below cover this table only."
        )
        self.history_panel.layout().addWidget(self.history_hint)
        layout.addWidget(self.history_panel)
        return page

    def _build_statistics(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        header = PanelHeader("STATISTICS")
        layout.addWidget(header.widget)
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        grid.addWidget(self._metric_card("COVERED", "accent_green"), 0, 0)
        grid.addWidget(self._metric_card("SPENT IN WINDOW", "accent_blue"), 0, 1)
        grid.addWidget(self._metric_card("PER MINUTE", "accent_purple"), 1, 0)
        grid.addWidget(self._metric_card("PER HOUR", "accent_yellow"), 1, 1)
        layout.addLayout(grid)

        layout.addStretch(1)

        self.statistics_panel, self.statistics_note = self._info_panel("No records yet.")
        self.statistics_api_note = self._info_label("")
        self.statistics_panel.layout().addWidget(self.statistics_api_note)
        layout.addWidget(self.statistics_panel)
        return page

    def _build_key_info(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        header = PanelHeader("API KEY")
        change_button = make_button("Change API key", "primary", parent=self)
        change_button.clicked.connect(self.open_settings)
        header.add_widget(change_button)
        layout.addWidget(header.widget)

        card = QFrame()
        card.setObjectName("card")
        card.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)
        form = QGridLayout(card)
        form.setContentsMargins(16, 12, 16, 12)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(4)
        form.setColumnMinimumWidth(0, 150)
        form.setColumnStretch(1, 1)
        rows = (
            ("Key", "key_value"),
            ("Name", "name_value"),
            ("Status", "key_status_value"),
            ("Hash", "hash_value"),
            ("Created", "created_value"),
            ("Updated", "updated_value"),
            ("Reset period", "reset_value"),
            ("Free tier", "free_tier_value"),
            ("Limit", "limit_info_value"),
            ("Spent in the current period", "usage_monthly_value"),
            ("Remaining", "remaining_info_value"),
            ("Spent in total", "usage_total_value"),
            ("Last request", "last_request_value"),
        )
        for index, (label, attribute) in enumerate(rows):
            caption = self._muted_label(label)
            caption.setWordWrap(True)
            caption.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            caption.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)
            value = QLabel("--")
            value.setWordWrap(True)
            value.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            value.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)
            value.setTextInteractionFlags(Qt.TextSelectableByMouse)
            setattr(self, attribute, value)
            form.addWidget(caption, index, 0, Qt.AlignTop)
            form.addWidget(value, index, 1, Qt.AlignTop)

        note_text = (
            f"The key is stored in {self._key_hint_path()} with mode 600. "
            "The response is read from https://routerai.ru/api/v1/key."
        )
        note_panel, note_label = self._info_panel(note_text)

        layout.addWidget(card)
        layout.addWidget(note_panel)
        layout.addStretch(1)
        return page

    def _build_controls(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("card")
        row = QHBoxLayout(panel)
        row.setContentsMargins(12, 8, 12, 8)
        row.setSpacing(8)

        self.pause_button = make_button("Pause", "primary", parent=self, min_width=132)
        self.pause_button.setIconSize(QSize(12, 12))
        self.pause_button.setIcon(icons.control_icon(self.paused))
        self.pause_button.clicked.connect(self.toggle_pause)
        row.addWidget(self.pause_button)

        row.addWidget(self._muted_label("Interval"))
        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(10, 3600)
        self.interval_spin.setSuffix(" s")
        self.interval_spin.setValue(self.settings.poll_interval)
        self.interval_spin.setFixedWidth(100)
        row.addWidget(self.interval_spin)

        apply_button = make_button("Apply", "default", parent=self)
        apply_button.clicked.connect(self.apply_interval)
        row.addWidget(apply_button)

        refresh_button = make_button("Refresh now", "success", parent=self)
        refresh_button.clicked.connect(self.refresh_now)
        row.addWidget(refresh_button)
        row.addStretch(1)

        self.countdown_label = self._muted_label("")
        row.addWidget(self.countdown_label)
        return panel

    def _build_menu(self):
        menu_bar = self.menuBar()

        file_menu = menu_bar.addMenu("&File")
        settings_action = QAction("&Settings...", self)
        settings_action.setShortcut("Ctrl+,")
        settings_action.triggered.connect(self.open_settings)
        file_menu.addAction(settings_action)

        self.pause_action = QAction("&Pause monitoring", self)
        self.pause_action.setShortcut("Ctrl+P")
        self.pause_action.triggered.connect(self.toggle_pause)
        file_menu.addAction(self.pause_action)

        refresh_action = QAction("&Refresh now", self)
        refresh_action.setShortcut("F5")
        refresh_action.triggered.connect(self.refresh_now)
        file_menu.addAction(refresh_action)
        file_menu.addSeparator()

        clear_action = QAction("&Clear history", self)
        clear_action.triggered.connect(self.clear_history)
        file_menu.addAction(clear_action)
        file_menu.addSeparator()

        exit_action = QAction("E&xit", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.quit_application)
        file_menu.addAction(exit_action)

        if desktop_entry.is_supported():
            tools_menu = menu_bar.addMenu("&Tools")
            menu_entry_action = QAction("Create menu entry", self)
            menu_entry_action.triggered.connect(self.create_menu_entry)
            tools_menu.addAction(menu_entry_action)
            desktop_action = QAction("Create desktop shortcut", self)
            desktop_action.triggered.connect(self.create_desktop_shortcut)
            tools_menu.addAction(desktop_action)
            remove_action = QAction("Remove launchers", self)
            remove_action.triggered.connect(self.remove_launchers)
            tools_menu.addAction(remove_action)

        help_menu = menu_bar.addMenu("&Help")
        help_action = QAction("&Help", self)
        help_action.setShortcut("F1")
        help_action.triggered.connect(self.show_help)
        help_menu.addAction(help_action)
        help_menu.addSeparator()
        about_action = QAction("&About", self)
        about_action.setShortcut("Ctrl+Alt+A")
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def _restore_state(self):
        state = self.state_store.load()
        self.paused = bool(state.get("paused", False))
        snapshot = state.get("last_snapshot")
        info = KeyInfo.from_dict(snapshot) if isinstance(snapshot, dict) else None
        stored = state.get("fingerprint")
        if stored and stored != key_fingerprint(self._loader.cached):
            info = None
        if not snapshot_is_current(info):
            info = None
        if info is not None:
            self.last_info = info
        window = state.get("window")
        if isinstance(window, list) and len(window) == 2:
            try:
                self.resize(int(window[0]), int(window[1]))
            except (TypeError, ValueError):
                pass
        self._apply_pause_ui()
        if self.paused:
            self._set_status("Paused", ThemeManager.colors()["accent_yellow"])
            self.countdown_label.setText("Paused")

    def _save_state(self):
        state = {
            "paused": self.paused,
            "window": [self.width(), self.height()],
        }
        if self.last_info is not None:
            state["last_snapshot"] = self.last_info.to_dict()
            state["fingerprint"] = key_fingerprint(self._loader.cached)
        self.state_store.save(state)

    def _center_window(self):
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        frame = self.frameGeometry()
        frame.moveCenter(screen.availableGeometry().center())
        self.move(frame.topLeft())

    def start_monitoring(self):
        if self.worker is not None and self.worker.isRunning():
            return
        self.worker = MonitorWorker(
            self.client,
            self._loader.load,
            self.settings.poll_interval,
            self,
        )
        self.worker.snapshot_ready.connect(self._on_snapshot)
        self.worker.error_ready.connect(self._on_error)
        self.worker.state_changed.connect(self._on_worker_state)
        self.worker.next_poll_changed.connect(self._on_next_poll)
        self.worker.tick.connect(self._on_tick)
        self.worker.start()

    def shutdown(self):
        self._save_state()
        if self.worker is not None:
            self.worker.stop()
            if not self.worker.wait(6000):
                self.worker.terminate()
                self.worker.wait(1000)
            self.worker = None
        self.client.close()

    def _on_snapshot(self, info: KeyInfo):
        self.last_info = info
        self._last_error = ""
        if not self.paused:
            self._set_status("Connected", ThemeManager.colors()["accent_green"])
        self.statusBar().showMessage("Updated " + format_timestamp(info.fetched_at), 5000)
        self._queue_refresh()
        entry = self.tracker.add_sample(info)
        if entry is not None and abs(entry.difference) > 0.004 and self.settings.notifications:
            self.notify_requested.emit(
                "Balance",
                f"{format_signed_money(entry.difference)} | now {format_money(entry.current, True)}",
            )

    def _queue_refresh(self):
        if self._refresh_pending:
            return
        self._refresh_pending = True
        self._pending_timer.start()

    def _flush_pending(self):
        self._refresh_pending = False
        if self.last_info is None:
            return
        self.refresh_all()
        self.refresh_tooltip()
        self._save_state()

    def _on_error(self, kind: str, message: str):
        titles = {
            "no_key": "No API key",
            "auth": "Authorization failed",
            "rate": "Rate limit",
            "net": "Network error",
            "api": "API error",
        }
        self._last_error = message
        self.refresh_tooltip()
        if not self.paused:
            self._set_status(titles.get(kind, "Error"), ModernStyle.DANGER)
        self.statusBar().showMessage(message, 8000)
        if self.last_info is None:
            text = message
        else:
            text = (
                f"{message} Last known values from "
                f"{format_timestamp(self.last_info.fetched_at)} are shown."
            )
        self.overview_note.setTextFormat(Qt.PlainText)
        self.overview_note.setStyleSheet(
            f"QLabel {{ color: {ModernStyle.DANGER}; background: transparent; }}"
        )
        self.overview_note.setText(text)

    def _on_worker_state(self, state: str):
        if state == PAUSED:
            self._set_status("Paused", ThemeManager.colors()["accent_yellow"])
            self.countdown_label.setText("Paused")
            return
        if state == POLLING:
            self._set_status("Updating", ThemeManager.colors()["selection"])
            self.countdown_label.setText("Requesting...")
            return
        if state == WAITING:
            if self.last_info is not None:
                self._set_status("Connected", ThemeManager.colors()["accent_green"])
            else:
                self._set_status("Waiting", ThemeManager.colors()["fg_medium"])

    def _on_next_poll(self, seconds: int):
        self._countdown = max(0, int(seconds))
        if self.paused:
            self.countdown_label.setText("Paused")
            return
        self.countdown_label.setText(f"Next poll in {self._countdown}s")
        self.countdown_changed.emit(self._countdown)
        self.refresh_tooltip()

    def _on_tick(self, seconds: int):
        if self.paused:
            return
        if seconds <= 0:
            self._countdown = 0
            self.countdown_label.setText("Refreshing...")
            self.countdown_changed.emit(0)
            return
        self._countdown = int(seconds)
        self.countdown_label.setText(f"Next poll in {seconds}s")
        self.countdown_changed.emit(self._countdown)
        self.refresh_tooltip()

    def _set_status(self, text: str, color: str):
        self.status_label.setText(text)
        self.status_dot.setStyleSheet(ThemeManager.dot_style(color))

    def _apply_pause_ui(self):
        c = ThemeManager.colors()
        if self.paused:
            apply_button_variant(self.pause_button, "success")
            self.pause_button.setText("Resume")
            self.pause_button.setIcon(icons.control_icon(True))
            self.pause_button.setToolTip("Monitoring is paused, click to resume")
            self.pause_action.setText("&Resume monitoring")
            self.status_badge.setText("PAUSED")
            self.status_badge.setStyleSheet(
                f"QLabel {{ color: #14171b; background-color: {c['accent_yellow']};"
                f" border-radius: 3px; padding: 1px 8px; font-size: 10px;"
                f" font-weight: bold; letter-spacing: 1px; }}"
            )
            self.setWindowTitle(f"{__app_name__} - paused")
        else:
            apply_button_variant(self.pause_button, "primary")
            self.pause_button.setText("Pause")
            self.pause_button.setIcon(icons.control_icon(False))
            self.pause_button.setToolTip("Monitoring is active, click to pause")
            self.pause_action.setText("&Pause monitoring")
            self.status_badge.setText("LIVE")
            self.status_badge.setStyleSheet(
                f"QLabel {{ color: {c['accent_green']}; background-color: transparent;"
                f" border: 1px solid {c['accent_green']}; border-radius: 3px;"
                f" padding: 1px 8px; font-size: 10px; font-weight: bold;"
                f" letter-spacing: 1px; }}"
            )
            self.setWindowTitle(__app_name__)

    def toggle_pause(self):
        self.paused = not self.paused
        self._apply_pause_ui()
        self._save_state()
        if self.worker is not None:
            self.worker.set_paused(self.paused)
            if not self.paused:
                self.worker.request_refresh()
        self.pause_changed.emit(self.paused)
        if self.paused:
            self._set_status("Paused", ThemeManager.colors()["accent_yellow"])
            self.countdown_label.setText("Paused")
            self.statusBar().showMessage("Monitoring paused", 3000)
        else:
            self._set_status("Waiting", ThemeManager.colors()["fg_medium"])
            self.countdown_label.setText("Next poll in ...")
            self.statusBar().showMessage("Monitoring resumed", 3000)

    def apply_interval(self):
        value = int(self.interval_spin.value())
        if value == self.settings.poll_interval:
            self.statusBar().showMessage(f"Interval is already {value} s", 3000)
            return
        self.settings.poll_interval = value
        self.settings_store.save(self.settings)
        if self.worker is not None:
            self.worker.set_interval(value)
        self.statusBar().showMessage(f"Interval set to {value} s", 3000)

    def refresh_now(self):
        if self.paused:
            self.statusBar().showMessage("Monitoring is paused, resume it to refresh", 4000)
            return
        if self.worker is None:
            return
        self.worker.request_refresh()
        self.statusBar().showMessage("Request started", 3000)

    def clear_history(self):
        reply = QMessageBox.question(
            self,
            "Clear history",
            "Remove all stored balance records? This cannot be undone.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        self.tracker.clear()
        self.refresh_history()
        self.refresh_statistics()
        self.refresh_overview()
        self.statusBar().showMessage("History cleared", 4000)

    def open_settings(self):
        self._open_settings_dialog()

    def _open_settings_dialog(self):
        dialog = SettingsDialog(self.settings, self.key_store.load(), self)
        if not dialog.exec_():
            return
        new_settings = dialog.settings()
        action, key = dialog.key_action()
        profile_changed = False
        if action == SET_KEY:
            if self.key_store.save(key):
                profile_changed = self._loader.replace(key)
            else:
                QMessageBox.warning(self, "Key not saved", "The API key file could not be updated.")
        elif action == CLEAR_KEY:
            if self.key_store.clear():
                profile_changed = self._loader.replace("")
            else:
                QMessageBox.warning(self, "Key not removed", "The API key file could not be removed.")
        if profile_changed:
            self._switch_key_profile()

        theme_changed = new_settings.theme != self.settings.theme
        autostart_changed = new_settings.autostart != self.settings.autostart
        self.settings = new_settings
        self.settings_store.save(self.settings)
        self.tracker.configure(
            persist=self.settings.save_history,
            limit=self.settings.history_limit,
            mode=self.settings.history_mode,
            min_interval=self.settings.history_min_interval,
        )
        self.interval_spin.setValue(self.settings.poll_interval)
        if self.worker is not None:
            self.worker.set_interval(self.settings.poll_interval)

        if autostart_changed:
            if desktop_entry.set_autostart(self.settings.autostart):
                self.statusBar().showMessage(
                    "Autostart enabled" if self.settings.autostart else "Autostart disabled",
                    4000,
                )
            else:
                self.settings.autostart = desktop_entry.is_autostart_enabled()
                self.settings_store.save(self.settings)
                QMessageBox.warning(
                    self,
                    "Autostart",
                    "The autostart entry could not be updated.",
                )

        application = QApplication.instance()
        if application is not None:
            resolved = ThemeManager.apply(application, self.settings.theme)
            if resolved != self._applied_theme or theme_changed:
                self._applied_theme = resolved
                self._refresh_theme_widgets()

        self.refresh_all()
        if profile_changed and self.worker is not None and not self.paused:
            self.worker.request_refresh()
        self.statusBar().showMessage("Settings saved", 4000)

    def _adopt_legacy_history(self):
        key = self._loader.cached
        if not key:
            return
        legacy = HistoryStore()
        if not legacy.path.exists():
            return
        profile = HistoryStore.for_key(key)
        if profile.path.exists():
            return
        profile.save(legacy.load())

    def _switch_key_profile(self):
        key = self._loader.cached
        self.tracker.switch_store(HistoryStore.for_key(key))
        self.last_info = None
        state = self.state_store.load()
        state.pop("last_snapshot", None)
        state.pop("fingerprint", None)
        if key:
            state["fingerprint"] = key_fingerprint(key)
        self.state_store.save(state)
        self.refresh_all()
        self.refresh_tooltip()
        self.statusBar().showMessage("API key changed, history profile reset", 5000)

    def _refresh_theme_widgets(self):
        self._apply_theme_colors()
        self.refresh_all()

    def show_help(self):
        help_dialog(self).exec_()

    def show_about(self):
        about_dialog(self).exec_()

    def create_menu_entry(self):
        if desktop_entry.create_menu_entry():
            self.statusBar().showMessage("Menu entry created", 4000)
            return
        QMessageBox.warning(self, "Menu entry", "The menu entry could not be created.")

    def create_desktop_shortcut(self):
        if desktop_entry.create_desktop_entry():
            self.statusBar().showMessage("Desktop shortcut created", 4000)
            return
        QMessageBox.warning(self, "Desktop shortcut", "The desktop shortcut could not be created.")

    def remove_launchers(self):
        removed = []
        if desktop_entry.remove_menu_entry():
            removed.append("menu entry")
        if desktop_entry.remove_desktop_entry():
            removed.append("desktop shortcut")
        if removed:
            self.statusBar().showMessage(f"Removed: {', '.join(removed)}", 4000)
            return
        self.statusBar().showMessage("No launchers created by this application were found", 4000)

    def apply_theme_change(self, resolved: str):
        if not resolved or resolved == self._applied_theme:
            return
        application = QApplication.instance()
        if application is None:
            return
        ThemeManager.apply(application, resolved)
        self._applied_theme = resolved
        self._refresh_theme_widgets()
        self.theme_changed.emit(resolved)

    def refresh_all(self):
        self.refresh_overview()
        self.refresh_history()
        self.refresh_statistics()
        self.refresh_key_info()

    def refresh_overview(self):
        info = self.last_info
        self._refresh_status_bar()
        self._refresh_notice()
        if info is None:
            for label in (self.limit_value, self.spent_value, self.remaining_value):
                label.setText("--")
            self.usage_value.setText("--")
            self.usage_progress.setFormat("--")
            self.usage_progress.setValue(0)
            self.usage_progress.setStyleSheet(
                ThemeManager.progress_style(ThemeManager.colors()["selection"])
            )
            return

        if info.limit is None:
            self.limit_value.setText("Unlimited")
        else:
            self.limit_value.setText(format_money(info.limit, True))
        self.spent_value.setText(format_money(info.spent, True))
        if info.remaining is not None:
            self.remaining_value.setText(format_money(info.remaining, True))
        else:
            self.remaining_value.setText("--")
        percent = info.usage_percent
        self.usage_value.setText(format_percent(percent))
        self.usage_progress.setFormat(format_percent(percent) if percent is not None else "--")
        if percent is None:
            self.usage_progress.setValue(0)
        else:
            self.usage_progress.setValue(int(round(percent)))
        self.usage_progress.setStyleSheet(ThemeManager.progress_style(_usage_color(percent)))
        self.overview_period.setText(self._period_label(info))
        self.overview_note.setStyleSheet("")
        self.overview_note.setText(self._overview_note_text(info))
        self.overview_panel.setVisible(True)

    @staticmethod
    def _period_label(info: KeyInfo) -> str:
        period = humanize_period(info.reset_period)
        return f"period: {period.lower()}" if period != "--" else "period: not reported"

    @staticmethod
    def _overview_note_text(info: KeyInfo) -> str:
        pairs = []
        if info.reset_period:
            pairs.append(f"Reset period: {humanize_period(info.reset_period)}")
        if info.fetched_at:
            pairs.append(f"Updated: {format_timestamp(info.fetched_at)}")
        if info.usage_total is not None:
            pairs.append(f"Total for the key: {format_money(info.usage_total, True)}")
        return " | ".join(pairs)

    def _apply_theme_colors(self):
        c = ThemeManager.colors()
        self.status_dot.setStyleSheet(ThemeManager.dot_style(c["fg_medium"]))
        for key, value in self._metric_values.items():
            value.setStyleSheet(
                f"QLabel {{ color: {c['fg_light']}; font-size: 22px;"
                f" font-weight: bold; background: transparent; }}"
            )
        for key, caption in self._metric_captions.items():
            caption.setStyleSheet(
                f"QLabel {{ color: {c[self._metric_colors[key]]}; background: transparent; }}"
            )
        self.stats_bar.restyle()
        self.usage_progress.setStyleSheet(
            ThemeManager.progress_style(c["selection"])
        )
        self._apply_pause_ui()

    def _refresh_notice(self):
        info = self.last_info
        if info is None or info.limit is None or info.remaining is None:
            return
        if info.remaining < -0.004:
            self._show_notice(
                f"Alert: the key is over the limit by "
                f"{format_money(abs(info.remaining), True)}. Requests are blocked.",
                "error",
            )
            return
        threshold = round(max(1.0, info.limit * 0.1), 4)
        if 0.0 <= info.remaining <= threshold:
            self._show_notice(
                f"Low balance: {format_money(info.remaining, True)} left of "
                f"{format_money(info.limit, True)}.",
                "warning",
            )
            return
        if not info.enabled:
            self._show_notice("The key is disabled on the server.", "error")
            return
        self._show_notice("", None)

    def _show_notice(self, text: str, kind):
        c = ThemeManager.colors()
        if not text:
            self.notice_label.setVisible(False)
            return
        color = ModernStyle.DANGER if kind == "error" else c["accent_yellow"]
        self.notice_label.setText(text)
        self.notice_label.setStyleSheet(
            f"QLabel {{ color: {color}; font-weight: bold; background: transparent; }}"
        )
        self.notice_label.setVisible(True)

    def _refresh_status_bar(self):
        info = self.last_info
        if info is None:
            self.stats_bar.update_stats("--", "--", "--")
            return
        remaining = info.remaining
        if remaining is None and info.limit is not None:
            remaining = max(info.limit - info.spent, 0.0)
        self.stats_bar.update_stats(
            format_money(remaining, True),
            format_money(info.spent, True),
            format_percent(info.usage_percent),
        )

    def refresh_history(self):
        entries = self.tracker.entries
        entries.reverse()
        self.history_table.setRowCount(len(entries))
        success = QBrush(QColor(ThemeManager.colors()["accent_green"]))
        warning = QBrush(QColor(ThemeManager.colors()["accent_yellow"]))
        text_brush = QBrush(QColor(ThemeManager.colors()["fg_light"]))
        for row, entry in enumerate(entries):
            values = (
                format_timestamp(entry.timestamp),
                format_money(entry.previous, True),
                format_money(entry.current, True),
                format_signed_money(entry.difference),
            )
            for column, text in enumerate(values):
                item = QTableWidgetItem(text)
                if column >= 1:
                    item.setTextAlignment(int(Qt.AlignRight | Qt.AlignVCenter))
                if column == 3:
                    if entry.difference > 0:
                        item.setForeground(success)
                    elif entry.difference < 0:
                        item.setForeground(warning)
                    else:
                        item.setForeground(text_brush)
                self.history_table.setItem(row, column, item)
        self.history_count.setText(f"{len(entries)} records")
        self.clear_history_button.setEnabled(bool(entries))
        self.history_note.setText(self._history_note_text(self.tracker.statistics()))

    def refresh_statistics(self):
        stats = self.tracker.statistics()
        records = stats["records"]
        self.covered_value.setText(
            humanize_duration(stats["window_seconds"]) if records else "--"
        )
        self.spent_in_window_value.setText(
            format_money(stats["spent"], True) if records else "--"
        )
        self.per_minute_value.setText(format_rate(stats["per_minute"]))
        self.per_hour_value.setText(format_rate(stats["per_hour"]))
        self.statistics_note.setTextFormat(Qt.PlainText)
        self.statistics_note.setText(self._statistics_observed_text(stats))
        self.statistics_api_note.setText(self._statistics_server_text())

    @staticmethod
    def _moment_text(moment) -> str:
        if moment is None:
            return "--"
        return moment.strftime("%d.%m.%Y %H:%M")

    @classmethod
    def _window_text(cls, stats: dict) -> str:
        return (
            f"{cls._moment_text(stats['first'])} - {cls._moment_text(stats['last'])}"
            f" ({humanize_duration(stats['window_seconds'])})"
        )

    @classmethod
    def _history_note_text(cls, stats: dict) -> str:
        records = stats["records"]
        if not records:
            return (
                "No records yet. A record is written when the remaining balance changes "
                "between two polls."
            )
        if records < 2:
            return (
                f"Single record at {cls._moment_text(stats['first'])}: "
                "there is nothing to compare yet."
            )
        return (
            f"Window: {cls._window_text(stats)}"
            f" | {records} records, {stats['events']} balance changes"
            f" | spent in the window: {format_money(stats['spent'], True)}\n"
            f"Average over the window: {format_rate(stats['per_minute'])} per minute,"
            f" {format_rate(stats['per_hour'])} per hour."
        )

    @classmethod
    def _statistics_observed_text(cls, stats: dict) -> str:
        records = stats["records"]
        if not records:
            return (
                "No records yet. The window and the averages appear after the second poll "
                "with a changed balance."
            )
        if records < 2:
            return (
                f"Single record at {cls._moment_text(stats['first'])}: "
                "the window and the averages appear after the second record."
            )
        return (
            f"Window: {cls._window_text(stats)}, {records} records,"
            f" {stats['events']} balance changes."
            " The values cover only what the application observed while running:"
            " gaps, paused monitoring and cleared history are not counted."
        )

    def _statistics_server_text(self) -> str:
        info = self.last_info
        if info is None:
            return "Server figures: no data yet."
        period = humanize_period(info.reset_period)
        spent = format_money(info.spent, True)
        if period == "--":
            return f"Server: spent {spent}."
        return f"Server: spent {spent} in the current {period.lower()} period."

    def refresh_key_info(self):
        key = self.key_store.load()
        self.key_value.setText(mask_key(key) if key else "not set")
        info = self.last_info
        if info is None:
            for label in (
                self.name_value,
                self.key_status_value,
                self.hash_value,
                self.created_value,
                self.updated_value,
                self.reset_value,
                self.free_tier_value,
                self.limit_info_value,
                self.usage_monthly_value,
                self.remaining_info_value,
                self.usage_total_value,
                self.last_request_value,
            ):
                label.setText("--")
            return
        self.name_value.setText(info.name or "--")
        self.key_name_label.setText(
            f"{info.name} | {info.status}" if info.name else (info.status or "No key")
        )
        self.key_status_value.setText(info.status or "--")
        self._paint_state(self.key_status_value, info.enabled)
        self.hash_value.setText(shorten_hash(info.key_hash))
        self.created_value.setText(format_datetime_text(info.created_at))
        self.updated_value.setText(format_datetime_text(info.updated_at))
        self.reset_value.setText(humanize_period(info.reset_period))
        self.free_tier_value.setText("Yes" if info.free_tier else "No")
        self.limit_info_value.setText(
            "Unlimited" if info.limit is None else format_money(info.limit, True)
        )
        self.usage_monthly_value.setText(
            f"{format_money(info.spent, True)}"
            + ("" if info.usage_percent is None
               else f" ({format_percent(info.usage_percent)} of the limit)")
        )
        self.remaining_info_value.setText(
            "--" if info.remaining is None else format_money(info.remaining, True)
        )
        self.usage_total_value.setText(
            format_money(info.usage_total if info.usage_total is not None else info.spent, True)
        )
        self.last_request_value.setText(format_timestamp(info.fetched_at))

    @staticmethod
    def _paint_state(label: QLabel, enabled: bool):
        c = ThemeManager.colors()
        color = c["accent_green"] if enabled else ModernStyle.DANGER
        label.setStyleSheet(
            f"QLabel {{ color: {color}; font-weight: bold; background: transparent; }}"
        )

    def tooltip_lines(self):
        info = self.last_info
        error = self._last_error
        lines = []
        if info is None:
            lines.append(("No data received yet", "muted"))
        else:
            if info.name:
                lines.append((f"Key: {info.name} | {info.status or 'Unknown'}", "muted"))
            limit = info.limit
            remaining = info.remaining
            if remaining is None and limit is not None:
                remaining = max(limit - info.spent, 0.0)
            if limit is None:
                lines.append((f"Spent: {format_money(info.spent, True)}", "value"))
            else:
                lines.append(
                    (
                        f"Limit: {format_money(limit, True)}"
                        f" | Spent: {format_money(info.spent, True)}"
                        f" | Left: {format_money(remaining, True)}",
                        "value",
                    )
                )
            percent = info.usage_percent
            if percent is not None:
                lines.append(
                    (
                        f"Usage: {format_percent(percent)} of the limit used",
                        "usage",
                    )
                )
            if info.reset_period:
                lines.append((f"Reset: {humanize_period(info.reset_period)}", "muted"))
            if info.fetched_at:
                lines.append((f"Updated: {format_timestamp(info.fetched_at)}", "muted"))
        if error:
            lines.append((f"Error: {error}", "error"))
        if self.paused:
            lines.append(("Paused", "paused"))
        else:
            lines.append((f"Next poll in {max(0, int(self._countdown))} s", "muted"))
        return lines

    def tooltip_state(self) -> str:
        if self.paused:
            return "paused"
        if self._last_error:
            return "error"
        if self.last_info is not None:
            return "running"
        return "unknown"

    def tooltip_summary(self) -> str:
        return "\n".join(text for text, _ in self.tooltip_lines())

    def menu_balance(self) -> str:
        info = self.last_info
        if info is None:
            return "No data received yet"
        limit = info.limit
        remaining = info.remaining
        if remaining is None and limit is not None:
            remaining = max(limit - info.spent, 0.0)
        if limit is None:
            return f"Limit: unlimited | Spent: {format_money(info.spent, True)}"
        return (
            f"Limit: {format_money(limit, True)}"
            f" | Spent: {format_money(info.spent, True)}"
            f" | Left: {format_money(remaining, True)}"
        )

    def refresh_tooltip(self):
        self.tooltip_changed.emit(self.tooltip_summary())
        self.tooltip_balance_changed.emit(self.menu_balance())
        self.tooltip_state_changed.emit(self.tooltip_state())

    def show_and_raise(self):
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    def quit_application(self):
        self._quitting = True
        self.quit_requested.emit()

    def closeEvent(self, event):
        if self._quitting:
            self._save_state()
            event.accept()
            return
        event.ignore()
        self._save_state()
        self.hide()
        if not self._tray_hint_shown:
            self._tray_hint_shown = True
            self.notify_requested.emit(
                "Smart Limit Monitor",
                "The application keeps running in the system tray.",
            )
