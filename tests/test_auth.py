from fastapi.testclient import TestClient
from tests.conftest import auth_headers, register_user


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
    def test_login_success_returns_token(self, client: TestClient):
        register_user(client)

        response = client.post(
            "/auth/login", json={"email": "alice@example.com", "password": "Str0ngPass!"}
        )

        assert response.status_code == 200
        token = response.json()
        assert token["token_type"] == "bearer"
        assert len(token["access_token"]) > 20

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
