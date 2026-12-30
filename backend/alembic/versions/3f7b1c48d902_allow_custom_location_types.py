"""Allow optional, admin-defined location type labels."""

from alembic import op
import sqlalchemy as sa

revision = "3f7b1c48d902"
down_revision = "b2c233850af7"
branch_labels = None
depends_on = None

legacy_labels = ("STORAGE", "SHOP_FLOOR", "IN_TRANSIT", "QUARANTINE")
legacy_type = sa.Enum(*legacy_labels, name="locationtype")


def upgrade() -> None:
    with op.batch_alter_table("locations") as batch:
        batch.alter_column(
            "location_type", existing_type=legacy_type, type_=sa.String(100),
            existing_nullable=False, nullable=True,
        )


def downgrade() -> None:
    # Compare in Python because MySQL string collations can ignore case and spaces.
    labels = op.get_bind().execute(sa.text("SELECT location_type FROM locations"))
    with labels:
        if any(label not in legacy_labels for label in labels.scalars()):
            raise RuntimeError(
                "Cannot downgrade while a location type is null or differs from the "
                "legacy labels STORAGE, SHOP_FLOOR, IN_TRANSIT, and QUARANTINE."
            )

    with op.batch_alter_table("locations") as batch:
        batch.alter_column(
            "location_type", existing_type=sa.String(100), type_=legacy_type,
            existing_nullable=True, nullable=False,
        )
