"""Tests for board CRUD and membership management."""

from fastapi.testclient import TestClient
from tests.conftest import auth_headers, login_headers, register_user


def create_board(client: TestClient, headers: dict, title: str = "Sprint Board", **kwargs) -> dict:
    """Helper: create a board and return the payload."""
    response = client.post(
        "/boards",
        headers=headers,
        json={"title": title, "description": kwargs.get("description")},
    )
    assert response.status_code == 201, response.text
    return response.json()


class TestCreateBoard:
    def test_create_board_success(self, client: TestClient):
        headers = auth_headers(client)

        board = create_board(client, headers, title="Dev Team")

        assert board["title"] == "Dev Team"
        assert board["owner_id"] > 0

    def test_create_board_owner_becomes_admin_member(self, client: TestClient):
        headers = auth_headers(client)
        board = create_board(client, headers)

        detail = client.get(f"/boards/{board['id']}", headers=headers).json()

        roles = {m["user_id"]: m["role"] for m in detail["members"]}
        assert roles[board["owner_id"]] == "admin"

    def test_create_board_requires_authentication(self, client: TestClient):
        response = client.post("/boards", json={"title": "Nope"})

        assert response.status_code == 401

    def test_create_board_title_too_long(self, client: TestClient):
        headers = auth_headers(client)

        response = client.post("/boards", headers=headers, json={"title": "x" * 201})

        assert response.status_code == 422

    def test_create_board_blank_title_rejected(self, client: TestClient):
        headers = auth_headers(client)

        response = client.post("/boards", headers=headers, json={"title": "   "})

        # Whitespace-only titles still satisfy the length constraint, but the
        # API must not accept an effectively empty title.
        assert response.status_code == 422


class TestListAndGetBoards:
    def test_list_boards_returns_only_own_boards(self, client: TestClient):
        alice = auth_headers(client, email="alice@example.com")
        bob = auth_headers(client, email="bob@example.com")
        create_board(client, alice, title="Alice Board")
        create_board(client, bob, title="Bob Board")

        alice_boards = client.get("/boards", headers=alice).json()
        bob_boards = client.get("/boards", headers=bob).json()

        assert [b["title"] for b in alice_boards] == ["Alice Board"]
        assert [b["title"] for b in bob_boards] == ["Bob Board"]

    def test_get_board_unknown_id_not_found(self, client: TestClient):
        headers = auth_headers(client)

        response = client.get("/boards/999", headers=headers)

        assert response.status_code == 404

    def test_get_board_denied_for_non_member(self, client: TestClient):
        alice = auth_headers(client, email="alice@example.com")
        bob = auth_headers(client, email="bob@example.com")
        board = create_board(client, alice)

        response = client.get(f"/boards/{board['id']}", headers=bob)

        assert response.status_code == 403


class TestUpdateAndDeleteBoard:
    def test_update_board_by_admin(self, client: TestClient):
        headers = auth_headers(client)
        board = create_board(client, headers)

        response = client.put(f"/boards/{board['id']}", headers=headers, json={"title": "Renamed"})

        assert response.status_code == 200
        assert response.json()["title"] == "Renamed"

    def test_update_board_by_plain_member_forbidden(self, client: TestClient):
        alice = auth_headers(client, email="alice@example.com")
        board = create_board(client, alice)
        bob_id = register_user(client, email="bob@example.com")["id"]
        client.post(
            f"/boards/{board['id']}/members",
            headers=alice,
            json={"user_id": bob_id},
        )
        bob = login_headers(client, email="bob@example.com")

        response = client.put(f"/boards/{board['id']}", headers=bob, json={"title": "Hijacked"})

        assert response.status_code == 403

    def test_delete_board_by_admin(self, client: TestClient):
        headers = auth_headers(client)
        board = create_board(client, headers)

        response = client.delete(f"/boards/{board['id']}", headers=headers)

        assert response.status_code == 204
        assert client.get(f"/boards/{board['id']}", headers=headers).status_code == 404

    def test_delete_board_by_plain_member_forbidden(self, client: TestClient):
        alice = auth_headers(client, email="alice@example.com")
        board = create_board(client, alice)
        bob_id = register_user(client, email="bob@example.com")["id"]
        client.post(f"/boards/{board['id']}/members", headers=alice, json={"user_id": bob_id})
        bob = login_headers(client, email="bob@example.com")

        response = client.delete(f"/boards/{board['id']}", headers=bob)

        assert response.status_code == 403


