from __future__ import annotations

import hmac
import json
import logging
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import datetime, time as local_time, timedelta, timezone
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

import httpx
import psycopg
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .barcode_sequence import BarcodeSequenceError, reserve_barcode_assignments
from .config import Settings
from .database import CatalogRepository
from .labels import PrintService, build_large_label
from .models import (
    BarcodeAdminLoginRequest,
    BarcodeAssignmentCommitRequest,
    BarcodeAssignmentPreviewRequest,
    BarcodeCheckRequest,
    BarcodeEntryCommitRequest,
    ManualItemLookupRequest,
    OuterPackBarcodeCommitRequest,
    PrintRequest,
    PurchaseOrderLookupRequest,
    StaffLabelPrintRequest,
)
from .myob import (
    BarcodeAssignmentConflict,
    BarcodeOwnershipConflict,
    MyobClient,
    MyobError,
    PurchaseOrderNotFound,
    _barcode_reference_values,
    merge_catalog_items,
    merge_purchase_order,
    outer_pack_references,
    plan_entered_barcodes,
    plan_outer_pack_barcodes,
    refresh_barcode_assignment_targets,
    supplier_reference_values,
    validate_barcode_assignments,
)
from .printer import PrinterDiscovery, PrinterUnavailable


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("barcode-printer")

settings = Settings.from_env()
catalog = CatalogRepository(settings)
myob = MyobClient(settings)
discovery = PrinterDiscovery(settings)
printing = PrintService(settings, discovery)
large_printer_settings = settings.large_label_settings()
large_discovery = PrinterDiscovery(
    large_printer_settings, cache_filename="large-printer.json"
)
large_printing = PrintService(
    large_printer_settings,
    large_discovery,
    label_builder=build_large_label,
    spool_extension="zpl",
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.spool_dir.mkdir(parents=True, exist_ok=True)
    missing = settings.validate_runtime()
    if missing:
        logger.warning("Missing runtime settings: %s", ", ".join(missing))

    stopped = threading.Event()
    if not settings.myob_auth_issues():
        threading.Thread(
            target=_run_nightly_catalog_sync,
            args=(stopped,),
            name="nightly-catalog-sync",
            daemon=True,
        ).start()
    try:
        yield
    finally:
        stopped.set()


app = FastAPI(
    title="PRV Barcode Printer",
    version="1.21.0",
    docs_url="/api/docs",
    redoc_url=None,
    lifespan=lifespan,
)

static_dir = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=static_dir), name="static")

barcode_admin_sessions: dict[str, float] = {}
barcode_large_batch_sessions: dict[str, float] = {}
barcode_assignment_previews: dict[str, dict] = {}
barcode_catalog_cache: dict = {"items": None, "stored_at": None, "generation": 0}
barcode_stock_cache: dict = {"quantities": None, "stored_at": None}
barcode_entry_jobs: dict[str, dict] = {}
barcode_assignment_jobs: dict[str, dict] = {}
stock_refresh_jobs: dict[str, dict] = {}
barcode_admin_lock = threading.Lock()
barcode_catalog_refresh_lock = threading.Lock()
barcode_stock_refresh_lock = threading.Lock()
barcode_write_lock = threading.Lock()
barcode_entry_jobs_lock = threading.Lock()
barcode_assignment_jobs_lock = threading.Lock()
stock_refresh_jobs_lock = threading.Lock()
DEFAULT_BARCODE_ASSIGNMENT_LIMIT = 350
BARCODE_STOCK_CACHE_SECONDS = 24 * 60 * 60
BARCODE_ENTRY_JOB_RETENTION_SECONDS = 60 * 60
STOCK_REFRESH_JOB_RETENTION_SECONDS = 60 * 60
BARCODE_VERIFICATION_BATCH_SIZE = 5
CATALOG_CHANGE_OVERLAP = timedelta(minutes=5)
CATALOG_NIGHTLY_TIME = local_time(3, 30)
CATALOG_NIGHTLY_WINDOW = timedelta(minutes=75)


@dataclass(frozen=True)
class AssignmentCatalogue:
    items: list[dict]
    stored_at: float
    checked_through: int | None = None
    full_synced_at: int | None = None

    def has_global_references(self) -> bool:
        return all("global_references" in item for item in self.items)

    def public_snapshot(self) -> tuple[list[dict], float]:
        return self.items, self.stored_at


def _bearer_token(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Barcode administration PIN required")
    return authorization.removeprefix("Bearer ").strip()


def require_barcode_admin(authorization: str | None) -> str:
    token = _bearer_token(authorization)
    now = time.monotonic()
    with barcode_admin_lock:
        expires_at = barcode_admin_sessions.get(token, 0)
        if expires_at <= now:
            barcode_admin_sessions.pop(token, None)
            barcode_large_batch_sessions.pop(token, None)
            raise HTTPException(status_code=401, detail="Barcode administration session expired")
    return token


def renew_barcode_admin_session(token: str) -> int:
    expires_in = max(5, settings.barcode_admin_session_minutes) * 60
    expires_at = time.monotonic() + expires_in
    with barcode_admin_lock:
        barcode_admin_sessions[token] = expires_at
        if token in barcode_large_batch_sessions:
            barcode_large_batch_sessions[token] = expires_at
    return expires_in


def large_barcode_batches_unlocked(token: str) -> bool:
    now = time.monotonic()
    with barcode_admin_lock:
        expires_at = barcode_large_batch_sessions.get(token, 0)
        if expires_at <= now:
            barcode_large_batch_sessions.pop(token, None)
            return False
    return True


def _barcode_catalog_path() -> Path:
    return settings.data_dir / "barcode-stock-items.json"


def _barcode_stock_path() -> Path:
    return settings.data_dir / "barcode-stock-on-hand.json"


def _read_stored_assignment_catalog() -> AssignmentCatalogue | None:
    path = _barcode_catalog_path()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        items = payload["items"]
        stored_at = float(payload["stored_at"])
        if payload.get("version") not in {2, 3} or not isinstance(items, list):
            raise ValueError("unsupported catalogue format")
        return AssignmentCatalogue(
            [item for item in items if item.get("status") == "Active"],
            stored_at,
            payload.get("checked_through"),
            payload.get("full_synced_at"),
        )
    except FileNotFoundError:
        return None
    except (AttributeError, KeyError, TypeError, ValueError, OSError) as exc:
        logger.warning("Ignoring unreadable stored barcode catalogue: %s", exc)
        return None


def _write_stored_assignment_catalog(snapshot: AssignmentCatalogue) -> None:
    path = _barcode_catalog_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps({
            "version": 3,
            "items": snapshot.items,
            "stored_at": snapshot.stored_at,
            "checked_through": snapshot.checked_through,
            "full_synced_at": snapshot.full_synced_at,
        }),
        encoding="utf-8",
    )
    temporary.replace(path)


