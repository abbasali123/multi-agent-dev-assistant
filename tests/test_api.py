from fastapi.testclient import TestClient

from devteam.api.app import create_app
from devteam.config import Settings
from devteam.factory import build_service

REQ = {"requirement": "Build an inventory management system"}


def test_health_and_config(client):
    assert client.get("/health").json()["status"] == "ok"
    cfg = client.get("/api/config").json()
    assert cfg["publish_enabled"] is True and cfg["sandbox"] == "subprocess"


def test_run_flow_over_http(client):
    run = client.post("/api/runs", json=REQ).json()
    rid = run["id"]
    assert run["status"] == "awaiting_plan_approval"
    run = client.post(f"/api/runs/{rid}/plan/approve").json()
    assert run["status"] == "awaiting_final_approval"
    assert client.get("/api/runs").json()[0]["id"] == rid
    assert len(client.get(f"/api/runs/{rid}/events").json()) > 10
    f = client.get(f"/api/runs/{rid}/files", params={"path": "inventory/service.py"}).json()
    assert "InventoryService" in f["content"]
    z = client.get(f"/api/runs/{rid}/download")
    assert z.headers["content-type"] == "application/zip" and z.content[:2] == b"PK"
    assert client.post(f"/api/runs/{rid}/approve").json()["status"] == "completed"


def test_errors_map_to_http_codes(client):
    assert client.post("/api/runs", json={"requirement": "x"}).status_code == 422
    assert client.get("/api/runs/999").status_code == 404
    rid = client.post("/api/runs", json=REQ).json()["id"]
    assert client.post(f"/api/runs/{rid}/approve").status_code == 409
    assert client.post(f"/api/runs/{rid}/changes", json={"feedback": "x"}).status_code == 422
    assert client.get(f"/api/runs/{rid}/files", params={"path": "../x"}).status_code == 404


def test_api_key_auth(settings):
    s = Settings(**{**settings.model_dump(), "api_key": "secret-key"})
    with TestClient(create_app(s, build_service(s, background=False))) as c:
        assert c.get("/health").status_code == 200
        assert c.get("/api/runs").status_code == 401
        assert c.get("/api/runs", headers={"X-API-Key": "wrong"}).status_code == 401
        assert c.get("/api/runs", headers={"X-API-Key": "secret-key"}).status_code == 200


def test_publish_requires_completed_run(client):
    rid = client.post("/api/runs", json=REQ).json()["id"]
    r = client.post(f"/api/runs/{rid}/publish", json={"repo_name": "demo"})
    assert r.status_code == 409
    assert (
        client.post(f"/api/runs/{rid}/publish", json={"repo_name": "bad name!"}).status_code == 422
    )


def test_publish_after_approval_uses_mocked_github(settings):
    import httpx

    from devteam.github import GitHubPublisher

    calls = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append((req.method, req.url.path, req.headers["authorization"]))
        if req.url.path == "/user/repos":
            return httpx.Response(
                201,
                json={
                    "owner": {"login": "me"},
                    "name": "inv",
                    "html_url": "https://github.com/me/inv",
                },
            )
        return httpx.Response(201, json={})

    pub = GitHubPublisher(settings, httpx.MockTransport(handler))
    svc = build_service(settings, background=False, publisher=pub)
    with TestClient(create_app(settings, svc)) as c:
        rid = c.post("/api/runs", json=REQ).json()["id"]
        c.post(f"/api/runs/{rid}/plan/approve")
        c.post(f"/api/runs/{rid}/approve")
        out = c.post(f"/api/runs/{rid}/publish", json={"repo_name": "inv"}).json()
        assert out["url"] == "https://github.com/me/inv" and out["files"] == 6
        assert c.get(f"/api/runs/{rid}").json()["published_url"] == out["url"]
        assert c.post(f"/api/runs/{rid}/publish", json={"repo_name": "inv2"}).status_code == 409
    puts = [p for m, p, _ in calls if m == "PUT"]
    assert "/repos/me/inv/contents/inventory/service.py" in puts
    assert all(h == "Bearer ghp_test_token" for _, _, h in calls)
    assert "ghp_test_token" not in str(out)


def test_publish_disabled_without_token(settings):
    s = Settings(**{**settings.model_dump(), "github_token": None})
    svc = build_service(s, background=False)
    with TestClient(create_app(s, svc)) as c:
        rid = c.post("/api/runs", json=REQ).json()["id"]
        c.post(f"/api/runs/{rid}/plan/approve")
        c.post(f"/api/runs/{rid}/approve")
        r = c.post(f"/api/runs/{rid}/publish", json={"repo_name": "x"})
        assert r.status_code == 409 and "GITHUB_TOKEN" in r.json()["detail"]
