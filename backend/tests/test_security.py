"""Regressions found while trying to break the API."""
import io
import time
import zipfile

import pytest

from app.core import rate_limit
from app.core.config import get_settings
from app.core.security import create_token, read_token
from app.main import app
from app.models import User, UserSettings
from tests.conftest import PASSWORD

API = "/api/v1"
bearer = lambda token: {"Authorization": f"Bearer {token}"}

PUBLIC = {("POST", "/auth/signup"), ("POST", "/auth/login"), ("POST", "/auth/oauth"), ("GET", "/catalog"), ("GET", "/health")}


def test_every_private_route_needs_a_token(client):
    """Walks the API's own description, so a new route cannot be forgotten."""
    checked = 0
    for path, methods in app.openapi()["paths"].items():
        for method in methods:
            if (method.upper(), path.removeprefix(API)) in PUBLIC:
                continue
            for name in ("interview_id", "question_id", "analysis_id"):
                path = path.replace("{%s}" % name, "1")
            response = client.request(method, path)
            # 422 means the body was checked first. Nothing private is returned either way.
            assert response.status_code in (401, 422), (method, path, response.status_code)
            checked += 1
    assert checked >= 25


def test_changing_the_password_signs_out_other_devices(client, user):
    body = {"current_password": PASSWORD, "new_password": "brand-new-pass"}
    fresh = client.post(f"{API}/users/me/password", headers=user["headers"], json=body).json()
    assert client.get(f"{API}/auth/me", headers=user["headers"]).status_code == 401
    assert client.post(f"{API}/auth/refresh", headers=bearer(user["refresh_token"])).status_code == 401
    assert client.get(f"{API}/auth/me", headers=bearer(fresh["access_token"])).status_code == 200
    renewed = client.post(f"{API}/auth/refresh", headers=bearer(fresh["refresh_token"])).json()["access_token"]
    assert client.get(f"{API}/auth/me", headers=bearer(renewed)).status_code == 200


def test_logout_everywhere(client, user, new_user):
    other = new_user()
    second = client.post(f"{API}/auth/login", json={"email": user["email"], "password": PASSWORD}).json()
    assert client.post(f"{API}/auth/logout-all", headers=user["headers"]).status_code == 200
    for token in (user["access_token"], second["access_token"]):
        assert client.get(f"{API}/auth/me", headers=bearer(token)).status_code == 401
    assert client.post(f"{API}/auth/refresh", headers=bearer(second["refresh_token"])).status_code == 401
    assert client.get(f"{API}/auth/me", headers=other["headers"]).status_code == 200


def test_tokens_expire(client, user, monkeypatch):
    monkeypatch.setattr(get_settings(), "access_token_minutes", -1)
    expired = create_token(user["user"]["id"], "access")
    assert read_token(expired, "access") is None
    assert client.get(f"{API}/auth/me", headers=bearer(expired)).status_code == 401


def test_changing_the_email_needs_the_password(client, user):
    patch = lambda **body: client.patch(f"{API}/users/me", headers=user["headers"], json=body)
    missing = patch(email="thief@example.com")
    assert missing.status_code == 422 and "current_password" in missing.json()["fields"]
    assert patch(email="thief@example.com", current_password="wrong").status_code == 400
    assert patch(full_name="Still Fine", email=user["email"]).status_code == 200, "an unchanged email needs no password"
    assert patch(email="mine@example.com", current_password=PASSWORD).json()["user"]["email"] == "mine@example.com"


def test_password_guessing_with_a_stolen_token_is_limited(client, user, monkeypatch):
    monkeypatch.setattr(get_settings(), "rate_limit_enabled", True)
    guess = lambda: client.post(f"{API}/users/me/password", headers=user["headers"],
                                json={"current_password": "guess", "new_password": "brand-new-pass"}).status_code
    assert [guess() for _ in range(11)] == [400] * 10 + [429]


def test_flooding_the_limiter_does_not_reset_a_blocked_client(monkeypatch):
    monkeypatch.setattr(get_settings(), "rate_limit_enabled", True)
    monkeypatch.setattr(rate_limit, "MAX_TRACKED_CLIENTS", 20)
    limiter = rate_limit.RateLimit(3, 60)
    visit = lambda host: limiter(type("R", (), {"client": type("C", (), {"host": host})}))
    for _ in range(3):
        visit("attacker")
    for i in range(100):
        visit(f"other-{i}")
    assert len(limiter._hits) <= 20
    with pytest.raises(rate_limit.AppError):
        visit("attacker")


