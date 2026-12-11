# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

import requests

API_URL = "https://routerai.ru/api/v1/key"
REQUEST_TIMEOUT = 5
CONNECT_TIMEOUT = 3.05
USER_AGENT = "smart-limit-monitor/1.0"

NO_KEY = "no_key"
AUTH = "auth"
RATE = "rate"
NETWORK = "net"
API = "api"

BACKOFF = {
    AUTH: 300,
    NO_KEY: 300,
    RATE: 300,
    NETWORK: 120,
    API: 120,
}

ERROR_TITLES = {
    NO_KEY: "API key is not configured",
    AUTH: "Authorization failed",
    RATE: "Rate limit exceeded",
    NETWORK: "Network error",
    API: "API error",
}


class ApiError(Exception):
    def __init__(self, kind: str, message: str, status: Optional[int] = None):
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.status = status

    @property
    def title(self) -> str:
        return ERROR_TITLES.get(self.kind, "Request failed")


@dataclass(frozen=True)
class KeyInfo:
    limit: Optional[float]
    remaining: Optional[float]
    spent: float
    name: str = ""
    status: str = ""
    created_at: str = ""
    reset_period: str = ""
    free_tier: bool = False
    fetched_at: str = ""
    usage_daily: Optional[float] = None
    usage_monthly: Optional[float] = None
    usage_total: Optional[float] = None
    key_hash: str = ""
    updated_at: str = ""

    @property
    def unlimited(self) -> bool:
        return self.limit is None

    @property
    def usage_percent(self) -> Optional[float]:
        if self.limit is None or self.limit <= 0:
            return None
        return max(0.0, min(100.0, self.spent / self.limit * 100.0))

    @property
    def monthly_usage_percent(self) -> Optional[float]:
        if self.limit is None or self.limit <= 0 or self.usage_monthly is None:
            return None
        return max(0.0, min(100.0, self.usage_monthly / self.limit * 100.0))

    @property
    def enabled(self) -> bool:
        return self.status.lower() != "disabled"

    @property
    def daily_reset(self) -> bool:
        return period_kind(self.reset_period) == "day"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data) -> Optional["KeyInfo"]:
        if not isinstance(data, dict):
            return None
        try:
            spent = float(data.get("spent", 0.0))
        except (TypeError, ValueError):
            return None
        return cls(
            limit=_optional_float(data.get("limit")),
            remaining=_optional_float(data.get("remaining")),
            spent=spent,
            name=str(data.get("name", "")),
            status=str(data.get("status", "")),
            created_at=str(data.get("created_at", "")),
            reset_period=str(data.get("reset_period", "")),
            free_tier=bool(data.get("free_tier", False)),
            fetched_at=str(data.get("fetched_at", "")),
            usage_daily=_optional_float(data.get("usage_daily")),
            usage_monthly=_optional_float(data.get("usage_monthly")),
            usage_total=_optional_float(data.get("usage_total")),
            key_hash=str(data.get("key_hash", "")),
            updated_at=str(data.get("updated_at", "")),
        )


def _optional_float(value) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None


def _as_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float, bool)):
        return str(value)
    return ""


def _wait_time(kind: str) -> int:
    return BACKOFF.get(kind, 120)


