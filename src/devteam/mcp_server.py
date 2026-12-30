"""MCP server: lets other agents / IDEs drive the dev team over stdio.

Deliberately read + submit only. Approving a plan or the final code (and publishing to GitHub)
are human actions and are NOT exposed here.
"""

from __future__ import annotations

import json

from mcp.server.fastmcp import FastMCP

from devteam.factory import build_service
from devteam.service import RunService

_service: RunService | None = None


def _svc() -> RunService:
    global _service
    if _service is None:
        _service = build_service()
    return _service


mcp = FastMCP("devteam")


@mcp.tool()
def submit_requirement(requirement: str) -> str:
    """Start a run: the Planner and Architect draft a plan that then waits for human approval."""
    run = _svc().create_run(requirement)
    return json.dumps({"run_id": run.id, "status": run.status})


@mcp.tool()
def get_run_status(run_id: int) -> str:
    """Status, phase and task progress of a run."""
    r = _svc().get_run(run_id)
    return json.dumps(
        {"run_id": r.id, "status": r.status, "phase": r.phase, "tasks_done": r.tasks_done,
         "tasks_total": r.tasks_total, "error": r.error}
    )  # fmt: skip


@mcp.tool()
def list_tasks(run_id: int) -> str:
    """The planned tasks of a run and their status."""
    plan = _svc().get_run(run_id).state.plan
    return json.dumps([t.model_dump(mode="json") for t in plan.tasks] if plan else [])


@mcp.tool()
def list_files(run_id: int) -> str:
    """Paths of the files generated so far."""
    return json.dumps(sorted(_svc().get_run(run_id).state.files))


@mcp.tool()
def read_file(run_id: int, path: str) -> str:
    """Content of one generated file."""
    return _svc().read_file(run_id, path)


@mcp.tool()
def get_events(run_id: int, after: int = 0) -> str:
    """The execution log (agent steps and decisions) after event id `after`."""
    return json.dumps([e.model_dump(mode="json") for e in _svc().events(run_id, after)])


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
