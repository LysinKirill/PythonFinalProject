"""Optional demo data seeder.

Fills a running server with users, boards, tasks and comments so that the
recommendations, notifications and statistics endpoints have something to
show. Safe to re-run: existing boards are detected and skipped.

Usage:
    uvicorn app.main:app            # terminal 1
    python scripts/seed_demo.py     # terminal 2 (BASE_URL to override the address)
"""

import os
import sys

import httpx

BASE_URL = os.environ.get("BASE_URL", "http://localhost:8000")
PASSWORD = "Str0ngPass!"

USERS = [
    {"email": "alice@example.com", "first_name": "Alice", "last_name": "Larkin"},
    {"email": "bob@example.com", "first_name": "Bob", "last_name": "Novak"},
    {"email": "carol@example.com", "first_name": "Carol", "last_name": "Vega"},
]

BOARDS = [
    {
        "owner": "alice@example.com",
        "members": ["bob@example.com", "carol@example.com"],
        "title": "Release 1.0",
        "description": (
            "Всё, что нужно успеть к первому релизу: стабилизация, проверки "
            "и сопроводительные материалы."
        ),
        "tasks": [
            {
                "title": "Fix database connection leak",
                "type": "bug",
                "description": "Пул соединений не возвращал соединения после ошибок запросов.",
                "assignee": "alice@example.com",
                "priority": "high",
                "due_date": "2020-02-10",
                "solve": True,
            },
            {
                "title": "Write database migration guide",
                "description": "Пошаговая инструкция по применению миграций на стенде и в бою.",
                "priority": "high",
                "due_date": "2030-03-01",
            },
            {
                "title": "Verify backup restore",
                "description": "Проверить, что восстановление из свежего бэкапа работает.",
                "assignee": "bob@example.com",
                "priority": "medium",
                "due_date": "2020-05-01",
            },
            {
                "title": "Smoke test the installer",
                "type": "bug",
                "description": "Прогнать установщик на чистой машине и зафиксировать замечания.",
                "assignee": "bob@example.com",
                "priority": "medium",
                "due_date": "2030-04-15",
                "status": "in_progress",
            },
            {
                "title": "Design release poster",
                "description": "Картинка для анонса релиза в блоге и соцсетях.",
                "priority": "low",
                "due_date": "2030-05-20",
            },
        ],
        "comments": [
            (
                "Smoke test the installer",
                "bob@example.com",
                "Установщик встал на чистую Ubuntu, замечаний нет.",
            ),
        ],
    },
    {
        "owner": "bob@example.com",
        "members": ["alice@example.com"],
        "title": "Data Platform",
        "description": "Хранилище и ETL-процессы: надёжность пайплайнов и скорость отчётов.",
        "tasks": [
            {
                "title": "Tune slow warehouse queries",
                "description": "Ночные отчёты не успевали до начала рабочего дня.",
                "assignee": "bob@example.com",
                "priority": "high",
                "due_date": "2020-03-15",
                "solve": True,
            },
            {
                "title": "Profile warehouse query plans",
                "type": "improvement",
                "description": "Разобрать топ медленных запросов и оценить потенциал индексов.",
                "priority": "high",
                "due_date": "2030-02-25",
            },
            {
                "title": "Document ingestion contract",
                "description": "Описать схему входных данных и правила ретраев для поставщиков.",
                "priority": "medium",
                "due_date": "2030-04-10",
            },
            {
                "title": "Archive old partitions",
                "type": "improvement",
                "description": "Перенести партиции старше двух лет в холодное хранилище.",
                "assignee": "alice@example.com",
                "priority": "low",
                "due_date": "2020-01-20",
            },
        ],
        "comments": [],
    },
    {
        "owner": "carol@example.com",
        "members": ["alice@example.com", "bob@example.com"],
        "title": "Website Refresh",
        "description": "Обновление сайта: новые страницы услуг и современный дизайн.",
        "tasks": [
            {
                "title": "Draft homepage layout",
                "description": "Первый вариант сетки главной страницы для обсуждения.",
                "assignee": "carol@example.com",
                "priority": "medium",
                "due_date": "2020-04-05",
                "solve": True,
            },
            {
                "title": "Sketch pricing page wireframe",
                "description": "Каркас страницы тарифов с блоком ответов на частые вопросы.",
                "priority": "medium",
                "due_date": "2030-03-15",
            },
        ],
        "comments": [
            (
                "Sketch pricing page wireframe",
                "bob@example.com",
                "Добавь блок сравнения тарифов, его просил отдел маркетинга.",
            ),
        ],
    },
]