def _server_message(response) -> str:
    parser = getattr(response, "json", None)
    if parser is None:
        return ""
    try:
        payload = parser()
    except Exception:
        return ""
    if not isinstance(payload, dict):
        return ""
    for key in ("error", "message", "detail", "reason"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return " ".join(value.split())[:200]
    return ""


def period_kind(reset_period: str) -> str:
    period = (reset_period or "").lower()
    if "daily" in period or "day" in period:
        return "day"
    if "weekly" in period or "week" in period:
        return "week"
    if "monthly" in period or "month" in period:
        return "month"
    if "yearly" in period or "annual" in period or "year" in period:
        return "year"
    return ""


def _spent_for_period(
    reset_period: str,
    usage_daily: Optional[float],
    usage_monthly: Optional[float],
    usage_total: Optional[float],
    limit: Optional[float],
    remaining: Optional[float],
) -> float:
    balance_spent = None if limit is None or remaining is None else limit - remaining
    kind = period_kind(reset_period)
    if kind == "day":
        order = (usage_daily, balance_spent)
    elif kind == "week":
        order = (balance_spent, usage_daily)
    elif kind == "month":
        order = (usage_monthly, balance_spent)
    elif kind == "year":
        order = (usage_total, balance_spent)
    else:
        order = (balance_spent, usage_daily, usage_monthly, usage_total)
    for value in order:
        if value is not None:
            return round(max(0.0, float(value)), 4)
    return 0.0


def snapshot_is_current(info: Optional["KeyInfo"], now: Optional[datetime] = None) -> bool:
    if info is None:
        return False
    try:
        moment = datetime.fromisoformat(info.fetched_at)
    except (TypeError, ValueError):
        return False
    now = now or datetime.now()
    if moment > now + timedelta(minutes=5):
        return False
    kind = period_kind(info.reset_period)
    if kind == "day":
        return moment.date() == now.date()
    if kind == "week":
        return now - moment < timedelta(days=7)
    if kind == "month":
        return (moment.year, moment.month) == (now.year, now.month)
    if kind == "year":
        return moment.year == now.year
    return now - moment < timedelta(hours=24)


class ApiClient:
    def __init__(self, session: Optional[requests.Session] = None, timeout: int = REQUEST_TIMEOUT):
        self._session = session or requests.Session()
        self._timeout = timeout

    def close(self):
        try:
            self._session.close()
        except Exception:
            pass

    def fetch(self, api_key: str, timeout: Optional[int] = None) -> KeyInfo:
        key = (api_key or "").strip()
        if not key:
            raise ApiError(NO_KEY, "No API key is stored. Open Settings and add a key.")
        headers = {
            "Authorization": f"Bearer {key}",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        try:
            response = self._session.get(
                API_URL,
                headers=headers,
                timeout=(CONNECT_TIMEOUT, timeout or self._timeout),
            )
        except requests.Timeout as error:
            raise ApiError(NETWORK, "The request timed out.") from error
        except requests.RequestException as error:
            raise ApiError(NETWORK, f"Cannot reach the server: {error}") from error
        return self._parse(response)

    def _parse(self, response: Any) -> KeyInfo:
        status = int(getattr(response, "status_code", 0))
        detail = _server_message(response)
        suffix = f" Server says: {detail}" if detail else ""
        if status in (401, 403):
            raise ApiError(
                AUTH,
                f"The server rejected the request with status {status}.{suffix}",
                status,
            )
        if status == 429:
            raise ApiError(
                RATE,
                f"The server is rate limiting requests with status {status}.{suffix}",
                status,
            )
        if status >= 500:
            raise ApiError(NETWORK, f"The server returned error {status}.", status)
        if status >= 400:
            raise ApiError(API, f"The request was rejected with status {status}.", status)
        try:
            payload = response.json()
        except ValueError as error:
            raise ApiError(API, "The response is not valid JSON.") from error
        if not isinstance(payload, dict):
            raise ApiError(API, "Unexpected response format.")
        if "error" in payload and "data" not in payload:
            raise ApiError(API, _as_text(payload.get("error")) or "The API returned an error.")
        data = payload.get("data")
        if not isinstance(data, dict):
            data = payload

        limit = _optional_float(data.get("limit"))
        remaining = _optional_float(data.get("limit_remaining"))
        usage_daily = _optional_float(data.get("usage_daily"))
        usage_monthly = _optional_float(data.get("usage_monthly"))
        usage_total = _optional_float(data.get("usage"))
        if (
            limit is None
            and remaining is None
            and usage_daily is None
            and usage_monthly is None
            and usage_total is None
        ):
            raise ApiError(API, "The response does not contain balance information.")

        reset_period = _as_text(data.get("limit_reset"))
        spent = _spent_for_period(
            reset_period, usage_daily, usage_monthly, usage_total, limit, remaining
        )
        name = _as_text(data.get("name")) or _as_text(data.get("label")) or "API key"
        disabled = data.get("disabled")
        if disabled in (True, "true", 1, "1"):
            status_text = "Disabled"
        elif disabled in (False, "false", 0, "0"):
            status_text = "Active"
        else:
            status_text = _as_text(data.get("status")) or "Active"
            status_text = status_text[:1].upper() + status_text[1:]

        return KeyInfo(
            limit=limit,
            remaining=remaining,
            spent=spent,
            name=name,
            status=status_text,
            created_at=_as_text(data.get("created_at")),
            reset_period=reset_period,
            free_tier=bool(data.get("is_free_tier", False)),
            fetched_at=datetime.now().isoformat(timespec="seconds"),
            usage_daily=usage_daily,
            usage_monthly=usage_monthly,
            usage_total=usage_total,
            key_hash=_as_text(data.get("hash")),
            updated_at=_as_text(data.get("updated_at")),
        )
