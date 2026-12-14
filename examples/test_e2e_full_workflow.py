from fastapi.testclient import TestClient
from tests.conftest import login, register_user


def test_full_kanban_workflow(client: TestClient):
    # 1. Alice registers and logs in.
    register_user(client, email="alice@example.com")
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

    # 4. Alice creates a task and assigns it to Bob; Bob gets a notification.
    task = client.post(
        f"/boards/{board['id']}/tasks",
        headers=alice,
        json={
            "title": "Write database release notes",
            "priority": "high",
            "assignee_id": bob_id,
            "due_date": "2030-06-01",
        },
    ).json()
    assert task["status"] == "todo"
    bob_notifications = client.get("/notifications", headers=bob).json()
    assert any("assigned you a task" in n["text"] for n in bob_notifications)

    # 5. Bob moves the task through the kanban flow: todo -> in progress -> done;
    #    Alice (the reporter) is notified about the status change.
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
    alice_notifications = client.get("/notifications", headers=alice).json()
    assert any("moved to done" in n["text"] for n in alice_notifications)

    # 6. The task list supports filters by author and due-date range.
    me = client.get("/users/me", headers=alice).json()
    tasks = client.get(
        f"/boards/{board['id']}/tasks?reporter_id={me['id']}&due_after=2030-01-01",
        headers=alice,
    ).json()
    assert [t["id"] for t in tasks] == [task["id"]]

    # 7. The team discusses the task; a board admin cleans up afterwards.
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
    # Alice learns about the (deleted) comment from her notifications.
    alice_notifications = client.get("/notifications", headers=alice).json()
    assert any("commented on task" in n["text"] for n in alice_notifications)

    # 8. Recommendations: Alice solved a database-related task, so the next
    #    database task on the board is recommended to her.
    client.post(
        f"/boards/{board['id']}/tasks",
        headers=alice,
        json={"title": "Fix database connection pool", "priority": "medium"},
    )
    recommended = client.get(f"/boards/{board['id']}/tasks/recommended", headers=alice).json()
    assert [t["title"] for t in recommended] == ["Fix database connection pool"]

    # 9. Refresh tokens: a fresh token pair is issued for the refresh token.
    login_payload = client.post(
        "/auth/login", json={"email": "bob@example.com", "password": "Str0ngPass!"}
    ).json()
    refreshed = client.post(
        "/auth/refresh", json={"refresh_token": login_payload["refresh_token"]}
    ).json()
    assert len(refreshed["access_token"]) > 20
    assert (
        client.get(
            "/users/me", headers={"Authorization": f"Bearer {refreshed['access_token']}"}
        ).json()["email"]
        == "bob@example.com"
    )

    # 10. Password change: the current password is required for the new one.
    assert (
        client.put(
            "/users/me/password",
            headers=bob,
            json={"current_password": "Str0ngPass!", "new_password": "N3wStrong!"},
        ).status_code
        == 204
    )
    assert (
        client.post(
            "/auth/login", json={"email": "bob@example.com", "password": "N3wStrong!"}
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/auth/login", json={"email": "bob@example.com", "password": "Str0ngPass!"}
        ).status_code
        == 401
    )

    # 11. Alice reviews the aggregated board statistics.
    stats = client.get(f"/boards/{board['id']}/stats", headers=alice).json()
    assert stats == {"total": 2, "todo": 1, "in_progress": 0, "done": 1, "overdue": 0}

    # 12. A user outside the board sees nothing of it.
    register_user(client, email="eve@example.com")
    eve = {"Authorization": f"Bearer {login(client, email='eve@example.com')}"}
    assert client.get(f"/boards/{board['id']}", headers=eve).status_code == 403
    assert board["id"] not in [b["id"] for b in client.get("/boards", headers=eve).json()]
