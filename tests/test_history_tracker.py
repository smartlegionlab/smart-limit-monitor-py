# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from datetime import datetime, timedelta

import pytest

from smart_limit_monitor.api_client import KeyInfo
from smart_limit_monitor.history_tracker import HistoryTracker
from smart_limit_monitor.storage import HistoryStore


def make_info(remaining, spent=None, limit=100):
    if spent is None:
        spent = limit - remaining
    return KeyInfo(limit=limit, remaining=remaining, spent=spent)


def test_add_sample_ignores_unchanged(tmp_path):
    tracker = HistoryTracker(HistoryStore(tmp_path / "h.json"), limit=10)
    now = datetime(2026, 5, 1, 12, 0, 0)
    first = tracker.add_sample(make_info(100), now)
    assert first is not None and first.difference == 0
    second = tracker.add_sample(make_info(95.98), now + timedelta(minutes=1))
    assert second.difference == -4.02
    assert tracker.add_sample(make_info(95.98), now + timedelta(minutes=2)) is None
    assert len(tracker) == 2


def test_add_sample_ignores_unchanged_after_first(tmp_path):
    tracker = HistoryTracker(HistoryStore(tmp_path / "h.json"), limit=10)
    now = datetime(2026, 5, 1, 12, 0, 0)
    tracker.add_sample(make_info(100), now)
    tracker.add_sample(make_info(95.98), now + timedelta(minutes=1))
    assert tracker.add_sample(make_info(95.98), now + timedelta(minutes=2)) is None
    assert len(tracker) == 2


def test_limit_trimming(tmp_path):
    tracker = HistoryTracker(HistoryStore(tmp_path / "h.json"), limit=3)
    start = datetime(2026, 5, 1, 12, 0, 0)
    for index in range(6):
        tracker.add_sample(make_info(100 - index * 2), start + timedelta(minutes=index))
    assert len(tracker) == 3
    assert [entry.current for entry in tracker.entries] == [94.0, 92.0, 90.0]


def test_statistics_cover_the_recorded_window(tmp_path):
    tracker = HistoryTracker(HistoryStore(tmp_path / "h.json"), limit=100)
    now = datetime(2026, 5, 10, 15, 0, 0)
    tracker.add_sample(make_info(150), now - timedelta(days=20))
    tracker.add_sample(make_info(100), now - timedelta(days=10))
    tracker.add_sample(make_info(90), now - timedelta(days=2))
    tracker.add_sample(make_info(120), now - timedelta(days=1))
    tracker.add_sample(make_info(118), now - timedelta(hours=2))
    tracker.add_sample(make_info(117), now)
    stats = tracker.statistics()
    assert stats["records"] == 6
    assert stats["events"] == 4
    assert stats["spent"] == 63.0
    assert stats["first"] == now - timedelta(days=20)
    assert stats["last"] == now
    assert stats["window_seconds"] == pytest.approx(20 * 86400)
    assert stats["per_minute"] == pytest.approx(round(63.0 / (20 * 1440), 4))
    assert stats["per_hour"] == pytest.approx(round(63.0 / (20 * 24), 4))


def test_spend_since(tmp_path):
    tracker = HistoryTracker(HistoryStore(tmp_path / "h.json"), limit=10)
    now = datetime(2026, 5, 10, 15, 0, 0)
    tracker.add_sample(make_info(90), now - timedelta(days=3))
    tracker.add_sample(make_info(80), now - timedelta(days=1))
    tracker.add_sample(make_info(75), now)
    assert tracker.spend_since(now - timedelta(hours=1)) == 5.0
    assert tracker.spend_since(now - timedelta(days=2)) == 15.0


def test_clear_and_persistence(tmp_path):
    path = tmp_path / "h.json"
    tracker = HistoryTracker(HistoryStore(path), limit=10)
    tracker.add_sample(make_info(100), datetime(2026, 5, 1, 10, 0, 0))
    tracker.add_sample(make_info(90), datetime(2026, 5, 1, 11, 0, 0))
    reloaded = HistoryTracker(HistoryStore(path), limit=10)
    assert len(reloaded) == 2
    assert reloaded.entries[-1].difference == -10.0
    assert reloaded.clear() is True
    assert tracker.clear() is True
    assert HistoryTracker(HistoryStore(path), limit=10).entries == []


