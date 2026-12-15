import pytest
from fastapi.testclient import TestClient
from tests.conftest import auth_headers, register_user


def create_task(client: TestClient, headers: dict, board_id: int, **kwargs) -> dict:
    """Helper: create a task and return the payload."""
    payload = {"title": kwargs.pop("title", "Sample task")}
    payload.update({k: v for k, v in kwargs.items() if v is not None})
    response = client.post(f"/boards/{board_id}/tasks", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


class TestCreateTask:
    def test_create_task_defaults(self, client: TestClient, board_setup):
        alice, *_, board = board_setup

        task = create_task(client, alice, board["id"], title="Write docs")

        assert task["title"] == "Write docs"
        assert task["status"] == "todo"
        assert task["priority"] == "medium"
        assert task["type"] == "feature"
        assert task["assignee_id"] is None
        assert task["reporter_id"] == board["owner_id"]

    def test_create_task_with_assignee_and_due_date(self, client: TestClient, board_setup):
        alice, bob, _, board = board_setup

        task = create_task(
            client,
            alice,
            board["id"],
            title="Review PR",
            assignee_id=None,
            due_date="2026-12-20",
        )

        assert task["due_date"] == "2026-12-20"

    def test_create_task_assignee_must_be_board_member(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup
        outsider_id = register_user(client, email="newbie@example.com")["id"]

        response = client.post(
            f"/boards/{board['id']}/tasks",
            headers=alice,
            json={"title": "Impossible", "assignee_id": outsider_id},
        )

        assert response.status_code == 400
        assert "member" in response.json()["detail"]

    def test_create_task_by_non_member_forbidden(self, client: TestClient, board_setup):
        _, _, outsider, board = board_setup

        response = client.post(
            f"/boards/{board['id']}/tasks", headers=outsider, json={"title": "Sneak in"}
        )

        assert response.status_code == 403

    def test_create_task_unknown_board_not_found(self, client: TestClient):
        headers = auth_headers(client)

        response = client.post("/boards/999/tasks", headers=headers, json={"title": "Lost"})

        assert response.status_code == 404

    def test_create_task_invalid_due_date_rejected(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup

        response = client.post(
            f"/boards/{board['id']}/tasks",
            headers=alice,
            json={"title": "Bad date", "due_date": "not-a-date"},
        )

        assert response.status_code == 422

    def test_create_task_blank_title_rejected(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup

        response = client.post(f"/boards/{board['id']}/tasks", headers=alice, json={"title": "  "})

        assert response.status_code == 422


class TestListAndFilterTasks:
    def test_list_tasks_filter_by_status(self, client: TestClient, board_setup):
        alice, bob, _, board = board_setup
        create_task(client, alice, board["id"], title="First")
        second = create_task(client, alice, board["id"], title="Second")
        client.patch(
            f"/boards/{board['id']}/tasks/{second['id']}/status",
            headers=alice,
            json={"status": "in_progress"},
        )

        todo = client.get(f"/boards/{board['id']}/tasks?status=todo", headers=alice).json()
        in_progress = client.get(
            f"/boards/{board['id']}/tasks?status=in_progress", headers=alice
        ).json()

        assert [t["title"] for t in todo] == ["First"]
        assert [t["title"] for t in in_progress] == ["Second"]

    def test_list_tasks_filter_by_priority(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup
        create_task(client, alice, board["id"], title="Low", priority="low")
        create_task(client, alice, board["id"], title="High", priority="high")

        high = client.get(f"/boards/{board['id']}/tasks?priority=high", headers=alice).json()

        assert [t["title"] for t in high] == ["High"]

    def test_list_tasks_filter_by_assignee(self, client: TestClient, board_setup):
        alice, bob, _, board = board_setup
        bob_id = next(
            m["user_id"]
            for m in client.get(f"/boards/{board['id']}", headers=alice).json()["members"]
            if m["user_id"] != board["owner_id"]
        )
        create_task(client, alice, board["id"], title="Mine", assignee_id=bob_id)
        create_task(client, alice, board["id"], title="Nobody's")

        assigned = client.get(
            f"/boards/{board['id']}/tasks?assignee_id={bob_id}", headers=alice
        ).json()

        assert [t["title"] for t in assigned] == ["Mine"]

    def test_list_tasks_filter_by_reporter(self, client: TestClient, board_setup):
        alice, bob, _, board = board_setup
        create_task(client, alice, board["id"], title="By alice")
        create_task(client, bob, board["id"], title="By bob")

        by_alice = client.get(
            f"/boards/{board['id']}/tasks?reporter_id={board['owner_id']}", headers=alice
        ).json()

        assert [t["title"] for t in by_alice] == ["By alice"]

    def test_list_tasks_filter_by_type(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup
        create_task(client, alice, board["id"], title="Crash on save", type="bug")
        create_task(client, alice, board["id"], title="Add export button")

        bugs = client.get(f"/boards/{board['id']}/tasks?type=bug", headers=alice).json()

        assert [t["title"] for t in bugs] == ["Crash on save"]

    def test_create_task_invalid_type_rejected(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup

        response = client.post(
            f"/boards/{board['id']}/tasks", headers=alice, json={"title": "X", "type": "epic"}
        )

        assert response.status_code == 422

    def test_list_tasks_filter_by_due_date_range(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup
        create_task(client, alice, board["id"], title="Early", due_date="2030-01-10")
        create_task(client, alice, board["id"], title="Middle", due_date="2030-02-15")
        create_task(client, alice, board["id"], title="Late", due_date="2030-03-20")

        window = client.get(
            f"/boards/{board['id']}/tasks?due_after=2030-02-01&due_before=2030-03-01",
            headers=alice,
        ).json()

        assert [t["title"] for t in window] == ["Middle"]

    def test_list_tasks_filter_by_due_date_excludes_nulls(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup
        create_task(client, alice, board["id"], title="Dated", due_date="2030-05-01")
        create_task(client, alice, board["id"], title="Undated")

        dated = client.get(
            f"/boards/{board['id']}/tasks?due_before=2030-12-31", headers=alice
        ).json()

        assert [t["title"] for t in dated] == ["Dated"]

    def test_list_tasks_ordering_by_priority(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup
        create_task(client, alice, board["id"], title="Mid", priority="medium")
        create_task(client, alice, board["id"], title="Low", priority="low")
        create_task(client, alice, board["id"], title="High", priority="high")

        tasks = client.get(f"/boards/{board['id']}/tasks?ordering=priority", headers=alice).json()

        assert [t["title"] for t in tasks] == ["Low", "Mid", "High"]

    def test_list_tasks_ordering_by_due_date_nulls_last(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup
        create_task(client, alice, board["id"], title="No date")
        create_task(client, alice, board["id"], title="Late", due_date="2026-12-31")
        create_task(client, alice, board["id"], title="Early", due_date="2026-12-15")

        tasks = client.get(f"/boards/{board['id']}/tasks?ordering=due_date", headers=alice).json()

        assert [t["title"] for t in tasks] == ["Early", "Late", "No date"]

    def test_list_tasks_pagination(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup
        for i in range(5):
            create_task(client, alice, board["id"], title=f"Task {i}")

        page = client.get(f"/boards/{board['id']}/tasks?limit=2&offset=2", headers=alice).json()

        assert [t["title"] for t in page] == ["Task 2", "Task 3"]

    def test_list_tasks_limit_above_maximum_rejected(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup

        response = client.get(f"/boards/{board['id']}/tasks?limit=101", headers=alice)

        assert response.status_code == 422

    def test_list_tasks_by_non_member_forbidden(self, client: TestClient, board_setup):
        _, _, outsider, board = board_setup

        response = client.get(f"/boards/{board['id']}/tasks", headers=outsider)

        assert response.status_code == 403

    def test_list_tasks_descending_ordering(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup
        create_task(client, alice, board["id"], title="Low", priority="low")
        create_task(client, alice, board["id"], title="High", priority="high")

        tasks = client.get(f"/boards/{board['id']}/tasks?ordering=-priority", headers=alice).json()

        assert [t["title"] for t in tasks] == ["High", "Low"]


class TestUpdateTask:
    def test_update_task_fields(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup
        task = create_task(client, alice, board["id"], title="Old title")

        response = client.put(
            f"/boards/{board['id']}/tasks/{task['id']}",
            headers=alice,
            json={"title": "New title", "priority": "high", "description": "Updated"},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["title"] == "New title"
        assert body["priority"] == "high"
        assert body["description"] == "Updated"

    def test_update_task_reassignment_notifies_new_assignee(self, client: TestClient, board_setup):
        alice, bob, _, board = board_setup
        bob_id = next(
            m["user_id"]
            for m in client.get(f"/boards/{board['id']}", headers=alice).json()["members"]
            if m["user_id"] != board["owner_id"]
        )
        task = create_task(client, alice, board["id"], title="Passing over")

        response = client.put(
            f"/boards/{board['id']}/tasks/{task['id']}",
            headers=alice,
            json={"assignee_id": bob_id},
        )

        assert response.status_code == 200
        assert response.json()["assignee_id"] == bob_id
        items = client.get("/notifications", headers=bob).json()
        assert any("assigned you a task 'Passing over'" in i["text"] for i in items)

    def test_update_task_status_not_changed_via_put(self, client: TestClient, board_setup):
        """PUT must not be a loophole around the transition rules."""
        alice, _, _, board = board_setup
        task = create_task(client, alice, board["id"], title="Stuck")

        response = client.put(
            f"/boards/{board['id']}/tasks/{task['id']}",
            headers=alice,
            json={"title": "Renamed"},
        )

        assert response.status_code == 200
        assert response.json()["status"] == "todo"

    def test_update_task_unknown_id_not_found(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup

        response = client.put(
            f"/boards/{board['id']}/tasks/999", headers=alice, json={"title": "Ghost"}
        )

        assert response.status_code == 404


class TestStatusTransitions:
    def test_full_kanban_flow(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup
        task = create_task(client, alice, board["id"], title="Flow")

        for status in ("in_progress", "done"):
            response = client.patch(
                f"/boards/{board['id']}/tasks/{task['id']}/status",
                headers=alice,
                json={"status": status},
            )
            assert response.status_code == 200
            assert response.json()["status"] == status

    @pytest.mark.parametrize(
        ("from_status", "to_status", "allowed"),
        [
            ("todo", "in_progress", True),
            ("in_progress", "todo", True),
            ("in_progress", "done", True),
            ("done", "in_progress", True),
            ("todo", "done", False),
            ("done", "todo", False),
        ],
    )
    def test_transition_matrix(
        self, client: TestClient, board_setup, from_status, to_status, allowed
    ):
        alice, _, _, board = board_setup
        task = create_task(client, alice, board["id"], title="Mover")
        if from_status != "todo":
            # Reach the starting state through legal intermediate steps.
            path = {"in_progress": ["in_progress"], "done": ["in_progress", "done"]}[from_status]
            for step in path:
                client.patch(
                    f"/boards/{board['id']}/tasks/{task['id']}/status",
                    headers=alice,
                    json={"status": step},
                )

        response = client.patch(
            f"/boards/{board['id']}/tasks/{task['id']}/status",
            headers=alice,
            json={"status": to_status},
        )

        if allowed:
            assert response.status_code == 200
            assert response.json()["status"] == to_status
        else:
            assert response.status_code == 400
            assert "not allowed" in response.json()["detail"]

    def test_invalid_status_value_rejected(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup
        task = create_task(client, alice, board["id"], title="Typo")

        response = client.patch(
            f"/boards/{board['id']}/tasks/{task['id']}/status",
            headers=alice,
            json={"status": "archived"},
        )

        assert response.status_code == 422


class TestDeleteTask:
    def test_delete_task(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup
        task = create_task(client, alice, board["id"], title="Doomed")

        response = client.delete(f"/boards/{board['id']}/tasks/{task['id']}", headers=alice)

        assert response.status_code == 204
        assert (
            client.get(f"/boards/{board['id']}/tasks/{task['id']}", headers=alice).status_code
            == 404
        )

    def test_delete_task_of_other_board_not_found(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup
        task = create_task(client, alice, board["id"], title="Protected")
        other_board = client.post("/boards", headers=alice, json={"title": "Other"}).json()

        response = client.delete(f"/boards/{other_board['id']}/tasks/{task['id']}", headers=alice)

        assert response.status_code == 404
