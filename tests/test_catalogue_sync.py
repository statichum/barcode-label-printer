import json
import threading
import time
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock
from zoneinfo import ZoneInfo

import httpx
from fastapi.testclient import TestClient

from app import main
from app.myob import MyobClient, MyobError
from tests.helpers import settings


def cached_item(code, **fields):
    return {"item_code": code, "description": code, "status": "Active", "global_references": [], **fields}


def install_snapshot(tmp_path, monkeypatch, items, checkpoint, full_at=None):
    monkeypatch.setattr(main, "settings", settings(tmp_path))
    monkeypatch.setattr(main, "barcode_catalog_cache", {"items": None, "stored_at": None, "generation": 0})
    monkeypatch.setattr(main, "barcode_stock_cache", {"quantities": None, "stored_at": None})
    snapshot = main.AssignmentCatalogue(items, checkpoint + 10, checkpoint, full_at)
    main._write_stored_assignment_catalog(snapshot)
    return snapshot


def test_manual_refresh_uses_syncer_root_then_fetches_only_changed_items(tmp_path, monkeypatch):
    checkpoint = int(time.time()) - 3600
    install_snapshot(
        tmp_path, monkeypatch,
        [cached_item("CHANGED"), cached_item("INACTIVE"), cached_item("UNCHANGED")],
        checkpoint, full_at=checkpoint,
    )
    client = MyobClient(main.settings)
    requests = []
    codes = ["CHANGED", "INACTIVE", "NEW"]
    since = datetime.fromtimestamp(checkpoint, timezone.utc) - timedelta(minutes=5)

    def handle(request):
        if request.url.path == "/entity/auth/login":
            return httpx.Response(204)
        requests.append(request)
        if request.url.path == f"{main.settings.myob_stock_change_api_root}/StockItem":
            return httpx.Response(200, json=[
                {"InventoryID": {"value": code}, "LastModified": {"value": since.isoformat()}}
                for code in codes
            ])
        return httpx.Response(200, json=[
            {
                "InventoryID": {"value": code},
                "ItemStatus": {"value": "Inactive" if code == "INACTIVE" else "Active"},
                "CrossReferences": [{
                    "AlternateType": {"value": "Global"},
                    "AlternateID": {"value": "0123456789"},
                    "Description": {"value": "BOX:25"},
                }] if code == "CHANGED" else [],
            }
            for code in codes
        ])

    client._client.close()
    with httpx.Client(base_url=main.settings.myob_base_url, transport=httpx.MockTransport(handle)) as http:
        client._client = http
        monkeypatch.setattr(main, "myob", client)
        response = TestClient(main.app).get("/api/barcode-entry/items?outer=true&refresh=true")

    assert len(requests) == 2
    feed, details = requests
    assert feed.url.params["$filter"] == f"LastModified ge datetimeoffset'{since.isoformat()}'"
    assert feed.url.params["$select"] == "InventoryID,LastModified"
    assert details.url.path == f"{main.settings.myob_api_root}/StockItem"
    assert details.url.params["$filter"] == " or ".join(f"InventoryID eq '{code}'" for code in codes)
    assert response.status_code == 200
    items = {item["item_code"]: item for item in response.json()["items"]}
    assert set(items) == {"CHANGED", "UNCHANGED", "NEW"}
    assert items["CHANGED"]["outer_packs"] == [{"barcode": "0123456789", "quantity": 25}]
    stored = main._read_stored_assignment_catalog()
    assert stored.checked_through > checkpoint
    assert stored.full_synced_at == checkpoint


def test_stock_change_feed_pages_by_inventory_code(tmp_path):
    config = settings(tmp_path)
    client = MyobClient(config)
    since = datetime(2026, 12, 1, tzinfo=timezone.utc)
    requests = []

    def handle(request):
        if request.url.path == "/entity/auth/login":
            return httpx.Response(204)
        requests.append(request)
        codes = [f"SKU{i:04d}" for i in range(500)] if len(requests) == 1 else ["SKU0500"]
        return httpx.Response(200, json=[
            {"InventoryID": {"value": code}, "LastModified": {"value": since.isoformat()}}
            for code in codes
        ])

    client._client.close()
    with httpx.Client(base_url=config.myob_base_url, transport=httpx.MockTransport(handle)) as http:
        client._client = http
        assert len(client.list_changed_stock_item_codes(since)) == 501

    assert requests[1].url.params["$filter"] == (
        f"LastModified ge datetimeoffset'{since.isoformat()}' and InventoryID gt 'SKU0499'"
    )


