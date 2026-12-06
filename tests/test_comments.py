"""Tests for task comments."""

import pytest
from fastapi.testclient import TestClient
from tests.conftest import auth_headers, login_headers, register_user


@pytest.fixture
def comment_setup(client: TestClient):
    """Board owner Alice, plain member Bob and outsider Eve."""
    alice = auth_headers(client, email="alice@example.com")
    board = client.post("/boards", headers=alice, json={"title": "Board"}).json()
    bob_id = register_user(client, email="bob@example.com")["id"]
    client.post(f"/boards/{board['id']}/members", headers=alice, json={"user_id": bob_id})
    bob = login_headers(client, email="bob@example.com")
    outsider = auth_headers(client, email="eve@example.com")

    task = client.post(
        f"/boards/{board['id']}/tasks", headers=alice, json={"title": "Discuss me"}
    ).json()
    return alice, bob, outsider, board, task


def add_comment(client: TestClient, headers: dict, board_id: int, task_id: int, text: str) -> dict:
    """Helper: add a comment and return the payload."""
    response = client.post(
        f"/boards/{board_id}/tasks/{task_id}/comments", headers=headers, json={"text": text}
    )
    assert response.status_code == 201, response.text
    return response.json()


class TestCreateComment:
    def test_add_comment_by_member(self, client: TestClient, comment_setup):
        alice, bob, _, board, task = comment_setup

        comment = add_comment(client, bob, board["id"], task["id"], "First!")

        assert comment["text"] == "First!"
        assert comment["author_id"] != board["owner_id"]

    def test_add_comment_by_non_member_forbidden(self, client: TestClient, comment_setup):
        _, _, outsider, board, task = comment_setup

        response = client.post(
            f"/boards/{board['id']}/tasks/{task['id']}/comments",
            headers=outsider,
            json={"text": "Sneaky"},
        )

        assert response.status_code == 403

    def test_add_comment_unknown_task_not_found(self, client: TestClient, comment_setup):
        alice, _, _, board, _ = comment_setup

        response = client.post(
            f"/boards/{board['id']}/tasks/999/comments", headers=alice, json={"text": "Where?"}
        )

        assert response.status_code == 404

    def test_add_comment_blank_text_rejected(self, client: TestClient, comment_setup):
        alice, _, _, board, task = comment_setup

        response = client.post(
            f"/boards/{board['id']}/tasks/{task['id']}/comments",
            headers=alice,
            json={"text": "   "},
        )

        assert response.status_code == 422

    def test_add_comment_too_long_text_rejected(self, client: TestClient, comment_setup):
        alice, _, _, board, task = comment_setup

        response = client.post(
            f"/boards/{board['id']}/tasks/{task['id']}/comments",
            headers=alice,
            json={"text": "x" * 2001},
        )

        assert response.status_code == 422


class TestListComments:
    def test_list_comments_chronological(self, client: TestClient, comment_setup):
        alice, bob, _, board, task = comment_setup
        add_comment(client, alice, board["id"], task["id"], "One")
        add_comment(client, bob, board["id"], task["id"], "Two")
        add_comment(client, alice, board["id"], task["id"], "Three")

        comments = client.get(
            f"/boards/{board['id']}/tasks/{task['id']}/comments", headers=alice
        ).json()

        assert [c["text"] for c in comments] == ["One", "Two", "Three"]

    def test_list_comments_by_non_member_forbidden(self, client: TestClient, comment_setup):
        alice, _, outsider, board, task = comment_setup
        add_comment(client, alice, board["id"], task["id"], "Secret")

        response = client.get(
            f"/boards/{board['id']}/tasks/{task['id']}/comments", headers=outsider
        )

        assert response.status_code == 403


class TestDeleteComment:
    def test_delete_own_comment(self, client: TestClient, comment_setup):
        alice, _, _, board, task = comment_setup
        comment = add_comment(client, alice, board["id"], task["id"], "Mine")

        response = client.delete(
            f"/boards/{board['id']}/tasks/{task['id']}/comments/{comment['id']}",
            headers=alice,
        )

        assert response.status_code == 204

    def test_delete_other_users_comment_by_plain_member_forbidden(self, client, comment_setup):
        alice, bob, _, board, task = comment_setup
        comment = add_comment(client, alice, board["id"], task["id"], "Alice's")

        response = client.delete(
            f"/boards/{board['id']}/tasks/{task['id']}/comments/{comment['id']}",
            headers=bob,
        )

        assert response.status_code == 403

    def test_admin_can_delete_other_users_comment(self, client: TestClient, comment_setup):
        alice, bob, _, board, task = comment_setup
        comment = add_comment(client, bob, board["id"], task["id"], "Bob's")

        response = client.delete(
            f"/boards/{board['id']}/tasks/{task['id']}/comments/{comment['id']}",
            headers=alice,
        )

        assert response.status_code == 204

    def test_delete_comment_unknown_id_not_found(self, client: TestClient, comment_setup):
        alice, _, _, board, task = comment_setup

        response = client.delete(
            f"/boards/{board['id']}/tasks/{task['id']}/comments/999", headers=alice
        )

        assert response.status_code == 404
