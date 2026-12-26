import pytest

from app.core.security import create_token
from app.models import User
from tests.conftest import PASSWORD

# Produced by Flask-Bcrypt in the old application, for the password "legacy-pass-1".
FLASK_BCRYPT_HASH = "$2b$12$0Mo1hXWwCu7gyE.jiwI.y.we/AAjOR5SvYOH4A44AZr6SqVC./WWm"


def signup(client, **overrides):
    return client.post("/api/v1/auth/signup", json={
        "full_name": "Ravi Example", "email": "ravi@example.com", "password": PASSWORD, **overrides})


def test_signup_login_and_me(client, user):
    response = client.post("/api/v1/auth/login", json={"email": user["email"].upper(), "password": PASSWORD})
    assert response.status_code == 200
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    me = client.get("/api/v1/auth/me", headers=headers).json()["user"]
    assert me["email"] == user["email"]
    assert me["avatar_initials"] == "AE"
    assert "password_hash" not in me


def test_duplicate_email_is_rejected(client):
    assert signup(client).status_code == 201
    response = signup(client, email="RAVI@example.com")
    assert response.status_code == 409


@pytest.mark.parametrize("overrides", [
    {"full_name": "   "}, {"email": "not-an-email"}, {"password": "short"}, {"password": "é" * 40},
])
def test_invalid_signup(client, overrides):
    response = signup(client, **{"email": "new@example.com", **overrides})
    assert response.status_code == 422
    assert set(response.json()["fields"]) == set(overrides)


def test_validation_errors_never_echo_the_password(client):
    assert "tiny-pw" not in signup(client, password="tiny-pw").text


@pytest.mark.parametrize("email,password", [("nobody@example.com", PASSWORD), (None, "wrong-password"), (None, "x" * 100)])
def test_failed_logins_look_identical(client, user, email, password):
    response = client.post("/api/v1/auth/login", json={"email": email or user["email"], "password": password})
    assert response.status_code == 401
    assert response.json() == {"error": "Incorrect email or password"}


def test_passwords_from_the_flask_app_still_work(client, db):
    db.add(User(full_name="Legacy User", email="legacy@example.com", password_hash=FLASK_BCRYPT_HASH))
    db.commit()
    response = client.post("/api/v1/auth/login", json={"email": "legacy@example.com", "password": "legacy-pass-1"})
    assert response.status_code == 200


def test_token_types_are_not_interchangeable(client, user):
    refresh = {"Authorization": f"Bearer {user['refresh_token']}"}
    assert client.get("/api/v1/auth/me", headers=refresh).status_code == 401
    assert client.post("/api/v1/auth/refresh", headers=user["headers"]).status_code == 401
    token = client.post("/api/v1/auth/refresh", headers=refresh).json()["access_token"]
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200


@pytest.mark.parametrize("header", [None, "Bearer nonsense", "Basic abc"])
def test_bad_credentials_are_rejected(client, header):
    response = client.get("/api/v1/auth/me", headers={"Authorization": header} if header else {})
    assert response.status_code == 401


def test_token_for_a_missing_user_is_rejected(client):
    headers = {"Authorization": f"Bearer {create_token(999_999, 'access')}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_oauth_no_longer_signs_anyone_in(client, user):
    """Regression: the Flask version returned tokens for any email address."""
    response = client.post("/api/v1/auth/oauth", json={
        "provider": "google", "oauth_id": "x", "email": user["email"], "full_name": "Attacker"})
    assert response.status_code == 501
    assert "access_token" not in response.json()


def test_logout(client, auth):
    assert client.post("/api/v1/auth/logout", headers=auth).status_code == 200


def test_login_is_rate_limited(client, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "rate_limit_enabled", True)
    codes = [client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "b"}).status_code
             for _ in range(11)]
    assert codes == [401] * 10 + [429]
