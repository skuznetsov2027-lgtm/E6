"""add_role_to_users

Revision ID: d4ce7cb1cbf3
Revises: ffb7daf842a7
Create Date: 2026-03-01 12:30:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d4ce7cb1cbf3"
down_revision: Union[str, Sequence[str], None] = "ffb7daf842a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    columns = [col["name"] for col in inspector.get_columns("users")]

    if "role" not in columns:
        with op.batch_alter_table("users") as batch_op:
            batch_op.add_column(
                sa.Column(
                    "role",
                    sa.String(length=50),
                    server_default="member",
                    nullable=False,
                )
            )


def downgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    columns = [col["name"] for col in inspector.get_columns("users")]

    if "role" in columns:
        with op.batch_alter_table("users") as batch_op:
            batch_op.drop_column("role")