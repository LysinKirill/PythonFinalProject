"""split user full_name into first and last name

Revision ID: 343ae7956c63
Revises: 0f8224918f4c
Create Date: 2026-12-16 07:06:18.154616

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "343ae7956c63"
down_revision: str | None = "0f8224918f4c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("first_name", sa.String(length=80), nullable=True))
    op.add_column("users", sa.Column("last_name", sa.String(length=80), nullable=True))

    conn = op.get_bind()
    rows = conn.execute(sa.text("SELECT id, full_name FROM users")).fetchall()
    for user_id, full_name in rows:
        first_name, _, last_name = (full_name or "").partition(" ")
        conn.execute(
            sa.text(
                "UPDATE users SET first_name = :first_name, last_name = :last_name "
                "WHERE id = :id"
            ),
            {"first_name": first_name, "last_name": last_name, "id": user_id},
        )

    with op.batch_alter_table("users") as batch:
        batch.alter_column("first_name", existing_type=sa.String(length=80), nullable=False)
        batch.alter_column("last_name", existing_type=sa.String(length=80), nullable=False)
        batch.drop_column("full_name")


def downgrade() -> None:
    op.add_column("users", sa.Column("full_name", sa.String(length=120), nullable=True))
    op.get_bind().execute(
        sa.text("UPDATE users SET full_name = TRIM(first_name || ' ' || last_name)")
    )

    with op.batch_alter_table("users") as batch:
        batch.alter_column("full_name", existing_type=sa.String(length=120), nullable=False)
        batch.drop_column("last_name")
        batch.drop_column("first_name")
