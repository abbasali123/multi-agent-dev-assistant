"""Command line interface: `devteam serve | run | mcp | check`."""

from __future__ import annotations

import argparse
import sys

from devteam.config import get_settings


def _serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run("devteam.api.app:app_factory", factory=True, host=args.host, port=args.port)
    return 0


def _run(args: argparse.Namespace) -> int:
    """Run the whole pipeline in the terminal, approving automatically with --yes."""
    from devteam.factory import build_service

    svc = build_service(background=False)
    run = svc.create_run(args.requirement)
    print(f"run {run.id}: {run.status}")
    if run.status != "awaiting_plan_approval":
        print(run.error, file=sys.stderr)
        return 1
    for t in run.state.plan.tasks if run.state.plan else []:
        print(f"  {t.id} {t.title}")
    if not args.yes and input("Approve plan? [y/N] ").lower() != "y":
        svc.reject(run.id)
        return 0
    run = svc.approve_plan(run.id)
    for t in run.state.test_runs:
        print(f"tests: {'PASS' if t.passed else 'FAIL'} ({t.passed_count} passed)")
    print(f"status: {run.status}; files: {', '.join(sorted(run.state.files))}")
    if run.status == "awaiting_final_approval" and (
        args.yes or input("Approve code? [y/N] ").lower() == "y"
    ):
        svc.approve_final(run.id)
        if args.out:
            _write(svc, run.id, args.out)
    return 0 if run.status != "failed" else 1


def _write(svc, run_id: int, out: str) -> None:
    from pathlib import Path

    from devteam.workspace import write_tree

    dest = Path(out)
    dest.mkdir(parents=True, exist_ok=True)
    write_tree(dest, svc.get_run(run_id).state.files)
    print(f"wrote project to {dest}")


def _mcp(_: argparse.Namespace) -> int:
    from devteam.mcp_server import main as mcp_main

    mcp_main()
    return 0


def _check(_: argparse.Namespace) -> int:
    s = get_settings()
    missing = s.missing_credentials()
    print(f"model: {s.llm_provider}:{s.llm_model}  sandbox: {s.sandbox}  demo: {s.demo_mode}")
    if missing:
        print("missing: " + ", ".join(missing))
        return 1
    print("configuration OK")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="devteam", description="Multi-agent software dev assistant")
    sub = p.add_subparsers(dest="cmd", required=True)
    sv = sub.add_parser("serve", help="start the API")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8000)
    sv.set_defaults(fn=_serve)
    r = sub.add_parser("run", help="build a project from a requirement")
    r.add_argument("requirement")
    r.add_argument("--yes", action="store_true", help="auto-approve plan and code")
    r.add_argument("--out", help="directory to write the approved project to")
    r.set_defaults(fn=_run)
    sub.add_parser("mcp", help="start the MCP server (stdio)").set_defaults(fn=_mcp)
    sub.add_parser("check", help="validate configuration").set_defaults(fn=_check)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
