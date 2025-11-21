"""add user profile fields

Revision ID: 20251121214320
Revises: 8c7f5eec3a2d
Create Date: 2025-11-21 21:43:20.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "20251121214320"
down_revision: Union[str, Sequence[str], None] = "8c7f5eec3a2d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("name", sa.String(), nullable=True))
    op.add_column("users", sa.Column("picture", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "picture")
    op.drop_column("users", "name")