def _assignment_catalog_state() -> tuple[AssignmentCatalogue | None, int]:
    with barcode_admin_lock:
        items = barcode_catalog_cache["items"]
        generation = barcode_catalog_cache["generation"]
        if items is None:
            return None, generation
        return AssignmentCatalogue(
            items,
            barcode_catalog_cache["stored_at"],
            barcode_catalog_cache.get("checked_through"),
            barcode_catalog_cache.get("full_synced_at"),
        ), generation


def _set_assignment_catalog(snapshot: AssignmentCatalogue, *, synced: bool = False) -> None:
    with barcode_admin_lock:
        barcode_catalog_cache.update(
            items=snapshot.items,
            stored_at=snapshot.stored_at,
            checked_through=snapshot.checked_through,
            full_synced_at=snapshot.full_synced_at,
        )
        if synced:
            barcode_catalog_cache["generation"] += 1


def _stored_assignment_item(item: dict) -> dict:
    stored = dict(item)
    stored["alternate_ids"] = sorted(item.get("alternate_ids", []))
    barcode_ids = item.get("barcode_ids")
    if barcode_ids is None:
        selected = item.get("barcode_reference_value") or item.get("barcode")
        barcode_ids = {selected} if selected else set()
    stored["barcode_ids"] = sorted(barcode_ids)
    stored["supplier_codes"] = sorted(supplier_reference_values(item))
    return stored


def _public_assignment_catalog(items: list[dict]) -> list[dict]:
    return [
        {
            "item_code": item["item_code"],
            "description": item["description"],
            "barcode": item.get("barcode_reference_value"),
            "assignable": item.get("barcode_reference_count", 0) <= 1,
            "warning": (
                "Multiple Barcode rows must be cleaned up in MYOB"
                if item.get("barcode_reference_count", 0) > 1
                else None
            ),
        }
        for item in items
        if item.get("status") == "Active"
    ]


def _public_barcode_entry_catalog(
    items: list[dict], quantities: dict[str, int] | None = None
) -> list[dict]:
    quantities = quantities or {}
    public_items = []
    for item in items:
        if item.get("status") != "Active":
            continue
        barcode_value = str(item.get("barcode_reference_value") or "").strip()
        has_barcode = bool(barcode_value and barcode_value.casefold() != "x")
        duplicate_rows = item.get("barcode_reference_count", 0) > 1
        public_items.append(
            {
                "item_code": item["item_code"],
                "description": item["description"],
                "barcode": item.get("barcode"),
                "outer_packs": [
                    {"barcode": pack["barcode"], "quantity": pack["quantity"]}
                    for pack in outer_pack_references(item)
                ],
                "stock_on_hand": quantities.get(item["item_code"].upper()),
                "barcode_entry_allowed": not duplicate_rows,
                "warning": (
                    "Multiple Barcode rows must be cleaned up in MYOB"
                    if duplicate_rows
                    else f"Current barcode {barcode_value} will be replaced"
                    if has_barcode
                    else None
                ),
            }
        )
    return public_items


def _read_stored_barcode_stock() -> tuple[dict[str, int], float] | None:
    path = _barcode_stock_path()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        stored_at = float(payload["stored_at"])
        raw_quantities = payload["quantities"]
        if payload.get("version") != 2 or not isinstance(raw_quantities, dict):
            raise ValueError("unsupported stock snapshot format")
        quantities = {
            str(code).strip().upper(): max(0, int(quantity))
            for code, quantity in raw_quantities.items()
            if str(code).strip()
        }
        return quantities, stored_at
    except FileNotFoundError:
        return None
    except (KeyError, TypeError, ValueError, OSError, json.JSONDecodeError) as exc:
        logger.warning("Ignoring unreadable barcode stock snapshot: %s", exc)
        return None


def _write_stored_barcode_stock(
    quantities: dict[str, int], stored_at: float
) -> None:
    path = _barcode_stock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(
            {"version": 2, "stored_at": stored_at, "quantities": quantities}
        ),
        encoding="utf-8",
    )
    temporary.replace(path)


def load_barcode_stock_on_hand(
    refresh: bool = False,
    progress: Callable[[str, int, int, str], None] | None = None,
) -> tuple[dict[str, int], float | None, bool]:
    with barcode_stock_refresh_lock:
        quantities = barcode_stock_cache["quantities"]
        stored_at = barcode_stock_cache["stored_at"]
        if not refresh and quantities is not None:
            fresh = bool(
                stored_at
                and time.time() - stored_at < BARCODE_STOCK_CACHE_SECONDS
            )
            return (quantities if fresh else {}), stored_at, fresh

        if not refresh:
            stored = _read_stored_barcode_stock()
            if stored is None:
                return {}, None, False
            quantities, stored_at = stored
            barcode_stock_cache.update(
                {"quantities": quantities, "stored_at": stored_at}
            )
            fresh = time.time() - stored_at < BARCODE_STOCK_CACHE_SECONDS
            return (quantities if fresh else {}), stored_at, fresh

        items, _ = load_assignment_catalog()
        item_codes = [
            item["item_code"] for item in items if item.get("status") == "Active"
        ]
        total = len(item_codes)
        if progress:
            progress(
                "requesting",
                0,
                total,
                f"Requesting MAIN availability for {total:,} stock items from MYOB…",
            )

        def report_rows(completed: int, row_total: int) -> None:
            if progress:
                progress(
                    "receiving",
                    completed,
                    row_total,
                    f"Receiving stock items: {completed:,} / {row_total:,}",
                )

        if progress:
            quantities = myob.get_main_qty_available(
                item_codes, progress=report_rows
            )
            progress("storing", total, total, "Saving the refreshed stock snapshot…")
        else:
            quantities = myob.get_main_qty_available(item_codes)
        stored_at = time.time()
        _write_stored_barcode_stock(quantities, stored_at)
        barcode_stock_cache.update(
            {"quantities": quantities, "stored_at": stored_at}
        )
        logger.info("Stored MAIN available stock for %s items", len(quantities))
        return quantities, stored_at, True


