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
        from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

        self.titles = {}
        self.values = {}
        self.colors = {"balance": "accent_green", "spent": "accent_yellow", "usage": "accent_purple"}
        self.dividers = []
        self.widget = QFrame(parent)
        self.widget.setObjectName("card")
        row = QHBoxLayout(self.widget)
        row.setContentsMargins(14, 8, 14, 8)
        row.setSpacing(10)
        order = ["balance", "spent", "usage"]
        for position, (key, title, color_key) in enumerate(
            (
                ("balance", "BALANCE", "accent_green"),
                ("spent", "SPENT", "accent_yellow"),
                ("usage", "USAGE", "accent_purple"),
            )
        ):
            block = QWidget()
            block.setObjectName("statBlock")
            box = QVBoxLayout(block)
            box.setContentsMargins(0, 0, 0, 0)
            box.setSpacing(2)
            title_label = QLabel(title)
            self._style_title(title_label, color_key)
            value_label = QLabel("--")
            value_label.setWordWrap(True)
            value_label.setMinimumWidth(0)
            self._style_value(value_label)
            box.addWidget(title_label)
            box.addWidget(value_label)
            row.addWidget(block, 1)
            self.titles[key] = title_label
            self.values[key] = value_label
            if position < len(order) - 1:
                divider = QFrame()
                divider.setFrameShape(QFrame.VLine)
                divider.setFixedWidth(1)
                divider.setStyleSheet(
                    f"QFrame {{ background-color: {ThemeManager.colors()['border']};"
                    f" border: none; }}"
                )
                self.dividers.append(divider)
                row.addWidget(divider)

    @staticmethod
    def _style_title(label, color_key: str):
        from PyQt5.QtGui import QFont
        font = QFont(ModernStyle.FONT_FAMILY, 9)
        font.setBold(True)
        font.setLetterSpacing(QFont.AbsoluteSpacing, 1.2)
        label.setFont(font)
        label.setStyleSheet(
            f"QLabel {{ color: {ThemeManager.colors()[color_key]}; background: transparent; }}"
        )

    @staticmethod
    def _style_value(label):
        label.setStyleSheet(
            f"QLabel {{ color: {ThemeManager.colors()['fg_light']}; font-size: 16px;"
            f" font-weight: bold; background: transparent; }}"
        )

    def restyle(self):
        c = ThemeManager.colors()
        for key, label in self.titles.items():
            self._style_title(label, self.colors[key])
        for label in self.values.values():
            self._style_value(label)
        for divider in self.dividers:
            divider.setStyleSheet(
                f"QFrame {{ background-color: {c['border']}; border: none; }}"
            )

    def update_stats(self, balance: str, spent: str, usage: str):
        self.values["balance"].setText(balance)
        self.values["spent"].setText(spent)
        self.values["usage"].setText(usage)
