"""Add daily_attendance: one consolidated row per employee per day.

Spam-proof by construction (UNIQUE(user_id, work_date)); check-in/out upsert this row.
Status (Present/Late/Absent) is derived and stored for fast reporting.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-09
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "daily_attendance",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("time_in", sa.DateTime(timezone=True), nullable=True),
        sa.Column("time_out", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=10), nullable=False, server_default="Absent"),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True),
            server_default=sa.func.now(), nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_daily_attendance"),
        sa.UniqueConstraint("user_id", "work_date", name="uq_daily_user_date"),
        sa.CheckConstraint(
            "status IN ('Present', 'Late', 'Absent')", name="ck_daily_status"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_daily_user_id", ondelete="CASCADE"
        ),
    )


def downgrade() -> None:
    op.drop_table("daily_attendance")
