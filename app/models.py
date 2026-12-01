from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class PurchaseOrderLookupRequest(BaseModel):
    po_number: str = Field(min_length=1, max_length=40)

    @field_validator("po_number")
    @classmethod
    def clean_po_number(cls, value: str) -> str:
        value = value.strip()
        if not value or not all(char.isalnum() or char in "-_" for char in value):
            raise ValueError("Enter a valid purchase order number")
        return value


class ManualItemLookupRequest(BaseModel):
    item_codes: list[str] = Field(min_length=1, max_length=100)

    @field_validator("item_codes")
    @classmethod
    def clean_codes(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        for value in values:
            code = value.strip().upper()
            if not code or len(code) > 80 or any(ord(char) < 32 for char in code):
                raise ValueError("One or more item codes are invalid")
            if code not in cleaned:
                cleaned.append(code)
        if not cleaned:
            raise ValueError("Enter at least one item code")
        return cleaned


class PrintItemRequest(BaseModel):
    item_code: str = Field(min_length=1, max_length=80)
    quantity: int = Field(ge=1, le=999)

    @field_validator("item_code")
    @classmethod
    def clean_item_code(cls, value: str) -> str:
        return value.strip().upper()


class PrintRequest(BaseModel):
    items: list[PrintItemRequest] = Field(min_length=1, max_length=350)
    source: str = Field(default="manual", max_length=20)
    reference: str | None = Field(default=None, max_length=80)
    label_size: Literal["standard", "large"] = "standard"

    @field_validator("items")
    @classmethod
    def limit_total_labels(cls, values: list[PrintItemRequest]) -> list[PrintItemRequest]:
        if sum(item.quantity for item in values) > 2000:
            raise ValueError("A print job cannot exceed 2,000 labels")
        return values


class StaffLabelPrintRequest(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    badge_code: str = Field(min_length=13, max_length=13)
    quantity: int = Field(default=1, ge=1, le=20)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned or any(ord(char) < 32 for char in cleaned):
            raise ValueError("Enter a valid staff name")
        return cleaned

    @field_validator("badge_code")
    @classmethod
    def clean_badge_code(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not re.fullmatch(r"PPU-[A-Z0-9]{4}-[A-Z0-9]{4}", cleaned):
            raise ValueError("Staff badge code must use the PPU- format")
        return cleaned


class BarcodeAdminLoginRequest(BaseModel):
    pin: str = Field(min_length=4, max_length=12, pattern=r"^[0-9]+$")


class BarcodeAssignmentPreviewRequest(BaseModel):
    # The normal 350-item limit is enforced against the authenticated admin
    # session. This upper bound is only a defensive request-size ceiling.
    item_codes: list[str] = Field(min_length=1, max_length=20_000)

    @field_validator("item_codes")
    @classmethod
    def clean_item_codes(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        for value in values:
            code = value.strip().upper()
            if not code or len(code) > 80 or any(ord(char) < 32 for char in code):
                raise ValueError("One or more item codes are invalid")
            if code not in cleaned:
                cleaned.append(code)
        if not cleaned:
            raise ValueError("Select at least one item")
        return cleaned


class BarcodeAssignmentCommitRequest(BaseModel):
    preview_token: str = Field(min_length=20, max_length=200)


class BarcodeEntryItemRequest(BaseModel):
    item_code: str = Field(min_length=1, max_length=80)
    barcode: str = Field(min_length=4, max_length=40)

    @field_validator("item_code")
    @classmethod
    def clean_item_code(cls, value: str) -> str:
        code = value.strip().upper()
        if not code or any(ord(char) < 32 for char in code):
            raise ValueError("Enter a valid item code")
        return code

    @field_validator("barcode")
    @classmethod
    def clean_barcode(cls, value: str) -> str:
        barcode = value.strip()
        if not re.fullmatch(r"[0-9A-Za-z._/+%$-]{4,40}", barcode):
            raise ValueError(
                "Barcodes may contain letters, numbers, dots, slashes, plus, "
                "percent, dollar signs, or hyphens"
            )
        return barcode


class BarcodeReassignmentRequest(BarcodeEntryItemRequest):
    from_item_code: str = Field(min_length=1, max_length=80)

    @field_validator("from_item_code")
    @classmethod
    def clean_from_item_code(cls, value: str) -> str:
        code = value.strip().upper()
        if not code or any(ord(char) < 32 for char in code):
            raise ValueError("Enter a valid conflicting item code")
        return code


class BarcodeEntryBatchRequest(BaseModel):
    entries: list[BarcodeEntryItemRequest] = Field(min_length=1, max_length=350)

    @field_validator("entries")
    @classmethod
    def reject_duplicate_entries(
        cls, values: list[BarcodeEntryItemRequest]
    ) -> list[BarcodeEntryItemRequest]:
        item_codes = [item.item_code for item in values]
        if len(set(item_codes)) != len(item_codes):
            raise ValueError("Each item may appear only once in a barcode batch")
        barcodes = [item.barcode.casefold() for item in values]
        if len(set(barcodes)) != len(barcodes):
            raise ValueError("Each scanned barcode may appear only once in a batch")
        return values


class BarcodeEntryCommitRequest(BarcodeEntryBatchRequest):
    reassignments: list[BarcodeReassignmentRequest] = Field(
        default_factory=list,
        max_length=350,
    )

    @field_validator("reassignments")
    @classmethod
    def reject_duplicate_reassignments(
        cls, values: list[BarcodeReassignmentRequest]
    ) -> list[BarcodeReassignmentRequest]:
        keys = [
            (value.item_code, value.barcode.casefold(), value.from_item_code)
            for value in values
        ]
        if len(set(keys)) != len(keys):
            raise ValueError("Each barcode reassignment may appear only once")
        if any(value.item_code == value.from_item_code for value in values):
            raise ValueError("A barcode cannot be reassigned from and to the same item")
        return values


class OuterPackBarcodeItemRequest(BarcodeEntryItemRequest):
    quantity: int = Field(strict=True, ge=1, le=9_007_199_254_740_991)


class OuterPackBarcodeCommitRequest(BarcodeEntryBatchRequest):
    entries: list[OuterPackBarcodeItemRequest] = Field(min_length=1, max_length=350)


class BarcodeCheckRequest(BaseModel):
    barcode: str = Field(min_length=4, max_length=40)

    @field_validator("barcode")
    @classmethod
    def clean_barcode(cls, value: str) -> str:
        barcode = value.strip()
        if not re.fullmatch(r"[0-9A-Za-z._/+%$-]{4,40}", barcode):
            raise ValueError("Scan a valid barcode")
        return barcode
