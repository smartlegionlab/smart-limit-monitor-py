# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QPushButton

from .theme import ModernStyle, ThemeManager

VARIANTS = {
    "default": ("bg_button", "bg_button_hover", "fg_light"),
    "primary": ("selection", "hover", None),
    "success": (None, None, None),
    "danger": (None, None, None),
    "warning": (None, None, None),
}


def _colors(variant: str, theme: dict) -> tuple:
    if variant == "primary":
        return theme["selection"], theme["hover"], "#ffffff"
    if variant == "success":
        return ModernStyle.SUCCESS, ModernStyle.SUCCESS_HOVER, "#ffffff"
    if variant == "danger":
        return ModernStyle.DANGER, ModernStyle.DANGER_HOVER, "#ffffff"
    if variant == "warning":
        return ModernStyle.WARNING, "#e0a800", "#14171b"
    return theme["bg_button"], theme["bg_button_hover"], theme["fg_light"]


def apply_button_variant(button: QPushButton, variant: str = "default"):
    theme = ThemeManager.colors()
    background, hover, foreground = _colors(variant, theme)
    button.setStyleSheet(f"""
        QPushButton {{
            background-color: {background};
            color: {foreground};
            font-weight: bold;
            font-size: 11px;
            padding: 6px 12px;
            border: none;
            border-radius: 4px;
        }}
        QPushButton:hover {{
            background-color: {hover};
        }}
        QPushButton:pressed {{
            background-color: {theme['pressed']};
        }}
        QPushButton:disabled {{
            background-color: {theme['pressed']};
            color: {theme['disabled_fg']};
        }}
    """)
    return button


def make_button(text: str, variant: str = "default", parent=None, min_width: int = 0) -> QPushButton:
    theme = ThemeManager.colors()
    background, hover, foreground = _colors(variant, theme)
    button = QPushButton(text, parent)
    button.setCursor(Qt.PointingHandCursor)
    button.setStyleSheet(f"""
        QPushButton {{
            background-color: {background};
            color: {foreground};
            font-weight: bold;
            font-size: 11px;
            padding: 6px 12px;
            border: none;
            border-radius: 4px;
        }}
        QPushButton:hover {{
            background-color: {hover};
        }}
        QPushButton:pressed {{
            background-color: {theme['pressed']};
        }}
        QPushButton:disabled {{
            background-color: {theme['pressed']};
            color: {theme['disabled_fg']};
        }}
    """)
    if min_width:
        button.setMinimumWidth(min_width)
    return button


class PanelHeader:
    def __init__(self, title: str, parent=None):
        from PyQt5.QtGui import QFont
        from PyQt5.QtWidgets import QHBoxLayout, QLabel, QWidget

        self.widget = QWidget(parent)
        self.widget.setFixedHeight(28)
        layout = QHBoxLayout(self.widget)
        layout.setContentsMargins(2, 0, 2, 0)
        layout.setSpacing(8)
        self.title_label = QLabel(title)
        font = QFont(ModernStyle.FONT_FAMILY, 10)
        font.setBold(True)
        font.setLetterSpacing(QFont.AbsoluteSpacing, 1.2)
        self.title_label.setFont(font)
        self.title_label.setStyleSheet(
            f"QLabel {{ color: {ThemeManager.colors()['fg_medium']}; background: transparent; }}"
        )
        layout.addWidget(self.title_label)
        layout.addStretch()

    def add_widget(self, widget):
        self.widget.layout().addWidget(widget)


class StatsBar:
    def __init__(self, parent=None):
        from PyQt5.QtWidgets import QHBoxLayout, QLabel, QWidget

        self.widget = QWidget(parent)
        layout = QHBoxLayout(self.widget)
        layout.setContentsMargins(8, 2, 8, 2)
        layout.setSpacing(18)
        self.labels = {}
        self.titles = {}
        self.colors = {}
        for key, title, color_key in (
            ("balance", "Balance", "accent_green"),
            ("spent", "Spent", "accent_yellow"),
            ("usage", "Usage", "accent_blue"),
        ):
            container = QWidget()
            box = QHBoxLayout(container)
            box.setContentsMargins(0, 0, 0, 0)
            box.setSpacing(5)
            title_label = QLabel(title)
            title_label.setStyleSheet(
                f"QLabel {{ color: {ThemeManager.colors()[color_key]}; font-size: 10px;"
                f" font-weight: bold; background: transparent; }}"
            )
            box.addWidget(title_label)
            self.titles[key] = title_label
            self.colors[key] = color_key
            value_label = QLabel("--")
            value_label.setStyleSheet(
                f"QLabel {{ color: {ThemeManager.colors()['fg_light']}; font-size: 11px;"
                f" font-weight: bold; background: transparent; }}"
            )
            box.addWidget(value_label)
            layout.addWidget(container)
            self.labels[key] = value_label
        layout.addStretch()

    def restyle(self):
        c = ThemeManager.colors()
        for key, label in self.titles.items():
            label.setStyleSheet(
                f"QLabel {{ color: {c[self.colors[key]]}; font-size: 10px;"
                f" font-weight: bold; background: transparent; }}"
            )
        for label in self.labels.values():
            label.setStyleSheet(
                f"QLabel {{ color: {c['fg_light']}; font-size: 11px;"
                f" font-weight: bold; background: transparent; }}"
            )

    def update_stats(self, balance: str, spent: str, usage: str):
        self.labels["balance"].setText(balance)
        self.labels["spent"].setText(spent)
        self.labels["usage"].setText(usage)
