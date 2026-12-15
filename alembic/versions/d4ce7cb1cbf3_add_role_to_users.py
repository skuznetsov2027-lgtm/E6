"""add_role_to_users

Revision ID: d4ce7cb1cbf3
Revises: ffb7daf842a7
Create Date: 2026-12-15 15:21:16.391289

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4ce7cb1cbf3'
down_revision: Union[str, Sequence[str], None] = 'ffb7daf842a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'users',
        sa.Column(
            'role',
            sa.Enum('USER', 'ADMIN', name='userrole'),
            nullable=False,
            server_default='USER',
        ),
    )
    # ### end Alembic commands ###


def downgrade() -> None:
    op.drop_column('users', 'role')
    # ### end Alembic commands ###
