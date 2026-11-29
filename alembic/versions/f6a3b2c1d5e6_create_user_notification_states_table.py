"""create_user_notification_states_table

Revision ID: f6a3b2c1d5e6
Revises: e5f2a1c8b3d4
Create Date: 2026-11-29 10:05:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'f6a3b2c1d5e6'
down_revision: Union[str, Sequence[str], None] = 'e5f2a1c8b3d4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    if 'user_notification_states' not in inspector.get_table_names():
        op.create_table(
            'user_notification_states',
            sa.Column('user_id', sa.UUID(), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
            sa.Column('deleted_ids', sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
            sa.Column('read_ids', sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
            sa.Column('updated_at', sa.DateTime(), nullable=True, server_default=sa.func.now())
        )


def downgrade() -> None:
    op.drop_table('user_notification_states')
