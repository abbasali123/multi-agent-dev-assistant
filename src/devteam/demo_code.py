"""The inventory project the offline stand-in model 'writes'.

Two bugs are planted so the review / test loops are visible without a real model:
  * low_stock uses `<` instead of `<=`  -> caught by the Reviewer.
  * remove_stock allows going negative  -> missed by review, caught by the real pytest run.
"""

from __future__ import annotations

MODELS = '''"""Domain models."""

from dataclasses import dataclass


@dataclass
class Item:
    sku: str
    name: str
    quantity: int = 0
    reorder_level: int = 5
'''

SERVICE_TEMPLATE = '''"""Inventory business logic (in-memory)."""

from inventory.models import Item


class InventoryError(Exception):
    """Raised for invalid inventory operations."""


class InventoryService:
    def __init__(self) -> None:
        self._items: dict[str, Item] = {}

    def add_item(self, sku: str, name: str, quantity: int = 0, reorder_level: int = 5) -> Item:
        if not sku.strip() or not name.strip():
            raise InventoryError("sku and name are required")
        if quantity < 0 or reorder_level < 0:
            raise InventoryError("quantity and reorder_level must be >= 0")
        if sku in self._items:
            raise InventoryError(f"item {sku} already exists")
        item = Item(sku, name, quantity, reorder_level)
        self._items[sku] = item
        return item

    def get(self, sku: str) -> Item:
        try:
            return self._items[sku]
        except KeyError:
            raise InventoryError(f"unknown item {sku}") from None

    def add_stock(self, sku: str, amount: int) -> Item:
        if amount <= 0:
            raise InventoryError("amount must be positive")
        item = self.get(sku)
        item.quantity += amount
        return item

    def remove_stock(self, sku: str, amount: int) -> Item:
        if amount <= 0:
            raise InventoryError("amount must be positive")
        item = self.get(sku)
{remove_guard}        item.quantity -= amount
        return item

    def low_stock(self) -> list[Item]:
        """Items at or below their reorder level."""
        return [i for i in self._items.values() if i.quantity {low_op} i.reorder_level]

    def total_units(self) -> int:
        return sum(i.quantity for i in self._items.values())
'''

CLI = '''"""Command line demo for the inventory service."""

import argparse

from inventory.service import InventoryService


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inventory report")
    parser.add_argument("--threshold", type=int, default=5)
    args = parser.parse_args(argv)
    svc = InventoryService()
    svc.add_item("A-1", "Widget", 12, args.threshold)
    svc.add_item("B-2", "Gadget", args.threshold, args.threshold)
    print(f"Total units: {svc.total_units()}")
    for item in svc.low_stock():
        print(f"LOW: {item.sku} {item.name} ({item.quantity})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''

README = """# Inventory Management

A small in-memory inventory system: add items, adjust stock, list low-stock items.

## Layout
- `inventory/models.py` - the `Item` dataclass
- `inventory/service.py` - `InventoryService` business rules
- `inventory/cli.py` - command line report
- `tests/` - pytest suite

## Run
```
python -m inventory.cli --threshold 5
pytest
```
"""

TESTS = """import pytest

from inventory.service import InventoryError, InventoryService


@pytest.fixture
def svc() -> InventoryService:
    s = InventoryService()
    s.add_item("A-1", "Widget", quantity=10, reorder_level=5)
    return s


def test_add_and_get(svc):
    assert svc.get("A-1").name == "Widget"


def test_duplicate_sku_rejected(svc):
    with pytest.raises(InventoryError):
        svc.add_item("A-1", "Other")


def test_unknown_item(svc):
    with pytest.raises(InventoryError):
        svc.get("nope")


def test_add_stock(svc):
    assert svc.add_stock("A-1", 5).quantity == 15


def test_amount_must_be_positive(svc):
    with pytest.raises(InventoryError):
        svc.add_stock("A-1", 0)


def test_remove_stock(svc):
    assert svc.remove_stock("A-1", 4).quantity == 6


def test_cannot_remove_more_than_available(svc):
    with pytest.raises(InventoryError):
        svc.remove_stock("A-1", 11)
    assert svc.get("A-1").quantity == 10


def test_low_stock_includes_threshold(svc):
    svc.remove_stock("A-1", 5)
    assert [i.sku for i in svc.low_stock()] == ["A-1"]


def test_total_units(svc):
    svc.add_item("B-2", "Gadget", quantity=3)
    assert svc.total_units() == 13
"""


def service(low_fixed: bool, remove_fixed: bool) -> str:
    guard = (
        '        if amount > item.quantity:\n            raise InventoryError("insufficient stock")\n'
        if remove_fixed
        else ""
    )
    return SERVICE_TEMPLATE.replace("{remove_guard}", guard).replace(
        "{low_op}", "<=" if low_fixed else "<"
    )
