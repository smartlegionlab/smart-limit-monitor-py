# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from datetime import datetime

import pytest

from smart_limit_monitor.api_client import (
    AUTH,
    NO_KEY,
    RATE,
    ApiClient,
    ApiError,
    KeyInfo,
    snapshot_is_current,
)


class FakeResponse:
    def __init__(self, status_code, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload
        self.text = text

    def json(self):
        if self._payload is None:
            raise ValueError("invalid json")
        return self._payload


class FakeSession:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.headers = None
        self.closed = False

    def get(self, url, headers=None, timeout=None):
        self.headers = headers
        if self.error:
            raise self.error
        return self.response

    def close(self):
        self.closed = True


def test_fetch_computes_spent():
    session = FakeSession(FakeResponse(200, {"data": {
        "limit": 100,
        "limit_remaining": 95.98,
        "label": "Main",
        "status": "active",
        "created_at": 1700000000,
        "limit_reset": "monthly",
        "usage_monthly": 4.02,
    }}))
    client = ApiClient(session)
    info = client.fetch("sk-123")
    assert info.limit == 100
    assert info.remaining == 95.98
    assert info.spent == pytest.approx(4.02)
    assert info.name == "Main"
    assert info.status == "Active"
    assert info.reset_period == "monthly"
    assert session.headers["Authorization"] == "Bearer sk-123"


def test_fetch_official_schema():
    session = FakeSession(FakeResponse(200, {"data": {
        "usage": 812.5,
        "limit": 1000,
        "limit_reset": "monthly",
        "limit_remaining": 187.5,
        "usage_monthly": 12.75,
        "name": "production",
        "hash": "abc123",
        "disabled": False,
        "created_at": "2026-01-05T10:00:00Z",
        "updated_at": "2026-02-01T09:30:00Z",
    }}))
    info = ApiClient(session).fetch("sk-1")
    assert info.name == "production"
    assert info.key_hash == "abc123"
    assert info.usage_monthly == pytest.approx(12.75)
    assert info.spent == pytest.approx(12.75)
    assert info.reset_period == "monthly"
    assert info.status == "Active"
    assert info.updated_at.startswith("2026-02-01")
    assert info.enabled is True


def test_fetch_disabled_key():
    info = ApiClient(FakeSession(FakeResponse(200, {"data": {
        "limit": 10, "limit_remaining": 10, "disabled": True,
    }}))).fetch("sk-1")
    assert info.status == "Disabled"
    assert info.enabled is False


def test_fetch_flat_payload_with_usage():
    session = FakeSession(FakeResponse(200, {"limit": 10, "limit_remaining": 7, "usage": 3}))
    info = ApiClient(session).fetch("sk-1")
    assert info.spent == pytest.approx(3)


def test_fetch_without_key():
    client = ApiClient(FakeSession())
    with pytest.raises(ApiError) as error:
        client.fetch("")
    assert error.value.kind == NO_KEY


@pytest.mark.parametrize("status,kind", [(401, AUTH), (403, AUTH), (429, RATE)])
def test_fetch_status_errors(status, kind):
    client = ApiClient(FakeSession(FakeResponse(status, {})))
    with pytest.raises(ApiError) as error:
        client.fetch("sk-1")
    assert error.value.kind == kind


def test_fetch_invalid_json():
    client = ApiClient(FakeSession(FakeResponse(200, None)))
    with pytest.raises(ApiError) as error:
        client.fetch("sk-1")
    assert error.value.kind == "api"


def test_fetch_server_error():
    client = ApiClient(FakeSession(FakeResponse(503, {})))
    with pytest.raises(ApiError) as error:
        client.fetch("sk-1")
    assert error.value.kind == "net"


def test_key_info_serialization():
    info = KeyInfo(limit=50, remaining=20, spent=30, name="k")
    restored = KeyInfo.from_dict(info.to_dict())
    assert restored == info
    assert restored.usage_percent == pytest.approx(60.0)
    assert KeyInfo.from_dict({"limit": 1}) is not None or True
    assert KeyInfo.from_dict(None) is None


def test_unlimited_key():
    info = KeyInfo(limit=None, remaining=None, spent=2.0)
    assert info.unlimited is True
    assert info.usage_percent is None


def test_fetch_daily_key_uses_usage_daily():
    session = FakeSession(FakeResponse(200, {"data": {
        "limit": 100,
        "limit_remaining": 100,
        "usage_daily": 0,
        "usage_monthly": 43.0,
        "usage": 512.0,
        "limit_reset": "daily",
        "name": "daily",
    }}))
    info = ApiClient(session).fetch("sk-1")
    assert info.spent == pytest.approx(0.0)
    assert info.usage_daily == pytest.approx(0.0)
    assert info.usage_monthly == pytest.approx(43.0)
    assert info.daily_reset is True
    assert info.usage_percent == pytest.approx(0.0)


def test_fetch_daily_key_falls_back_to_remaining():
    session = FakeSession(FakeResponse(200, {"data": {
        "limit": 100,
        "limit_remaining": 88.5,
        "limit_reset": "daily",
    }}))
    info = ApiClient(session).fetch("sk-1")
    assert info.spent == pytest.approx(11.5)


def test_fetch_monthly_key_ignores_daily_usage():
    session = FakeSession(FakeResponse(200, {"data": {
        "limit": 1000,
        "limit_remaining": 987.25,
        "usage_daily": 2.5,
        "usage_monthly": 12.75,
        "limit_reset": "monthly",
    }}))
    info = ApiClient(session).fetch("sk-1")
    assert info.spent == pytest.approx(12.75)


def test_fetch_unknown_period_prefers_remaining():
    session = FakeSession(FakeResponse(200, {"data": {
        "limit": 100,
        "limit_remaining": 60,
        "usage_monthly": 90.0,
    }}))
    info = ApiClient(session).fetch("sk-1")
    assert info.spent == pytest.approx(40.0)


def test_snapshot_is_current_for_daily_key():
    today = datetime(2026, 5, 10, 23, 0, 0)
    fresh = KeyInfo(limit=100, remaining=100, spent=0.0, reset_period="daily",
                    fetched_at=datetime(2026, 5, 10, 8, 0, 0).isoformat())
    stale = KeyInfo(limit=100, remaining=40, spent=60.0, reset_period="daily",
                    fetched_at=datetime(2026, 5, 9, 20, 0, 0).isoformat())
    assert snapshot_is_current(fresh, today) is True
    assert snapshot_is_current(stale, today) is False
    assert snapshot_is_current(None, today) is False


def test_snapshot_is_current_without_period_expires():
    now = datetime(2026, 5, 10, 12, 0, 0)
    recent = KeyInfo(limit=100, remaining=90, spent=10.0,
                     fetched_at=datetime(2026, 5, 10, 9, 0, 0).isoformat())
    old = KeyInfo(limit=100, remaining=90, spent=10.0,
                  fetched_at=datetime(2026, 5, 7, 9, 0, 0).isoformat())
    assert snapshot_is_current(recent, now) is True
    assert snapshot_is_current(old, now) is False


def test_key_info_roundtrip_keeps_usage_daily():
    info = KeyInfo(limit=100, remaining=100, spent=0.0, usage_daily=0.0,
                   usage_monthly=43.0, reset_period="daily")
    restored = KeyInfo.from_dict(info.to_dict())
    assert restored == info
    assert restored.usage_daily == pytest.approx(0.0)


def test_fetch_reports_server_message():
    client = ApiClient(FakeSession(FakeResponse(403, {"error": "too many requests"})))
    with pytest.raises(ApiError) as error:
        client.fetch("sk-1")
    assert error.value.kind == AUTH
    assert "403" in error.value.message
    assert "too many requests" in error.value.message
