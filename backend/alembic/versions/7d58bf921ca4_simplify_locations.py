"""Archive retired location fields before simplifying the schema."""

from alembic import op
import sqlalchemy as sa

revision = "7d58bf921ca4"
down_revision = "3f7b1c48d902"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE legacy_locations AS
        SELECT id, barcode, zone, aisle, rack, shelf, location_type, pick_sequence, is_active FROM locations
    """)
    op.create_index("ix_legacy_locations_id", "legacy_locations", ["id"], unique=True)
    if op.get_context().dialect.name == "mysql":
        # One ALTER gives existing rows the same time for both new columns.
        op.execute("""
            ALTER TABLE locations
                ADD COLUMN description TEXT NULL,
                ADD COLUMN created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                ADD COLUMN updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                DROP COLUMN barcode, DROP COLUMN zone, DROP COLUMN aisle, DROP COLUMN rack,
                DROP COLUMN shelf, DROP COLUMN location_type, DROP COLUMN pick_sequence, DROP COLUMN is_active
        """)
        return

    with op.batch_alter_table("locations") as batch:
        batch.add_column(sa.Column("description", sa.Text(), nullable=True))
        for name in ("created_at", "updated_at"):
            batch.add_column(sa.Column(name, sa.DateTime(), nullable=False, server_default=sa.func.current_timestamp()))
        for name in ("barcode", "zone", "aisle", "rack", "shelf", "location_type", "pick_sequence", "is_active"):
            batch.drop_column(name)

    if op.get_context().dialect.name == "sqlite":
        op.execute("""
            CREATE TRIGGER locations_updated_at AFTER UPDATE OF name, description ON locations
            WHEN OLD.name IS NOT NEW.name OR OLD.description IS NOT NEW.description
            BEGIN
                UPDATE locations SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
            END
        """)


def downgrade() -> None:
    with op.batch_alter_table("locations") as batch:
        batch.add_column(sa.Column("barcode", sa.String(100), nullable=True))
        batch.create_unique_constraint("uq_locations_barcode", ["barcode"])
        for name in ("zone", "aisle", "rack", "shelf"):
            batch.add_column(sa.Column(name, sa.String(50), nullable=True))
        batch.add_column(sa.Column("location_type", sa.String(100), nullable=True))
        batch.add_column(sa.Column("pick_sequence", sa.Integer(), nullable=False, server_default=sa.text("0")))
        batch.add_column(sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
        for name in ("description", "created_at", "updated_at"):
            batch.drop_column(name)

    # The previous schema supplied these defaults in the application only.
    with op.batch_alter_table("locations") as batch:
        batch.alter_column("pick_sequence", existing_type=sa.Integer(), existing_nullable=False, server_default=None)
        batch.alter_column("is_active", existing_type=sa.Boolean(), existing_nullable=False, server_default=None)

    if sa.inspect(op.get_bind()).has_table("legacy_locations"):
        for field in ('barcode', 'zone', 'aisle', 'rack', 'shelf', 'location_type', 'pick_sequence', 'is_active'):
            op.execute(f"""
                UPDATE locations
                SET {field} = (SELECT {field} FROM legacy_locations WHERE id = locations.id)
                WHERE EXISTS (SELECT 1 FROM legacy_locations WHERE id = locations.id)
            """)
        op.drop_table("legacy_locations")

    if sa.inspect(op.get_bind()).has_table("location_details_snapshot"):
        for field in ("zone", "aisle", "rack", "shelf", "location_type", "pick_sequence"):
            value = "COALESCE(pick_sequence, 0)" if field == "pick_sequence" else field
            op.execute(f"""
                UPDATE locations
                SET {field} = (SELECT {value} FROM location_details_snapshot WHERE id = locations.id)
                WHERE EXISTS (SELECT 1 FROM location_details_snapshot WHERE id = locations.id)
            """)
        op.drop_table("location_details_snapshot")