@pytest.mark.parametrize("path", [
    "/interviews/abc", "/interviews/0", f"/interviews/{10**30}", "/analyses/abc", f"/analyses/{2**63}/report",
    f"/interviews/1/questions/{10**30}/audio",
])
def test_impossible_ids_are_not_found(client, auth, path):
    response = client.get(API + path, headers=auth)
    assert response.status_code == 404 and response.json() == {"error": "Not found"}


def test_huge_offset_is_rejected(client, auth):
    assert client.get(f"{API}/interviews", headers=auth, params={"offset": 10**30}).status_code == 422


def test_malformed_json(client):
    response = client.post(f"{API}/auth/login", content=b"{oops", headers={"Content-Type": "application/json"})
    assert response.status_code == 400 and response.json() == {"error": "The request is not valid JSON"}


@pytest.mark.parametrize("content_type,size", [("application/json", 300 * 1024), ("multipart/form-data; boundary=x", 17 * 1024 * 1024)])
@pytest.mark.parametrize("declared", [True, False])
def test_oversized_bodies_are_cut_off(client, content_type, size, declared):
    """Without Content-Length, a 40 MB body used to be read to the end."""
    sent = 0

    def chunks():
        nonlocal sent
        for _ in range(size // 65536 + 1):
            sent += 65536
            yield b"0" * 65536

    response = client.post(f"{API}/auth/login", content=b"0" * size if declared else chunks(), headers={"Content-Type": content_type})
    assert response.status_code == 413 and response.json() == {"error": "The request is too large"}


def test_private_responses_are_not_cached(client, auth):
    assert client.get(f"{API}/auth/me", headers=auth).headers["cache-control"] == "no-store"


@pytest.mark.parametrize("data,mime,status", [
    (b"<script>alert(1)</script>", "audio/webm", 415), (b"OggS", "audio/webm", 415), (b"RIFF....", "audio/mp4", 415),
    (b"\x1a\x45\xdf\xa3", "audio/webm;codecs=opus", 200), (b"OggS", "audio/ogg", 200),
    (b"\x00\x00\x00\x18ftypmp42", "audio/mp4", 200),
])
def test_recordings_must_really_be_audio(client, auth, data, mime, status):
    interview = client.post(f"{API}/interviews", headers=auth, json={
        "role": "Software Engineer", "category": "hr", "difficulty": "easy", "experience_level": "mid"}).json()["interview"]
    url = f"{API}/interviews/{interview['id']}/questions/{interview['questions'][0]['id']}/audio"
    assert client.put(url, headers=auth, files={"file": ("a", data, mime)}).status_code == status


def _docx(paragraphs: int) -> bytes:
    from docx import Document
    buffer = io.BytesIO()
    Document().save(buffer)
    out = io.BytesIO()
    with zipfile.ZipFile(buffer) as source, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            data = source.read(item)
            if item.filename == "word/document.xml":
                data = data.replace(b"<w:body>", b"<w:body>" + b"<w:p><w:r><w:t>experience word</w:t></w:r></w:p>" * paragraphs)
            target.writestr(item, data)
    return out.getvalue()


def _pdf_bomb() -> bytes:
    """A few KB that unpack to 200 MB of drawing commands."""
    import zlib
    packer = zlib.compressobj(9)
    stream = b"".join(packer.compress(b"0 0 m " * 175_000) for _ in range(200)) + packer.flush()
    return (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
            b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 9 9]/Contents 4 0 R>>endobj\n4 0 obj<</Filter/FlateDecode/Length "
            + str(len(stream)).encode() + b">>stream\n" + stream + b"\nendstream endobj\ntrailer<</Root 1 0 R>>")


@pytest.mark.parametrize("name", ["docx", "pdf"])
def test_files_built_to_exhaust_the_server_are_stopped(client, auth, name, monkeypatch):
    monkeypatch.setattr("app.services.resume_parser.PARSE_SECONDS", 4)
    data = _docx(60_000) if name == "docx" else _pdf_bomb()
    assert len(data) < 1024 * 1024
    started = time.monotonic()
    response = client.post(f"{API}/analyses", headers=auth, files={"file": (f"r.{name}", data)}, data={"role": "Web Developer"})
    assert response.status_code == 422 and time.monotonic() - started < 7


def test_settings_row_created_twice_at_once(client, user, db):
    """Two parallel first requests: the loser of the race must read the winner's row."""
    from app.repositories.users import settings_for
    row = db.get(User, user["user"]["id"])
    db.delete(row.settings)
    db.commit()
    db.refresh(row)
    assert row.settings is None
    from app.db.session import SessionLocal
    with SessionLocal() as other:
        other.add(UserSettings(user_id=row.id, dark_mode=True))
        other.commit()
    assert settings_for(db, row).dark_mode is True
