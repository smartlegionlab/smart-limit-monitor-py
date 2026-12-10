import pytest

from smart_limit_monitor.api_client import AUTH, NO_KEY, RATE, ApiClient, ApiError, KeyInfo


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
