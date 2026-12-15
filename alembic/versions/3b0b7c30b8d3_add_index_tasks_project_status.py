"""add_index_tasks_project_status

Revision ID: 3b0b7c30b8d3
Revises: 443abec019ff
Create Date: 2026-12-14 17:07:13.526018

"""
from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '3b0b7c30b8d3'
down_revision: str | Sequence[str] | None = '443abec019ff'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_tasks_project_id_status",
        "tasks",
        ["project_id", "status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_tasks_project_id_status", table_name="tasks")