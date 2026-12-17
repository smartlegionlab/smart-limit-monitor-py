# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from datetime import datetime
from typing import Optional


def format_money(value: Optional[float], currency: bool = False) -> str:
    if value is None:
        return "--"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "--"
    if abs(number - round(number)) < 0.005:
        text = f"{round(number):d}"
    else:
        text = f"{number:.2f}"
    return f"{text}\u20bd" if currency else text


def format_signed_money(value: Optional[float]) -> str:
    if value is None:
        return "--"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "--"
    sign = "+" if number > 0 else ("-" if number < 0 else "")
    return f"{sign}{format_money(abs(number))}\u20bd"


def format_percent(value: Optional[float]) -> str:
    if value is None:
        return "--"
    return f"{value:.1f}%"


def format_rate(value: Optional[float], currency: bool = True) -> str:
    if value is None:
        return "--"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "--"
    if number == int(number):
        text = f"{int(number)}"
    else:
        text = f"{number:.3f}".rstrip("0").rstrip(".")
    return f"{text}\u20bd" if currency else text


def humanize_duration(seconds: Optional[float]) -> str:
    if seconds is None:
        return "--"
    try:
        total = int(round(float(seconds)))
    except (TypeError, ValueError):
        return "--"
    if total < 0:
        return "--"
    if total < 60:
        return f"{total} s"
    minutes = total // 60
    if minutes < 60:
        return f"{minutes} min"
    hours, rest_minutes = divmod(minutes, 60)
    if hours < 24:
        return f"{hours} h {rest_minutes} min" if rest_minutes else f"{hours} h"
    days, rest_hours = divmod(hours, 24)
    return f"{days} d {rest_hours} h" if rest_hours else f"{days} d"


def mask_key(key: str) -> str:
    key = (key or "").strip()
    if not key:
        return ""
    if len(key) <= 8:
        return "sk-****"
    prefix = key[:3].rstrip("-")
    return f"{prefix}-****{key[-4:]}"


def shorten_hash(value: str) -> str:
    text = (value or "").strip()
    if not text:
        return ""
    if len(text) <= 10:
        return text
    return f"{text[:4]}...{text[-4:]}"


def parse_timestamp(value: str) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def format_timestamp(value: str) -> str:
    moment = parse_timestamp(value)
    if moment is None:
        return value or "--"
    return moment.strftime("%d.%m.%Y %H:%M:%S")


def format_datetime_text(value) -> str:
    if value in (None, ""):
        return "--"
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(value).strftime("%d.%m.%Y %H:%M")
        except (OSError, OverflowError, ValueError):
            return str(value)
    text = str(value).strip()
    if not text:
        return "--"
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return text
    return moment.strftime("%d.%m.%Y %H:%M")


def humanize_period(value) -> str:
    text = str(value or "").strip().lower()
    if not text:
        return "--"
    mapping = {
        "monthly": "Monthly",
        "month": "Monthly",
        "daily": "Daily",
        "day": "Daily",
        "weekly": "Weekly",
        "week": "Weekly",
        "yearly": "Yearly",
        "annual": "Yearly",
        "year": "Yearly",
        "never": "Never",
        "none": "Never",
    }
    return mapping.get(text, str(value).strip())
