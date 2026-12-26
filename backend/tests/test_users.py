from tests.conftest import PASSWORD

ME = "/api/v1/users/me"


def test_update_profile(client, auth):
    response = client.patch(ME, headers=auth, json={"full_name": "Maya Rao", "target_role": "Data Scientist"})
    user = response.json()["user"]
    assert (user["full_name"], user["avatar_initials"], user["target_role"]) == ("Maya Rao", "MR", "Data Scientist")
    assert client.patch(ME, headers=auth, json={"target_role": None}).json()["user"]["target_role"] is None
    assert client.get(ME, headers=auth).json()["user"]["full_name"] == "Maya Rao"


def test_profile_validation(client, auth, new_user):
    assert client.patch(ME, headers=auth, json={"target_role": "Astronaut"}).status_code == 422
    assert client.patch(ME, headers=auth, json={"full_name": None}).status_code == 422
    assert client.patch(ME, headers=auth, json={"email": new_user()["email"], "current_password": PASSWORD}).status_code == 409


def test_change_password(client, user):
    url, headers = f"{ME}/password", user["headers"]
    wrong = client.post(url, headers=headers, json={"current_password": "nope", "new_password": "brand-new-pass"})
    assert wrong.status_code == 400
    assert client.post(url, headers=headers, json={"current_password": PASSWORD, "new_password": "brand-new-pass"}).status_code == 200
    login = lambda pw: client.post("/api/v1/auth/login", json={"email": user["email"], "password": pw}).status_code
    assert (login(PASSWORD), login("brand-new-pass")) == (401, 200)


def test_settings(client, auth):
    url = f"{ME}/settings"
    assert client.get(url, headers=auth).json()["settings"] == {
        "dark_mode": False, "email_notifications": True, "compact_sidebar": False}
    changed = client.patch(url, headers=auth, json={"dark_mode": True}).json()["settings"]
    assert changed["dark_mode"] is True and changed["email_notifications"] is True
    assert client.patch(url, headers=auth, json={}).status_code == 400
    assert client.patch(url, headers=auth, json={"dark_mode": "yes"}).status_code == 422
