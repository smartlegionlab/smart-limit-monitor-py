# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from pathlib import Path
from typing import Optional

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPixmap

ICON_SIZES = (16, 22, 24, 32, 48, 64, 96, 128, 256)
BADGE_SIZES = (16, 22, 24, 32, 48, 64)
PACKAGE_ROOT = Path(__file__).resolve().parent
PROJECT_ICON = PACKAGE_ROOT / "data" / "icons" / "icon.png"

FONT_FAMILY = "DejaVu Sans"
TILE_COLOR = "#000000"
BAR_COLOR = "#2a8f5e"
BAR_LAST_COLOR = "#ffc107"
TRACK_COLOR = "#282828"
BADGE_BACKGROUND = "#101317"
BADGE_BORDER = "#3a4048"

BADGES = {
    "running": ("ON", "#4ee09c"),
    "paused": ("OFF", "#ffd166"),
    "error": ("X", "#dc3545"),
    "unknown": ("?", "#9aa3b0"),
}

_cache: Optional[QIcon] = None
_state_cache: dict = {}


def _font(size: int, bold: bool = True) -> QFont:
    font = QFont(FONT_FAMILY)
    font.setBold(bold)
    font.setPixelSize(max(4, size))
    return font


def render(size: int) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setPen(Qt.NoPen)

    rect = QRectF(0.0, 0.0, float(size), float(size))
    radius = size * 0.24
    painter.setBrush(QColor(TILE_COLOR))
    painter.drawRoundedRect(rect, radius, radius)

    center = size * 0.5
    track_width = size * 0.36
    track_height = size * 0.15
    track_left = center - track_width / 2.0
    track_bottom = size * 0.83
    track_top = track_bottom - track_height
    painter.setBrush(QColor(TRACK_COLOR))
    painter.drawRoundedRect(
        QRectF(track_left, track_top, track_width, track_height),
        track_height / 2.0,
        track_height / 2.0,
    )

    padding = max(1.0, track_height * 0.14)
    fill_height = track_height - padding * 2.0
    fill_width = (track_width - padding * 2.0) * 0.62
    painter.setBrush(QColor(BAR_COLOR))
    painter.drawRoundedRect(
        QRectF(track_left + padding, track_bottom - padding - fill_height, fill_width, fill_height),
        fill_height / 2.0,
        fill_height / 2.0,
    )

    bar_width = size * 0.085
    bar_gap = size * 0.05
    ratios = (0.30, 0.48, 0.66)
    total = len(ratios) * bar_width + (len(ratios) - 1) * bar_gap
    bar_bottom = track_top - size * 0.06
    for index, ratio in enumerate(ratios):
        height = size * ratio * 0.6
        left = center - total / 2.0 + index * (bar_width + bar_gap)
        painter.setBrush(QColor(BAR_LAST_COLOR if index == len(ratios) - 1 else BAR_COLOR))
        painter.drawRoundedRect(
            QRectF(left, bar_bottom - height, bar_width, height),
            bar_width / 2.0,
            bar_width / 2.0,
        )

    painter.end()
    return pixmap


def app_icon() -> QIcon:
    global _cache
    if _cache is None:
        icon = QIcon()
        if PROJECT_ICON.exists():
            icon = QIcon(str(PROJECT_ICON))
            if icon.isNull():
                icon = QIcon()
        if icon.isNull():
            for size in ICON_SIZES:
                icon.addPixmap(render(size))
        _cache = icon
    return _cache


def _shape(size: float) -> QPainterPath:
    frame = QRectF(0.5, 0.5, size - 1.0, size - 1.0)
    path = QPainterPath()
    path.addRoundedRect(frame, size * 0.22, size * 0.22)
    return path


def _fit_font(painter: QPainter, label: str, width: float, height: float,
              start: int, minimum: int) -> int:
    pixel = max(minimum, start)
    while pixel > minimum:
        painter.setFont(_font(pixel))
        metrics = painter.fontMetrics()
        if (metrics.horizontalAdvance(label) <= width
                and metrics.ascent() + metrics.descent() <= height):
            break
        pixel -= 1
    painter.setFont(_font(pixel))
    return pixel


def _render_badge(size: int, label: str, color: str) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.TextAntialiasing, True)

    frame = QRectF(0.5, 0.5, size - 1.0, size - 1.0)
    radius = size * 0.22
    background = QColor(BADGE_BACKGROUND)
    background.setAlpha(210)
    painter.setPen(Qt.NoPen)
    painter.setBrush(background)
    painter.drawRoundedRect(frame, radius, radius)

    accent = QColor(color)
    border = QColor(BADGE_BORDER)
    border.setAlpha(120)
    margin = max(1.0, size * 0.06)
    inner = QRectF(margin, margin, size - margin * 2, size - margin * 2)
    painter.setBrush(Qt.NoBrush)
    painter.setPen(border)
    painter.drawRoundedRect(inner, radius * 0.9, radius * 0.9)

    bar_height = max(1.5, size * 0.1)
    if bar_height < size * 0.3:
        strip = QRectF(margin, size - margin - bar_height, size - margin * 2, bar_height)
        painter.setPen(Qt.NoPen)
        painter.setBrush(accent)
        painter.drawRoundedRect(strip, bar_height / 2.0, bar_height / 2.0)

    text_area = QRectF(0.0, 0.0, size, size - (size * 0.16 if size >= 24 else 0.0))
    _fit_font(painter, label, text_area.width() * 0.70, text_area.height() * 0.62,
              int(size * 0.46), max(4, int(size * 0.2)))
    painter.setPen(QColor(color))
    painter.drawText(text_area, Qt.AlignCenter, label)
    painter.end()
    return pixmap


def state_icon(state: str = "running", size: int = 32) -> QIcon:
    state = state if state in BADGES else "unknown"
    key = ("state", state, size)
    if key in _state_cache:
        return _state_cache[key]
    label, color = BADGES[state]
    icon = QIcon()
    for dimension in BADGE_SIZES:
        icon.addPixmap(_render_badge(dimension, label, color))
    _state_cache[key] = icon
    return icon


def _render_dot(size: int, color: str, ring: bool) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    inset = max(1.0, size * 0.14)
    frame = QRectF(inset, inset, size - inset * 2, size - inset * 2)
    accent = QColor(color)
    if ring:
        painter.setBrush(Qt.NoBrush)
        painter.setPen(accent)
        painter.drawEllipse(frame)
        inner = max(1.0, size * 0.06)
        painter.setBrush(accent)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(frame.adjusted(inner, inner, -inner, -inner))
    else:
        painter.setBrush(accent)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(frame)
    painter.end()
    return pixmap


def control_icon(paused: bool) -> QIcon:
    key = ("control", bool(paused))
    if key in _state_cache:
        return _state_cache[key]
    color = BADGES["paused"][1] if paused else BADGES["running"][1]
    icon = QIcon()
    for dimension in BADGE_SIZES:
        icon.addPixmap(_render_dot(dimension, color, paused))
    _state_cache[key] = icon
    return icon


def write_icon_file(path: Path, size: int = 256) -> bool:
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        pixmap = render(size)
        return bool(pixmap.save(str(path), "PNG"))
    except (OSError, RuntimeError):
        return False