def load_assignment_catalog(
    refresh: bool = False, *, require_global_references: bool = False,
    full_sync_since: float | None = None,
) -> tuple[list[dict], float]:
    snapshot, starting_generation = _assignment_catalog_state()
    if (
        snapshot is not None and not refresh and full_sync_since is None
        and (not require_global_references or snapshot.has_global_references())
    ):
        return snapshot.public_snapshot()

    with barcode_catalog_refresh_lock:
        snapshot, generation = _assignment_catalog_state()
        if snapshot is None:
            snapshot = _read_stored_assignment_catalog()
            if snapshot is not None:
                _set_assignment_catalog(snapshot)

        if snapshot is not None and (not require_global_references or snapshot.has_global_references()):
            if full_sync_since is not None:
                if snapshot.full_synced_at is not None and snapshot.full_synced_at >= full_sync_since:
                    return snapshot.public_snapshot()
            elif not refresh or generation != starting_generation:
                return snapshot.public_snapshot()

        # Use the start time so edits made while pages are loading are still
        # eligible for the next incremental sync.
        started_at = int(time.time())
        if (
            full_sync_since is None
            and snapshot is not None
            and snapshot.checked_through is not None
            and snapshot.checked_through <= started_at
            and snapshot.has_global_references()
        ):
            since = datetime.fromtimestamp(snapshot.checked_through, timezone.utc) - CATALOG_CHANGE_OVERLAP
            changed_codes = myob.list_changed_stock_item_codes(since)
            changes = myob.get_assignment_stock_items(changed_codes) if changed_codes else {}
            by_code = {item["item_code"].upper(): item for item in snapshot.items}
            for code in changed_codes:
                key = code.upper()
                item = changes.get(key)
                if item is not None and not item.get("status"):
                    raise MyobError(f"MYOB did not return a stock-item status for {code}.")
                if item is not None and item["status"] == "Active":
                    by_code[key] = _stored_assignment_item(item)
                else:
                    by_code.pop(key, None)
            updated = AssignmentCatalogue(
                list(by_code.values()), time.time(), started_at, snapshot.full_synced_at,
            )
            sync_detail = f"incremental sync since {since.isoformat()} ({len(changed_codes)} changes)"
        else:
            items = [
                _stored_assignment_item(item)
                for item in myob.list_active_stock_items()
                if item["status"] == "Active"
            ]
            updated = AssignmentCatalogue(items, time.time(), started_at, started_at)
            sync_detail = "full sync"
        _write_stored_assignment_catalog(updated)
        _set_assignment_catalog(updated, synced=True)
        logger.info("Stored %s active stock items after %s", len(updated.items), sync_detail)
        return updated.public_snapshot()


def update_stored_assignment_catalog(verified_items: dict[str, dict]) -> None:
    with barcode_catalog_refresh_lock:
        snapshot, _ = _assignment_catalog_state()
        if snapshot is None:
            snapshot = _read_stored_assignment_catalog()
        if snapshot is None:
            return
        updated_items = []
        for item in snapshot.items:
            verified = verified_items.get(item["item_code"].upper())
            if verified is None:
                updated_items.append(item)
            elif verified.get("status") == "Active":
                updated_items.append(_stored_assignment_item(verified))
        updated = replace(snapshot, items=updated_items)
        _write_stored_assignment_catalog(updated)
        _set_assignment_catalog(updated)


def _run_nightly_catalog_sync(stopped: threading.Event) -> None:
    nz = ZoneInfo("Pacific/Auckland")
    while not stopped.is_set():
        now = datetime.now(nz)
        slot = datetime.combine(now.date(), CATALOG_NIGHTLY_TIME, tzinfo=nz)
        if slot <= now < slot + CATALOG_NIGHTLY_WINDOW:
            try:
                load_assignment_catalog(full_sync_since=slot.timestamp())
            except Exception:
                logger.exception("Nightly MYOB catalogue sync failed; keeping the previous snapshot")
                stopped.wait(300)
                continue
            slot += timedelta(days=1)
        elif now >= slot:
            slot += timedelta(days=1)
        while not stopped.is_set():
            delay = slot.timestamp() - time.time()
            if delay <= 0:
                break
            stopped.wait(min(delay, 60))


def load_catalog_items(item_codes: list[str]):
    codes = list(dict.fromkeys(code.strip().upper() for code in item_codes if code.strip()))
    database_items = catalog.get_items(codes)
    myob_items = myob.get_stock_items(codes)
    return merge_catalog_items(codes, database_items, myob_items)


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(static_dir / "index.html")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return FileResponse(static_dir / "icon-192.png", media_type="image/png")


@app.get("/service-worker.js", include_in_schema=False)
def service_worker():
    return FileResponse(
        static_dir / "service-worker.js",
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "PRV Barcode Printer",
        "myob_auth_mode": settings.myob_auth_mode,
        "print_enabled": settings.print_enabled,
        "large_print_enabled": settings.large_print_enabled,
        "barcode_assignment_enabled": settings.barcode_assignment_enabled,
        "missing_configuration": settings.validate_runtime(),
    }


@app.post("/api/barcode-admin/login")
def barcode_admin_login(request: BarcodeAdminLoginRequest):
    if not settings.barcode_admin_pin:
        raise HTTPException(status_code=503, detail="BARCODE_ADMIN_PIN is not configured")
    if not hmac.compare_digest(request.pin, settings.barcode_admin_pin):
        raise HTTPException(status_code=401, detail="Incorrect barcode administration PIN")
    token = secrets.token_urlsafe(32)
    expires_in = renew_barcode_admin_session(token)
    return {"token": token, "expires_in_seconds": expires_in}


