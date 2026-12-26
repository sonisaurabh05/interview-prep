import pytest
from pydantic import ValidationError

from app.api.v1 import progress
from app.core.config import Settings


def test_health_and_docs(client):
    assert client.get("/api/v1/health").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200


def test_unknown_routes_use_the_same_error_shape(client):
    assert client.get("/api/v1/nope").json() == {"error": "Not Found"}


def test_internal_errors_are_hidden(client, auth, monkeypatch):
    def explode(*_):
        raise RuntimeError("secret detail")
    monkeypatch.setattr(progress, "build_progress", explode)
    response = client.get("/api/v1/progress", headers={**auth, "Origin": "http://localhost:5173"})
    assert response.status_code == 500 and "secret detail" not in response.text
    assert response.json()["request_id"] == response.headers["x-request-id"]
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_only_allows_configured_origins(client):
    ask = lambda origin: client.get("/api/v1/health", headers={"Origin": origin}).headers.get("access-control-allow-origin")
    assert ask("http://localhost:5173") == "http://localhost:5173"
    assert ask("https://evil.example") is None


def test_oversized_requests_are_refused_early(client):
    response = client.post("/api/v1/auth/login", content=b"{}", headers={"Content-Length": str(10**9)})
    assert response.status_code == 413


def test_weak_secrets_and_wildcard_origins_are_refused():
    with pytest.raises(ValidationError):
        Settings(jwt_secret_key="short")
    assert Settings(jwt_secret_key="x" * 40, cors_origins="*").cors_origin_list == []
