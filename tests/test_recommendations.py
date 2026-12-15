from fastapi.testclient import TestClient
from tests.test_tasks import create_task


def solve_task(client: TestClient, headers: dict, board_id: int, task_id: int) -> None:
    """Move a task through the kanban flow up to the done status."""
    for status in ("in_progress", "done"):
        response = client.patch(
            f"/boards/{board_id}/tasks/{task_id}/status", headers=headers, json={"status": status}
        )
        assert response.status_code == 200, response.text


class TestRecommendations:
    def test_recommendations_match_topic_of_solved_tasks(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup
        solved = create_task(
            client,
            alice,
            board["id"],
            title="Fix database connection leak",
            assignee_id=board["owner_id"],
        )
        solve_task(client, alice, board["id"], solved["id"])
        create_task(client, alice, board["id"], title="Add database migration tooling")
        create_task(client, alice, board["id"], title="Redesign login page")

        response = client.get(f"/boards/{board['id']}/tasks/recommended", headers=alice)

        assert response.status_code == 200
        # Only tasks sharing the topic of the solved ones are recommended.
        assert [t["title"] for t in response.json()] == ["Add database migration tooling"]

    def test_recommendations_weight_rare_terms_higher(self, client: TestClient, board_setup):
        """A distinctive shared word must outweigh an overused one of the same count."""
        alice, _, _, board = board_setup
        solved_migration = create_task(
            client,
            alice,
            board["id"],
            title="Migrate database",
            assignee_id=board["owner_id"],
        )
        solve_task(client, alice, board["id"], solved_migration["id"])
        solved_schema = create_task(
            client,
            alice,
            board["id"],
            title="Migrate database schema",
            assignee_id=board["owner_id"],
        )
        solve_task(client, alice, board["id"], solved_schema["id"])
        create_task(client, alice, board["id"], title="Migrate legacy code")
        create_task(client, alice, board["id"], title="Database schema review")

        response = client.get(f"/boards/{board['id']}/tasks/recommended", headers=alice)

        assert response.status_code == 200
        # "schema" is rarer on the board than "migrate", so the schema task wins.
        assert [t["title"] for t in response.json()] == [
            "Database schema review",
            "Migrate legacy code",
        ]

    def test_recommendations_work_for_russian_titles(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup
        solved = create_task(
            client,
            alice,
            board["id"],
            title="Починить базу данных",
            assignee_id=board["owner_id"],
        )
        solve_task(client, alice, board["id"], solved["id"])
        create_task(client, alice, board["id"], title="Настроить резервное копирование базы данных")
        create_task(client, alice, board["id"], title="Обновить логотип сайта")

        response = client.get(f"/boards/{board['id']}/tasks/recommended", headers=alice)

        assert response.status_code == 200
        assert [t["title"] for t in response.json()] == [
            "Настроить резервное копирование базы данных"
        ]

    def test_recommendations_ignore_solved_tasks(self, client: TestClient, board_setup):
        alice, _, _, board = board_setup
        solved = create_task(
            client, alice, board["id"], title="Old chore", assignee_id=board["owner_id"]
        )
        solve_task(client, alice, board["id"], solved["id"])

        response = client.get(f"/boards/{board['id']}/tasks/recommended", headers=alice)

        assert [t["title"] for t in response.json()] == []

    def test_recommendations_fallback_to_backlog_without_history(
        self, client: TestClient, board_setup
    ):
        _, bob, _, board = board_setup
        create_task(client, bob, board["id"], title="Low prio chore", priority="low")
        create_task(client, bob, board["id"], title="Urgent incident", priority="high")

        response = client.get(f"/boards/{board['id']}/tasks/recommended", headers=bob)

        assert [t["title"] for t in response.json()] == ["Urgent incident", "Low prio chore"]

    def test_recommendations_respect_limit(self, client: TestClient, board_setup):
        _, bob, _, board = board_setup
        for i in range(3):
            create_task(client, bob, board["id"], title=f"Chore {i}")

        response = client.get(f"/boards/{board['id']}/tasks/recommended?limit=2", headers=bob)

        assert len(response.json()) == 2

    def test_recommendations_excludes_own_tasks(self, client: TestClient, board_setup):
        _, bob, _, board = board_setup
        bob_id = next(
            m["user_id"]
            for m in client.get(f"/boards/{board['id']}", headers=bob).json()["members"]
            if m["user_id"] != board["owner_id"]
        )
        create_task(client, bob, board["id"], title="Bob's own task", assignee_id=bob_id)

        response = client.get(f"/boards/{board['id']}/tasks/recommended", headers=bob)

        assert [t["title"] for t in response.json()] == []

    def test_recommendations_unknown_board_not_found(self, client: TestClient, board_setup):
        alice, _, _, _ = board_setup

        response = client.get("/boards/9999/tasks/recommended", headers=alice)

        assert response.status_code == 404

    def test_recommendations_by_non_member_forbidden(self, client: TestClient, board_setup):
        alice, _, outsider, board = board_setup

        response = client.get(f"/boards/{board['id']}/tasks/recommended", headers=outsider)

        assert response.status_code == 403

    def test_recommendations_require_authentication(self, client: TestClient, board_setup):
        _, _, _, board = board_setup

        response = client.get(f"/boards/{board['id']}/tasks/recommended")

        assert response.status_code == 401