@app.get("/api/barcode-admin/items")
def barcode_admin_items(
    refresh: bool = False,
    authorization: str | None = Header(default=None),
):
    require_barcode_admin(authorization)
    try:
        items, stored_at = load_assignment_catalog(refresh=refresh)
    except (MyobError, httpx.RequestError) as exc:
        logger.warning("MYOB barcode catalog lookup failed: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"items": _public_assignment_catalog(items), "stored_at": stored_at}


@app.get("/api/barcode-entry/items")
def barcode_entry_items(refresh: bool = False, outer: bool = False):
    try:
        if outer:
            items, stored_at = load_assignment_catalog(refresh=refresh, require_global_references=True)
        else:
            items, stored_at = load_assignment_catalog(refresh=refresh)
        quantities, stock_stored_at, stock_cache_fresh = (
            load_barcode_stock_on_hand()
        )
    except (MyobError, httpx.RequestError) as exc:
        logger.warning("MYOB barcode entry catalogue lookup failed: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {
        "items": _public_barcode_entry_catalog(items, quantities),
        "stored_at": stored_at,
        "stock_stored_at": stock_stored_at,
        "stock_cache_fresh": stock_cache_fresh,
        "stock_expires_at": (
            stock_stored_at + BARCODE_STOCK_CACHE_SECONDS
            if stock_stored_at
            else None
        ),
    }


@app.post("/api/barcodes/check")
def check_barcode(request: BarcodeCheckRequest):
    try:
        items, stored_at = load_assignment_catalog()
    except MyobError as exc:
        logger.warning("MYOB barcode check catalogue lookup failed: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    barcode_key = request.barcode.casefold()
    matches = [
        item
        for item in items
        if item.get("status") == "Active"
        and barcode_key != "x"
        and any(
            value.casefold() == barcode_key
            for value in _barcode_reference_values(item)
        )
    ]
    if not matches:
        return {
            "found": False,
            "barcode": request.barcode,
            "stored_at": stored_at,
        }
    if len(matches) > 1:
        item_codes = sorted(item["item_code"] for item in matches)
        raise HTTPException(
            status_code=409,
            detail=(
                f"Barcode {request.barcode} is linked to multiple MYOB items: "
                + ", ".join(item_codes)
            ),
        )

    item = matches[0]
    return {
        "found": True,
        "barcode": request.barcode,
        "item_code": item["item_code"],
        "description": item["description"],
        "supplier_codes": sorted(supplier_reference_values(item)),
        "stored_at": stored_at,
    }


@app.post("/api/barcode-entry/stock-on-hand/refresh")
def refresh_barcode_entry_stock_on_hand():
    try:
        quantities, stored_at, _ = load_barcode_stock_on_hand(refresh=True)
    except MyobError as exc:
        logger.warning("MYOB barcode stock-availability refresh failed: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {
        "quantities": quantities,
        "stored_at": stored_at,
        "stock_cache_fresh": True,
        "expires_at": stored_at + BARCODE_STOCK_CACHE_SECONDS,
    }


def _last_known_stock_item_count() -> int:
    with barcode_admin_lock:
        cached_items = barcode_catalog_cache["items"]
    if cached_items is not None:
        return sum(item.get("status") == "Active" for item in cached_items)
    stored = _read_stored_assignment_catalog()
    if stored is None:
        return 0
    return len(stored.items)


def _set_stock_refresh_job(job_id: str, **changes) -> None:
    with stock_refresh_jobs_lock:
        job = stock_refresh_jobs.get(job_id)
        if job is not None:
            if "completed" in changes and "total" in changes:
                sample = {
                    "phase": changes.get("phase", job.get("phase", "running")),
                    "completed": changes["completed"],
                    "total": changes["total"],
                    "message": changes.get("message", job.get("message", "")),
                }
                samples = job.setdefault("samples", [])
                if not samples or sample != samples[-1]:
                    samples.append(sample)
                    del samples[:-120]
            job.update(changes, updated_at=time.time())


def _run_stock_refresh_job(job_id: str) -> None:
    def report(phase: str, completed: int, total: int, message: str) -> None:
        _set_stock_refresh_job(
            job_id,
            status="running",
            phase=phase,
            completed=completed,
            total=total,
            message=message,
        )

    try:
        quantities, stored_at, _ = load_barcode_stock_on_hand(
            refresh=True, progress=report
        )
    except MyobError as exc:
        logger.warning("MYOB barcode stock-availability refresh failed: %s", exc)
        _set_stock_refresh_job(
            job_id,
            status="failed",
            phase="failed",
            error=str(exc),
            http_status=502,
        )
    except Exception:
        logger.exception("Unexpected stock-availability background job failure")
        _set_stock_refresh_job(
            job_id,
            status="failed",
            phase="failed",
            error="The stock refresh failed unexpectedly",
            http_status=500,
        )
    else:
        total = len(quantities)
        _set_stock_refresh_job(
            job_id,
            status="complete",
            phase="complete",
            completed=total,
            total=total,
            message=f"{total:,} stock items refreshed from MYOB",
            result={
                "quantities": quantities,
                "stored_at": stored_at,
                "stock_cache_fresh": True,
                "expires_at": stored_at + BARCODE_STOCK_CACHE_SECONDS,
            },
        )


@app.post("/api/stock-on-hand/refresh-jobs", status_code=202)
def start_stock_on_hand_refresh_job():
    now = time.time()
    with stock_refresh_jobs_lock:
        expired = [
            job_id
            for job_id, job in stock_refresh_jobs.items()
            if job.get("status") in {"complete", "failed"}
            and now - job.get("updated_at", now) > STOCK_REFRESH_JOB_RETENTION_SECONDS
        ]
        for job_id in expired:
            stock_refresh_jobs.pop(job_id, None)
        existing = next(
            (
                job
                for job in stock_refresh_jobs.values()
                if job.get("status") in {"queued", "running"}
            ),
            None,
        )
        if existing is not None:
            return {"job_id": existing["job_id"]}
        job_id = secrets.token_urlsafe(18)
        total = _last_known_stock_item_count()
        stock_refresh_jobs[job_id] = {
            "job_id": job_id,
            "status": "queued",
            "phase": "queued",
            "completed": 0,
            "total": total,
            "message": "Starting the MYOB stock refresh…",
            "samples": [],
            "updated_at": now,
        }
    threading.Thread(
        target=_run_stock_refresh_job,
        args=(job_id,),
        daemon=True,
        name=f"stock-refresh-{job_id[:8]}",
    ).start()
    return {"job_id": job_id}


@app.get("/api/stock-on-hand/refresh-jobs/{job_id}")
def stock_on_hand_refresh_job_status(job_id: str):
    with stock_refresh_jobs_lock:
        job = stock_refresh_jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Stock refresh job was not found")
        return dict(job)


@app.get("/api/stock-on-hand/status")
def stock_on_hand_status():
    quantities, stored_at, fresh = load_barcode_stock_on_hand()
    return {
        "available": bool(quantities) and fresh,
        "stored_at": stored_at,
        "stock_cache_fresh": fresh,
        "expires_at": (
            stored_at + BARCODE_STOCK_CACHE_SECONDS if stored_at else None
        ),
    }


def _barcode_write_workers(item_count: int) -> int:
    return max(1, min(settings.myob_barcode_write_concurrency, item_count))


def _barcode_chunks(values: list[str]) -> list[list[str]]:
    return [
        values[start : start + BARCODE_VERIFICATION_BATCH_SIZE]
        for start in range(0, len(values), BARCODE_VERIFICATION_BATCH_SIZE)
    ]


def _has_exact_barcode(item: dict | None, expected: str) -> bool:
    if item is None or item.get("barcode_reference_count") != 1:
        return False
    return {
        value.casefold() for value in _barcode_reference_values(item)
    } == {expected.casefold()}


def _commit_entered_barcodes(
    request: BarcodeEntryCommitRequest,
    progress=lambda phase, completed, total, message: None,
):
    if not settings.barcode_assignment_enabled:
        raise HTTPException(
            status_code=503,
            detail=(
                "Barcode writes are disabled; set "
                "BARCODE_ASSIGNMENT_ENABLED=true to enable them"
            ),
        )

    with barcode_write_lock:
        total = len(request.entries)
        progress("preparing", 0, total, f"Checking {total} product barcode(s)…")
        try:
            catalogue, _ = load_assignment_catalog()
            reassignment_item_codes = [
                reassignment.from_item_code
                for reassignment in request.reassignments
            ]
            current_items = myob.get_assignment_stock_items(
                [entry.item_code for entry in request.entries]
                + reassignment_item_codes
            )
            validation_items = [
                current_items.get(item["item_code"].upper(), item)
                for item in catalogue
            ]
            planned = plan_entered_barcodes(
                [entry.model_dump() for entry in request.entries],
                current_items,
                validation_items,
                [entry.model_dump() for entry in request.reassignments],
            )
        except BarcodeOwnershipConflict as exc:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "barcode_ownership_conflict",
                    "message": str(exc),
                    "conflicts": exc.conflicts,
                },
            ) from exc
        except BarcodeAssignmentConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except MyobError as exc:
            logger.warning("Final MYOB barcode entry check failed: %s", exc)
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        written: list[dict] = []
        removed = []
        try:
            removals = {
                (
                    removal["item_code"],
                    removal["barcode"],
                    removal["cross_reference_id"],
                )
                for entry in planned
                for removal in entry.get("remove_from", [])
            }
            removed_reference_ids = {entry[2] for entry in removals}
            if removals:
                progress(
                    "removing",
                    0,
                    total,
                    f"Removing {len(removals)} conflicting barcode link(s)…",
                )
            with ThreadPoolExecutor(
                max_workers=_barcode_write_workers(len(removals))
            ) as executor:
                removal_futures = {
                    executor.submit(
                        myob.remove_barcode, item_code, cross_reference_id
                    ): (item_code, barcode)
                    for item_code, barcode, cross_reference_id in sorted(removals)
                }
                removal_error = None
                for future in as_completed(removal_futures):
                    try:
                        future.result()
                    except Exception as exc:
                        removal_error = removal_error or exc
                    else:
                        item_code, barcode = removal_futures[future]
                        removed.append({"item_code": item_code, "barcode": barcode})
                if removal_error:
                    raise removal_error

            unchanged = [entry for entry in planned if entry["action"] == "unchanged"]
            sendable = [entry for entry in planned if entry["action"] != "unchanged"]
            sent_count = len(unchanged)
            progress(
                "sending",
                sent_count,
                total,
                f"{sent_count}/{total} sent to MYOB",
            )

            def write_entry(entry: dict) -> None:
                target_reference_id = entry.get("cross_reference_id")
                if target_reference_id in removed_reference_ids:
                    target_reference_id = None
                myob.assign_barcode(
                    entry["item_code"], entry["barcode"], target_reference_id
                )

            with ThreadPoolExecutor(
                max_workers=_barcode_write_workers(len(sendable))
            ) as executor:
                write_futures = {
                    executor.submit(write_entry, entry): entry for entry in sendable
                }
                write_error = None
                for future in as_completed(write_futures):
                    try:
                        future.result()
                    except Exception as exc:
                        write_error = write_error or exc
                    else:
                        entry = write_futures[future]
                        written.append(entry)
                        sent_count += 1
                        progress(
                            "sending",
                            sent_count,
                            total,
                            f"{sent_count}/{total} sent to MYOB",
                        )
                if write_error:
                    raise write_error

            target_codes = list(
                dict.fromkeys(entry["item_code"] for entry in planned)
            )
            removed_owner_codes = list(
                dict.fromkeys(
                    removal["item_code"]
                    for removal in removed
                    if removal["item_code"].upper()
                    not in {code.upper() for code in target_codes}
                )
            )
            verified: dict[str, dict] = {}
            checked_count = 0
            target_code_keys = {code.upper() for code in target_codes}
            verification_codes = target_codes + removed_owner_codes
            verification_chunks = _barcode_chunks(verification_codes)
            progress("checking", 0, total, f"Checking 0/{total} in MYOB")
            with ThreadPoolExecutor(
                max_workers=_barcode_write_workers(len(verification_chunks))
            ) as executor:
                check_futures = {
                    executor.submit(myob.get_assignment_stock_items, chunk): chunk
                    for chunk in verification_chunks
                }
                for future in as_completed(check_futures):
                    verified.update(future.result())
                    checked_count += sum(
                        code.upper() in target_code_keys
                        for code in check_futures[future]
                    )
                    progress(
                        "checking",
                        checked_count,
                        total,
                        f"Checking {checked_count}/{total} in MYOB",
                    )
            failed_verification = [
                entry["item_code"]
                for entry in planned
                if not _has_exact_barcode(
                    verified.get(entry["item_code"].upper()), entry["barcode"]
                )
            ]
            if failed_verification:
                raise MyobError(
                    "MYOB did not return the entered barcode for: "
                    + ", ".join(failed_verification)
                )
            expected_by_code = {
                entry["item_code"].upper(): entry["barcode"].casefold()
                for entry in planned
            }
            failed_removals = [
                removal["item_code"]
                for removal in removed
                if verified.get(removal["item_code"].upper()) is None
                or (
                    removal["barcode"].casefold()
                    in {
                        value.casefold()
                        for value in _barcode_reference_values(
                            verified[removal["item_code"].upper()]
                        )
                    }
                    and expected_by_code.get(removal["item_code"].upper())
                    != removal["barcode"].casefold()
                )
            ]
            if failed_removals:
                raise MyobError(
                    "MYOB still returned the conflicting barcode for: "
                    + ", ".join(failed_removals)
                )
        except MyobError as exc:
            logger.exception(
                "Direct barcode entry failed after %s removals and %s writes",
                len(removed),
                len(written),
            )
            suffix = (
                " MYOB may contain partial changes; refresh from MYOB before retrying."
                if written or removed
                else ""
            )
            raise HTTPException(
                status_code=502, detail=f"{exc}.{suffix}".strip()
            ) from exc

        update_stored_assignment_catalog(verified)
        progress("complete", total, total, f"{total}/{total} confirmed in MYOB")
        logger.info("Entered MYOB barcodes for %s item(s)", len(planned))
        return {
            "entered": planned,
            "removed": removed,
            "count": len(planned),
            "written_count": len(written),
            "reassigned_count": len(removed),
        }


