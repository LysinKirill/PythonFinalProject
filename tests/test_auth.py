from fastapi.testclient import TestClient
from tests.conftest import auth_headers, login_headers, register_user


class TestRegister:
    def test_register_success(self, client: TestClient):
        data = register_user(client, email="alice@example.com")

        assert data["email"] == "alice@example.com"
        assert data["first_name"] == "Alice"
        assert data["last_name"] == "Example"
        assert data["id"] > 0
        # The password (and its hash) must never leak into responses.
        assert "password" not in data
        assert "hashed_password" not in data

    def test_register_duplicate_email_conflict(self, client: TestClient):
        register_user(client, email="alice@example.com")

        response = client.post(
            "/auth/register",
            json={
                "email": "alice@example.com",
                "first_name": "Alice",
                "last_name": "Again",
                "password": "Str0ngPass!",
            },
        )

        assert response.status_code == 409
        assert "already registered" in response.json()["detail"]

    def test_register_invalid_email_rejected(self, client: TestClient):
        response = client.post(
            "/auth/register",
            json={
                "email": "not-an-email",
                "first_name": "Bob",
                "last_name": "Brown",
                "password": "Str0ngPass!",
            },
        )

        assert response.status_code == 422

    def test_register_short_password_rejected(self, client: TestClient):
        response = client.post(
            "/auth/register",
            json={
                "email": "bob@example.com",
                "first_name": "Bob",
                "last_name": "Brown",
                "password": "short",
            },
        )

        assert response.status_code == 422

    def test_register_empty_first_name_rejected(self, client: TestClient):
        response = client.post(
            "/auth/register",
            json={
                "email": "bob@example.com",
                "first_name": "",
                "last_name": "Brown",
                "password": "Str0ngPass!",
            },
        )

        assert response.status_code == 422


class TestLogin:
    def test_login_success_returns_token_pair(self, client: TestClient):
        register_user(client)

        response = client.post(
            "/auth/login", json={"email": "alice@example.com", "password": "Str0ngPass!"}
        )

        assert response.status_code == 200
        token = response.json()
        assert token["token_type"] == "bearer"
        assert len(token["access_token"]) > 20
        assert len(token["refresh_token"]) > 20

    def test_login_wrong_password_unauthorized(self, client: TestClient):
        register_user(client)

        response = client.post(
            "/auth/login", json={"email": "alice@example.com", "password": "WrongPass!"}
        )

        assert response.status_code == 401

    def test_login_unknown_email_unauthorized(self, client: TestClient):
        response = client.post(
            "/auth/login", json={"email": "ghost@example.com", "password": "Str0ngPass!"}
        )

        assert response.status_code == 401

    def test_login_wrong_password_same_error_as_unknown_email(self, client: TestClient):
        """Unknown email and bad password must be indistinguishable."""
        register_user(client)

        unknown = client.post(
            "/auth/login", json={"email": "ghost@example.com", "password": "Str0ngPass!"}
        )
        wrong = client.post(
            "/auth/login", json={"email": "alice@example.com", "password": "WrongPass!"}
        )

        assert unknown.json()["detail"] == wrong.json()["detail"]


class TestCurrentUser:
    def test_me_requires_authentication(self, client: TestClient):
        response = client.get("/users/me")

        assert response.status_code == 401

    def test_me_returns_authenticated_user(self, client: TestClient):
        headers = auth_headers(client, email="alice@example.com")

        response = client.get("/users/me", headers=headers)

        assert response.status_code == 200
        assert response.json()["email"] == "alice@example.com"

    def test_me_rejects_garbage_token(self, client: TestClient):
        response = client.get("/users/me", headers={"Authorization": "Bearer not-a-jwt"})

        assert response.status_code == 401


class TestRefresh:
    def test_refresh_returns_new_token_pair(self, client: TestClient):
        register_user(client)
        token = client.post(
            "/auth/login", json={"email": "alice@example.com", "password": "Str0ngPass!"}
        ).json()

        response = client.post("/auth/refresh", json={"refresh_token": token["refresh_token"]})

        assert response.status_code == 200
        new = response.json()
        assert len(new["access_token"]) > 20
        assert len(new["refresh_token"]) > 20
        assert new["token_type"] == "bearer"

    def test_refreshed_access_token_works(self, client: TestClient):
        register_user(client)
        token = client.post(
            "/auth/login", json={"email": "alice@example.com", "password": "Str0ngPass!"}
        ).json()
        new = client.post("/auth/refresh", json={"refresh_token": token["refresh_token"]}).json()

        response = client.get(
            "/users/me", headers={"Authorization": f"Bearer {new['access_token']}"}
        )

        assert response.status_code == 200
        assert response.json()["email"] == "alice@example.com"

    def test_refresh_with_access_token_rejected(self, client: TestClient):
        register_user(client)
        headers = login_headers(client)

        response = client.post(
            "/auth/refresh",
            json={"refresh_token": headers["Authorization"].removeprefix("Bearer ")},
        )

        assert response.status_code == 401

    def test_refresh_with_garbage_token_rejected(self, client: TestClient):
        response = client.post("/auth/refresh", json={"refresh_token": "not-a-jwt"})

        assert response.status_code == 401


class TestChangePassword:
    def test_change_password_success(self, client: TestClient):
        register_user(client)
        headers = login_headers(client)

        response = client.put(
            "/users/me/password",
            headers=headers,
            json={"current_password": "Str0ngPass!", "new_password": "N3wStrong!"},
        )

        assert response.status_code == 204
        # The new password must be accepted for login, the old one rejected.
        assert (
            client.post(
                "/auth/login", json={"email": "alice@example.com", "password": "N3wStrong!"}
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/auth/login", json={"email": "alice@example.com", "password": "Str0ngPass!"}
            ).status_code
            == 401
        )

    def test_change_password_wrong_current_rejected(self, client: TestClient):
        register_user(client)
        headers = login_headers(client)

        response = client.put(
            "/users/me/password",
            headers=headers,
            json={"current_password": "WrongPass!", "new_password": "N3wStrong!"},
        )

        assert response.status_code == 400
        assert "incorrect" in response.json()["detail"]

    def test_change_password_too_short_rejected(self, client: TestClient):
        register_user(client)
        headers = login_headers(client)

        response = client.put(
            "/users/me/password",
            headers=headers,
            json={"current_password": "Str0ngPass!", "new_password": "short"},
        )

        assert response.status_code == 422

    def test_change_password_requires_authentication(self, client: TestClient):
        response = client.put(
            "/users/me/password",
            json={"current_password": "Str0ngPass!", "new_password": "N3wStrong!"},
        )

        assert response.status_code == 401
