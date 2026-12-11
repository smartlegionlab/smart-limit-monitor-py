# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from pathlib import Path

from PyQt5.QtGui import QColor, QPalette


class ModernStyle:
    PRIMARY = "#007ACC"
    SECONDARY = "#6c757d"
    SUCCESS = "#2a8f5e"
    SUCCESS_HOVER = "#34a56e"
    DANGER = "#dc3545"
    DANGER_HOVER = "#c82333"
    WARNING = "#ffc107"
    BG_DARK = "#14171b"
    BG_MEDIUM = "#1c1f24"
    BG_LIGHT = "#24262c"
    BG_BUTTON = "#2d3038"
    BG_BUTTON_HOVER = "#3a3f48"
    FG_LIGHT = "#ffffff"
    FG_MEDIUM = "#7f8794"
    FG_DARK = "#82828c"
    BORDER = "#2f343d"
    SELECTION = "#007ACC"
    HOVER = "#2a6fb0"
    PRESSED = "#23262c"
    DISABLED_FG = "#5a606b"
    ACCENT_BLUE = "#4ea1ff"
    ACCENT_GREEN = "#4ee09c"
    ACCENT_PURPLE = "#b07ce8"
    ACCENT_YELLOW = "#ffd166"
    FONT_FAMILY = "Arial"
    FONT_SIZE_NORMAL = 10
    FONT_SIZE_TITLE = 14
    MONOSPACE_FAMILY = "Consolas, Monaco, monospace"

    LIGHT = {
        "bg_dark": "#f2f4f7",
        "bg_medium": "#ffffff",
        "bg_light": "#e8ebef",
        "bg_button": "#e2e6ea",
        "bg_button_hover": "#d4d9df",
        "fg_light": "#1b1f24",
        "fg_medium": "#5d6672",
        "border": "#d0d5dc",
        "hover": "#0b6bcb",
        "selection": "#0b6bcb",
        "pressed": "#cfd5dd",
        "disabled_fg": "#9aa2ad",
        "accent_blue": "#1a73d1",
        "accent_green": "#1f8b4c",
        "accent_purple": "#7a4fd0",
        "accent_yellow": "#a97a12",
    }

    DARK = {
        "bg_dark": BG_DARK,
        "bg_medium": BG_MEDIUM,
        "bg_light": BG_LIGHT,
        "bg_button": BG_BUTTON,
        "bg_button_hover": BG_BUTTON_HOVER,
        "fg_light": FG_LIGHT,
        "fg_medium": FG_MEDIUM,
        "border": BORDER,
        "hover": HOVER,
        "selection": SELECTION,
        "pressed": PRESSED,
        "disabled_fg": DISABLED_FG,
        "accent_blue": ACCENT_BLUE,
        "accent_green": ACCENT_GREEN,
        "accent_purple": ACCENT_PURPLE,
        "accent_yellow": ACCENT_YELLOW,
    }

    @classmethod
    def apply(cls, app):
        palette = QPalette()
        cls.update_palette(app, palette, cls.DARK)
        app.setPalette(palette)
        app.setStyleSheet(cls.stylesheet(cls.DARK))

    @classmethod
    def apply_theme(cls, app, mode: str = "dark") -> str:
        resolved = cls.resolve_mode(app, mode)
        colors = cls.DARK if resolved == "dark" else cls.LIGHT
        palette = QPalette()
        cls.update_palette(app, palette, colors)
        app.setPalette(palette)
        app.setStyleSheet(cls.stylesheet(colors))
        cls._active = resolved
        return resolved

    @staticmethod
    def resolve_mode(app, mode: str) -> str:
        if mode == "light":
            return "light"
        if mode == "dark":
            return "dark"
        return ModernStyle.system_mode()

    @staticmethod
    def system_mode() -> str:
        reader = getattr(ModernStyle, "system_scheme_reader", None)
        if reader is None:
            return "dark"
        try:
            scheme = str(reader() or "").lower()
        except Exception:
            return "dark"
        if "dark" in scheme:
            return "dark"
        if "light" in scheme:
            return "light"
        return "dark"

    @staticmethod
    def install_system_reader():
        reader = getattr(ModernStyle, "system_scheme_reader", None)
        if reader is not None:
            return True
        try:
            from PyQt5.QtCore import QSettings

            settings = QSettings("kdeglobals", QSettings.IniFormat)                 if False else QSettings(str(Path.home() / ".config" / "kdeglobals"),
                                        QSettings.IniFormat)
            value = settings.value("General/ColorScheme") or ""
            if value:
                ModernStyle.system_scheme_reader = lambda: value
                return True
        except Exception:
            pass
        try:
            from PyQt5.QtDBus import QDBusConnection, QDBusMessage

            def read_scheme():
                bus = QDBusConnection.sessionBus()
                message = QDBusMessage.createMethodCall(
                    "org.freedesktop.portal.Desktop",
                    "/org/freedesktop/portal/desktop",
                    "org.freedesktop.portal.Settings",
                    "Read",
                )
                message.setArguments(["org.freedesktop.appearance", "color-scheme"])
                reply = bus.call(message, QDBusConnection.Block, 800)
                arguments = list(getattr(reply, "arguments", []) or [])
                if not arguments:
                    return ""
                value = arguments[0]
                if isinstance(value, (list, tuple)) and value:
                    value = value[0]
                return {0: "default", 1: "dark", 2: "light"}.get(value, "")
        except Exception:
            return False
        ModernStyle.system_scheme_reader = read_scheme
        return True

    @staticmethod
    def update_palette(app, palette: QPalette, c: dict):
        palette.setColor(QPalette.Window, QColor(c["bg_dark"]))
        palette.setColor(QPalette.WindowText, QColor(c["fg_light"]))
        palette.setColor(QPalette.Base, QColor(c["bg_medium"]))
        palette.setColor(QPalette.AlternateBase, QColor(c["bg_light"]))
        palette.setColor(QPalette.ToolTipBase, QColor(c["bg_button"]))
        palette.setColor(QPalette.ToolTipText, QColor(c["fg_light"]))
        palette.setColor(QPalette.Text, QColor(c["fg_light"]))
        palette.setColor(QPalette.Button, QColor(c["bg_button"]))
        palette.setColor(QPalette.ButtonText, QColor(c["fg_light"]))
        palette.setColor(QPalette.BrightText, QColor(255, 80, 80))
        palette.setColor(QPalette.Link, QColor(c["selection"]))
        palette.setColor(QPalette.Highlight, QColor(c["selection"]))
        palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))
        palette.setColor(QPalette.Disabled, QPalette.Text, QColor(c["disabled_fg"]))
        palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(c["disabled_fg"]))
        palette.setColor(QPalette.Disabled, QPalette.WindowText, QColor(c["disabled_fg"]))
        app.setPalette(palette)

    @classmethod
    def card_style(cls, c: dict = None) -> str:
        c = c or cls.DARK
        return (
            f"QFrame#card {{ background-color: {c['bg_medium']};"
            f" border: 1px solid {c['border']}; border-radius: 6px; }}"
        )

    @classmethod
    def progress_style(cls, color: str = None, c: dict = None) -> str:
        c = c or cls.DARK
        color = color or c["selection"]
        return f"""
            QProgressBar {{
                border: 1px solid {c['border']};
                border-radius: 4px;
                text-align: center;
                background-color: {c['bg_medium']};
                color: {c['fg_light']};
                font-size: 11px;
                min-height: 16px;
                max-height: 16px;
            }}
            QProgressBar::chunk {{ background-color: {color}; border-radius: 3px; }}
        """

    @classmethod
    def document_style(cls, c: dict = None) -> str:
        c = c or cls.DARK
        return f"""
            QTextBrowser {{
                background-color: transparent;
                color: {c['fg_light']};
                border: none;
                padding: 0;
                font-size: 12px;
            }}
            QTextBrowser h1 {{ color: {c['selection']}; font-size: 22px; }}
            QTextBrowser h2 {{
                color: {c['accent_green']};
                font-size: 17px;
                border-bottom: 1px solid {c['border']};
                padding-bottom: 4px;
            }}
            QTextBrowser h3 {{ color: {c['fg_light']}; font-size: 14px; }}
            QTextBrowser code {{
                background-color: {c['bg_dark']};
                padding: 2px 5px;
                border-radius: 3px;
                font-family: {cls.MONOSPACE_FAMILY};
            }}
            QTextBrowser table {{ border: 1px solid {c['border']}; }}
            QTextBrowser ul, QTextBrowser ol {{ margin-left: 24px; padding-left: 12px; }}
            QTextBrowser th {{
                background-color: {c['bg_light']};
                color: {c['fg_light']};
                padding: 5px;
            }}
            QTextBrowser td {{ padding: 5px; border: 1px solid {c['border']}; }}
        """

    @classmethod
    def stylesheet(cls, c: dict = None) -> str:
        c = c or cls.DARK
        p = cls
        return f"""
        QMainWindow {{ background-color: {c['bg_dark']}; }}
        QWidget {{ color: {c['fg_light']}; font-family: {p.FONT_FAMILY}; font-size: 13px; }}
        QDialog {{ background-color: {c['bg_dark']}; }}
        QSplitter::handle {{ background-color: {c['bg_dark']}; }}
        QSplitter::handle:horizontal {{ width: 8px; }}
        QSplitter::handle:vertical {{ height: 8px; }}
        QPushButton {{
            background-color: {c['bg_button']};
            color: {c['fg_light']};
            border: 1px solid {c['border']};
            border-radius: 4px;
            padding: 6px 12px;
            font-weight: 500;
            font-size: 12px;
        }}
        QPushButton:hover {{ background-color: {c['bg_button_hover']}; border-color: {c['selection']}; }}
        QPushButton:pressed {{ background-color: {c['pressed']}; }}
        QPushButton:disabled {{ background-color: {c['pressed']}; color: {c['disabled_fg']}; }}
        QPushButton#primary {{
            background-color: {c['selection']};
            color: #ffffff;
            border: 1px solid {c['selection']};
            font-weight: bold;
        }}
        QPushButton#primary:hover {{ background-color: {c['hover']}; border-color: {c['hover']}; }}
        QPushButton#danger {{
            background-color: {p.DANGER};
            color: #ffffff;
            border: 1px solid {p.DANGER};
            font-weight: bold;
        }}
        QPushButton#danger:hover {{ background-color: {p.DANGER_HOVER}; border-color: {p.DANGER_HOVER}; }}
        QPushButton#success {{
            background-color: {p.SUCCESS};
            color: #ffffff;
            border: 1px solid {p.SUCCESS};
            font-weight: bold;
        }}
        QPushButton#success:hover {{ background-color: {p.SUCCESS_HOVER}; border-color: {p.SUCCESS_HOVER}; }}
        QLineEdit, QComboBox, QSpinBox {{
            background-color: {c['bg_medium']};
            border: 1px solid {c['border']};
            border-radius: 4px;
            padding: 5px 10px;
            color: {c['fg_light']};
        }}
        QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border: 1px solid {c['hover']}; }}
        QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{ color: {c['disabled_fg']}; }}
        QComboBox::drop-down {{ border: none; width: 18px; }}
        QComboBox QAbstractItemView {{
            background-color: {c['bg_medium']};
            border: 1px solid {c['border']};
            selection-background-color: {c['selection']};
            color: {c['fg_light']};
        }}
        QCheckBox {{ spacing: 8px; }}
        QCheckBox::indicator {{
            width: 16px;
            height: 16px;
            border: 1px solid {c['border']};
            border-radius: 3px;
            background-color: {c['bg_medium']};
        }}
        QCheckBox::indicator:checked {{ background-color: {c['selection']}; border-color: {c['selection']}; }}
        QTableWidget {{
            background-color: {c['bg_medium']};
            alternate-background-color: {c['bg_light']};
            border: 1px solid {c['border']};
            border-radius: 4px;
            outline: none;
            gridline-color: {c['border']};
            selection-background-color: {c['selection']};
            selection-color: #ffffff;
        }}
        QTableWidget::item {{ padding: 4px; border-bottom: 1px solid {c['border']}; }}
        QTableWidget::item:selected {{ background-color: {c['selection']}; color: #ffffff; }}
        QHeaderView::section {{
            background-color: {c['bg_light']};
            color: {c['fg_medium']};
            padding: 6px;
            border: none;
            border-bottom: 1px solid {c['border']};
            font-weight: bold;
            font-size: 11px;
        }}
        QTabWidget::pane {{
            border: 1px solid {c['border']};
            border-radius: 6px;
            background-color: {c['bg_medium']};
            top: -1px;
        }}
        QTabWidget::tab-bar {{ left: 8px; }}
        QTabBar {{ background: transparent; }}
        QTabBar::tab {{
            background-color: transparent;
            color: {c['fg_medium']};
            padding: 7px 16px;
            margin-right: 4px;
            font-weight: 600;
            font-size: 12px;
            border: none;
            border-bottom: 2px solid transparent;
        }}
        QTabBar::tab:selected {{ color: {c['fg_light']}; border-bottom: 2px solid {c['selection']}; }}
        QTabBar::tab:hover {{ color: {c['fg_light']}; }}
        QTextEdit, QPlainTextEdit {{
            background-color: {c['bg_dark']};
            border: 1px solid {c['border']};
            border-radius: 4px;
            color: {c['fg_medium']};
            padding: 6px;
            selection-background-color: {c['selection']};
        }}
        QFrame#card {{ background-color: {c['bg_medium']}; border: 1px solid {c['border']}; border-radius: 6px; }}
        QWidget#statBlock {{ background: transparent; border: none; }}
        QGroupBox {{
            border: 1px solid {c['border']};
            border-radius: 4px;
            margin-top: 10px;
            padding-top: 10px;
            font-weight: bold;
        }}
        QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 5px; color: {c['fg_light']}; }}
        QMenuBar {{ background-color: {c['bg_dark']}; border-bottom: 1px solid {c['border']}; }}
        QMenuBar::item {{ padding: 5px 10px; border-radius: 4px; background: transparent; }}
        QMenuBar::item:selected {{ background-color: {c['selection']}; }}
        QMenu {{ background-color: {c['bg_medium']}; border: 1px solid {c['border']}; }}
        QMenu::item {{ padding: 5px 20px; }}
        QMenu::item:selected {{ background-color: {c['selection']}; }}
        QMenu::separator {{ height: 1px; background-color: {c['border']}; margin: 4px 8px; }}
        QStatusBar {{ background-color: {c['bg_dark']}; color: {c['fg_medium']}; border-top: 1px solid {c['border']}; }}
        QStatusBar::item {{ border: none; }}
        QLabel {{ background: transparent; }}
        QLabel#muted {{ color: {c['fg_medium']}; }}
        QLabel#error {{ color: {p.DANGER}; }}
        QLabel#success {{ color: {c['accent_green']}; }}
        QLabel#warning {{ color: {c['accent_yellow']}; }}
        QScrollBar:vertical {{ border: none; background-color: {c['bg_dark']}; width: 10px; border-radius: 5px; }}
        QScrollBar::handle:vertical {{ background-color: {c['bg_light']}; border-radius: 5px; min-height: 20px; }}
        QScrollBar::handle:vertical:hover {{ background-color: {c['hover']}; }}
        QScrollBar:horizontal {{ border: none; background-color: {c['bg_dark']}; height: 10px; border-radius: 5px; }}
        QScrollBar::handle:horizontal {{ background-color: {c['bg_light']}; border-radius: 5px; min-width: 20px; }}
        QScrollBar::handle:horizontal:hover {{ background-color: {c['hover']}; }}
        QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
        QToolTip {{
            background-color: {c['bg_medium']};
            color: {c['fg_light']};
            border: 1px solid {c['border']};
            padding: 4px;
        }}
        """


