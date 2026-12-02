import json
import time
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main
from app.models import OuterPackBarcodeCommitRequest
from app.myob import MyobClient, plan_outer_pack_barcodes, stock_item_assignment_view
from tests.helpers import settings


def reference(kind, barcode, description=None, *, row_id=None):
    return {
        "id": row_id,
        "AlternateType": {"value": kind},
        "AlternateID": {"value": barcode},
        "Description": {"value": description},
    }


def stock_item(code, *references):
    return {
        "InventoryID": {"value": code},
        "Description": {"value": "Tyre"},
        "ItemStatus": {"value": "Active"},
        "CrossReferences": list(references),
    }


@pytest.mark.parametrize("quantity", [0, -1, 2.5, "25", True, 9_007_199_254_740_992])
def test_outer_pack_job_requires_positive_whole_quantity(quantity):
    response = TestClient(main.app).post(
        "/api/outer-pack-barcode-entry/jobs",
        json={"entries": [{"item_code": "TYRE", "barcode": "001234", "quantity": quantity}]},
    )
    assert response.status_code == 422


@pytest.mark.parametrize("existing_pack, delete_applied", [(False, False), (True, True), (True, False)])
def test_outer_pack_job_writes_global_and_confirms_after_timeout(
    tmp_path, monkeypatch, existing_pack, delete_applied,
):
    config = settings(tmp_path, barcode_assignment_enabled=True)
    product = reference("Barcode", "4026495767644")
    vendor = reference("Vendor Part Number", "67644")
    unrelated = reference("Global", "OLD-ALIAS", "Old item code")
    other_pack = reference("Global", "999999", "BOX:12", row_id="old-pack")
    item = stock_item("TUS70400130", vendor, product, unrelated)
    if existing_pack:
        item["CrossReferences"].append(other_pack)
    requests = []

    def handler(request):
        if request.url.path == "/entity/auth/login":
            return httpx.Response(204)
        assert request.url.path.endswith("/StockItem")
        if request.method == "GET":
            assert request.url.params["$expand"] == "CrossReferences"
            return httpx.Response(200, json=[item])
        payload = json.loads(request.content)
        requests.append(payload)
        for row in payload["CrossReferences"]:
            if row.get("delete"):
                if delete_applied:
                    item["CrossReferences"] = [
                        existing for existing in item["CrossReferences"] if existing.get("id") != row["id"]
                    ]
            else:
                item["CrossReferences"].append(row)
        raise httpx.ReadTimeout("MYOB did not acknowledge the write", request=request)

    myob = MyobClient(config)
    myob._client.close()
    monkeypatch.setattr(main, "settings", config)
    monkeypatch.setattr(main, "myob", myob)
    initial = stock_item_assignment_view(item)
    monkeypatch.setattr(main, "load_assignment_catalog", lambda **_kwargs: ([initial], 1.0))
    save_catalogue = MagicMock()
    monkeypatch.setattr(main, "update_stored_assignment_catalog", save_catalogue)
    with (
        httpx.Client(base_url="https://myob.test", transport=httpx.MockTransport(handler)) as transport,
        patch.object(main, "_run_nightly_catalog_sync"),
        TestClient(main.app) as client,
    ):
        myob._client = transport
        response = client.post(
            "/api/outer-pack-barcode-entry/jobs",
            json={"entries": [{"item_code": "tus70400130", "barcode": "4026495767651", "quantity": 25}]},
        )
        assert response.status_code == 202
        job_id = response.json()["job_id"]
        for _ in range(100):
            job = client.get(f"/api/barcode-entry/jobs/{job_id}").json()
            if job["status"] in {"failed", "complete"}:
                break
            time.sleep(0.01)

    replacement_rows = [{"id": "old-pack", "delete": True}] if existing_pack else []
    replacement_rows.append({
        "AlternateID": {"value": "4026495767651"},
        "AlternateType": {"value": "Global"},
        "Description": {"value": "BOX:25"},
    })
    assert requests == [{
        "InventoryID": {"value": "TUS70400130"},
        "CrossReferences": replacement_rows,
    }]
    assert job["status"] == "complete"
    assert item["CrossReferences"][:3] == [vendor, product, unrelated]
    assert save_catalogue.call_args.args[0]["TUS70400130"]["barcode"] == "4026495767644"
    if existing_pack and not delete_applied:
        assert job["result"] == {"count": 0, "unconfirmed": ["TUS70400130"], "entered": []}
        return

    assert job["result"] == {
        "count": 1,
        "unconfirmed": [],
        "entered": [{
            "item_code": "TUS70400130",
            "outer_packs": [{"barcode": "4026495767651", "quantity": 25}],
        }],
    }


@pytest.mark.parametrize("barcode", ["012345", "123450"])
def test_outer_pack_job_refuses_items_with_multiple_existing_box_barcodes(monkeypatch, barcode):
    item = stock_item_assignment_view(stock_item(
        "A",
        reference("Global", "012345", "BOX:25", row_id="first"),
        reference("Global", "112345", "BOX:12", row_id="second"),
    ))
    myob = MagicMock()
    myob.get_assignment_stock_items.return_value = {"A": item}
    monkeypatch.setattr(main, "myob", myob)
    monkeypatch.setattr(main, "load_assignment_catalog", lambda **_kwargs: ([item], 1.0))
    request = OuterPackBarcodeCommitRequest(
        entries=[{"item_code": "A", "barcode": barcode, "quantity": 25}]
    )

    with pytest.raises(main.HTTPException, match="Manage them directly in MYOB") as error:
        main._commit_outer_pack_barcodes(request, lambda *_args: None)
    assert error.value.status_code == 409
    myob.save_outer_pack_barcode.assert_not_called()


def test_outer_pack_rejects_conflicting_product_barcode(monkeypatch):
    myob = MagicMock()
    item = stock_item_assignment_view(stock_item("A"))
    owner = stock_item_assignment_view(stock_item("B", reference("Barcode", "001234")))
    myob.get_assignment_stock_items.return_value = {"A": item}
    monkeypatch.setattr(main, "myob", myob)
    monkeypatch.setattr(main, "load_assignment_catalog", lambda **_kwargs: ([item, owner], 1.0))
    request = OuterPackBarcodeCommitRequest(
        entries=[{"item_code": "A", "barcode": "001234", "quantity": 25}]
    )

    with pytest.raises(main.HTTPException, match="Barcode on B") as error:
        main._commit_outer_pack_barcodes(request, lambda *_args: None)
    assert error.value.status_code == 409
    myob.save_outer_pack_barcode.assert_not_called()


def test_existing_outer_pack_uses_its_own_row_for_quantity_changes():
    item = stock_item_assignment_view(stock_item(
        "A",
        reference("Barcode", "123456", row_id="product"),
        reference("Global", "012345", "BOX:25", row_id="outer"),
        reference("Global", "112345", "Legacy alias", row_id="other-global"),
    ))
    current = {"A": item}
    entry = {"item_code": "A", "barcode": "012345", "quantity": 25}
    assert plan_outer_pack_barcodes([entry], current, [item])[0]["action"] == "unchanged"
    entry["quantity"] = 30
    assert plan_outer_pack_barcodes([entry], current, [item]) == [
        {**entry, "action": "update", "reference_id": "outer"}
    ]
