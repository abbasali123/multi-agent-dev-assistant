"""Pydantic models: agent outputs, the shared run state, and API payloads."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


# ---------------- agent outputs ----------------
class TaskStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    DONE = "done"


class Task(BaseModel):
    id: str = Field(description="Short unique id, e.g. T1")
    title: str
    description: str = ""
    depends_on: list[str] = Field(default_factory=list)
    files: list[str] = Field(default_factory=list, description="Files this task will create.")
    status: TaskStatus = TaskStatus.PENDING


class Plan(BaseModel):
    """Planner Agent output: the requirement broken into ordered tasks."""

    summary: str
    tasks: list[Task]


class Component(BaseModel):
    name: str
    responsibility: str
    files: list[str] = Field(default_factory=list)


class Architecture(BaseModel):
    """Architect Agent output: the design the developer must follow."""

    overview: str
    components: list[Component]
    file_layout: list[str] = Field(description="Every file path in the project, relative.")
    data_model: str = ""
    decisions: list[str] = Field(default_factory=list)


class CodeFile(BaseModel):
    path: str = Field(description="Relative path, e.g. inventory/service.py")
    content: str


class CodeBundle(BaseModel):
    """Developer / Tester Agent output: files to write (existing paths are overwritten)."""

    files: list[CodeFile]
    notes: str = ""


class Issue(BaseModel):
    file: str = ""
    severity: Literal["blocker", "major", "minor"] = "major"
    description: str
    suggestion: str = ""


class Review(BaseModel):
    """Reviewer Agent output."""

    approved: bool
    score: int = Field(ge=1, le=10)
    summary: str = ""
    issues: list[Issue] = Field(default_factory=list)


class TestRun(BaseModel):
    """Result of running the generated tests in the sandbox."""

    passed: bool
    exit_code: int
    passed_count: int = 0
    failed_count: int = 0
    output: str = ""
    duration_ms: int = 0
    sandbox: str = "subprocess"
    timed_out: bool = False


# ---------------- shared state ----------------
class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    AWAITING_PLAN_APPROVAL = "awaiting_plan_approval"
    AWAITING_FINAL_APPROVAL = "awaiting_final_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    REJECTED = "rejected"


class RunState(BaseModel):
    """The single state object every agent reads and writes (persisted after each node)."""

    requirement: str = ""
    phase: Literal["plan", "build"] = "plan"
    feedback: str = ""  # human feedback for a re-plan
    plan: Plan | None = None
    architecture: Architecture | None = None
    files: dict[str, str] = Field(default_factory=dict)
    reviews: list[Review] = Field(default_factory=list)
    test_runs: list[TestRun] = Field(default_factory=list)
    fix_context: str = (
        ""  # what the developer must fix next (review issues / test failures / human)
    )
    fix_source: Literal["", "review", "test", "human"] = ""
    review_rounds: int = 0
    test_fixes: int = 0
    tests_written: bool = False


# ---------------- API payloads ----------------
class RunCreate(BaseModel):
    requirement: str = Field(min_length=10, max_length=4000)


class FeedbackIn(BaseModel):
    feedback: str = Field(min_length=3, max_length=4000)


class PublishIn(BaseModel):
    repo_name: str = Field(pattern=r"^[A-Za-z0-9._-]{1,100}$")
    private: bool = True
    description: str = Field(default="", max_length=300)


class PublishOut(BaseModel):
    url: str
    files: int


class EventOut(BaseModel):
    id: int
    at: datetime
    agent: str
    kind: str
    message: str
    data: dict | None = None


class RunSummary(BaseModel):
    id: int
    title: str
    status: RunStatus
    phase: str
    created_at: datetime
    updated_at: datetime


class RunOut(RunSummary):
    requirement: str
    error: str | None = None
    state: RunState
    published_url: str | None = None
    tasks_total: int = 0
    tasks_done: int = 0
