from fastapi.testclient import TestClient
from tests.conftest import login, register_user


def test_team_collaboration_flow(client: TestClient):
    """Onboarding, daily work and offboarding of a board member, over the API."""
    register_user(client, email="alice@example.com")
    alice = {"Authorization": f"Bearer {login(client, email='alice@example.com')}"}
    register_user(client, email="bob@example.com")
    bob = {"Authorization": f"Bearer {login(client, email='bob@example.com')}"}

    # 1. Alice creates a board and finds Bob through the search endpoint,
    #    the way a real client picks members.
    board = client.post("/boards", headers=alice, json={"title": "Onboarding"}).json()
    found = client.get("/users/search", headers=alice, params={"q": "bob"}).json()
    assert [u["email"] for u in found] == ["bob@example.com"]
    bob_id = found[0]["id"]
    assert (
        client.post(
            f"/boards/{board['id']}/members", headers=alice, json={"user_id": bob_id}
        ).status_code
        == 201
    )

    # 2. Alice assigns a task to Bob; the assignment lands in his notifications.
    task = client.post(
        f"/boards/{board['id']}/tasks",
        headers=alice,
        json={"title": "Set up laptop", "assignee_id": bob_id, "priority": "high"},
    ).json()
    bob_unread = client.get("/notifications", headers=bob, params={"unread_only": True}).json()
    assert any("assigned you a task" in n["text"] for n in bob_unread)

    # 3. Bob works on it: claims the task and moves it to done.
    for status in ("in_progress", "done"):
        response = client.patch(
            f"/boards/{board['id']}/tasks/{task['id']}/status", headers=bob, json={"status": status}
        )
        assert response.status_code == 200, response.text

    # 4. Bob marks the assignment notification as read.
    assignment = next(n for n in bob_unread if "assigned you a task" in n["text"])
    marked = client.patch(f"/notifications/{assignment['id']}/read", headers=bob)
    assert marked.status_code == 200
    assert marked.json()["is_read"] is True
    remaining = client.get("/notifications", headers=bob, params={"unread_only": True}).json()
    assert assignment["id"] not in [n["id"] for n in remaining]

    # 5. Offboarding: Alice removes Bob from the board. Bob immediately loses
    #    access, while the task he finished stays on the board.
    assert (
        client.delete(f"/boards/{board['id']}/members/{bob_id}", headers=alice).status_code == 204
    )
    assert client.get(f"/boards/{board['id']}", headers=bob).status_code == 403
    assert client.get(f"/boards/{board['id']}/tasks", headers=bob).status_code == 403

    stats = client.get(f"/boards/{board['id']}/stats", headers=alice).json()
    assert stats == {"total": 1, "todo": 0, "in_progress": 0, "done": 1, "overdue": 0}
