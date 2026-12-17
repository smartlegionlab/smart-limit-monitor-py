# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import html
import re

from PyQt5.QtCore import QUrl
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from .meta import (
    __app_name__,
    __author__,
    __author_url__,
    __license__,
    __license_url__,
    __repo_url__,
    __site_url__,
    app_version,
)
from .theme import ModernStyle, ThemeManager
from .widgets import make_button

HELP_TEXT = """
# Smart Limit Monitor

System tray application for Linux. It reads the API key state from
`https://routerai.ru/api/v1/key` and shows the limit, the spent amount of the
current limit period and the remaining balance.

## First start

1. Open Settings from the tray menu, the File menu or the Settings button.
2. Paste an API key. The key is stored in `~/.config/smart-limit-monitor/key`
   with mode 600.
3. Set the poll interval. The default is 60 seconds.
4. Press Refresh now to verify the connection.

## Window

The window opens at 1040x720 and can be reduced to 640x480. Every tab scrolls
when the window is smaller than its content, text wraps and is never clipped.

The header carries the application name and the key name with its status on the
left, the LIVE or PAUSED badge and the connection state on the right. Below it
the balance bar shows the remaining balance, the spent amount and the used part
of the limit in percent.

| Tab | Content |
|-----|---------|
| Overview | limit, spent in the current period, remaining balance, usage percent with a progress bar, notices, footer with the reset period, the update time and the total usage |
| History | time, previous balance, new balance, difference, total observed in these records, averages |
| Statistics | covered window, spending inside the window and the average per minute and per hour, server figures |
| Key | key mask, name, status, short hash, created, updated, reset period, free tier, limit, spent in the current period, remaining, spent in total, last request |

## Spending period

The spent amount follows `limit_reset` reported by the API, so a daily key
starts from zero after the daily reset and a monthly key after the monthly one.
The application does not mix calendar months with the period of the key.

History and statistics are built from balance changes observed at each poll.
They are approximate: a record is the change between two polls, not a single
request, and nothing is recorded while the application is closed. The covered
window is the span between the oldest and the newest stored record, the spent
amount is the sum of the balance decreases inside it, and the averages are the
spent amount divided by the window length. Calendar day, week and month sums
are not shown: after clearing the history they would be wrong.

## Control panel

- Pause and Resume stop and restart the polling without closing the window.
- The interval field accepts 10 to 3600 seconds.
- Refresh now starts a request immediately and clears the pending wait.
- The indicator shows the connection state and the last message.

## Errors

| Error | Meaning | Next request |
|-------|---------|--------------|
| no_key | No API key is stored | 300 s |
| auth | 401 or 403, the key is rejected or the request is limited, the message carries the server text | 300 s |
| rate | 429, too many requests | 300 s |
| net | timeout or 5xx | 120 s |
| api | invalid JSON or unexpected payload | 120 s |

On error the last known values stay on screen, in the balance bar and in the
tooltip, and the message shows in the bottom panel of Overview and in the
status bar.

## Tray

| Action | Result |
|--------|--------|
| Left click | open the main window |
| Right click | Show, Settings, Pause or Resume, Exit |
| Close button | hide the window, monitoring continues |
| File -> Exit | stop monitoring and quit |

The tooltip shows the state on the first line, the key name with its status
right under it and then the balance, for example `Key: prod | Active` followed
by `Limit: 100\u20bd | Spent: 4.02\u20bd | Left: 95.98\u20bd`. The tray icon is a badge
with `ON`, `OFF`, `X` or `?` and the menu starts with the application name, the
colored status, the same limit, spent and left line and the polling countdown.

## Storage

| File | Content |
|------|---------|
| `~/.config/smart-limit-monitor/key` | API key, mode 600 |
| `~/.config/smart-limit-monitor/settings.json` | settings |
| `~/.cache/smart-limit-monitor/profiles/<id>/history.json` | balance history of one key |
| `~/.cache/smart-limit-monitor/state.json` | pause state, last known values and window size |

Clear History removes the history file of the active key. Settings and the key
are kept.

## Shortcuts

| Shortcut | Action |
|----------|--------|
| F5 | Refresh now |
| Ctrl+P | Pause or Resume |
| Ctrl+, | Settings |
| F1 | Help |
| Ctrl+Alt+A | About |
| Ctrl+Q | Exit |
"""


def _colors() -> dict:
    return ThemeManager.colors()


def document_div(body: str) -> str:
    return f'<div style="font-family: {ModernStyle.FONT_FAMILY}; line-height: 140%;">{body}</div>'


