"""Archive retired supplier fields before simplifying the schema."""

from alembic import op
import sqlalchemy as sa

revision = "8b13f65e920a"
down_revision = ("7d58bf921ca4", "c7e4105a2d36")
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE legacy_suppliers AS
        SELECT id, party_type FROM suppliers
    """)
    op.create_index("ix_legacy_suppliers_id", "legacy_suppliers", ["id"], unique=True)
    op.drop_column("suppliers", "party_type")


def downgrade() -> None:
    legacy_type = sa.Enum("SUPPLIER", "DONOR", "BOTH", name="partytype")
    op.add_column("suppliers", sa.Column("party_type", legacy_type, nullable=False, server_default="SUPPLIER"))
    with op.batch_alter_table("suppliers") as batch:
        batch.alter_column("party_type", existing_type=legacy_type, existing_nullable=False, server_default=None)

    if sa.inspect(op.get_bind()).has_table("legacy_suppliers"):
        op.execute("""
            UPDATE suppliers
            SET party_type = (SELECT party_type FROM legacy_suppliers WHERE id = suppliers.id)
            WHERE EXISTS (SELECT 1 FROM legacy_suppliers WHERE id = suppliers.id)
        """)
        op.drop_table("legacy_suppliers")
