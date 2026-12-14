from fastapi import FastAPI

from app.api import auth, boards, comments, notifications, tasks, users


def create_app() -> FastAPI:
    """Build the FastAPI application with all routers attached."""
    return FastAPI(
        title="Kanban API",
        description="Team task management (kanban) REST API: "
        "boards, tasks, statuses, priorities, comments and notifications.",
        version="1.0.0",
    )


def register_routers(application: FastAPI) -> FastAPI:
    """Attach all API routers to the application."""
    application.include_router(auth.router)
    application.include_router(users.router)
    application.include_router(boards.router)
    application.include_router(tasks.router)
    application.include_router(comments.router)
    application.include_router(notifications.router)
    return application


app = register_routers(create_app())


@app.get("/health", tags=["system"])
async def healthcheck() -> dict[str, str]:
    """Liveness probe used by Docker and monitoring."""
    return {"status": "ok"}
