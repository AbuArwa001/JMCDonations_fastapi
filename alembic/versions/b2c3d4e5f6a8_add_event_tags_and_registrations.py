"""add_event_tags_and_registrations

Revision ID: b2c3d4e5f6a8
Revises: a1b2c3d4e5f7
Create Date: 2026-12-03 12:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b2c3d4e5f6a8'
down_revision: Union[str, Sequence[str], None] = 'a1b2c3d4e5f7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if 'events' in tables:
        cols = {c['name'] for c in inspector.get_columns('events')}
        if 'tags' not in cols:
            op.add_column('events', sa.Column('tags', sa.JSON(), nullable=False, server_default=sa.text("'[]'")))
        if 'is_registration_required' not in cols:
            op.add_column('events', sa.Column('is_registration_required', sa.Boolean(), nullable=False, server_default=sa.text('false')))

    if 'event_registrations' not in tables:
        op.create_table(
            'event_registrations',
            sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column('event_id', sa.Integer(), sa.ForeignKey('events.id', ondelete='CASCADE'), nullable=False, index=True),
            sa.Column('user_id', sa.UUID(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True, index=True),
            sa.Column('full_name', sa.String(255), nullable=True),
            sa.Column('email', sa.String(255), nullable=True),
            sa.Column('phone', sa.String(50), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        )


def downgrade() -> None:
    op.drop_table('event_registrations')
