"""Add icon column to categories

Revision ID: e5f2a1c8b3d4
Revises: d4e1a9b7c2f0
Create Date: 2026-11-29 08:55:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'e5f2a1c8b3d4'
down_revision: Union[str, Sequence[str], None] = 'd4e1a9b7c2f0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema - add icon column to categories table if not exists."""
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    columns = [c['name'] for c in inspector.get_columns('categories')]
    if 'icon' not in columns:
        op.add_column('categories', sa.Column('icon', sa.String(length=50), nullable=True))


def downgrade() -> None:
    """Downgrade schema - remove icon column."""
    op.drop_column('categories', 'icon')