def test_persistence_disabled(tmp_path):
    tracker = HistoryTracker(HistoryStore(tmp_path / "h.json"), limit=10, persist=False)
    tracker.add_sample(make_info(90), datetime(2026, 5, 1, 10, 0, 0))
    tracker.add_sample(make_info(80), datetime(2026, 5, 1, 11, 0, 0))
    assert not (tmp_path / "h.json").exists()


def test_keep_mode_does_not_trim(tmp_path):
    path = tmp_path / "h.json"
    tracker = HistoryTracker(HistoryStore(path), limit=2, mode="keep")
    start = datetime(2026, 5, 1, 12, 0, 0)
    for index in range(6):
        tracker.add_sample(make_info(100 - index * 2), start + timedelta(minutes=index))
    assert len(tracker) == 6
    reloaded = HistoryTracker(HistoryStore(path), limit=2, mode="keep")
    assert len(reloaded) == 6


def test_off_mode_records_nothing(tmp_path):
    path = tmp_path / "h.json"
    tracker = HistoryTracker(HistoryStore(path), limit=10, mode="off")
    assert tracker.add_sample(make_info(90), datetime(2026, 5, 1, 10, 0, 0)) is None
    assert len(tracker) == 0
    assert not path.exists()


def test_off_mode_keeps_existing_file(tmp_path):
    path = tmp_path / "h.json"
    tracker = HistoryTracker(HistoryStore(path), limit=10)
    tracker.add_sample(make_info(90), datetime(2026, 5, 1, 10, 0, 0))
    tracker.add_sample(make_info(80), datetime(2026, 5, 1, 11, 0, 0))
    assert path.exists()
    tracker.configure(mode="off")
    assert path.exists()
    assert len(tracker) == 0
    tracker.configure(mode="limit", limit=10)
    assert len(tracker) == 2


def test_min_interval_throttles(tmp_path):
    tracker = HistoryTracker(HistoryStore(tmp_path / "h.json"), limit=100, min_interval=5)
    start = datetime(2026, 5, 1, 12, 0, 0)
    tracker.add_sample(make_info(100), start)
    assert tracker.add_sample(make_info(99), start + timedelta(minutes=1)) is None
    assert tracker.add_sample(make_info(98), start + timedelta(minutes=3)) is None
    assert tracker.add_sample(make_info(97), start + timedelta(minutes=7)) is not None
    assert [entry.current for entry in tracker.entries] == [100.0, 97.0]


def test_switch_store_isolates_profiles(tmp_path):
    first_path = tmp_path / "a.json"
    second_path = tmp_path / "b.json"
    tracker = HistoryTracker(HistoryStore(first_path), limit=10)
    tracker.add_sample(make_info(90), datetime(2026, 5, 1, 10, 0, 0))
    tracker.switch_store(HistoryStore(second_path))
    assert len(tracker) == 0
    tracker.add_sample(make_info(50), datetime(2026, 5, 1, 11, 0, 0))
    assert len(tracker) == 1
    restored = HistoryTracker(HistoryStore(first_path), limit=10)
    assert len(restored) == 1
    assert restored.entries[-1].current == 90.0


def test_statistics_ignore_top_ups(tmp_path):
    tracker = HistoryTracker(HistoryStore(tmp_path / "h.json"), limit=10)
    now = datetime(2026, 5, 10, 15, 0, 0)
    tracker.add_sample(KeyInfo(limit=100, remaining=100, spent=40.0, reset_period="daily"),
                       now - timedelta(days=1))
    tracker.add_sample(KeyInfo(limit=100, remaining=82, spent=18.0, reset_period="daily"), now)
    stats = tracker.statistics()
    assert stats["spent"] == 18.0
    assert stats["per_hour"] == 0.75


def test_statistics_of_single_record_have_no_rate(tmp_path):
    tracker = HistoryTracker(HistoryStore(tmp_path / "h.json"), limit=10)
    tracker.add_sample(make_info(90), datetime(2026, 5, 10, 15, 0, 0))
    stats = tracker.statistics()
    assert stats["records"] == 1
    assert stats["spent"] == 0.0
    assert stats["window_seconds"] == 0.0
    assert stats["per_minute"] is None and stats["per_hour"] is None
