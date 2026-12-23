"""Merge location and master-data revisions and retire supplier classification.

A downgrade classifies every existing supplier as SUPPLIER. The previous
DONOR and BOTH classifications can only be recovered from a backup.
"""

from alembic import op
import sqlalchemy as sa

revision = "8b13f65e920a"
down_revision = ("7d58bf921ca4", "c7e4105a2d36")
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("suppliers", "party_type")


def downgrade() -> None:
    legacy_type = sa.Enum("SUPPLIER", "DONOR", "BOTH", name="partytype")
    op.add_column("suppliers", sa.Column("party_type", legacy_type, nullable=False, server_default="SUPPLIER"))
    with op.batch_alter_table("suppliers") as batch:
        batch.alter_column("party_type", existing_type=legacy_type, existing_nullable=False, server_default=None)
