"""Add holidays + leave_requests.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-09
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "holidays",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("holiday_date", sa.Date(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_holidays"),
        sa.UniqueConstraint("holiday_date", name="uq_holiday_date"),
    )

    op.create_table(
        "leave_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("leave_type", sa.String(length=20), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("decided_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_leave_requests"),
        sa.CheckConstraint("leave_type IN ('annual', 'medical', 'unpaid')", name="ck_leave_type"),
        sa.CheckConstraint("status IN ('pending', 'approved', 'rejected')", name="ck_leave_status"),
        sa.CheckConstraint("end_date >= start_date", name="ck_leave_dates"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_leave_user_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["decided_by"], ["users.id"], name="fk_leave_decided_by", ondelete="SET NULL"),
    )
    op.create_index("ix_leave_user_dates", "leave_requests", ["user_id", "start_date", "end_date"])


def downgrade() -> None:
    op.drop_index("ix_leave_user_dates", table_name="leave_requests")
    op.drop_table("leave_requests")
    op.drop_table("holidays")
