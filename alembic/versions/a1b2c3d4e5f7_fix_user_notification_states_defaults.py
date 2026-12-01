"""fix_user_notification_states_defaults

Revision ID: a1b2c3d4e5f7
Revises: f6a3b2c1d5e6
Create Date: 2026-12-01 23:14:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a1b2c3d4e5f7'
down_revision: Union[str, Sequence[str], None] = 'f6a3b2c1d5e6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if 'user_notification_states' not in inspector.get_table_names():
        return

    cols = {c['name'] for c in inspector.get_columns('user_notification_states')}

    if 'deleted_ids' not in cols:
        op.add_column('user_notification_states', sa.Column('deleted_ids', sa.JSON(), nullable=False, server_default=sa.text("'[]'")))
    if 'read_ids' not in cols:
        op.add_column('user_notification_states', sa.Column('read_ids', sa.JSON(), nullable=False, server_default=sa.text("'[]'")))
    if 'updated_at' not in cols:
        op.add_column('user_notification_states', sa.Column('updated_at', sa.DateTime(), nullable=True, server_default=sa.text('NOW()')))

    legacy_defaults = {
        'id': "gen_random_uuid()",
        'notification_id': "'state'",
        'is_deleted': "false",
        'is_read': "false",
        'created_at': "NOW()",
    }
    for col, default_expr in legacy_defaults.items():
        if col in cols:
            op.execute(sa.text(f"ALTER TABLE user_notification_states ALTER COLUMN {col} SET DEFAULT {default_expr}"))


def downgrade() -> None:
    pass
