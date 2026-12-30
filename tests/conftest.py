import pytest
from fastapi.testclient import TestClient

from devteam.api.app import create_app
from devteam.config import Settings
from devteam.factory import build_service


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 't.db'}",
        demo_mode=True,
        sandbox_timeout_s=30,
        github_token="ghp_test_token",
    )


@pytest.fixture
def svc(settings):
    return build_service(settings, background=False)


@pytest.fixture
def client(settings, svc):
    with TestClient(create_app(settings, svc)) as c:
        yield c
