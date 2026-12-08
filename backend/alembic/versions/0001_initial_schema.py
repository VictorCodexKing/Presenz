"""Initial schema: offices, users, attendance_records.

Creates the three core tables with the idempotency and integrity constraints defined in
the implementation plan:
  - offices: radial geofence config served to the client.
  - users: corporate accounts with role check.
  - attendance_records: UNIQUE(client_event_id) idempotency key + duplicate-window index.

Revision ID: 0001
Revises:
Create Date: 2026-12-08
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- offices ---
    op.create_table(
        "offices",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column(
            "radius_meters", sa.Integer(), nullable=False, server_default="50"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_offices"),
    )

    # --- users ---
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("username", sa.String(length=100), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column(
            "role", sa.String(length=20), nullable=False, server_default="employee"
        ),
        sa.Column("office_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "is_active", sa.Boolean(), nullable=False, server_default=sa.true()
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.UniqueConstraint("username", name="uq_users_username"),
        sa.CheckConstraint(
            "role IN ('employee', 'intern', 'admin')", name="ck_users_role"
        ),
        sa.ForeignKeyConstraint(
            ["office_id"],
            ["offices.id"],
            name="fk_users_office_id",
            ondelete="SET NULL",
        ),
    )
    op.create_index("ix_users_email", "users", ["email"])

    # --- attendance_records ---
    op.create_table(
        "attendance_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "client_event_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(length=20), nullable=False),
        sa.Column("event_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("gps_latitude", sa.Float(), nullable=False),
        sa.Column("gps_longitude", sa.Float(), nullable=False),
        sa.Column("accuracy", sa.Float(), nullable=False),
        sa.Column("image_object_key", sa.String(length=512), nullable=False),
        sa.Column("server_distance_m", sa.Float(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_attendance_records"),
        sa.CheckConstraint(
            "event_type IN ('ARRIVAL', 'DEPARTURE')",
            name="ck_attendance_event_type",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_attendance_user_id",
            ondelete="CASCADE",
        ),
    )
    # Idempotency key — a retried sync of a known UUID is rejected at the DB level.
    op.create_index(
        "uq_attendance_client_event_id",
        "attendance_records",
        ["client_event_id"],
        unique=True,
    )
    # Supports the (user_id, event_type, day) duplicate-window lookup.
    op.create_index(
        "ix_attendance_user_type_ts",
        "attendance_records",
        ["user_id", "event_type", "event_timestamp"],
    )


def downgrade() -> None:
    op.drop_index("ix_attendance_user_type_ts", table_name="attendance_records")
    op.drop_index(
        "uq_attendance_client_event_id", table_name="attendance_records"
    )
    op.drop_table("attendance_records")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
    op.drop_table("offices")
