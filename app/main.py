"""Application entry point: FastAPI factory and root router setup."""

from fastapi import FastAPI


def create_app() -> FastAPI:
    """Build the FastAPI application with all routers attached."""
    return FastAPI(
        title="Kanban API",
        description="Team task management (kanban) REST API: "
        "boards, tasks, statuses, priorities and comments.",
        version="1.0.0",
    )


app = create_app()


@app.get("/health", tags=["system"])
async def healthcheck() -> dict[str, str]:
    """Liveness probe used by Docker and monitoring."""
    return {"status": "ok"}
