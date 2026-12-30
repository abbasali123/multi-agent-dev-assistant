"""The agents as LangGraph nodes. Each node reads the shared RunState and returns an update."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from devteam import prompts
from devteam.config import Settings
from devteam.sandbox import Sandbox
from devteam.schemas import (
    Architecture,
    CodeBundle,
    Plan,
    Review,
    RunState,
    TaskStatus,
)
from devteam.workspace import merge_bundle

Emit = Callable[..., None]


@dataclass
class Deps:
    llm: Any
    sandbox: Sandbox
    settings: Settings
    emit: Emit  # emit(agent, kind, message, data=None)


def _ask(deps: Deps, schema: type, prompt: tuple[str, str]) -> Any:
    system, user = prompt
    chain = deps.llm.with_structured_output(schema)
    return chain.invoke([SystemMessage(content=system), HumanMessage(content=user)])


def _issues_text(review: Review) -> str:
    return "\n".join(
        f"- [{i.severity}] {i.file}: {i.description} Suggestion: {i.suggestion}"
        for i in review.issues
    )


def planner(state: RunState, deps: Deps) -> dict:
    deps.emit("planner", "start", "Breaking the requirement into tasks")
    plan: Plan = _ask(deps, Plan, prompts.planner(state, deps.settings.max_tasks))
    tasks = plan.tasks[: deps.settings.max_tasks]
    seen: set[str] = set()
    for n, t in enumerate(tasks, 1):
        if not t.id or t.id in seen:
            t.id = f"T{n}"
        seen.add(t.id)
        t.status = TaskStatus.PENDING
        t.depends_on = [d for d in t.depends_on if d in seen and d != t.id]
    plan.tasks = tasks
    deps.emit(
        "planner", "result", f"Planned {len(tasks)} tasks", {"tasks": [t.title for t in tasks]}
    )
    return {"plan": plan, "feedback": ""}


def architect(state: RunState, deps: Deps) -> dict:
    deps.emit("architect", "start", "Designing the architecture")
    arch: Architecture = _ask(deps, Architecture, prompts.architect(state))
    deps.emit("architect", "result", f"Designed {len(arch.components)} components",
              {"files": arch.file_layout})  # fmt: skip
    return {"architecture": arch}


def _next_task(plan: Plan):
    done = {t.id for t in plan.tasks if t.status == TaskStatus.DONE}
    pending = [t for t in plan.tasks if t.status != TaskStatus.DONE]
    ready = [t for t in pending if all(d in done for d in t.depends_on)]
    return (ready or pending or [None])[0]


def develop_task(state: RunState, deps: Deps) -> dict:
    assert state.plan is not None
    plan = state.plan.model_copy(deep=True)
    task = _next_task(plan)
    if task is None:
        return {}
    task.status = TaskStatus.IN_PROGRESS
    deps.emit(
        "developer", "task", f"{task.id}: {task.title}", {"task": task.id, "status": "in_progress"}
    )
    bundle: CodeBundle = _ask(deps, CodeBundle, prompts.developer(state, task))
    files, written, rejected = merge_bundle(state.files, bundle, deps.settings)
    for r in rejected:
        deps.emit("developer", "warning", f"Rejected file {r}")
    task.status = TaskStatus.DONE
    deps.emit("developer", "task", f"{task.id} done: wrote {len(written)} file(s)",
              {"task": task.id, "status": "done", "files": written})  # fmt: skip
    return {"plan": plan, "files": files}


def fix(state: RunState, deps: Deps) -> dict:
    deps.emit("developer", "fix", f"Fixing issues from {state.fix_source or 'feedback'}",
              {"source": state.fix_source})  # fmt: skip
    bundle: CodeBundle = _ask(deps, CodeBundle, prompts.fixer(state))
    files, written, rejected = merge_bundle(state.files, bundle, deps.settings)
    for r in rejected:
        deps.emit("developer", "warning", f"Rejected file {r}")
    deps.emit(
        "developer", "result", f"Updated {', '.join(written) or 'no files'}", {"files": written}
    )
    return {"files": files, "fix_context": ""}


def review(state: RunState, deps: Deps) -> dict:
    deps.emit("reviewer", "start", f"Reviewing {len(state.files)} files")
    result: Review = _ask(deps, Review, prompts.reviewer(state))
    if any(i.severity == "blocker" for i in result.issues):
        result.approved = False
    update: dict = {"reviews": [*state.reviews, result]}
    if result.approved or not result.issues:
        deps.emit(
            "reviewer", "result", f"Approved (score {result.score}/10)", {"score": result.score}
        )
        return update
    if state.review_rounds >= deps.settings.max_review_rounds:
        deps.emit("reviewer", "warning", "Issues remain but the revision limit was reached; "
                  "continuing to tests", {"issues": len(result.issues)})  # fmt: skip
        return update
    deps.emit(
        "reviewer",
        "result",
        f"Requested changes: {len(result.issues)} issue(s)",
        {"score": result.score, "issues": [i.description for i in result.issues]},
    )
    update.update(fix_context=_issues_text(result), fix_source="review",
                  review_rounds=state.review_rounds + 1)  # fmt: skip
    return update


def test(state: RunState, deps: Deps) -> dict:
    update: dict = {}
    files = state.files
    if not state.tests_written:
        deps.emit("tester", "start", "Writing tests")
        bundle: CodeBundle = _ask(deps, CodeBundle, prompts.tester(state))
        files, written, rejected = merge_bundle(files, bundle, deps.settings)
        for r in rejected:
            deps.emit("tester", "warning", f"Rejected file {r}")
        deps.emit("tester", "result", f"Wrote {len(written)} test file(s)", {"files": written})
        update.update(files=files, tests_written=True)
    deps.emit("tester", "start", f"Running tests in the {deps.sandbox.name} sandbox")
    t0 = time.perf_counter()
    run = deps.sandbox.run_tests(files)
    run.duration_ms = run.duration_ms or int((time.perf_counter() - t0) * 1000)
    update["test_runs"] = [*state.test_runs, run]
    if run.passed:
        deps.emit("tester", "result", f"{run.passed_count} tests passed", {"passed": True})
        return update
    deps.emit("tester", "result", f"{run.failed_count} failed, {run.passed_count} passed",
              {"passed": False})  # fmt: skip
    if state.test_fixes < deps.settings.max_test_fixes:
        update.update(fix_context=f"<test_output>\n{run.output}\n</test_output>", fix_source="test",
                      test_fixes=state.test_fixes + 1)  # fmt: skip
    else:
        deps.emit("tester", "warning", "Tests still failing after the fix limit")
    return update
