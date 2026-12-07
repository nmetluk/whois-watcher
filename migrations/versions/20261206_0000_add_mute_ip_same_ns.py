"""Per-domain suppression of IP notices with confirmed unchanged NS (TASK-0101)."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261206_mute_ip_same_ns"
down_revision: str | None = "20260610_domain_group"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "user_domains",
        sa.Column("mute_ip_same_ns", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )


def downgrade() -> None:
    op.drop_column("user_domains", "mute_ip_same_ns")
