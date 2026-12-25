"""Create initial users, watchlists, and click tables.

Revision ID: 20261221_0001
Revises:
"""

from alembic import op
import sqlalchemy as sa

revision = "20261221_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(32), nullable=False, unique=True),
        sa.Column("hash", sa.String(255), nullable=False, server_default=""),
        sa.Column("email", sa.String(320), nullable=True, unique=True),
        sa.Column("auth_provider", sa.String(32), nullable=False, server_default="local"),
        sa.Column("provider_id", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("uq_users_provider", "users", ["auth_provider", "provider_id"], unique=True)
    op.create_table(
        "watchlists",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("symbol", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "symbol", name="uq_watchlists_user_symbol"),
    )
    op.create_table(
        "clicks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("symbol", sa.String(32), nullable=False),
        sa.Column("user_id", sa.String(64), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("idx_click_symbol", "clicks", ["symbol"])
    op.create_index("idx_click_user", "clicks", ["user_id"])


def downgrade():
    op.drop_index("idx_click_user", table_name="clicks")
    op.drop_index("idx_click_symbol", table_name="clicks")
    op.drop_table("clicks")
    op.drop_table("watchlists")
    op.drop_index("uq_users_provider", table_name="users")
    op.drop_table("users")