def _inline(text: str) -> str:
    c = _colors()
    parts = []
    for chunk in re.split(r"(`[^`]*`|\*\*[^*]+\*\*)", text):
        if not chunk:
            continue
        if chunk.startswith("`") and chunk.endswith("`") and len(chunk) > 1:
            snippet = html.escape(chunk[1:-1])
            parts.append(
                f'<span style="background-color: {c["bg_dark"]}; color: {c["accent_yellow"]};'
                f' font-family: {ModernStyle.MONOSPACE_FAMILY};"> {snippet} </span>'
            )
        elif chunk.startswith("**") and chunk.endswith("**") and len(chunk) > 3:
            parts.append(f'<b style="color: {c["fg_light"]};">{html.escape(chunk[2:-2])}</b>')
        else:
            parts.append(html.escape(chunk))
    return "".join(parts)


class MarkdownDocument:
    def __init__(self, text: str):
        self._lines = text.splitlines()

    def to_html(self) -> str:
        c = _colors()
        parts = [f'<div style="color: {c["fg_light"]};">']
        index = 0
        while index < len(self._lines):
            line = self._lines[index].strip()
            if not line:
                index += 1
                continue
            if line.startswith("|"):
                block = []
                while index < len(self._lines) and self._lines[index].strip().startswith("|"):
                    block.append(self._lines[index].strip())
                    index += 1
                parts.append(self._table(block))
                continue
            if line.startswith("#"):
                level = len(line) - len(line.lstrip("#"))
                title = line[level:].strip()
                parts.append(self._heading(level, title))
                index += 1
                continue
            if line.startswith("- "):
                items = []
                while index < len(self._lines) and self._lines[index].strip().startswith("- "):
                    items.append(self._lines[index].strip()[2:].strip())
                    index += 1
                parts.append(self._list(items))
                continue
            parts.append(self._paragraph(line))
            index += 1
        parts.append("</div>")
        return "".join(parts)

    @staticmethod
    def _heading(level: int, title: str) -> str:
        c = _colors()
        if level == 1:
            return (
                f'<h2 style="color: {c["selection"]}; font-size: 18px; margin-bottom: 8px;">'
                f'{_inline(title)}</h2>'
            )
        return (
            f'<h3 style="color: {c["accent_green"]}; font-size: 13px; margin-top: 14px;'
            f' margin-bottom: 6px;">{_inline(title)}</h3>'
        )

    @staticmethod
    def _paragraph(text: str) -> str:
        c = _colors()
        return (
            f'<p style="color: {c["fg_light"]}; font-size: 12px; margin: 4px 0;">'
            f'{_inline(text)}</p>'
        )

    @staticmethod
    def _list(items) -> str:
        c = _colors()
        rows = "".join(
            f'<li style="color: {c["fg_light"]}; font-size: 12px;">{_inline(item)}</li>'
            for item in items
        )
        return f'<ul style="margin: 4px 0 8px 18px;">{rows}</ul>'

    @staticmethod
    def _table(block) -> str:
        c = _colors()
        rows = []
        for line in block:
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if cells and all(set(cell) <= set("-: ") and cell for cell in cells):
                continue
            rows.append(cells)
        if not rows:
            return ""
        head = "".join(
            f'<th style="background-color: {c["bg_light"]}; color: {c["fg_medium"]};'
            f' text-align: left; padding: 5px; font-size: 11px;">{_inline(cell)}</th>'
            for cell in rows[0]
        )
        body = "".join(
            "<tr>" + "".join(
                f'<td style="color: {c["fg_light"]}; padding: 5px; font-size: 12px;'
                f' border-top: 1px solid {c["border"]};">{_inline(cell)}</td>'
                for cell in row
            ) + "</tr>"
            for row in rows[1:]
        )
        return (
            f'<table cellspacing="0" cellpadding="0" width="100%"'
            f' style="border: 1px solid {c["border"]}; margin: 6px 0;">'
            f"<tr>{head}</tr>{body}</table>"
        )


