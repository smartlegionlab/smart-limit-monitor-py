# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from datetime import datetime

import pytest

from smart_limit_monitor import icons
from smart_limit_monitor.api_client import KeyInfo
from smart_limit_monitor.main_window import MainWindow
from smart_limit_monitor.settings_dialog import CLEAR_KEY, KEEP_KEY, SET_KEY, SettingsDialog
from smart_limit_monitor.storage import (
    HistoryStore,
    KeyStore,
    Settings,
    SettingsStore,
    StateStore,
)
from smart_limit_monitor.theme import ThemeManager
from smart_limit_monitor.tray_icon import TrayIcon


@pytest.fixture
def window(qt_app, isolated_dirs):
    ThemeManager.apply(qt_app, "dark")
    main = MainWindow()
    yield main
    main._quitting = True
    main.shutdown()
    main.deleteLater()


def test_window_builds(window):
    assert window.tabs.count() == 4
    assert window.tabs.tabText(0) == "Overview"
    assert window.history_table.columnCount() == 4
    assert window.interval_spin.value() == 60
    assert window.balance_label.text() == "--"


def test_snapshot_updates_view(window):
    window._on_snapshot(KeyInfo(limit=100, remaining=95.98, spent=4.02, name="k",
                                status="Active", fetched_at=datetime.now().isoformat()))
    window._flush_pending()
    assert window.limit_value.text() == "100\u20bd"
    assert window.balance_label.text() == "95.98\u20bd"
    assert window.remaining_value.text() == "95.98\u20bd"
    assert window.usage_progress.value() == 4
    tooltips = []
    balances = []
    window.tooltip_changed.connect(tooltips.append)
    window.tooltip_balance_changed.connect(balances.append)
    window.refresh_tooltip()
    assert balances[-1] == (
        "Limit: 100\u20bd | Spent: 4.02\u20bd | Left: 95.98\u20bd"
    )
    text = tooltips[-1]
    assert text.startswith("Key: k | Active")
    assert "Total for the key" not in text
    assert "Limit: 100\u20bd" in text
    assert "Spent: 4.02\u20bd" in text
    assert "Left: 95.98\u20bd" in text
    assert "\u20bd" in text and "used" in text
    assert "Next poll in" in text
    plain = window.tooltip_summary()
    assert "<" not in plain and ">" not in plain
    assert "Limit: 100\u20bd" in plain
    assert window.history_table.rowCount() == 1


def test_error_keeps_last_values(window):
    info = KeyInfo(limit=100, remaining=95.98, spent=4.02, fetched_at=datetime.now().isoformat())
    window._on_snapshot(info)
    window._flush_pending()
    window._on_error("net", "timeout")
    assert window.balance_label.text() == "95.98\u20bd"
    assert "timeout" in window.overview_note.text()


def test_pause_toggle(window):
    window.toggle_pause()
    assert window.paused is True
    assert window.pause_button.text() == "Resume"
    assert not window.pause_button.icon().isNull()
    assert not icons.state_icon("running").isNull()
    assert not icons.state_icon("paused").isNull()
    window.toggle_pause()
    assert window.paused is False
    assert window.pause_button.text() == "Pause"


def test_interval_apply(window):
    window.interval_spin.setValue(300)
    window.apply_interval()
    assert SettingsStore().load().poll_interval == 300


def test_clear_history(window, qt_app, monkeypatch):
    from PyQt5.QtWidgets import QMessageBox

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
    window._on_snapshot(KeyInfo(limit=100, remaining=90, spent=10,
                                fetched_at=datetime.now().isoformat()))
    window._flush_pending()
    assert window.history_table.rowCount() == 1
    window.clear_history()
    assert window.history_table.rowCount() == 0


def test_unlimited_key(window):
    window._on_snapshot(KeyInfo(limit=None, remaining=None, spent=3.0,
                                fetched_at=datetime.now().isoformat()))
    window._flush_pending()
    assert window.limit_value.text() == "Unlimited"
    assert window.usage_value.text() == "--"


def test_settings_dialog_roundtrip(qt_app):
    dialog = SettingsDialog(Settings(poll_interval=90), "sk-abcdefgh")
    assert dialog.interval_spin.value() == 90
    assert dialog.key_action() == (KEEP_KEY, "")
    dialog.key_edit.setText("sk-new")
    assert dialog.key_action() == (SET_KEY, "sk-new")
    dialog.key_edit.clear()
    dialog._on_remove_key()
    assert dialog.key_action() == (CLEAR_KEY, "")
    result = dialog.settings()
    assert result.poll_interval == 90
    dialog.deleteLater()