class TestMembers:
    def test_add_and_list_member(self, client: TestClient):
        alice = auth_headers(client, email="alice@example.com")
        board = create_board(client, alice)
        bob_id = register_user(client, email="bob@example.com")["id"]

        response = client.post(
            f"/boards/{board['id']}/members", headers=alice, json={"user_id": bob_id}
        )

        assert response.status_code == 201
        assert response.json()["role"] == "member"
        detail = client.get(f"/boards/{board['id']}", headers=alice).json()
        assert {m["user_id"] for m in detail["members"]} == {board["owner_id"], bob_id}

    def test_add_unknown_user_not_found(self, client: TestClient):
        headers = auth_headers(client)
        board = create_board(client, headers)

        response = client.post(
            f"/boards/{board['id']}/members", headers=headers, json={"user_id": 9999}
        )

        assert response.status_code == 404

    def test_add_duplicate_member_conflict(self, client: TestClient):
        alice = auth_headers(client, email="alice@example.com")
        board = create_board(client, alice)
        bob_id = register_user(client, email="bob@example.com")["id"]
        client.post(f"/boards/{board['id']}/members", headers=alice, json={"user_id": bob_id})

        response = client.post(
            f"/boards/{board['id']}/members", headers=alice, json={"user_id": bob_id}
        )

        assert response.status_code == 409

    def test_remove_member(self, client: TestClient):
        alice = auth_headers(client, email="alice@example.com")
        board = create_board(client, alice)
        bob_id = register_user(client, email="bob@example.com")["id"]
        client.post(f"/boards/{board['id']}/members", headers=alice, json={"user_id": bob_id})

        response = client.delete(f"/boards/{board['id']}/members/{bob_id}", headers=alice)

        assert response.status_code == 204

    def test_remove_owner_forbidden(self, client: TestClient):
        alice = auth_headers(client, email="alice@example.com")
        board = create_board(client, alice)
        bob_id = register_user(client, email="bob@example.com")["id"]
        client.post(
            f"/boards/{board['id']}/members",
            headers=alice,
            json={"user_id": bob_id, "role": "admin"},
        )

        response = client.delete(
            f"/boards/{board['id']}/members/{board['owner_id']}", headers=alice
        )

        assert response.status_code == 403

    def test_remove_non_member_not_found(self, client: TestClient):
        headers = auth_headers(client)
        board = create_board(client, headers)

        response = client.delete(f"/boards/{board['id']}/members/9999", headers=headers)

        assert response.status_code == 404


def create_task(client: TestClient, headers: dict, board_id: int, **kwargs) -> dict:
    """Helper: create a task on the board and return the payload."""
    payload = {"title": kwargs.pop("title", "Sample task")}
    payload.update({k: v for k, v in kwargs.items() if v is not None})
    response = client.post(f"/boards/{board_id}/tasks", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


class TestBoardStats:
    def test_stats_counts_and_overdue(self, client: TestClient):
        headers = auth_headers(client)
        board = create_board(client, headers)
        t1 = create_task(client, headers, board["id"], title="T1", due_date="2020-01-01")
        create_task(client, headers, board["id"], title="T2")
        t3 = create_task(client, headers, board["id"], title="T3", due_date="2020-02-01")
        client.patch(
            f"/boards/{board['id']}/tasks/{t3['id']}/status",
            headers=headers,
            json={"status": "in_progress"},
        )

        response = client.get(f"/boards/{board['id']}/stats", headers=headers)

        assert response.status_code == 200
        stats = response.json()
        assert stats["total"] == 3
        assert stats["todo"] == 2
        assert stats["in_progress"] == 1
        assert stats["done"] == 0
        # Both T1 (todo) and T3 (in progress) are past their due date
        # and not done, so both count as overdue.
        assert stats["overdue"] == 2

    def test_stats_requires_membership(self, client: TestClient):
        alice = auth_headers(client, email="alice@example.com")
        board = create_board(client, alice)
        outsider = auth_headers(client, email="eve@example.com")

        response = client.get(f"/boards/{board['id']}/stats", headers=outsider)

        assert response.status_code == 403

    def test_stats_unknown_board_not_found(self, client: TestClient):
        headers = auth_headers(client)

        response = client.get("/boards/999/stats", headers=headers)

        assert response.status_code == 404