class ThemeManager:
    MODES = ("system", "light", "dark")
    _active = "dark"

    @classmethod
    def active_mode(cls) -> str:
        return cls._active

    @classmethod
    def colors(cls) -> dict:
        return ModernStyle.DARK if cls._active == "dark" else ModernStyle.LIGHT

    @classmethod
    def apply(cls, app, mode: str = "system") -> str:
        ModernStyle.install_system_reader()
        cls._active = ModernStyle.apply_theme(app, mode)
        return cls._active

    @classmethod
    def watch_system(cls, app, callback) -> bool:
        try:
            from PyQt5.QtDBus import QDBusConnection

            bus = QDBusConnection.sessionBus()

            def handler(*args, **kwargs):
                callback(ModernStyle.system_mode())

            connected = bus.connect(
                "org.freedesktop.portal.Desktop",
                "/org/freedesktop/portal/desktop",
                "org.freedesktop.portal.Settings",
                "SettingChanged",
                handler,
            )
            return bool(connected)
        except Exception:
            return False

    @classmethod
    def document_style(cls) -> str:
        return ModernStyle.document_style(cls.colors())

    @classmethod
    def progress_style(cls, color: str) -> str:
        return ModernStyle.progress_style(color, cls.colors())

    @classmethod
    def input_style(cls) -> str:
        c = cls.colors()
        return f"""
            QLineEdit {{
                background-color: {c['bg_medium']};
                border: 1px solid {c['border']};
                border-radius: 4px;
                padding: 5px 10px;
                color: {c['fg_light']};
            }}
            QLineEdit:focus {{ border: 1px solid {c['hover']}; }}
            QLineEdit:disabled {{ color: {c['disabled_fg']}; }}
        """

    @classmethod
    def groupbox_style(cls) -> str:
        c = cls.colors()
        return f"""
            QGroupBox {{
                border: 1px solid {c['border']};
                border-radius: 6px;
                margin-top: 12px;
                padding-top: 12px;
                font-weight: bold;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
                color: {c['accent_blue']};
            }}
        """

    @classmethod
    def dot_style(cls, color: str) -> str:
        return f"background-color: {color}; border-radius: 5px;"