@app.post("/api/barcode-entry/commit")
def commit_entered_barcodes(request: BarcodeEntryCommitRequest):
    """Synchronous compatibility endpoint used by API clients and tests."""
    return _commit_entered_barcodes(request)


def _commit_outer_pack_barcodes(request: OuterPackBarcodeCommitRequest, progress) -> dict:
    entries = [entry.model_dump() for entry in request.entries]
    codes = [entry["item_code"] for entry in entries]
    total = len(entries)
    with barcode_write_lock:
        progress("preparing", 0, total, f"Checking {total} outer-pack barcode(s)…")
        try:
            catalogue, _ = load_assignment_catalog(require_global_references=True)
            current = myob.get_assignment_stock_items(codes)
            planned = plan_outer_pack_barcodes(entries, current, catalogue)
        except BarcodeAssignmentConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except (MyobError, httpx.RequestError) as exc:
            logger.warning("Outer-pack barcode preflight failed: %s", exc)
            raise HTTPException(status_code=502, detail="Could not check items in MYOB before saving.") from exc

        sent = sum(entry["action"] == "unchanged" for entry in planned)
        progress("sending", sent, total, f"{sent}/{total} sent to MYOB")
        with ThreadPoolExecutor(max_workers=_barcode_write_workers(total)) as executor:
            writes = {
                executor.submit(
                    myob.save_outer_pack_barcode,
                    entry["item_code"], entry["barcode"], entry["quantity"], entry["reference_id"],
                    replace_existing=entry["action"] == "replace",
                ): entry["item_code"]
                for entry in planned if entry["action"] != "unchanged"
            }
            for future in as_completed(writes):
                try:
                    future.result()
                except (MyobError, httpx.RequestError) as exc:
                    logger.warning("Outer-pack write for %s will be checked after error: %s", writes[future], exc)
                else:
                    sent += 1
                    progress("sending", sent, total, f"{sent}/{total} sent to MYOB")

        checked = 0
        verified = {}
        progress("checking", checked, total, f"Checking {checked}/{total} in MYOB")
        for chunk in _barcode_chunks(codes):
            try:
                verified.update(myob.get_assignment_stock_items(chunk))
            except (MyobError, httpx.RequestError) as exc:
                logger.warning("Could not verify outer-pack barcodes for %s: %s", ", ".join(chunk), exc)
            checked += len(chunk)
            progress("checking", checked, total, f"Checking {checked}/{total} in MYOB")
        if verified:
            update_stored_assignment_catalog(verified)

        entered = []
        unconfirmed = []
        for entry in planned:
            packs = outer_pack_references(verified.get(entry["item_code"], {}))
            if (
                len(packs) == 1
                and packs[0]["barcode"].casefold() == entry["barcode"].casefold()
                and packs[0]["quantity"] == entry["quantity"]
            ):
                entered.append({
                    "item_code": entry["item_code"],
                    "outer_packs": [
                        {"barcode": pack["barcode"], "quantity": pack["quantity"]} for pack in packs
                    ],
                })
            else:
                unconfirmed.append(entry["item_code"])
        return {"entered": entered, "unconfirmed": unconfirmed, "count": len(entered)}


