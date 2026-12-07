"""add itikaf_registrations table

Revision ID: d4e5f6a7b8c0
Revises: c3d4e5f6a7b9
Create Date: 2026-12-07 20:10:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "d4e5f6a7b8c0"
down_revision = "c3d4e5f6a7b9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if insp.has_table("itikaf_registrations"):
        return
    op.create_table(
        "itikaf_registrations",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("registration_code", sa.String(32), nullable=False, unique=True),
        sa.Column("season_label", sa.String(32), nullable=False, server_default="1447/2026"),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("full_name", sa.String(200), nullable=False),
        sa.Column("id_number", sa.String(80), nullable=False),
        sa.Column("phone_number", sa.String(40), nullable=False),
        sa.Column("next_of_kin_name", sa.String(200), nullable=False),
        sa.Column("next_of_kin_phone", sa.String(40), nullable=False),
        sa.Column("residential_area", sa.String(200), nullable=False),
        sa.Column("medical_condition", sa.Text(), nullable=False, server_default="None"),
        sa.Column("passport_photo_url", sa.String(500), nullable=False),
        sa.Column("id_document_url", sa.String(500), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="Pending"),
        sa.Column("admin_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_itikaf_reg_code", "itikaf_registrations", ["registration_code"], unique=True)
    op.create_index("ix_itikaf_season", "itikaf_registrations", ["season_label"])
    op.create_index("ix_itikaf_status", "itikaf_registrations", ["status"])
    op.create_index("ix_itikaf_user", "itikaf_registrations", ["user_id"])


def downgrade() -> None:
    op.drop_table("itikaf_registrations")
