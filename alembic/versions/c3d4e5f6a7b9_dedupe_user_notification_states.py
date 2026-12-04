"""dedupe_user_notification_states

Revision ID: c3d4e5f6a7b9
Revises: b2c3d4e5f6a8
Create Date: 2026-12-04 04:05:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c3d4e5f6a7b9'
down_revision: Union[str, Sequence[str], None] = 'b2c3d4e5f6a8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if 'user_notification_states' not in inspector.get_table_names():
        return

    # Keep only the most recent row per user_id so ORM updates by user_id always match 1 row
    op.execute(sa.text("""
        DELETE FROM user_notification_states a
        USING user_notification_states b
        WHERE a.ctid < b.ctid AND a.user_id = b.user_id
    """))


def downgrade() -> None:
    pass
