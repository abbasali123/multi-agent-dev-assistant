"""Wires settings, database, model, sandbox and the service together."""

from __future__ import annotations

from devteam.config import Settings, configure_environment, get_settings
from devteam.db import Base, make_engine, make_session_factory
from devteam.github import GitHubPublisher
from devteam.llm import get_llm
from devteam.sandbox import make_sandbox
from devteam.service import RunService


def build_service(
    settings: Settings | None = None,
    *,
    llm=None,
    sandbox=None,
    publisher: GitHubPublisher | None = None,
    background: bool = True,
) -> RunService:
    settings = settings or get_settings()
    configure_environment(settings)
    engine = make_engine(settings.database_url)
    if settings.auto_create_tables:
        Base.metadata.create_all(engine)
    return RunService(
        settings,
        make_session_factory(engine),
        llm or get_llm(settings),
        sandbox or make_sandbox(settings),
        publisher or GitHubPublisher(settings),
        background=background,
    )
