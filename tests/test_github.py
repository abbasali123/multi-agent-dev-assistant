import httpx
import pytest

from devteam.errors import ConflictError, DevTeamError
from devteam.github import GitHubPublisher


def make(settings, status):
    def handler(req):
        return httpx.Response(status, json={"message": "secret details"})

    return GitHubPublisher(settings, httpx.MockTransport(handler))


def test_existing_repo_is_a_conflict(settings):
    with pytest.raises(ConflictError):
        make(settings, 422).publish({"a.py": "1"}, "x")


def test_api_errors_do_not_leak_body(settings):
    with pytest.raises(DevTeamError) as e:
        make(settings, 401).publish({"a.py": "1"}, "x")
    assert "secret details" not in str(e.value) and "401" in str(e.value)
