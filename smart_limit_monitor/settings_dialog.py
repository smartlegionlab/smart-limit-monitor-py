# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .storage import (
    MAX_HISTORY_LIMIT,
    MAX_HISTORY_MIN_INTERVAL,
    MAX_POLL_INTERVAL,
    MIN_HISTORY_LIMIT,
    MIN_HISTORY_MIN_INTERVAL,
    MIN_POLL_INTERVAL,
    Settings,
)
from .theme import ThemeManager
from .utils import mask_key
from .widgets import make_button

KEEP_KEY = "keep"
SET_KEY = "set"
CLEAR_KEY = "clear"


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, stored_key: str = "", parent: QWidget = None):
        super().__init__(parent)
        self._settings = settings.normalized()
        self._stored_key = (stored_key or "").strip()
        self._clear_requested = False

        self.setWindowTitle("Settings")
        self.setMinimumWidth(620)
        self.setModal(True)
        self.setStyleSheet(ThemeManager.input_style() + ThemeManager.groupbox_style())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        header = QLabel("<h3 style='margin:2px 0;'>Settings</h3>")
        header.setTextFormat(Qt.RichText)
        layout.addWidget(header)

        layout.addWidget(self._build_security_group())
        layout.addWidget(self._build_monitoring_group())
        layout.addWidget(self._build_history_group())
        layout.addWidget(self._build_appearance_group())
        layout.addStretch(1)
        layout.addLayout(self._build_buttons())

    def _build_security_group(self) -> QGroupBox:
        group = QGroupBox("API key")
        box = QVBoxLayout()
        box.setSpacing(8)

        stored = mask_key(self._stored_key) if self._stored_key else "not set"
        self.stored_label = QLabel(f"Stored key: {stored}")
        self.stored_label.setObjectName("muted")
        box.addWidget(self.stored_label)

        self.key_edit = QLineEdit()
        self.key_edit.setEchoMode(QLineEdit.Password)
        self.key_edit.setPlaceholderText("Enter a new key to replace the stored one")
        box.addWidget(self.key_edit)

        row = QHBoxLayout()
        self.show_key = QCheckBox("Show key")
        self.show_key.toggled.connect(self._toggle_key_visibility)
        row.addWidget(self.show_key)
        row.addStretch(1)
        self.remove_button = make_button("Remove stored key", "danger", parent=self)
        self.remove_button.setEnabled(bool(self._stored_key))
        self.remove_button.clicked.connect(self._on_remove_key)
        row.addWidget(self.remove_button)
        box.addLayout(row)

        hint = QLabel(
            "The key is stored in ~/.config/smart-limit-monitor/key with mode 600.\n"
            "Requests send it only to https://routerai.ru/api/v1/key, it never reaches logs."
        )
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        box.addWidget(hint)

        group.setLayout(box)
        return group

    def _build_monitoring_group(self) -> QGroupBox:
        group = QGroupBox("Monitoring")
        form = QFormLayout()
        form.setSpacing(10)

        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(MIN_POLL_INTERVAL, MAX_POLL_INTERVAL)
        self.interval_spin.setSuffix(" s")
        self.interval_spin.setValue(self._settings.poll_interval)
        form.addRow("Poll interval", self.interval_spin)

        self.notifications_check = QCheckBox("Show balance notifications")
        self.notifications_check.setChecked(self._settings.notifications)
        form.addRow("", self.notifications_check)

        self.autostart_check = QCheckBox("Start with the system")
        self.autostart_check.setChecked(self._settings.autostart)
        form.addRow("", self.autostart_check)

        group.setLayout(form)
        return group

    def _build_history_group(self) -> QGroupBox:
        group = QGroupBox("History")
        form = QFormLayout()
        form.setSpacing(10)

        self.history_mode_combo = QComboBox()
        self.history_mode_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLength)
        self.history_mode_combo.setMinimumContentsLength(18)
        self.history_mode_combo.addItems(
            [
                "Limit and rotate",
                "Keep until cleared",
                "Do not record",
            ]
        )
        self.history_mode_combo.setToolTip(
            "Limit and rotate drops the oldest records above the maximum length.\n"
            "Keep until cleared stores every change.\n"
            "Do not record keeps history in memory only until exit."
        )
        self.history_mode_combo.setCurrentIndex(
            {"limit": 0, "keep": 1, "off": 2}.get(self._settings.history_mode, 0)
        )
        self.history_mode_combo.currentIndexChanged.connect(self._on_history_mode_changed)
        form.addRow("Mode", self.history_mode_combo)

        self.history_limit_spin = QSpinBox()
        self.history_limit_spin.setRange(MIN_HISTORY_LIMIT, MAX_HISTORY_LIMIT)
        self.history_limit_spin.setSuffix(" records")
        self.history_limit_spin.setValue(self._settings.history_limit)
        form.addRow("Maximum length", self.history_limit_spin)

        self.history_interval_spin = QSpinBox()
        self.history_interval_spin.setRange(MIN_HISTORY_MIN_INTERVAL, MAX_HISTORY_MIN_INTERVAL)
        self.history_interval_spin.setSuffix(" min")
        self.history_interval_spin.setSpecialValueText("every change")
        self.history_interval_spin.setValue(self._settings.history_min_interval)
        form.addRow("Minimum gap", self.history_interval_spin)

        hint = QLabel(
            "History is stored per API key, changing the key starts empty.\n"
            "Do not record keeps records in memory only until exit."
        )
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        form.addRow("", hint)

        self._on_history_mode_changed(self.history_mode_combo.currentIndex())

        group.setLayout(form)
        return group

    def _build_appearance_group(self) -> QGroupBox:
        group = QGroupBox("Appearance")
        form = QFormLayout()
        form.setSpacing(10)
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["System", "Light", "Dark"])
        index = {"system": 0, "light": 1, "dark": 2}.get(self._settings.theme, 0)
        self.theme_combo.setCurrentIndex(index)
        form.addRow("Theme", self.theme_combo)
        group.setLayout(form)
        return group

    def _build_buttons(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch(1)
        cancel = make_button("Cancel", "default", parent=self, min_width=110)
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        self.save_button = make_button("Save", "primary", parent=self, min_width=110)
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self.accept)
        row.addWidget(self.save_button)
        return row

    def _toggle_key_visibility(self, visible: bool):
        mode = QLineEdit.Normal if visible else QLineEdit.Password
        self.key_edit.setEchoMode(mode)

    def _on_remove_key(self):
        if not self._clear_requested:
            self._clear_requested = True
            self.remove_button.setText("Keep stored key")
            self.stored_label.setText("Stored key: will be removed on save")
            self.key_edit.setEnabled(False)
            self.key_edit.clear()
            return
        self._clear_requested = False
        self.remove_button.setText("Remove stored key")
        stored = mask_key(self._stored_key) if self._stored_key else "not set"
        self.stored_label.setText(f"Stored key: {stored}")
        self.key_edit.setEnabled(True)

    def _on_history_mode_changed(self, index: int):
        self.history_limit_spin.setEnabled(index == 0)
        self.history_interval_spin.setEnabled(index in (0, 1))
        tooltip = "" if index in (0, 1) else "History recording is disabled"
        self.history_limit_spin.setToolTip(tooltip)
        self.history_interval_spin.setToolTip(tooltip)

    def key_action(self) -> tuple:
        text = self.key_edit.text().strip()
        if self._clear_requested:
            return CLEAR_KEY, ""
        if text:
            return SET_KEY, text
        return KEEP_KEY, ""

    def settings(self) -> Settings:
        mode = ["limit", "keep", "off"][self.history_mode_combo.currentIndex()]
        return Settings(
            poll_interval=self.interval_spin.value(),
            save_history=mode != "off",
            history_mode=mode,
            history_limit=self.history_limit_spin.value(),
            history_min_interval=self.history_interval_spin.value(),
            notifications=self.notifications_check.isChecked(),
            autostart=self.autostart_check.isChecked(),
            theme=["system", "light", "dark"][self.theme_combo.currentIndex()],
        ).normalized()

    def keyPressEvent(self, event):
        if event.key() in (16777220, 16777221) and isinstance(self.focusWidget(), QLineEdit):
            self.accept()
            return
        super().keyPressEvent(event)

    def accept(self):
        action, key = self.key_action()
        if action == SET_KEY and not key.startswith("sk-"):
            reply = QMessageBox.question(
                self,
                "Unusual key format",
                "The key does not start with 'sk-'. Save it anyway?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                return
        super().accept()
