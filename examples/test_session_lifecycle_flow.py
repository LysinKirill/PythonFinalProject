from fastapi.testclient import TestClient
from tests.conftest import login_headers, register_user


def test_session_lifecycle_flow(client: TestClient):
    """From registration to a rotated password: tokens, refresh and password change."""
    register_user(client, email="dave@example.com")
    dave = login_headers(client, email="dave@example.com")

    # 1. The session works and identifies the right user.
    me = client.get("/users/me", headers=dave).json()
    assert me["email"] == "dave@example.com"

    # 2. A login returns a token pair; the refresh token yields a fresh pair.
    tokens = client.post(
        "/auth/login", json={"email": "dave@example.com", "password": "Str0ngPass!"}
    ).json()
    assert set(tokens) == {"access_token", "refresh_token", "token_type"}
    refreshed = client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]}).json()
    assert len(refreshed["access_token"]) > 20
    assert (
        client.get(
            "/users/me", headers={"Authorization": f"Bearer {refreshed['access_token']}"}
        ).json()["email"]
        == "dave@example.com"
    )

    # 3. An access token must not be usable as a refresh token.
    response = client.post("/auth/refresh", json={"refresh_token": tokens["access_token"]})
    assert response.status_code == 401

    # 4. Password change requires the current password to match.
    wrong_current = client.put(
        "/users/me/password",
        headers=dave,
        json={"current_password": "WrongPass!", "new_password": "N3wStrong!"},
    )
    assert wrong_current.status_code == 400

    # 5. With the right one the password rotates: old credentials stop working.
    assert (
        client.put(
            "/users/me/password",
            headers=dave,
            json={"current_password": "Str0ngPass!", "new_password": "N3wStrong!"},
        ).status_code
        == 204
    )
    assert (
        client.post(
            "/auth/login", json={"email": "dave@example.com", "password": "Str0ngPass!"}
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/auth/login", json={"email": "dave@example.com", "password": "N3wStrong!"}
        ).status_code
        == 200
    )
