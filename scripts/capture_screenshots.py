"""Capture README screenshots of the React app (needs a running API + Vite dev server).

    # terminal 1: DEMO_MODE=true DATABASE_URL=sqlite:///data/shots.db devteam serve
    # terminal 2: cd frontend && npm run dev
    python scripts/capture_screenshots.py [http://localhost:5173]

Playwright is intentionally not a project dependency: `pip install playwright` somewhere else.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:5173"
OUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)


class Api:
    """Tiny stdlib JSON client, so the script only needs Playwright installed."""

    def _call(self, method: str, path: str, body: dict | None = None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            f"{BASE}/api{path}", data=data, method=method,
            headers={"Content-Type": "application/json"},
        )  # fmt: skip
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.load(resp)

    def get(self, path: str):
        return self._call("GET", path)

    def post(self, path: str, json: dict | None = None):
        return self._call("POST", path, json if json is not None else None)


api = Api()


def wait_for(run_id: int, statuses: set[str]) -> dict:
    for _ in range(120):
        run = api.get(f"/runs/{run_id}")
        if run["status"] in statuses:
            return run
        time.sleep(0.5)
    raise SystemExit(f"run {run_id} never reached {statuses}")


def seed() -> tuple[int, int, int]:
    done = api.post("/runs", json={"requirement": "Build a warehouse stock tracker"})["id"]
    wait_for(done, {"awaiting_plan_approval"})
    api.post(f"/runs/{done}/plan/approve")
    wait_for(done, {"awaiting_final_approval"})
    api.post(f"/runs/{done}/approve")
    review = api.post("/runs", json={"requirement": "Build an inventory management system"})["id"]
    wait_for(review, {"awaiting_plan_approval"})
    api.post(f"/runs/{review}/plan/approve")
    wait_for(review, {"awaiting_final_approval"})
    plan = api.post("/runs", json={"requirement": "Build a small order tracking service"})["id"]
    wait_for(plan, {"awaiting_plan_approval"})
    return done, review, plan


def main() -> None:
    _, review, plan = seed()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=2)

        def shot(name: str, full: bool = False) -> None:
            page.wait_for_timeout(500)
            page.screenshot(path=str(OUT / f"{name}.png"), full_page=full)
            print("saved", name)

        page.goto(f"{BASE}/#/")
        page.get_by_label("Requirement").fill("Build an inventory management system")
        page.wait_for_selector(".run-link")
        shot("01-new-run")

        page.goto(f"{BASE}/#/runs/{plan}")
        page.wait_for_selector(".approval")
        shot("02-plan-approval")

        page.goto(f"{BASE}/#/runs/{review}")
        page.wait_for_selector(".approval")
        page.get_by_role("tab", name="Code").click()
        page.get_by_role("button", name="inventory/service.py").click()
        shot("03-code")
        page.get_by_role("tab", name="Review").click()
        shot("04-review-loop")
        page.get_by_role("tab", name="Tests").click()
        shot("05-test-loop")
        page.get_by_role("tab", name="Log").click()
        shot("06-execution-log")
        page.get_by_role("tab", name="Architecture").click()
        shot("07-architecture")
        browser.close()


if __name__ == "__main__":
    main()
