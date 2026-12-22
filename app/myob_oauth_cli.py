from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from datetime import datetime, timezone

import httpx

from .config import Settings
from .myob import MyobClient, MyobError
from .myob_oauth import MyobOAuthError


def _probe(client: MyobClient) -> None:
    settings = client.settings
    endpoints = [
        ("StockItem", settings.myob_api_root, "InventoryID"),
        ("PurchaseOrder", settings.myob_api_root, "OrderNbr"),
        ("StockItem change feed", settings.myob_stock_change_api_root, "InventoryID,LastModified"),
    ]
    for label, root, fields in endpoints:
        entity = "StockItem" if label == "StockItem change feed" else label
        try:
            result = client._authenticated_request(
                "GET", f"{root}/{entity}", params={"$top": 1, "$select": fields}, timeout=15,
            )
            result.raise_for_status()
            if not isinstance(result.json(), list):
                raise MyobError(f"{label}: MYOB returned an unexpected response.")
        except httpx.HTTPStatusError as exc:
            raise MyobError(f"{label}: MYOB returned HTTP {exc.response.status_code}.") from None
        except (httpx.RequestError, ValueError):
            raise MyobError(f"{label}: could not read a valid response from MYOB.") from None
        print(f"MYOB OAuth probe: {label} OK")


def main() -> int:
    parser = argparse.ArgumentParser(description="Set up or check Label Station's MYOB OAuth grant.")
    parser.add_argument("command", choices=["connect", "status", "refresh", "probe"])
    command = parser.parse_args().command
    try:
        settings = replace(Settings.from_env(), myob_auth_mode="oauth")
        client = MyobClient(settings)
        with client._client as transport:
            store = client.oauth
            assert store is not None
            if command == "connect":
                store.connect(transport, settings.myob_username, settings.myob_password)
            elif command == "refresh":
                store.access_token(transport, force=True)
            elif command == "probe":
                _probe(client)
            expires = store.status()
            if expires is None:
                print("Label Station is not connected to MYOB OAuth.")
                return 1
            print(f"MYOB OAuth connected. Access token expiry: {datetime.fromtimestamp(expires / 1000, timezone.utc).isoformat()}")
    except (MyobError, MyobOAuthError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
