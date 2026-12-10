"""add hijri day offset and maghrib rollover to prayer settings

Revision ID: a7b8c9d0e1f3
Revises: f6a7b8c9d0e2
Create Date: 2026-12-10
"""
from alembic import op
import sqlalchemy as sa

revision = "a7b8c9d0e1f3"
down_revision = "f6a7b8c9d0e2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "prayer_calculation_settings",
        sa.Column("hijri_day_offset", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "prayer_calculation_settings",
        sa.Column("hijri_rollover_at_maghrib", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade() -> None:
    op.drop_column("prayer_calculation_settings", "hijri_rollover_at_maghrib")
    op.drop_column("prayer_calculation_settings", "hijri_day_offset")
