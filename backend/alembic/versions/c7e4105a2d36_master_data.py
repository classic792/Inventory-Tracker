"""Restore optional ABC classification and seed shared SKU prefix counters."""
from alembic import op
import sqlalchemy as sa


revision = "c7e4105a2d36"
down_revision = "b2c233850af7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("items", sa.Column("abc_class", sa.Enum("A", "B", "C", name="abcclass"), nullable=True))
    sequences = op.create_table(
        "sku_sequences",
        sa.Column("prefix", sa.String(3), primary_key=True),
        sa.Column("last_number", sa.String(79), nullable=False),
    )
    connection = op.get_bind()
    largest = {}
    for sku in connection.execute(sa.text("SELECT sku FROM items")).scalars():
        prefix, _, suffix = sku.rstrip().rpartition("-")
        prefix = prefix.upper()
        if (1 <= len(prefix) <= 3 and prefix.isalnum()
                and suffix.isascii() and suffix.isdigit() and len(suffix) >= 4):
            largest[prefix] = max(largest.get(prefix, 0), int(suffix))
    if largest:
        connection.execute(sequences.insert(), [
            {"prefix": prefix, "last_number": str(number)}
            for prefix, number in largest.items()
        ])


def downgrade() -> None:
    op.drop_table("sku_sequences")
    op.drop_column("items", "abc_class")
