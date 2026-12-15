from fastapi.testclient import TestClient
from tests.conftest import auth_headers, login_headers, register_user
from tests.test_tasks import create_task


def solve_task(client: TestClient, headers: dict, board_id: int, task_id: int) -> None:
    """Move a task through the kanban flow up to the done status."""
    for status in ("in_progress", "done"):
        response = client.patch(
            f"/boards/{board_id}/tasks/{task_id}/status", headers=headers, json={"status": status}
        )
        assert response.status_code == 200, response.text


def shared_board(client: TestClient) -> tuple[dict, dict, dict, dict]:
    """Alice's board with member Bob; returns alice, bob, bob_id, board."""
    alice = auth_headers(client, email="alice@example.com")
    board = client.post("/boards", headers=alice, json={"title": "Team Board"}).json()
    bob = register_user(client, email="bob@example.com")
    client.post(f"/boards/{board['id']}/members", headers=alice, json={"user_id": bob["id"]})
    bob_headers = login_headers(client, email="bob@example.com")
    return alice, bob_headers, bob["id"], board


def notifications(client: TestClient, headers: dict, **params) -> list[dict]:
    response = client.get("/notifications", headers=headers, params=params)
    assert response.status_code == 200, response.text
    return response.json()


class TestNotificationGeneration:
    def test_assignee_notified_on_task_creation(self, client: TestClient):
        alice, bob, bob_id, board = shared_board(client)

        create_task(client, alice, board["id"], title="Hard job", assignee_id=bob_id)

        items = notifications(client, bob)
        assert len(items) == 1
        assert "assigned you a task 'Hard job'" in items[0]["text"]
        assert items[0]["is_read"] is False
        assert items[0]["user_id"] == bob_id

    def test_status_change_notifies_assignee_and_reporter_not_actor(self, client: TestClient):
        alice, bob, bob_id, board = shared_board(client)
        task = create_task(client, alice, board["id"], title="Tracked", assignee_id=bob_id)

        solve_task(client, bob, board["id"], task["id"])

        # Bob moved the task he is assigned to; Alice (the reporter) is notified.
        alice_items = notifications(client, alice)
        assert any("moved to done" in i["text"] for i in alice_items)
        # The actor does not get notified about their own action.
        assert not any("moved to" in i["text"] for i in notifications(client, bob))

    def test_comment_notifies_reporter(self, client: TestClient):
        alice, bob, _, board = shared_board(client)
        task = create_task(client, alice, board["id"], title="Discussed")

        response = client.post(
            f"/boards/{board['id']}/tasks/{task['id']}/comments",
            headers=bob,
            json={"text": "Looking into it"},
        )
        assert response.status_code == 201, response.text

        items = notifications(client, alice)
        assert any("commented on task 'Discussed'" in i["text"] for i in items)

    def test_actor_gets_no_self_notifications(self, client: TestClient):
        alice, _, _, board = shared_board(client)
        task = create_task(client, alice, board["id"], title="Solo")

        solve_task(client, alice, board["id"], task["id"])

        assert notifications(client, alice) == []

    def test_unassignment_notifies_former_assignee(self, client: TestClient):
        alice, bob, bob_id, board = shared_board(client)
        task = create_task(client, alice, board["id"], title="Handed off", assignee_id=bob_id)

        response = client.put(
            f"/boards/{board['id']}/tasks/{task['id']}", headers=alice, json={"assignee_id": None}
        )
        assert response.status_code == 200
        assert response.json()["assignee_id"] is None

        items = notifications(client, bob)
        assert any("unassigned you from task 'Handed off'" in i["text"] for i in items)


class TestNotificationEndpoints:
    def test_unread_only_filter(self, client: TestClient):
        alice, bob, bob_id, board = shared_board(client)
        create_task(client, alice, board["id"], title="For bob", assignee_id=bob_id)

        unread = notifications(client, bob, unread_only="true")
        assert len(unread) == 1
        marked = client.patch(f"/notifications/{unread[0]['id']}/read", headers=bob)
        assert marked.status_code == 200
        assert marked.json()["is_read"] is True

        assert notifications(client, bob, unread_only="true") == []
        assert len(notifications(client, bob)) == 1

    def test_mark_read_notification_of_other_user_not_found(self, client: TestClient):
        alice, bob, bob_id, board = shared_board(client)
        create_task(client, alice, board["id"], title="For bob", assignee_id=bob_id)
        bob_items = notifications(client, bob)
        assert len(bob_items) == 1

        response = client.patch(f"/notifications/{bob_items[0]['id']}/read", headers=alice)

        assert response.status_code == 404

    def test_unknown_notification_not_found(self, client: TestClient):
        alice, _, _, _ = shared_board(client)

        response = client.patch("/notifications/9999/read", headers=alice)

        assert response.status_code == 404

    def test_list_requires_authentication(self, client: TestClient):
        response = client.get("/notifications")

        assert response.status_code == 401