def api(client: httpx.Client, method: str, path: str, token: str | None = None, **kwargs):
    headers = kwargs.pop("headers", {})
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return client.request(method, BASE_URL + path, headers=headers, **kwargs)


def register_user(client: httpx.Client, user: dict) -> str:
    """Register the user (skips 409 on re-runs) and return a fresh access token."""
    payload = {**user, "password": PASSWORD}
    if api(client, "POST", "/auth/register", json=payload).status_code != 201:
        pass  # Seeding was run before; the user already exists.
    return api(
        client, "POST", "/auth/login", json={"email": user["email"], "password": PASSWORD}
    ).json()["access_token"]


def move_task(client: httpx.Client, token: str, board_id: int, task_id: int, target: str) -> None:
    """Move a task to the target status following the kanban transition rules."""
    if target == "done":
        statuses = ("in_progress", "done")
    elif target == "in_progress":
        statuses = ("in_progress",)
    else:
        return
    for status in statuses:
        response = api(
            client,
            "PATCH",
            f"/boards/{board_id}/tasks/{task_id}/status",
            token,
            json={"status": status},
        )
        response.raise_for_status()


def seed(client: httpx.Client) -> None:
    tokens = {user["email"]: register_user(client, user) for user in USERS}

    for spec in BOARDS:
        owner = spec["owner"]
        owner_token = tokens[owner]

        existing = api(client, "GET", "/boards", owner_token).json()
        if any(board["title"] == spec["title"] for board in existing):
            print(f"board {spec['title']} already exists, skipping")
            continue

        board = api(
            client,
            "POST",
            "/boards",
            owner_token,
            json={"title": spec["title"], "description": spec["description"]},
        ).json()
        print(f"created board {board['title']}")

        # Resolve user ids through the search endpoint the way a frontend would.
        user_ids = {}
        for email in [owner, *spec["members"]]:
            found = api(
                client, "GET", "/users/search", owner_token, params={"q": email.split("@")[0]}
            ).json()
            user_ids[email] = next(u["id"] for u in found if u["email"] == email)

        for email in spec["members"]:
            api(
                client,
                "POST",
                f"/boards/{board['id']}/members",
                owner_token,
                json={"user_id": user_ids[email]},
            )

        task_ids = {}
        for task in spec["tasks"]:
            payload = {
                "title": task["title"],
                "description": task.get("description"),
                "priority": task.get("priority", "medium"),
                "due_date": task.get("due_date"),
            }
            if "assignee" in task:
                payload["assignee_id"] = user_ids[task["assignee"]]
            created = api(client, "POST", f"/boards/{board['id']}/tasks", owner_token, json=payload)
            created.raise_for_status()
            task_ids[task["title"]] = created.json()["id"]

            target = "done" if task.get("solve") else task.get("status")
            actor = tokens[task.get("assignee", owner)]
            if target:
                move_task(client, actor, board["id"], task_ids[task["title"]], target)

        for task_title, author, text in spec["comments"]:
            response = api(
                client,
                "POST",
                f"/boards/{board['id']}/tasks/{task_ids[task_title]}/comments",
                tokens[author],
                json={"text": text},
            )
            response.raise_for_status()


def main() -> int:
    with httpx.Client(timeout=10) as client:
        api(client, "GET", "/health").raise_for_status()
        seed(client)

    print()
    print("Demo data is ready.")
    print(f"Swagger UI: {BASE_URL}/docs")
    print(f"Accounts (password for all: {PASSWORD}):")
    for user in USERS:
        print(f"  {user['email']}  ({user['first_name']} {user['last_name']})")
    print("Try: log in as alice and call GET /boards/{id}/tasks/recommended on Release 1.0.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
