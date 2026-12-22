from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qs

import httpx
import pytest

from app import myob_oauth
from app.myob import MyobClient, MyobError
from app.myob_oauth import MyobOAuthError, MyobOAuthStore
from app.myob_oauth_cli import _probe
from tests.helpers import settings


def oauth_settings(tmp_path, **overrides):
    return settings(tmp_path, **{
        "myob_auth_mode": "oauth",
        "myob_oauth_client_id": "label-station@PRV",
        "myob_oauth_client_secret": "test-client-secret",
        **overrides,
    })


def token(number, **extra):
    return httpx.Response(200, json={
        "token_type": "Bearer",
        "access_token": f"access-{number}",
        "refresh_token": f"refresh-{number}",
        "expires_in": 3600,
        "scope": "api offline_access",
        **extra,
    }, headers={"Set-Cookie": "ignored=old; Path=/; Secure"})


def transport(config, handler):
    return httpx.Client(base_url=config.myob_base_url, transport=httpx.MockTransport(handler))


def test_oauth_cli_uses_existing_grant_on_restart_and_probes_both_api_roots(tmp_path, capsys):
    config = oauth_settings(tmp_path)
    paths = []

    def handle(request):
        assert "cookie" not in request.headers
        if request.method == "POST":
            assert request.url.path == "/identity/connect/token"
            assert parse_qs(request.content.decode()) == {
                "grant_type": ["password"],
                "client_id": ["label-station@PRV"],
                "client_secret": ["test-client-secret"],
                "username": ["test-user"],
                "password": ["test-password"],
                "scope": ["api offline_access"],
            }
            return token(1)
        assert request.headers["authorization"] == "Bearer access-1"
        assert request.url.params["$top"] == "1"
        paths.append(request.url.path)
        return httpx.Response(200, json=[])

    store = MyobOAuthStore(config)
    with transport(config, handle) as http:
        store.connect(http, config.myob_username, config.myob_password)
        client = MyobClient(oauth_settings(tmp_path, myob_username="", myob_password=""))
        client._client.close()
        client._client = http
        assert client.settings.myob_auth_issues() == []
        _probe(client)

    assert store.token_db.stat().st_mode & 0o777 == 0o600
    assert paths == [
        f"{config.myob_api_root}/StockItem",
        f"{config.myob_api_root}/PurchaseOrder",
        f"{config.myob_stock_change_api_root}/StockItem",
    ]
    assert "access-1" not in capsys.readouterr().out


def test_oauth_401_renews_and_retries_a_read_but_never_replays_a_write(tmp_path):
    config = oauth_settings(tmp_path)
    api_calls = []
    refresh_calls = []

    def handle(request):
        assert "cookie" not in request.headers
        if request.url.path == "/identity/connect/token":
            form = parse_qs(request.content.decode())
            if form["grant_type"] == ["password"]:
                return token(1)
            refresh_calls.append(form["refresh_token"][0])
            return token(len(refresh_calls) + 1)
        method = request.method
        auth = request.headers["authorization"]
        api_calls.append((method, auth))
        if (method, auth) == ("GET", "Bearer access-2"):
            return httpx.Response(200, json=[])
        return httpx.Response(401)

    client = MyobClient(config)
    client._client.close()
    with transport(config, handle) as http:
        client._client = http
        client.oauth.connect(http, config.myob_username, config.myob_password)
        assert client.get_assignment_stock_items(["SKU"]) == {}
        with pytest.raises(MyobError, match="HTTP 401"):
            client.save_outer_pack_barcode("SKU", "0123456789", 25)
        assert client.oauth.access_token(http) == "access-3"

    assert refresh_calls == ["refresh-1", "refresh-2"]
    assert api_calls == [
        ("GET", "Bearer access-1"), ("GET", "Bearer access-2"), ("PUT", "Bearer access-2"),
    ]


def test_oauth_stock_availability_uses_bearer_for_streaming(tmp_path):
    config = oauth_settings(tmp_path)

    def handle(request):
        if request.url.path == "/identity/connect/token":
            return token(1)
        assert request.headers["authorization"] == "Bearer access-1"
        assert "cookie" not in request.headers
        assert request.method == "PUT"
        assert request.url.path.endswith("/StockAvailability")
        return httpx.Response(200, json={"Result": [{
            "InventoryID": {"value": "SKU"}, "WarehouseID": {"value": "MAIN"},
            "QtyAvailable": {"value": 7},
        }]})

    client = MyobClient(config)
    client._client.close()
    with transport(config, handle) as http:
        client._client = http
        client.oauth.connect(http, config.myob_username, config.myob_password)
        assert client.get_main_qty_available(["SKU"]) == {"SKU": 7}


def test_two_stores_share_a_single_refresh_after_token_rejection(tmp_path):
    config = oauth_settings(tmp_path)
    first = MyobOAuthStore(config)
    other_process_store = MyobOAuthStore(config)
    calls = []

    def handle(request):
        form = parse_qs(request.content.decode())
        calls.append(form["grant_type"][0])
        return token(len(calls))

    with transport(config, handle) as http:
        first.connect(http, config.myob_username, config.myob_password)
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = set(executor.map(
                lambda store: store.access_token(http, rejected="access-1"),
                [first, other_process_store],
            ))
    assert results == {"access-2"}
    assert calls == ["password", "refresh_token"]


def test_oauth_refreshes_near_expiry_and_keeps_rotating_token(tmp_path, monkeypatch):
    config = oauth_settings(tmp_path)
    now = [1000]
    monkeypatch.setattr(myob_oauth.time, "time", lambda: now[0])
    refreshes = []

    def handle(request):
        form = parse_qs(request.content.decode())
        if form["grant_type"] == ["password"]:
            return token(1)
        refreshes.append(form["refresh_token"][0])
        return token(len(refreshes) + 1)

    store = MyobOAuthStore(config)
    with transport(config, handle) as http:
        store.connect(http, config.myob_username, config.myob_password)
        now[0] += 3550
        assert store.access_token(http) == "access-2"
        assert store.access_token(http, force=True) == "access-3"
    assert refreshes == ["refresh-1", "refresh-2"]


def test_oauth_refuses_cross_origin_and_does_not_fall_back_without_a_grant(tmp_path):
    config = oauth_settings(tmp_path)
    client = MyobClient(config)
    client._client.close()
    calls = []
    with transport(config, lambda request: calls.append(request)) as http:
        client._client = http
        with pytest.raises(MyobError, match="different origin"):
            client._authenticated_request("GET", "https://elsewhere.invalid/StockItem")
        with pytest.raises(MyobError, match="not connected"):
            client.get_assignment_stock_items(["SKU"])
    assert calls == []


def test_oauth_rejects_an_insecure_token_database(tmp_path):
    store = MyobOAuthStore(oauth_settings(tmp_path, myob_oauth_token_db=tmp_path / "grant.db"))
    store.token_db.touch()
    store.token_db.chmod(0o644)
    with pytest.raises(MyobOAuthError, match="owner-only"):
        store.status()
