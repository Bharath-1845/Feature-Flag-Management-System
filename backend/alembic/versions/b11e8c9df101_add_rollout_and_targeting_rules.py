"""add rollout and targeting rules

Revision ID: b11e8c9df101
Revises: a00d7b6df657
Create Date: 2026-11-13 23:22:58.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b11e8c9df101'
down_revision: Union[str, Sequence[str], None] = 'a00d7b6df657'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Column rollout_percentage was added to flags
    op.add_column('flags', sa.Column('rollout_percentage', sa.Integer(), nullable=False, server_default='0'))


def downgrade() -> None:
    op.drop_column('flags', 'rollout_percentage')
