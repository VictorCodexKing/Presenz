"""Make selfie + GPS columns nullable to support one-tap web check-in.

The verified mobile/selfie flow still populates all of these. The employee web portal's
one-tap check-in records GPS only if the browser grants it, and never a selfie.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-09
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column("attendance_records", "gps_latitude", existing_type=sa.Float(), nullable=True)
    op.alter_column("attendance_records", "gps_longitude", existing_type=sa.Float(), nullable=True)
    op.alter_column("attendance_records", "accuracy", existing_type=sa.Float(), nullable=True)
    op.alter_column("attendance_records", "image_object_key", existing_type=sa.String(length=512), nullable=True)


def downgrade() -> None:
    # Note: reverting requires no NULLs present in these columns.
    op.alter_column("attendance_records", "image_object_key", existing_type=sa.String(length=512), nullable=False)
    op.alter_column("attendance_records", "accuracy", existing_type=sa.Float(), nullable=False)
    op.alter_column("attendance_records", "gps_longitude", existing_type=sa.Float(), nullable=False)
    op.alter_column("attendance_records", "gps_latitude", existing_type=sa.Float(), nullable=False)
