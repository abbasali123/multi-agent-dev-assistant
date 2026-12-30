"""Run lifecycle: background execution, live events and the two human approval checkpoints.

Statuses:  queued -> running -> awaiting_plan_approval -> running -> awaiting_final_approval
           -> completed          (failed / rejected are terminal; failed runs can be retried)

The approval checkpoints are rows in the database, not an in-memory interrupt: they survive
restarts and any number of workers.
"""

from __future__ import annotations

import io
import logging
import zipfile
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from devteam.agents.graph import build_graph
from devteam.agents.nodes import Deps
from devteam.config import Settings
from devteam.db import EventRow, RunRow, utcnow
from devteam.errors import ConflictError, NotFoundError, ValidationError
from devteam.github import GitHubPublisher
from devteam.sandbox import Sandbox
from devteam.schemas import (
    EventOut,
    PublishIn,
    PublishOut,
    RunOut,
    RunState,
    RunStatus,
    RunSummary,
    TaskStatus,
)
from devteam.workspace import clean_path

log = logging.getLogger(__name__)
S = RunStatus


class RunService:
    def __init__(
        self,
        settings: Settings,
        session_factory: sessionmaker[Session],
        llm: Any,
        sandbox: Sandbox,
        publisher: GitHubPublisher | None = None,
        background: bool = True,
    ) -> None:
        self._settings = settings
        self._sf = session_factory
        self._llm = llm
        self._sandbox = sandbox
        self._publisher = publisher or GitHubPublisher(settings)
        self._pool = (
            ThreadPoolExecutor(max_workers=settings.max_concurrent_runs, thread_name_prefix="run")
            if background
            else None
        )

    # ------------------------------------------------------------ public: lifecycle
    def create_run(self, requirement: str) -> RunOut:
        requirement = requirement.strip()
        if len(requirement) < 10:
            raise ValidationError("Describe what to build in at least 10 characters.")
        state = RunState(requirement=requirement)
        title = " ".join(requirement.split())[:80]
        with self._sf() as s:
            row = RunRow(
                title=title,
                requirement=requirement,
                status=S.QUEUED,
                phase="plan",
                state=state.model_dump(mode="json"),
            )
            s.add(row)
            s.commit()
            run_id = row.id
        self._event(run_id, "system", "info", "Run created")
        self._launch(run_id)
        return self.get_run(run_id)

    def approve_plan(self, run_id: int) -> RunOut:
        state = self._expect(run_id, {S.AWAITING_PLAN_APPROVAL})
        state.phase = "build"
        self._event(run_id, "human", "decision", "Plan approved")
        self._set(run_id, status=S.QUEUED, state=state, phase="build")
        self._launch(run_id)
        return self.get_run(run_id)

    def revise_plan(self, run_id: int, feedback: str) -> RunOut:
        state = self._expect(run_id, {S.AWAITING_PLAN_APPROVAL})
        state.phase, state.feedback = "plan", feedback.strip()
        self._event(run_id, "human", "decision", f"Requested plan changes: {feedback.strip()}")
        self._set(run_id, status=S.QUEUED, state=state, phase="plan")
        self._launch(run_id)
        return self.get_run(run_id)

    def approve_final(self, run_id: int) -> RunOut:
        self._expect(run_id, {S.AWAITING_FINAL_APPROVAL})
        self._event(run_id, "human", "decision", "Code approved")
        self._set(run_id, status=S.COMPLETED)
        return self.get_run(run_id)

    def request_changes(self, run_id: int, feedback: str) -> RunOut:
        state = self._expect(run_id, {S.AWAITING_FINAL_APPROVAL})
        state.fix_context = f"Human reviewer feedback:\n{feedback.strip()}"
        state.fix_source = "human"
        state.review_rounds = state.test_fixes = 0
        self._event(run_id, "human", "decision", f"Requested code changes: {feedback.strip()}")
        self._set(run_id, status=S.QUEUED, state=state)
        self._launch(run_id)
        return self.get_run(run_id)

    def reject(self, run_id: int) -> RunOut:
        self._expect(run_id, {S.AWAITING_PLAN_APPROVAL, S.AWAITING_FINAL_APPROVAL})
        self._event(run_id, "human", "decision", "Run rejected")
        self._set(run_id, status=S.REJECTED)
        return self.get_run(run_id)

    def retry(self, run_id: int) -> RunOut:
        state = self._expect(run_id, {S.FAILED})
        state.phase = "build" if state.plan and state.architecture else "plan"
        self._event(run_id, "system", "info", "Retrying failed run")
        self._set(run_id, status=S.QUEUED, state=state, phase=state.phase, error=None)
        self._launch(run_id)
        return self.get_run(run_id)

    def publish(self, run_id: int, data: PublishIn) -> PublishOut:
        state = self._expect(run_id, {S.COMPLETED})
        with self._sf() as s:
            if s.get(RunRow, run_id).published_url:  # type: ignore[union-attr]
                raise ConflictError("This run has already been published.")
        url = self._publisher.publish(state.files, data.repo_name, data.private, data.description)
        self._set(run_id, published_url=url)
        self._event(run_id, "human", "decision", f"Published to {url}")
        return PublishOut(url=url, files=len(state.files))

    def recover_interrupted(self) -> int:
        """Runs left 'running' by a crash/restart can never finish: mark them failed (retryable)."""
        with self._sf() as s:
            ids = list(s.scalars(select(RunRow.id).where(RunRow.status.in_([S.QUEUED, S.RUNNING]))))
            if ids:
                s.execute(
                    update(RunRow)
                    .where(RunRow.id.in_(ids))
                    .values(status=S.FAILED, error="Interrupted by server restart")
                )
                s.commit()
        for run_id in ids:
            self._event(run_id, "system", "error", "Interrupted by server restart")
        return len(ids)

    def shutdown(self) -> None:
        if self._pool:
            self._pool.shutdown(wait=False, cancel_futures=True)

    # ------------------------------------------------------------ public: queries
    def list_runs(self, limit: int = 50) -> list[RunSummary]:
        with self._sf() as s:
            rows = s.scalars(select(RunRow).order_by(RunRow.id.desc()).limit(limit))
            return [self._summary(r) for r in rows]

    def get_run(self, run_id: int) -> RunOut:
        with self._sf() as s:
            return self._out(self._row(s, run_id))

    def events(self, run_id: int, after: int = 0, limit: int = 500) -> list[EventOut]:
        with self._sf() as s:
            self._row(s, run_id)
            q = (
                select(EventRow)
                .where(EventRow.run_id == run_id, EventRow.id > after)
                .order_by(EventRow.id)
                .limit(limit)
            )
            return [
                EventOut(
                    id=e.id, at=e.at, agent=e.agent, kind=e.kind, message=e.message, data=e.data
                )
                for e in s.scalars(q)
            ]

    def read_file(self, run_id: int, path: str) -> str:
        files = self.get_run(run_id).state.files
        try:
            return files[clean_path(path)]
        except (KeyError, ValueError):
            raise NotFoundError(f"File not found: {path}") from None

    def export_zip(self, run_id: int) -> bytes:
        files = self.get_run(run_id).state.files
        if not files:
            raise ConflictError("This run has no generated files yet.")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for path, content in sorted(files.items()):
                z.writestr(clean_path(path), content)
        return buf.getvalue()

    # ------------------------------------------------------------ execution
    def _launch(self, run_id: int) -> None:
        if self._pool:
            self._pool.submit(self._execute, run_id)
        else:
            self._execute(run_id)

    def _execute(self, run_id: int) -> None:
        try:
            self._set(run_id, status=S.RUNNING, error=None)
            with self._sf() as s:
                state = RunState.model_validate(self._row(s, run_id).state)
            graph = build_graph(Deps(self._llm, self._sandbox, self._settings, self._sink(run_id)))
            latest = state
            for values in graph.stream(
                state, config={"recursion_limit": 100}, stream_mode="values"
            ):
                latest = values if isinstance(values, RunState) else RunState.model_validate(values)
                self._set(run_id, state=latest)
            final = (
                S.AWAITING_PLAN_APPROVAL if latest.phase == "plan" else S.AWAITING_FINAL_APPROVAL
            )
            if latest.fix_source == "human":
                latest.fix_source = ""
            self._set(run_id, status=final, state=latest)
            self._event(run_id, "system", "info", "Waiting for your approval")
        except Exception as exc:
            log.exception("run %s failed", run_id)
            msg = f"{type(exc).__name__}: {exc}"[:500]
            self._set(run_id, status=S.FAILED, error=msg)
            self._event(run_id, "system", "error", msg)

    def _sink(self, run_id: int):
        def emit(agent: str, kind: str, message: str, data: dict | None = None) -> None:
            self._event(run_id, agent, kind, message, data)
            if kind == "task" and data and data.get("status") == "in_progress":
                self._mark_in_progress(run_id, data["task"])

        return emit

    def _mark_in_progress(self, run_id: int, task_id: str) -> None:
        with self._sf() as s:
            row = self._row(s, run_id)
            state = RunState.model_validate(row.state)
            for t in state.plan.tasks if state.plan else []:
                if t.id == task_id:
                    t.status = TaskStatus.IN_PROGRESS
            row.state = state.model_dump(mode="json")
            s.commit()

    # ------------------------------------------------------------ helpers
    def _event(
        self, run_id: int, agent: str, kind: str, message: str, data: dict | None = None
    ) -> None:
        with self._sf() as s:
            s.add(
                EventRow(run_id=run_id, agent=agent, kind=kind, message=message[:2000], data=data)
            )
            s.commit()

    def _expect(self, run_id: int, allowed: Iterable[RunStatus]) -> RunState:
        with self._sf() as s:
            row = self._row(s, run_id)
            if row.status not in {a.value for a in allowed}:
                raise ConflictError(f"Run is '{row.status}'; this action needs {sorted(allowed)}.")
            return RunState.model_validate(row.state)

    def _set(self, run_id: int, state: RunState | None = None, **fields: Any) -> None:
        with self._sf() as s:
            row = self._row(s, run_id)
            if state is not None:
                row.state = state.model_dump(mode="json")
            for k, v in fields.items():
                setattr(row, k, v.value if isinstance(v, RunStatus) else v)
            row.updated_at = utcnow()
            s.commit()

    @staticmethod
    def _row(s: Session, run_id: int) -> RunRow:
        row = s.get(RunRow, run_id)
        if row is None:
            raise NotFoundError(f"Run {run_id} not found.")
        return row

    @staticmethod
    def _summary(r: RunRow) -> RunSummary:
        return RunSummary(
            id=r.id, title=r.title, status=r.status, phase=r.phase,
            created_at=r.created_at, updated_at=r.updated_at,
        )  # fmt: skip

    def _out(self, r: RunRow) -> RunOut:
        state = RunState.model_validate(r.state)
        tasks = state.plan.tasks if state.plan else []
        return RunOut(
            **self._summary(r).model_dump(),
            requirement=r.requirement,
            error=r.error,
            state=state,
            published_url=r.published_url,
            tasks_total=len(tasks),
            tasks_done=sum(t.status == TaskStatus.DONE for t in tasks),
        )