def test_failed_refresh_and_verified_barcode_writes_preserve_checkpoint(tmp_path, monkeypatch):
    checkpoint = int(time.time()) - 3600
    original = install_snapshot(tmp_path, monkeypatch, [cached_item("OLD")], checkpoint)
    myob = Mock()
    myob.list_changed_stock_item_codes.side_effect = MyobError("MYOB is unavailable")
    monkeypatch.setattr(main, "myob", myob)

    response = TestClient(main.app).get("/api/barcode-entry/items?refresh=true")
    assert response.status_code == 502
    assert main._read_stored_assignment_catalog() == original
    myob.list_active_stock_items.assert_not_called()

    main.update_stored_assignment_catalog({"OLD": cached_item("OLD", barcode="0123456789")})
    updated = main._read_stored_assignment_catalog()
    assert updated.items[0]["barcode"] == "0123456789"
    assert updated.checked_through == checkpoint
    assert updated.stored_at == original.stored_at


def test_legacy_snapshot_bootstraps_then_empty_delta_fetches_no_details(tmp_path, monkeypatch):
    checkpoint = int(time.time()) - 3600
    install_snapshot(tmp_path, monkeypatch, [], checkpoint)
    main._barcode_catalog_path().write_text(json.dumps({
        "version": 2, "items": [cached_item("OLD")], "stored_at": checkpoint,
    }))
    myob = Mock()
    myob.list_active_stock_items.return_value = [cached_item("BASELINE")]
    myob.list_changed_stock_item_codes.return_value = []
    monkeypatch.setattr(main, "myob", myob)

    assert [item["item_code"] for item in main.load_assignment_catalog()[0]] == ["OLD"]
    baseline, _ = main.load_assignment_catalog(refresh=True)
    assert [item["item_code"] for item in baseline] == ["BASELINE"]
    assert main.load_assignment_catalog(refresh=True)[0] == baseline
    myob.list_active_stock_items.assert_called_once_with()
    myob.list_changed_stock_item_codes.assert_called_once()
    myob.get_assignment_stock_items.assert_not_called()


def test_nightly_sync_replaces_snapshot_once_per_slot(tmp_path, monkeypatch):
    checkpoint = int(time.time()) - 3600
    install_snapshot(tmp_path, monkeypatch, [cached_item("REMOVED")], checkpoint, full_at=checkpoint)
    myob = Mock()
    myob.list_active_stock_items.return_value = [cached_item("NEW")]
    monkeypatch.setattr(main, "myob", myob)
    slot = checkpoint + 1800

    current, _ = main.load_assignment_catalog(full_sync_since=slot)
    assert [item["item_code"] for item in current] == ["NEW"]
    assert main.load_assignment_catalog(full_sync_since=slot)[0] == current
    myob.list_active_stock_items.assert_called_once_with()
    myob.list_changed_stock_item_codes.assert_not_called()
    assert main._read_stored_assignment_catalog().full_synced_at >= slot


def test_scheduler_uses_330_new_zealand_local_time(monkeypatch):
    nz = ZoneInfo("Pacific/Auckland")
    now = datetime(2026, 12, 2, 3, 35, tzinfo=nz)
    stopped = threading.Event()

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz)

    load = Mock(side_effect=lambda **_kwargs: stopped.set())
    monkeypatch.setattr(main, "datetime", FixedDatetime)
    monkeypatch.setattr(main, "load_assignment_catalog", load)
    main._run_nightly_catalog_sync(stopped)
    load.assert_called_once_with(full_sync_since=datetime(2026, 12, 2, 3, 30, tzinfo=nz).timestamp())
