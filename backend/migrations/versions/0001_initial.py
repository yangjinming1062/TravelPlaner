"""Initial user and planning storage."""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("username", sa.String(128), nullable=False, unique=True),
        sa.Column("email", sa.String(254), unique=True),
        sa.Column("phone", sa.String(32), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(256), nullable=False),
        sa.Column("token_version", sa.Integer(), nullable=False),
        sa.Column("nickname", sa.String(128), nullable=False),
        sa.Column("gender", sa.String(32), nullable=False),
        sa.Column("preferences", sa.JSON(), nullable=False),
        sa.Column("preferences_configured", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "password_resets",
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts_left", sa.Integer(), nullable=False),
    )
    op.create_table(
        "planning_tasks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("planning_type", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("title", sa.String(128), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
        sa.Column("target", sa.String(128), nullable=False),
        sa.Column("departure_date", sa.Date(), nullable=False),
        sa.Column("return_date", sa.Date(), nullable=False),
        sa.Column("group_size", sa.Integer(), nullable=False),
        sa.Column("transport_mode", sa.String(16), nullable=False),
        sa.Column("request_data", sa.JSON(), nullable=False),
        sa.Column("result", sa.JSON()),
        sa.Column("is_favorite", sa.Boolean(), nullable=False),
        sa.Column("error_code", sa.String(32)),
        sa.Column("error", sa.String(512)),
        sa.Column("claim_token", sa.String(36)),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "planning_type IN ('single', 'route', 'multi', 'smart')", name="ck_planning_tasks_type"
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'processing', 'completed', 'failed')", name="ck_planning_tasks_status"
        ),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_planning_tasks_user_created", "planning_tasks", ["user_id", "created_at", "id"])
    op.create_index("ix_planning_tasks_claim", "planning_tasks", ["status", "lease_until", "id"])


def downgrade() -> None:
    op.drop_table("planning_tasks")
    op.drop_table("password_resets")
    op.drop_table("users")