class AboutContent:
    def about_html(self) -> str:
        c = _colors()
        author = html.escape(__author__)
        return f"""
        <div style="color: {c['fg_light']};">
        <h1 style="color: {c['selection']}; margin-bottom: 4px;">{html.escape(__app_name__)}</h1>
        <p style="color: {c['fg_medium']}; margin-top: 0;">
            Version {app_version()} | {html.escape(__license__)} license
        </p>
        <p style="color: {c['fg_light']};">
            System tray monitor for the API balance. Reads the key state, tracks
            balance changes of the current limit period and keeps a local history.
        </p>
        <h2 style="color: {c['accent_green']}; font-size: 15px;">Capabilities</h2>
        <ul style="color: {c['fg_light']};">
            <li>Tray icon with the balance tooltip and the control menu</li>
            <li>Balance bar with the remaining amount, the spent amount and the used part of the limit</li>
            <li>Overview, history, statistics and key information with the spending period of the key</li>
            <li>Configurable poll interval with error backoff</li>
            <li>Local history with a size limit and manual clearing</li>
            <li>Desktop launcher and autostart entries</li>
        </ul>
        <h2 style="color: {c['accent_green']}; font-size: 15px;">Environment</h2>
        <table cellspacing="0" cellpadding="4" width="100%"
               style="border: 1px solid {c['border']};">
            <tr>
                <td style="color: {c['fg_medium']}; width: 40%;">Python</td>
                <td style="color: {c['fg_light']};">3.10 or newer</td>
            </tr>
            <tr>
                <td style="color: {c['fg_medium']};">Interface</td>
                <td style="color: {c['fg_light']};">PyQt5 5.15</td>
            </tr>
            <tr>
                <td style="color: {c['fg_medium']};">Endpoint</td>
                <td style="color: {c['fg_light']};">routerai.ru/api/v1/key</td>
            </tr>
            <tr>
                <td style="color: {c['fg_medium']};">Repository</td>
                <td style="color: {c['fg_light']};">{html.escape(__repo_url__)}</td>
            </tr>
            <tr>
                <td style="color: {c['fg_medium']};">Website</td>
                <td style="color: {c['fg_light']};">
                    <a href="{html.escape(__site_url__)}"
                       style="color: {c['selection']};">{html.escape(__site_url__)}</a>
                </td>
            </tr>
        </table>
        <h2 style="color: {c['accent_green']}; font-size: 15px;">Author</h2>
        <p style="color: {c['fg_light']};">{author}</p>
        <p style="color: {c['fg_medium']}; font-size: 11px;">
            The software is provided as is, without warranty of any kind.
        </p>
        </div>
        """


class HelpContent:
    def __init__(self, text: str = None):
        self._text = text if text is not None else HELP_TEXT
        self._html = None

    def help_html(self) -> str:
        if self._html is None:
            self._html = MarkdownDocument(self._text).to_html()
        return self._html


class DocumentDialog(QDialog):
    def __init__(self, title: str, content: str, links=None, parent: QWidget = None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(720, 540)
        self.resize(760, 600)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(16, 16, 16, 16)
        self.layout.setSpacing(12)

        frame = QFrame()
        frame.setObjectName("card")
        frame_layout = QVBoxLayout(frame)
        frame_layout.setContentsMargins(16, 16, 16, 16)
        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(True)
        self.browser.setStyleSheet(ModernStyle.document_style(ThemeManager.colors()))
        self.browser.setHtml(document_div(content))
        frame_layout.addWidget(self.browser)
        self.layout.addWidget(frame, 1)

        self.button_row = QHBoxLayout()
        self.button_row.setSpacing(8)
        self.layout.addLayout(self.button_row)
        self.button_row.addStretch(1)
        for text, url in links or []:
            self.add_link_button(text, url)
        self.add_close_button()

    def add_link_button(self, text: str, url: str) -> QPushButton:
        button = make_button(text, "default", parent=self, min_width=110)
        button.setStyleSheet(button.styleSheet() + "QPushButton { border: 1px solid %s; }" % ThemeManager.colors()["border"])
        button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(url)))
        self.button_row.addWidget(button)
        return button

    def add_close_button(self) -> QPushButton:
        button = make_button("Close", "primary", parent=self, min_width=110)
        button.setDefault(True)
        button.clicked.connect(self.accept)
        self.button_row.addWidget(button)
        return button


def about_dialog(parent: QWidget = None) -> DocumentDialog:
    return DocumentDialog(
        f"About {__app_name__}",
        AboutContent().about_html(),
        [
            ("Website", __site_url__),
            ("Repository", __repo_url__),
            ("Author", __author_url__),
            ("License", __license_url__),
        ],
        parent,
    )


def help_dialog(parent: QWidget = None) -> DocumentDialog:
    return DocumentDialog(
        f"{__app_name__} Help",
        HelpContent().help_html(),
        [("Website", __site_url__), ("Repository", __repo_url__)],
        parent,
    )
