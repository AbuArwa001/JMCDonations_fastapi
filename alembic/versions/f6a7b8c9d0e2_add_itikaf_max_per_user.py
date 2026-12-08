"""add max_per_user to itikaf_seasons

Revision ID: f6a7b8c9d0e2
Revises: e5f6a7b8c9d1
Create Date: 2026-12-08 20:30:00.000000
"""
from alembic import op
import sqlalchemy as sa

revision = "f6a7b8c9d0e2"
down_revision = "e5f6a7b8c9d1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if insp.has_table("itikaf_seasons"):
        cols = [c["name"] for c in insp.get_columns("itikaf_seasons")]
        if "max_per_user" not in cols:
            op.add_column("itikaf_seasons", sa.Column("max_per_user", sa.Integer(), nullable=False, server_default="3"))


def downgrade() -> None:
    op.drop_column("itikaf_seasons", "max_per_user")
