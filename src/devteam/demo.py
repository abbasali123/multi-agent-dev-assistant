"""Offline stand-in model: deterministic structured outputs for the five agents.

It lets the whole pipeline (graph, loops, sandbox, API, UI) run with no API key. It always
"builds" the same small inventory system, with two planted bugs that exercise the review loop
and the test-fix loop (see demo_code.py). It is not a model of LLM quality.
"""

from __future__ import annotations

import re
from typing import Any

from devteam import demo_code
from devteam.schemas import (
    Architecture,
    CodeBundle,
    CodeFile,
    Component,
    Issue,
    Plan,
    Review,
    Task,
)

PLAN = Plan(
    summary="Build a small in-memory inventory system with a service layer, CLI and tests.",
    tasks=[
        Task(id="T1", title="Domain models", description="Item dataclass with sku, name, "
             "quantity and reorder level.", files=["inventory/__init__.py", "inventory/models.py"]),
        Task(id="T2", title="Inventory service", description="Add items, add/remove stock with "
             "validation, list low-stock items.", depends_on=["T1"], files=["inventory/service.py"]),
        Task(id="T3", title="Command line report", description="CLI that prints totals and "
             "low-stock items.", depends_on=["T2"], files=["inventory/cli.py"]),
        Task(id="T4", title="Documentation", description="README with layout and usage.",
             depends_on=["T3"], files=["README.md"]),
    ],
)  # fmt: skip

ARCHITECTURE = Architecture(
    overview="A layered Python package: plain dataclass models, a service class holding all "
    "business rules, and a thin CLI on top. State is in memory.",
    components=[
        Component(name="Item", responsibility="Data holder for one stock-keeping unit.",
                  files=["inventory/models.py"]),
        Component(name="InventoryService", responsibility="Validates and applies stock changes; "
                  "reports low stock.", files=["inventory/service.py"]),
        Component(name="CLI", responsibility="Prints an inventory report.",
                  files=["inventory/cli.py"]),
    ],
    file_layout=["inventory/__init__.py", "inventory/models.py", "inventory/service.py",
                 "inventory/cli.py", "tests/test_inventory.py", "README.md"],
    data_model="Item(sku, name, quantity >= 0, reorder_level >= 0), keyed by sku.",
    decisions=["Domain errors raised as InventoryError.", "Business rules live only in the service."],
)  # fmt: skip


def _text(messages: Any) -> str:
    if isinstance(messages, str):
        return messages
    parts = []
    for m in messages:
        parts.append(m if isinstance(m, str) else str(getattr(m, "content", m)))
    return "\n".join(parts)


class _Structured:
    def __init__(self, schema: type) -> None:
        self.schema = schema

    def invoke(self, messages: Any, *_: Any, **__: Any) -> Any:
        text = _text(messages)
        if self.schema is Plan:
            return PLAN.model_copy(deep=True)
        if self.schema is Architecture:
            return ARCHITECTURE.model_copy(deep=True)
        if self.schema is Review:
            return self._review(text)
        if "ROLE: TESTER" in text:
            return CodeBundle(
                files=[CodeFile(path="tests/test_inventory.py", content=demo_code.TESTS)],
                notes="Wrote 9 tests covering validation, stock changes and low stock.",
            )
        return self._develop(text)

    def _develop(self, text: str) -> CodeBundle:
        if "FIX MODE" in text:
            issues = text.split("<issues>")[-1].split("</issues>")[0].lower()
            low_fixed = "<= i.reorder_level" in text or "low_stock" in issues
            remove_fixed = "if amount > item.quantity" in text or any(
                k in issues for k in ("remove", "insufficient", "more_than_available")
            )
            return CodeBundle(
                files=[CodeFile(path="inventory/service.py",
                                content=demo_code.service(low_fixed, remove_fixed))],
                notes="Applied the requested fixes.",
            )  # fmt: skip
        m = re.search(r"TASK (T\d+)", text)
        task = m.group(1) if m else "T1"
        files = {
            "T1": {"inventory/__init__.py": '"""Inventory management."""\n',
                   "inventory/models.py": demo_code.MODELS},
            "T2": {"inventory/service.py": demo_code.service(False, False)},
            "T3": {"inventory/cli.py": demo_code.CLI},
            "T4": {"README.md": demo_code.README},
        }.get(task, {})  # fmt: skip
        return CodeBundle(
            files=[CodeFile(path=p, content=c) for p, c in files.items()],
            notes=f"Implemented {task}.",
        )

    def _review(self, text: str) -> Review:
        if re.search(r"quantity\s*<\s*i\.reorder_level", text):
            return Review(
                approved=False, score=6,
                summary="Boundary bug in low-stock reporting.",
                issues=[Issue(
                    file="inventory/service.py", severity="major",
                    description="low_stock() uses `<`, so an item exactly at its reorder level is "
                    "not reported although the docstring says 'at or below'.",
                    suggestion="Use `<=` when comparing quantity with reorder_level.",
                )],
            )  # fmt: skip
        return Review(
            approved=True,
            score=9,
            summary="Clear structure, validation on every public method, matches the design.",
        )


class DemoLLM:
    def with_structured_output(self, schema: type, **_: Any) -> _Structured:
        return _Structured(schema)
