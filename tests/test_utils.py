# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from smart_limit_monitor.utils import (
    format_datetime_text,
    format_money,
    format_percent,
    format_signed_money,
    humanize_period,
    mask_key,
)


def test_format_money():
    assert format_money(100) == "100"
    assert format_money(95.98, True) == "95.98\u20bd"
    assert format_money(None) == "--"
    assert format_money("bad") == "--"


def test_signed_money():
    assert format_signed_money(-4.02) == "-4.02\u20bd"
    assert format_signed_money(10) == "+10\u20bd"
    assert format_signed_money(0) == "0\u20bd"


def test_mask_key():
    assert mask_key("") == ""
    assert mask_key("abc") == "sk-****"
    assert mask_key("sk-1234567890abcdef") == "sk-****cdef"


def test_format_percent():
    assert format_percent(4.02) == "4.0%"
    assert format_percent(None) == "--"


def test_datetime_text():
    assert format_datetime_text(1700000000).count(".") == 2
    assert format_datetime_text("2026-05-01T10:00:00") == "01.05.2026 10:00"
    assert format_datetime_text("") == "--"


def test_period():
    assert humanize_period("monthly") == "Monthly"
    assert humanize_period("") == "--"


def test_shorten_hash():
    from smart_limit_monitor.utils import shorten_hash

    assert shorten_hash("") == ""
    assert shorten_hash("abc123") == "abc123"
    assert shorten_hash("ab12cd34ef5678901234") == "ab12...1234"
