"""add itikaf_seasons table and season_id FK on itikaf_registrations

Revision ID: e5f6a7b8c9d1
Revises: d4e5f6a7b8c0
Create Date: 2026-12-07 22:15:00.000000
"""
from alembic import op
import sqlalchemy as sa

revision = "e5f6a7b8c9d1"
down_revision = "d4e5f6a7b8c0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if not insp.has_table("itikaf_seasons"):
        op.create_table(
            "itikaf_seasons",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("title", sa.String(160), nullable=False),
            sa.Column("season_label", sa.String(32), nullable=False, unique=True),
            sa.Column("hijri_year", sa.String(16), nullable=False),
            sa.Column("gregorian_year", sa.Integer(), nullable=False),
            sa.Column("start_date", sa.Date(), nullable=True),
            sa.Column("end_date", sa.Date(), nullable=True),
            sa.Column("max_capacity", sa.Integer(), nullable=True),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("is_open", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_itikaf_seasons_label", "itikaf_seasons", ["season_label"], unique=True)
        op.create_index("ix_itikaf_seasons_open", "itikaf_seasons", ["is_open"])

    cols = [c["name"] for c in insp.get_columns("itikaf_registrations")] if insp.has_table("itikaf_registrations") else []
    if insp.has_table("itikaf_registrations") and "season_id" not in cols:
        op.add_column("itikaf_registrations", sa.Column("season_id", sa.Integer(), sa.ForeignKey("itikaf_seasons.id", ondelete="SET NULL"), nullable=True))
        op.create_index("ix_itikaf_reg_season_id", "itikaf_registrations", ["season_id"])


def downgrade() -> None:
    op.drop_column("itikaf_registrations", "season_id")
    op.drop_table("itikaf_seasons")
