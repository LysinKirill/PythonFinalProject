# End-to-end test of the full kanban workflow.
#
# Walks a realistic user journey through the public API only, from
# registration to a finished board: two users collaborate on a board,
# move a task through the kanban flow, discuss it in comments and
# check the aggregated statistics.

from fastapi.testclient import TestClient
from tests.conftest import login, register_user


def test_full_kanban_workflow(client: TestClient):
    # 1. Alice registers and logs in.
    alice_profile = register_user(client, email="alice@example.com")
    alice = {"Authorization": f"Bearer {login(client, email='alice@example.com')}"}
    assert client.get("/users/me", headers=alice).json()["email"] == "alice@example.com"

    # 2. Bob registers too; both will work on the same board.
    bob_id = register_user(client, email="bob@example.com")["id"]
    bob = {"Authorization": f"Bearer {login(client, email='bob@example.com')}"}

    # 3. Alice creates a board and invites Bob as a plain member.
    board = client.post(
        "/boards",
        headers=alice,
        json={"title": "Release 1.0", "description": "Everything for the first release"},
    ).json()
    response = client.post(
        f"/boards/{board['id']}/members", headers=alice, json={"user_id": bob_id}
    )
    assert response.status_code == 201

    # 4. Alice creates a task and assigns it to Bob.
    task = client.post(
        f"/boards/{board['id']}/tasks",
        headers=alice,
        json={"title": "Write release notes", "priority": "high", "assignee_id": bob_id},
    ).json()
    assert task["status"] == "todo"

    # 5. Bob moves the task through the kanban flow: todo -> in progress -> done.
    for status in ("in_progress", "done"):
        response = client.patch(
            f"/boards/{board['id']}/tasks/{task['id']}/status",
            headers=bob,
            json={"status": status},
        )
        assert response.status_code == 200, response.text
    assert (
        client.get(f"/boards/{board['id']}/tasks/{task['id']}", headers=bob).json()["status"]
        == "done"
    )

    # 6. The team discusses the task; a board admin cleans up afterwards.
    comment = client.post(
        f"/boards/{board['id']}/tasks/{task['id']}/comments",
        headers=bob,
        json={"text": "Release notes are ready for review."},
    ).json()
    assert (
        client.delete(
            f"/boards/{board['id']}/tasks/{task['id']}/comments/{comment['id']}",
            headers=alice,
        ).status_code
        == 204
    )

    # 7. Alice reviews the aggregated board statistics.
    stats = client.get(f"/boards/{board['id']}/stats", headers=alice).json()
    assert stats == {"total": 1, "todo": 0, "in_progress": 0, "done": 1, "overdue": 0}

    # 8. A user outside the board sees nothing of it.
    register_user(client, email="eve@example.com")
    eve = {"Authorization": f"Bearer {login(client, email='eve@example.com')}"}
    assert client.get(f"/boards/{board['id']}", headers=eve).status_code == 403
    assert board["id"] not in [b["id"] for b in client.get("/boards", headers=eve).json()]
