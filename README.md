# Kanban API

Team task management (kanban) REST API built as the final project for the
«Язык Python для разработчиков» course.

The service lets a team organize work on shared boards: users register and
log in, create boards, invite teammates, manage tasks with priorities and
deadlines, move tasks through the kanban workflow (todo → in progress → done)
and discuss them in comments.

## Technology

| Component    | Choice                                            |
|--------------|---------------------------------------------------|
| Language     | Python 3.12, fully asynchronous API               |
| Framework    | FastAPI + Uvicorn (ASGI)                          |
| Validation   | Pydantic v2                                       |
| ORM          | SQLAlchemy 2.0 (async)                            |
| Database     | PostgreSQL (SQLite for local runs and tests)      |
| Migrations   | Alembic                                           |
| Auth         | JWT bearer tokens, bcrypt password hashing        |
| Tests        | PyTest + pytest-cov (99% coverage), E2E scenario  |
| Deployment   | Docker + Docker Compose                           |

## Quick start (Docker Compose)

The database is created and migrated automatically on the first launch:

```bash
docker compose up --build
```

After startup:

- API: http://localhost:8000
- Interactive docs (Swagger UI): http://localhost:8000/docs

## Running locally without Docker

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

# SQLite is used by default for local runs, no extra setup needed:
export DATABASE_URL="sqlite+aiosqlite:///./kanban.db"

alembic upgrade head          # create the database schema
uvicorn app.main:app --reload
```

Environment variables (see `env.example`): `DATABASE_URL`, `JWT_SECRET`,
`JWT_EXPIRE_MINUTES`. `JWT_SECRET` is required for real usage; if it is not
set, the service logs an error and falls back to a random one-time secret,
so demo runs work out of the box (tokens then do not survive a restart).

## Running the tests

```bash
pip install -r requirements-dev.txt
pytest --cov=app --cov-report=term
```

The test suite covers all endpoints (validation, business rules, edge cases)
plus an end-to-end scenario in `examples/test_e2e_full_workflow.py` that walks
a full user journey: registration → login → board → members → tasks →
status transitions → comments → statistics.

## API overview

All endpoints require authentication except registration and login.
Authorization is bearer-token based (`Authorization: Bearer <token>`).

| Method & path                                | Description                                    |
|----------------------------------------------|------------------------------------------------|
| `POST /auth/register`                        | Register a new user                            |
| `POST /auth/login`                           | Exchange credentials for a JWT token           |
| `GET /users/me`                              | Current user profile                           |
| `POST /boards`                               | Create a board (creator becomes its admin)     |
| `GET /boards`                                | List boards the user participates in           |
| `GET /boards/{id}`                           | Board details with members                     |
| `PUT /boards/{id}`                           | Update board (admin only)                      |
| `DELETE /boards/{id}`                        | Delete board with its tasks (admin only)       |
| `POST /boards/{id}/members`                  | Add a member (admin only)                      |
| `DELETE /boards/{id}/members/{user_id}`      | Remove a member (admin only)                   |
| `GET /boards/{id}/stats`                     | Task counters by status and overdue            |
| `POST /boards/{id}/tasks`                    | Create a task (board members only)             |
| `GET /boards/{id}/tasks`                     | List tasks with filters, ordering, pagination  |
| `GET /boards/{id}/tasks/{task_id}`           | Task details                                   |
| `PUT /boards/{id}/tasks/{task_id}`           | Update task attributes                         |
| `PATCH /boards/{id}/tasks/{task_id}/status`  | Move task along the kanban workflow            |
| `DELETE /boards/{id}/tasks/{task_id}`        | Delete task with its comments                  |
| `POST /boards/{id}/tasks/{task_id}/comments` | Add a comment                                  |
| `GET /boards/{id}/tasks/{task_id}/comments`  | List comments                                  |
| `DELETE .../comments/{comment_id}`           | Delete a comment (author or board admin)       |

Key business rules:

- Only board members can see a board and work with its tasks; unknown board
  ids return `404`, foreign boards return `403`.
- A task assignee must be a member of the board.
- Status transitions are validated: a task must go through *in progress*
  before it can be marked *done*, and a done task is reopened via
  *in progress* (illegal transitions return `400`).
- Comments can be deleted only by their author or a board admin.

## Project structure

```
app/
  api/        # FastAPI routers and shared dependencies (auth session, current user)
  core/       # configuration (pydantic-settings), password hashing, JWT
  db/         # declarative base, async engine and session factory
  models/     # SQLAlchemy ORM models
  schemas/    # Pydantic request/response schemas
  services/   # business logic, decoupled from the HTTP layer
  main.py     # application factory
alembic/      # database migrations
tests/        # endpoint tests (PyTest)
examples/     # end-to-end workflow test
```
