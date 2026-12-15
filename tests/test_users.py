"""Tests for the user search endpoint."""

from fastapi.testclient import TestClient
from tests.conftest import auth_headers, register_user


class TestUserSearch:
    def test_search_by_email_substring(self, client: TestClient):
        headers = auth_headers(client, email="alice@example.com")
        register_user(client, email="bob.smith@corp.com")

        results = client.get("/users/search", headers=headers, params={"q": "smith"}).json()

        assert [u["email"] for u in results] == ["bob.smith@corp.com"]

    def test_search_by_last_name(self, client: TestClient):
        headers = auth_headers(client)
        register_user(client, email="bob@example.com", first_name="Bob", last_name="Marley")

        results = client.get("/users/search", headers=headers, params={"q": "marley"}).json()

        assert [u["last_name"] for u in results] == ["Marley"]

    def test_search_case_insensitive(self, client: TestClient):
        headers = auth_headers(client, email="alice@example.com")

        results = client.get("/users/search", headers=headers, params={"q": "ALICE@EXAMPLE"}).json()

        assert [u["email"] for u in results] == ["alice@example.com"]

    def test_search_no_results(self, client: TestClient):
        headers = auth_headers(client)

        results = client.get("/users/search", headers=headers, params={"q": "nobody"}).json()

        assert results == []

    def test_search_treats_like_wildcards_literally(self, client: TestClient):
        headers = auth_headers(client, email="alice@example.com")

        # %, _ and \\ must match nothing rather than acting as LIKE wildcards.
        for query in ("%", "_", "a%"):
            results = client.get("/users/search", headers=headers, params={"q": query}).json()
            assert results == [], query

    def test_search_underscore_is_literal(self, client: TestClient):
        headers = auth_headers(client, email="alice@example.com")
        register_user(client, email="b_smith@corp.com", first_name="Robert", last_name="Downey")

        by_underscore = client.get("/users/search", headers=headers, params={"q": "b_smith"}).json()
        assert [u["email"] for u in by_underscore] == ["b_smith@corp.com"]

        # If the underscore acted as a single-char wildcard, this would match too.
        as_wildcard = client.get("/users/search", headers=headers, params={"q": "bxsmith"}).json()
        assert as_wildcard == []

    def test_search_limit(self, client: TestClient):
        headers = auth_headers(client, email="base@example.com")
        for i in range(5):
            register_user(client, email=f"member{i}@example.com")

        results = client.get(
            "/users/search", headers=headers, params={"q": "member", "limit": 2}
        ).json()

        assert len(results) == 2

    def test_search_result_fields(self, client: TestClient):
        headers = auth_headers(client)

        results = client.get("/users/search", headers=headers, params={"q": "alice"}).json()

        assert set(results[0]) == {"id", "email", "first_name", "last_name"}

    def test_search_requires_authentication(self, client: TestClient):
        response = client.get("/users/search", params={"q": "alice"})

        assert response.status_code == 401

    def test_search_empty_query_rejected(self, client: TestClient):
        headers = auth_headers(client)

        response = client.get("/users/search", headers=headers, params={"q": ""})

        assert response.status_code == 422

    def test_search_limit_above_maximum_rejected(self, client: TestClient):
        headers = auth_headers(client)

        response = client.get("/users/search", headers=headers, params={"q": "a", "limit": 21})

        assert response.status_code == 422