def _set_barcode_entry_job(job_id: str, **changes) -> None:
    with barcode_entry_jobs_lock:
        barcode_entry_jobs[job_id].update(changes, updated_at=time.time())


def _run_barcode_entry_job(
    job_id: str, request: BarcodeEntryCommitRequest | OuterPackBarcodeCommitRequest
) -> None:
    def report(phase: str, completed: int, total: int, message: str) -> None:
        _set_barcode_entry_job(
            job_id,
            status="running",
            phase=phase,
            completed=completed,
            total=total,
            message=message,
        )

    try:
        if isinstance(request, OuterPackBarcodeCommitRequest):
            result = _commit_outer_pack_barcodes(request, report)
        else:
            result = _commit_entered_barcodes(request, report)
    except HTTPException as exc:
        detail = exc.detail
        message = detail.get("message", "MYOB update failed") if isinstance(detail, dict) else str(detail)
        _set_barcode_entry_job(
            job_id,
            status="failed",
            phase="failed",
            error=message,
            detail=detail,
            http_status=exc.status_code,
        )
    except Exception:
        logger.exception("Unexpected barcode-entry background job failure")
        _set_barcode_entry_job(
            job_id,
            status="failed",
            phase="failed",
            error="The barcode update failed unexpectedly",
            detail=None,
            http_status=500,
        )
    else:
        _set_barcode_entry_job(
            job_id,
            status="complete",
            phase="complete",
            completed=len(request.entries),
            message=f"{result['count']}/{len(request.entries)} confirmed in MYOB",
            result=result,
        )


@app.post("/api/barcode-entry/jobs", status_code=202)
def start_barcode_entry_job(request: BarcodeEntryCommitRequest):
    return _start_barcode_entry_job(request)


@app.post("/api/outer-pack-barcode-entry/jobs", status_code=202)
def start_outer_pack_barcode_entry_job(request: OuterPackBarcodeCommitRequest):
    return _start_barcode_entry_job(request)


def _start_barcode_entry_job(request: BarcodeEntryCommitRequest | OuterPackBarcodeCommitRequest):
    if not settings.barcode_assignment_enabled:
        raise HTTPException(
            status_code=503,
            detail=(
                "Barcode writes are disabled; set "
                "BARCODE_ASSIGNMENT_ENABLED=true to enable them"
            ),
        )
    now = time.time()
    with barcode_entry_jobs_lock:
        expired = [
            job_id
            for job_id, job in barcode_entry_jobs.items()
            if job.get("status") in {"complete", "failed"}
            and now - job.get("updated_at", now) > BARCODE_ENTRY_JOB_RETENTION_SECONDS
        ]
        for job_id in expired:
            barcode_entry_jobs.pop(job_id, None)
        job_id = secrets.token_urlsafe(18)
        barcode_entry_jobs[job_id] = {
            "job_id": job_id,
            "status": "queued",
            "phase": "queued",
            "completed": 0,
            "total": len(request.entries),
            "message": "Waiting to update MYOB…",
            "updated_at": now,
        }
    threading.Thread(
        target=_run_barcode_entry_job,
        args=(job_id, request),
        daemon=True,
        name=f"barcode-entry-{job_id[:8]}",
    ).start()
    return {"job_id": job_id}


@app.get("/api/barcode-entry/jobs/{job_id}")
def barcode_entry_job_status(job_id: str):
    with barcode_entry_jobs_lock:
        job = barcode_entry_jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Barcode update job was not found")
        return dict(job)


@app.post("/api/barcode-admin/unlock-large-batches")
def unlock_large_barcode_batches(
    request: BarcodeAdminLoginRequest,
    authorization: str | None = Header(default=None),
):
    admin_token = require_barcode_admin(authorization)
    if not hmac.compare_digest(request.pin, settings.barcode_admin_pin):
        raise HTTPException(status_code=403, detail="Incorrect administration PIN")
    with barcode_admin_lock:
        expires_at = barcode_admin_sessions[admin_token]
        barcode_large_batch_sessions[admin_token] = expires_at
    return {"unlocked": True}


