"""add task type

Revision ID: 4a94f08d52dd
Revises: 8cca9699da0a
Create Date: 2026-12-16 20:54:46.966185

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "4a94f08d52dd"
down_revision: str | None = "8cca9699da0a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # PostgreSQL has no native CREATE TYPE for a column added out of table scope.
    # Labels must be the enum member names to match what SQLAlchemy binds at runtime.
    if op.get_bind().dialect.name == "postgresql":
        op.execute("CREATE TYPE task_type AS ENUM ('BUG', 'FEATURE', 'IMPROVEMENT')")
    # Existing tasks fall back to the default type before the column goes NOT NULL.
    op.add_column(
        "tasks",
        sa.Column(
            "type",
            sa.Enum("BUG", "FEATURE", "IMPROVEMENT", name="task_type"),
            nullable=False,
            server_default="FEATURE",
        ),
    )
    op.create_index(op.f("ix_tasks_type"), "tasks", ["type"], unique=False)
    with op.batch_alter_table("tasks") as batch:
        batch.alter_column("type", server_default=None)


def downgrade() -> None:
    op.drop_index(op.f("ix_tasks_type"), table_name="tasks")
    op.drop_column("tasks", "type")
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP TYPE IF EXISTS task_type")
