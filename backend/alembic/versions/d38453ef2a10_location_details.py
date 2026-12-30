"""Merge requests and supplier branches and add optional storage details."""
import sqlalchemy as sa
from alembic import op

revision = "d38453ef2a10"
down_revision = ("1a63759d1650", "8b13f65e920a")

fields = ("zone", "aisle", "rack", "shelf", "location_type")


def upgrade():
    for field in fields:
        op.add_column("locations", sa.Column(field, sa.String(100), nullable=True))
    op.add_column("locations", sa.Column("pick_sequence", sa.Integer(), nullable=True))

    # Older installations may already have run the destructive revision.
    inspector = sa.inspect(op.get_bind())
    snapshot = inspector.has_table("location_details_snapshot")
    source = "location_details_snapshot" if snapshot else "legacy_locations"
    if inspector.has_table(source):
        for field in (*fields, "pick_sequence"):
            op.execute(f"""
                UPDATE locations
                SET {field} = (SELECT {field} FROM {source} WHERE id = locations.id)
                WHERE EXISTS (SELECT 1 FROM {source} WHERE id = locations.id)
            """)
    if snapshot:
        op.drop_table("location_details_snapshot")


def downgrade():
    op.execute("""
        CREATE TABLE location_details_snapshot AS
        SELECT id, zone, aisle, rack, shelf, location_type, pick_sequence FROM locations
    """)
    op.create_index("ix_location_details_snapshot_id", "location_details_snapshot", ["id"], unique=True)
    for field in (*fields, "pick_sequence"):
        op.drop_column("locations", field)