def test_tray_menu(qt_app):
    tray = TrayIcon()
    assert tray.tooltip() == "Smart Limit Monitor | N/A\nNo data"
    tray.set_tooltip("Limit: 100\u20bd\nLeft: 95.98\u20bd")
    assert "95.98" in tray.tooltip()
    assert tray.tooltip().startswith("Smart Limit Monitor | N/A\n")
    tray.set_state("paused")
    assert tray.tooltip().startswith("Smart Limit Monitor | PAUSED\n")
    tray.set_countdown(42)
    assert tray._interval_action.text() == "Polling: next in 42 s"
    assert tray._title_action.text() == "Smart Limit Monitor"
    assert tray._title_action.font().bold()
    tray.set_status_line("running")
    assert tray._status_action.text() == "Monitoring"
    assert not tray._status_action.icon().isNull()
    tray.set_status_line("error")
    assert tray._status_action.text() == "Connection error"
    tray.set_balance_line("Left: 82\u20bd of 100\u20bd (18.0% used)")
    assert "82" in tray._balance_action.text()
    assert tray.state() == "error"
    tray.set_paused(True)
    assert tray._pause_action.text() == "Resume monitoring"
    assert tray.state() == "paused"
    tray.set_paused(False)
    assert tray._pause_action.text() == "Pause monitoring"
    assert tray.state() == "running"
    tray.deleteLater()


def test_dialogs_render(qt_app):
    from smart_limit_monitor.dialogs import about_dialog, help_dialog

    about = about_dialog()
    assert about.browser.toPlainText()
    help_window = help_dialog()
    assert "Settings" in help_window.browser.toPlainText()
    about.deleteLater()
    help_window.deleteLater()


def test_state_persistence(qt_app, isolated_dirs):
    ThemeManager.apply(qt_app, "dark")
    first = MainWindow()
    first._on_snapshot(KeyInfo(limit=100, remaining=80, spent=20,
                               fetched_at=datetime.now().isoformat()))
    first._flush_pending()
    first.toggle_pause()
    first._quitting = True
    first.shutdown()
    second = MainWindow()
    assert second.paused is True
    assert second.last_info is not None
    assert second.last_info.remaining == 80
    second._quitting = True
    second.shutdown()
    KeyStore().clear()
    HistoryStore().clear()


def test_daily_key_shows_period_spent(window):
    window._on_snapshot(KeyInfo(limit=100, remaining=100, spent=0.0, usage_daily=0.0,
                                usage_monthly=43.0, reset_period="daily",
                                fetched_at=datetime.now().isoformat()))
    window._flush_pending()
    assert window.spent_value.text() == "0\u20bd"
    assert window.balance_label.text() == "100\u20bd"
    assert window.usage_progress.value() == 0
    assert window.overview_period.text() == "period: daily"


def test_overview_shows_period_details_only(window):
    window._on_snapshot(KeyInfo(limit=100, remaining=95.98, spent=4.02, name="prod",
                                status="Active", usage_monthly=43.0, usage_total=812.5,
                                reset_period="daily", fetched_at=datetime.now().isoformat()))
    window._flush_pending()
    note = window.overview_note.text()
    assert "Reset period" in note and "Daily" in note
    assert "Updated" in note
    assert "This month" not in note
    assert "Total for the key" in note
    assert "Hash" not in note and "Status" not in note


def test_statistics_split_observed_and_server(window):
    window._on_snapshot(KeyInfo(limit=100, remaining=90.0, spent=10.0,
                                usage_monthly=43.0, usage_total=812.5, reset_period="daily",
                                fetched_at=datetime.now().isoformat()))
    window._flush_pending()
    server = window.statistics_api_note.text()
    assert "Server" in server and "10\u20bd" in server and "daily" in server
    observed = window.statistics_note.text()
    assert "registered" not in observed.lower()
    assert "top ups" not in observed.lower()
    assert "Window" in observed or "No records" in observed or "Single record" in observed


def test_history_note_reports_window_and_rate(window):
    window._on_snapshot(KeyInfo(limit=100, remaining=90.0, spent=10.0, reset_period="daily",
                                fetched_at=datetime.now().isoformat()))
    window._flush_pending()
    window._on_snapshot(KeyInfo(limit=100, remaining=85.0, spent=15.0, reset_period="daily",
                                fetched_at=datetime.now().isoformat()))
    window._flush_pending()
    note = window.history_note.text()
    assert "Window:" in note
    assert "spent in the window" in note
    assert "5\u20bd" in note
    assert "per minute" in note and "per hour" in note
    assert "Observed spending" not in note


def test_statistics_cards_shrink_to_single_record(window):
    window._on_snapshot(KeyInfo(limit=100, remaining=90.0, spent=10.0, reset_period="daily",
                                fetched_at=datetime.now().isoformat()))
    window._flush_pending()
    assert window.spent_in_window_value.text() == "0\u20bd"
    assert window.per_minute_value.text() == "--"
    assert window.per_hour_value.text() == "--"
    window._on_snapshot(KeyInfo(limit=100, remaining=85.0, spent=15.0, reset_period="daily",
                                fetched_at=datetime.now().isoformat()))
    window._flush_pending()
    assert window.spent_in_window_value.text() == "5\u20bd"
    assert window.covered_value.text() != "--"


def test_stale_snapshot_is_dropped(qt_app, isolated_dirs):
    ThemeManager.apply(qt_app, "dark")
    info = KeyInfo(limit=100, remaining=40, spent=60.0, reset_period="daily",
                   fetched_at="2026-01-01T10:00:00")
    state = StateStore()
    state.save({"paused": False, "last_snapshot": info.to_dict()})
    window = MainWindow()
    assert window.last_info is None
    window._quitting = True
    window.shutdown()
    window.deleteLater()
