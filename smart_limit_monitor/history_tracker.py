# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from .storage import HistoryStore
from .utils import parse_timestamp

MODE_LIMIT = "limit"
MODE_KEEP = "keep"
MODE_OFF = "off"


@dataclass
class HistoryEntry:
    timestamp: str
    previous: float
    current: float
    difference: float
    spent: float
    limit: Optional[float]

    @property
    def moment(self) -> Optional[datetime]:
        return parse_timestamp(self.timestamp)

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "previous": self.previous,
            "current": self.current,
            "difference": self.difference,
            "spent": self.spent,
            "limit": self.limit,
        }

    @classmethod
    def from_dict(cls, data) -> Optional["HistoryEntry"]:
        if not isinstance(data, dict):
            return None
        try:
            return cls(
                timestamp=str(data["timestamp"]),
                previous=float(data["previous"]),
                current=float(data["current"]),
                difference=float(data["difference"]),
                spent=float(data["spent"]),
                limit=None if data.get("limit") is None else float(data["limit"]),
            )
        except (KeyError, TypeError, ValueError):
            return None


class HistoryTracker:
    def __init__(
        self,
        store: HistoryStore,
        limit: int = 500,
        persist: bool = True,
        mode: str = MODE_LIMIT,
        min_interval: int = 0,
    ):
        self._store = store
        self._mode = mode if mode in (MODE_LIMIT, MODE_KEEP, MODE_OFF) else MODE_LIMIT
        self._persist = bool(persist) and self._mode != MODE_OFF
        self._limit = max(1, int(limit))
        self._min_interval = max(0, int(min_interval)) * 60
        self._entries: List[HistoryEntry] = []
        self._last_saved: Optional[datetime] = None
        self._load()

    def _load(self):
        if not self._persist:
            self._entries = []
            return
        raw = self._store.load()
        entries = []
        for item in raw:
            entry = HistoryEntry.from_dict(item)
            if entry is not None:
                entries.append(entry)
        self._entries = entries
        self._trim()

    @property
    def entries(self) -> List[HistoryEntry]:
        return list(self._entries)

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def limit(self) -> int:
        return self._limit

    @property
    def min_interval(self) -> int:
        return self._min_interval // 60

    @property
    def persists(self) -> bool:
        return self._persist

    def __len__(self) -> int:
        return len(self._entries)

    def configure(
        self,
        persist: bool = True,
        limit: int = 500,
        mode: str = MODE_LIMIT,
        min_interval: int = 0,
    ):
        previous_mode = self._mode
        self._mode = mode if mode in (MODE_LIMIT, MODE_KEEP, MODE_OFF) else MODE_LIMIT
        self._persist = bool(persist) and self._mode != MODE_OFF
        self._limit = max(1, int(limit))
        self._min_interval = max(0, int(min_interval)) * 60
        if self._mode == MODE_OFF:
            if previous_mode != MODE_OFF:
                self._entries = []
                self._last_saved = None
            return
        if previous_mode == MODE_OFF:
            self._load()
            return
        self._trim()
        self.save()

    def set_retention(self, persist: bool, limit: int):
        self.configure(persist, limit, self._mode, self.min_interval)

    def switch_store(self, store: HistoryStore):
        self._store = store
        self._entries = []
        self._last_saved = None
        self._load()

    def _trim(self):
        if self._mode == MODE_KEEP:
            return
        if len(self._entries) > self._limit:
            self._entries = self._entries[-self._limit:]

    def _throttled(self, moment: datetime) -> bool:
        if self._min_interval <= 0 or self._last_saved is None:
            return False
        elapsed = (moment - self._last_saved).total_seconds()
        return 0 <= elapsed < self._min_interval

    def add_sample(self, info, timestamp: Optional[datetime] = None) -> Optional[HistoryEntry]:
        if self._mode == MODE_OFF:
            return None
        if info is None or info.remaining is None:
            return None
        now = timestamp or datetime.now()
        previous_entry = self._entries[-1] if self._entries else None
        previous = previous_entry.current if previous_entry else info.remaining
        difference = round(info.remaining - previous, 4)
        if previous_entry is not None and abs(difference) < 0.005:
            return None
        if previous_entry is not None and self._throttled(now):
            return None
        entry = HistoryEntry(
            timestamp=now.isoformat(timespec="seconds"),
            previous=previous,
            current=info.remaining,
            difference=difference,
            spent=info.spent,
            limit=info.limit,
        )
        self._entries.append(entry)
        self._trim()
        self._last_saved = now
        self.save()
        return entry

    def save(self) -> bool:
        if not self._persist:
            return False
        return self._store.save([entry.to_dict() for entry in self._entries])

    def clear(self) -> bool:
        self._entries = []
        self._last_saved = None
        return self._store.clear()

    def spend_since(self, start: datetime) -> float:
        total = 0.0
        for entry in self._entries:
            moment = entry.moment
            if moment is None or moment < start:
                continue
            if entry.difference < 0:
                total += -entry.difference
        return round(total, 4)

    def statistics(self, now: Optional[datetime] = None) -> Dict[str, object]:
        now = now or datetime.now()
        day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        week_start = day_start - timedelta(days=6)
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        total_spent = 0.0
        day_spent = 0.0
        week_spent = 0.0
        month_spent = 0.0
        events = 0
        first: Optional[datetime] = None
        last: Optional[datetime] = None
        for entry in self._entries:
            moment = entry.moment
            if moment is None:
                continue
            if first is None or moment < first:
                first = moment
            if last is None or moment > last:
                last = moment
            if entry.difference >= 0:
                continue
            spent = -entry.difference
            events += 1
            total_spent += spent
            if moment >= day_start:
                day_spent += spent
            if moment >= week_start:
                week_spent += spent
            if moment >= month_start:
                month_spent += spent
        return {
            "records": len(self._entries),
            "events": events,
            "total_spent": round(total_spent, 4),
            "day_spent": round(day_spent, 4),
            "week_spent": round(week_spent, 4),
            "month_spent": round(month_spent, 4),
            "first": first,
            "last": last,
        }