@app.post("/api/barcode-admin/assignments/preview")
def preview_barcode_assignments(
    request: BarcodeAssignmentPreviewRequest,
    authorization: str | None = Header(default=None),
):
    admin_token = require_barcode_admin(authorization)
    if (
        len(request.item_codes) > DEFAULT_BARCODE_ASSIGNMENT_LIMIT
        and not large_barcode_batches_unlocked(admin_token)
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                f"Batches over {DEFAULT_BARCODE_ASSIGNMENT_LIMIT} items require "
                "the administration PIN to be re-entered"
            ),
        )
    try:
        all_items, _ = load_assignment_catalog()
        assignments = reserve_barcode_assignments(
            data_dir=settings.data_dir,
            item_codes=request.item_codes,
            active_items=all_items,
            load_all_items=lambda: myob.list_stock_items(active_only=False),
        )
    except BarcodeAssignmentConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except BarcodeSequenceError as exc:
        logger.error("Barcode sequence reservation failed: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except MyobError as exc:
        logger.warning("Barcode catalogue lookup failed: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    preview_token = secrets.token_urlsafe(32)
    with barcode_admin_lock:
        barcode_assignment_previews[preview_token] = {
            "admin_token": admin_token,
            "assignments": assignments,
            "expires_at": time.monotonic() + 600,
        }
    return {
        "preview_token": preview_token,
        "assignments": assignments,
        "writes_enabled": settings.barcode_assignment_enabled,
    }


def _prepare_barcode_assignment_commit(
    request: BarcodeAssignmentCommitRequest,
    admin_token: str,
) -> list[dict]:
    if not settings.barcode_assignment_enabled:
        raise HTTPException(
            status_code=503,
            detail="Barcode writes are disabled; set BARCODE_ASSIGNMENT_ENABLED=true to enable them",
        )
    with barcode_admin_lock:
        preview = barcode_assignment_previews.pop(request.preview_token, None)
    if (
        not preview
        or preview["admin_token"] != admin_token
        or preview["expires_at"] <= time.monotonic()
    ):
        raise HTTPException(status_code=409, detail="Assignment preview expired; review the items again")

    return preview["assignments"]


def _commit_barcode_assignments(
    assignments: list[dict],
    admin_token: str,
    progress=lambda phase, completed, total, message: None,
):
    with barcode_write_lock:
        return _commit_barcode_assignments_locked(
            assignments, admin_token, progress
        )


def _commit_barcode_assignments_locked(
    assignments: list[dict],
    admin_token: str,
    progress,
):
    # Re-read and validate while holding the shared write lock. This prevents
    # separate tablets from committing overlapping batches against stale data.
    try:
        all_items, _ = load_assignment_catalog()
        current_items = myob.get_assignment_stock_items(
            [item["item_code"] for item in assignments]
        )
        assignments = refresh_barcode_assignment_targets(assignments, current_items)
        validation_items = [
            current_items.get(item["item_code"].upper(), item)
            for item in all_items
        ]
        validate_barcode_assignments(assignments, validation_items)
    except BarcodeAssignmentConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except MyobError as exc:
        logger.warning("Final barcode catalogue check failed: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    write_acknowledged: list[dict] = []
    write_failures: list[tuple[dict, Exception]] = []
    verified: dict[str, dict] = {}
    confirmed_count = 0
    total = len(assignments)
    progress("sending", 0, total, f"0/{total} sent to MYOB")
    try:
        with ThreadPoolExecutor(
            max_workers=_barcode_write_workers(len(assignments))
        ) as executor:
            futures = {
                executor.submit(
                    myob.assign_barcode,
                    assignment["item_code"],
                    assignment["barcode"],
                    assignment.get("cross_reference_id"),
                ): assignment
                for assignment in assignments
            }
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as exc:
                    assignment = futures[future]
                    write_failures.append((assignment, exc))
                    logger.warning(
                        "MYOB barcode write for %s returned %s: %s; "
                        "the item will be read back before the batch is failed",
                        assignment["item_code"],
                        type(exc).__name__,
                        exc,
                    )
                else:
                    write_acknowledged.append(futures[future])
                    progress(
                        "sending",
                        len(write_acknowledged),
                        total,
                        f"{len(write_acknowledged)}/{total} sent to MYOB",
                    )

        # A write timeout is ambiguous: MYOB can commit the StockItem PUT but
        # take too long to return its response. Always read every target back
        # before deciding whether the batch succeeded or failed.
        checked = 0
        progress("checking", 0, total, f"Checking 0/{total} in MYOB")
        chunks = _barcode_chunks([item["item_code"] for item in assignments])
        with ThreadPoolExecutor(
            max_workers=_barcode_write_workers(len(chunks))
        ) as executor:
            futures = {
                executor.submit(myob.get_assignment_stock_items, chunk): chunk
                for chunk in chunks
            }
            for future in as_completed(futures):
                verified.update(future.result())
                checked += len(futures[future])
                progress(
                    "checking",
                    checked,
                    total,
                    f"Checking {checked}/{total} in MYOB",
                )
        failed_verification = [
            item["item_code"]
            for item in assignments
            if not _has_exact_barcode(
                verified.get(item["item_code"].upper()), item["barcode"]
            )
        ]
        confirmed_count = total - len(failed_verification)
        update_stored_assignment_catalog(verified)
        if failed_verification:
            raise MyobError(
                f"MYOB confirmed {confirmed_count}/{total} barcode assignments. "
                f"Not confirmed: {', '.join(failed_verification)}"
            )
        if write_failures:
            logger.warning(
                "MYOB read-back confirmed all %s barcode assignment(s) after "
                "%s write request(s) returned an error",
                total,
                len(write_failures),
            )
    except MyobError as exc:
        logger.exception(
            "Barcode assignment failed after %s acknowledged writes; "
            "MYOB read-back confirmed %s of %s",
            len(write_acknowledged),
            confirmed_count,
            total,
        )
        suffix = (
            " MYOB may already contain changes; refresh from MYOB before retrying."
            if confirmed_count or write_acknowledged or write_failures
            else ""
        )
        raise HTTPException(status_code=502, detail=f"{exc}.{suffix}".strip()) from exc

    renew_barcode_admin_session(admin_token)
    progress("complete", total, total, f"{total}/{total} confirmed in MYOB")
    logger.info("Assigned MYOB barcodes to %s item(s)", total)
    return {"assigned": assignments, "count": len(assignments)}


@app.post("/api/barcode-admin/assignments/commit")
def commit_barcode_assignments(
    request: BarcodeAssignmentCommitRequest,
    authorization: str | None = Header(default=None),
):
    admin_token = require_barcode_admin(authorization)
    assignments = _prepare_barcode_assignment_commit(request, admin_token)
    return _commit_barcode_assignments(assignments, admin_token)


def _set_barcode_assignment_job(job_id: str, **changes) -> None:
    with barcode_assignment_jobs_lock:
        barcode_assignment_jobs[job_id].update(changes, updated_at=time.time())


def _run_barcode_assignment_job(
    job_id: str, assignments: list[dict], admin_token: str
) -> None:
    def report(phase: str, completed: int, total: int, message: str) -> None:
        _set_barcode_assignment_job(
            job_id,
            status="running",
            phase=phase,
            completed=completed,
            total=total,
            message=message,
        )

    try:
        result = _commit_barcode_assignments(assignments, admin_token, report)
    except HTTPException as exc:
        _set_barcode_assignment_job(
            job_id,
            status="failed",
            phase="failed",
            error=str(exc.detail),
            detail=exc.detail,
            http_status=exc.status_code,
        )
    except Exception:
        logger.exception("Unexpected internal-barcode background job failure")
        _set_barcode_assignment_job(
            job_id,
            status="failed",
            phase="failed",
            error="The barcode assignment failed unexpectedly",
            detail=None,
            http_status=500,
        )
    else:
        _set_barcode_assignment_job(
            job_id,
            status="complete",
            phase="complete",
            completed=len(assignments),
            message=f"{len(assignments)}/{len(assignments)} confirmed in MYOB",
            result=result,
        )


@app.post("/api/barcode-admin/assignments/jobs", status_code=202)
def start_barcode_assignment_job(
    request: BarcodeAssignmentCommitRequest,
    authorization: str | None = Header(default=None),
):
    admin_token = require_barcode_admin(authorization)
    assignments = _prepare_barcode_assignment_commit(request, admin_token)
    renew_barcode_admin_session(admin_token)
    now = time.time()
    job_id = secrets.token_urlsafe(18)
    with barcode_assignment_jobs_lock:
        expired = [
            existing_job_id
            for existing_job_id, job in barcode_assignment_jobs.items()
            if job.get("status") in {"complete", "failed"}
            and now - job.get("updated_at", now) > BARCODE_ENTRY_JOB_RETENTION_SECONDS
        ]
        for existing_job_id in expired:
            barcode_assignment_jobs.pop(existing_job_id, None)
        barcode_assignment_jobs[job_id] = {
            "job_id": job_id,
            "admin_token": admin_token,
            "status": "queued",
            "phase": "queued",
            "completed": 0,
            "total": len(assignments),
            "message": "Waiting to update MYOB…",
            "updated_at": now,
        }
    threading.Thread(
        target=_run_barcode_assignment_job,
        args=(job_id, assignments, admin_token),
        daemon=True,
        name=f"barcode-assignment-{job_id[:8]}",
    ).start()
    return {"job_id": job_id}


@app.get("/api/barcode-admin/assignments/jobs/{job_id}")
def barcode_assignment_job_status(
    job_id: str,
    authorization: str | None = Header(default=None),
):
    admin_token = require_barcode_admin(authorization)
    with barcode_assignment_jobs_lock:
        job = barcode_assignment_jobs.get(job_id)
        if job is None or job["admin_token"] != admin_token:
            raise HTTPException(status_code=404, detail="Barcode assignment job was not found")
        return {key: value for key, value in job.items() if key != "admin_token"}


@app.post("/api/barcode-admin/stock-labels")
def barcode_assignment_stock_labels(
    request: BarcodeAssignmentPreviewRequest,
    refresh_stock: bool = False,
    authorization: str | None = Header(default=None),
):
    require_barcode_admin(authorization)
    catalogue, _ = load_assignment_catalog()
    by_code = {item["item_code"].upper(): item for item in catalogue}
    try:
        quantities, stock_stored_at, stock_cache_fresh = (
            load_barcode_stock_on_hand(refresh=refresh_stock)
        )
    except MyobError as exc:
        logger.warning("MYOB MAIN stock-availability refresh failed: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if not stock_cache_fresh:
        status = "expired" if stock_stored_at else "has not been refreshed"
        raise HTTPException(
            status_code=409,
            detail=(
                f"The MAIN available-stock cache {status}. Refresh stock before "
                "preparing labels."
            ),
        )

    items = []
    zero_stock = []
    limited = []
    for code in request.item_codes:
        item = by_code.get(code.upper())
        if not item:
            continue
        on_hand = max(0, quantities.get(code.upper(), 0))
        if on_hand <= 0:
            zero_stock.append(item["item_code"])
            continue
        quantity = min(on_hand, 999)
        if on_hand > 999:
            limited.append(item["item_code"])
        items.append(
            {
                "item_code": item["item_code"],
                "description": item["description"],
                "barcode": item.get("barcode"),
                "quantity": quantity,
                "qty_on_hand": on_hand,
                "selected": bool(item.get("barcode")),
                "printable": bool(item.get("barcode")),
                "warning": (
                    f"MAIN QtyAvailable is {on_hand}; label quantity is limited to 999"
                    if on_hand > 999
                    else None
                ),
            }
        )
    return {
        "warehouse": "MAIN",
        "items": items,
        "zero_stock": zero_stock,
        "limited": limited,
        "stock_stored_at": stock_stored_at,
        "stock_expires_at": stock_stored_at + BARCODE_STOCK_CACHE_SECONDS,
    }


@app.get("/api/printer/status")
def printer_status(target: str = "standard"):
    if target == "large":
        return large_discovery.status()
    if target != "standard":
        raise HTTPException(status_code=422, detail="Unknown printer target")
    return discovery.status()


@app.post("/api/purchase-orders/lookup")
def purchase_order_lookup(request: PurchaseOrderLookupRequest):
    try:
        order = myob.get_purchase_order(request.po_number)
        item_codes = [
            str(line.get("InventoryID", {}).get("value", "")).strip()
            for line in order.get("Details", [])
        ]
        enriched = load_catalog_items(item_codes)
        return merge_purchase_order(order, enriched)
    except PurchaseOrderNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except MyobError as exc:
        logger.warning("MYOB lookup failed: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except psycopg.Error as exc:
        logger.exception("Database lookup failed")
        raise HTTPException(
            status_code=503,
            detail="The syncer database is currently unavailable",
        ) from exc


@app.post("/api/items/lookup")
def manual_item_lookup(request: ManualItemLookupRequest):
    try:
        found = load_catalog_items(request.item_codes)
    except MyobError as exc:
        logger.warning("MYOB stock item lookup failed: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except psycopg.Error as exc:
        logger.exception("Database lookup failed")
        raise HTTPException(
            status_code=503,
            detail="The syncer database is currently unavailable",
        ) from exc
    quantities, stock_stored_at, stock_cache_fresh = load_barcode_stock_on_hand()
    return {
        "items": [
            {
                "item_code": found[code].item_code if code in found else code,
                "description": found[code].description if code in found else code,
                "barcode": found[code].barcode if code in found else None,
                "quantity": 1,
                "qty_on_hand": quantities.get(code.upper()) if stock_cache_fresh else None,
                "selected": bool(code in found and found[code].barcode),
                "printable": bool(code in found and found[code].barcode),
                "warning": None
                if code in found and found[code].barcode
                else "Item or barcode cross-reference not found in MYOB",
            }
            for code in request.item_codes
        ],
        "stock_stored_at": stock_stored_at,
        "stock_cache_fresh": stock_cache_fresh,
        "stock_expires_at": (
            stock_stored_at + BARCODE_STOCK_CACHE_SECONDS
            if stock_stored_at
            else None
        ),
    }


@app.post("/api/print")
def print_labels(request: PrintRequest):
    requested_codes = [item.item_code for item in request.items]
    try:
        found = load_catalog_items(requested_codes)
    except MyobError as exc:
        logger.warning("MYOB stock item lookup failed: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except psycopg.Error as exc:
        logger.exception("Database lookup failed")
        raise HTTPException(
            status_code=503,
            detail="The syncer database is currently unavailable",
        ) from exc

    missing = [
        code for code in dict.fromkeys(requested_codes) if code not in found or not found[code].barcode
    ]
    if missing:
        raise HTTPException(
            status_code=422,
            detail=f"No printable barcode found for: {', '.join(missing)}",
        )

    try:
        print_service = large_printing if request.label_size == "large" else printing
        result = print_service.print_items(
            [(found[item.item_code], item.quantity) for item in request.items],
            source=request.source,
            reference=request.reference,
        )
    except ValueError as exc:
        logger.warning("Label generation failed: %s", exc)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except PrinterUnavailable as exc:
        logger.warning("Printer connection failed: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    logger.info(
        "Print job %s %s with %s labels",
        result["job_id"],
        result["status"],
        result["label_count"],
    )
    if result.get("delivery"):
        logger.info(
            "Print job %s delivered %s of %s bytes in %.3f seconds over %s attempt(s)",
            result["job_id"],
            result["delivery"]["bytes_sent"],
            result["delivery"]["bytes_total"],
            result["delivery"]["elapsed_seconds"],
            result["delivery"]["attempts"],
        )
    return result


@app.post("/api/staff-labels/print")
def print_staff_label(request: StaffLabelPrintRequest):
    try:
        result = printing.print_staff_label(
            name=request.name,
            badge_code=request.badge_code,
            quantity=request.quantity,
        )
    except ValueError as exc:
        logger.warning("Staff label generation failed: %s", exc)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except PrinterUnavailable as exc:
        logger.warning("Staff label printer connection failed: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    logger.info(
        "Staff label job %s %s for %s",
        result["job_id"],
        result["status"],
        request.name,
    )
    return result
