import os
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.db.database import _engine, get_db
from app.db.models import Batch, Category, Item, Location, Role, StockAdjustment, StockTransaction, User
from app.main import app


class LocationTests(TestCase):
    previous_revision = "3f7b1c48d902"
    location_revision = "head"
    fields = {"zone", "aisle", "rack", "shelf", "location_type", "pick_sequence", "id", "name", "description", "created_at", "updated_at"}

    def temporary_database_url(self):
        directory = self.enterContext(TemporaryDirectory())
        return f"sqlite:///{Path(directory, 'inventory.db').as_posix()}"

    def setUp(self):
        url = self.temporary_database_url()
        self.enterContext(patch.dict(os.environ, DATABASE_URL=url, JWT_SECRET_KEY="location-tests-only-" * 2))
        self.config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        command.upgrade(self.config, self.previous_revision)
        # The item fixtures use ABC classification from the master-data branch.
        command.upgrade(self.config, "c7e4105a2d36")
        self.engine = _engine()
        self.addCleanup(self.engine.dispose)
        with self.engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO locations (id, name, barcode, location_type, pick_sequence, is_active)
                VALUES (1, 'Pantry', 'P1', 'Dry goods', 4, 1), (2, 'Fridge', NULL, NULL, 0, 0)
            """))
        received = datetime(2026, 1, 1)
        with Session(self.engine) as db:
            for key, role in enumerate(("admin", "editor"), start=1):
                db.add(User(id=key, role=Role(role_name=role, can_edit_master_data=role == "editor"),
                            full_name=role, email=f"{role}@example.com", password_hash="unused", created_at=received))
            category = Category(name="Produce")
            for key, name in enumerate(("Pear", "Apple"), start=1):
                item = Item(id=key, category=category, sku=name, name=name, base_uom="each")
                db.add(Batch(id=key, item=item, location_id=1, batch_number=f"B{key}", expiry_date=date(2030, 1, 1),
                             quantity_received=10, quantity_remaining=10, received_at=received))
            db.flush()
            db.add(StockTransaction(id=1, reference_number="T1", transaction_type="TRANSFER_IN",
                                    source_location_id=1, destination_location_id=2, performed_by_id=1, created_at=received))
            db.add(StockAdjustment(id=1, item_id=1, batch_id=1, location_id=1, adjustment_type="DAMAGED",
                                   reason_code="damage", expected_quantity=10, counted_quantity=9, quantity_delta=-1,
                                   performed_by_id=1, approved_by_id=1, created_at=received))
            db.commit()
        command.upgrade(self.config, self.location_revision)

    def test_migration_and_references(self):
        columns = inspect(self.engine).get_columns("locations")
        self.assertEqual({column["name"] for column in columns}, self.fields)
        with Session(self.engine) as db:
            locations = db.scalars(select(Location).order_by(Location.id)).all()
            self.assertEqual([(row.id, row.name) for row in locations], [(1, "Pantry"), (2, "Fridge")])
            for location in locations:
                self.assertIsNone(location.description)
                self.assertIsInstance(location.created_at, datetime)
                self.assertEqual(location.created_at, location.updated_at)
            self.assertEqual(locations[0].location_type, "Dry goods")
            self.assertEqual(locations[0].pick_sequence, 4)
            self.assertEqual(locations[1].pick_sequence, 0)
            self.assertEqual(db.scalar(text("SELECT barcode FROM legacy_locations WHERE id=1")), "P1")
            self.assertEqual({batch.item.name for batch in locations[0].batches}, {"Pear", "Apple"})
            transaction = db.get(StockTransaction, 1)
            self.assertEqual((transaction.source_location.id, transaction.destination_location.id), (1, 2))
            self.assertEqual(db.get(StockAdjustment, 1).location.id, 1)
            for invalid in (None, 999):
                with self.subTest(location_id=invalid), self.assertRaises(IntegrityError):
                    db.get(Batch, 2).location_id = invalid
                    db.commit()
                db.rollback()
        with self.engine.begin() as conn:
            conn.execute(text("UPDATE locations SET aisle = 'Updated' WHERE id = 1"))
        command.downgrade(self.config, self.previous_revision)
        command.upgrade(self.config, self.location_revision)
        with Session(self.engine) as db:
            self.assertEqual(db.get(Batch, 2).location.name, "Pantry")
            self.assertEqual(db.get(Location, 1).aisle, "Updated")

    def test_explorer_order_and_photos(self):
        with Session(self.engine) as db:
            db.get(Location, 2).pick_sequence = 1
            batch = db.get(Batch, 2)
            batch.location_id = 2
            batch.date_photo_url = "/uploads/date.jpg"
            db.commit()
            self.enterContext(patch.dict(app.dependency_overrides, {get_db: lambda: db}))
            with TestClient(app) as client:
                response = client.get("/api/batches", headers={"Authorization": f"Bearer {create_access_token(2)}"})
            self.assertEqual(response.status_code, 200)
            self.assertEqual([(row["id"], row["date_photo_url"]) for row in response.json()],
                             [(2, "/uploads/date.jpg"), (1, None)])

    def test_admin_workflow(self):
        def test_db():
            with Session(self.engine) as db:
                yield db

        self.enterContext(patch.dict(app.dependency_overrides, {get_db: test_db}))
        client = self.enterContext(TestClient(app))
        admin = {"Authorization": f"Bearer {create_access_token(1)}"}
        editor = {"Authorization": f"Bearer {create_access_token(2)}"}
        locations = "/api/locations"
        assignment = "/api/batches/1/location"
        listing = client.get(locations)
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(set(listing.json()[0]), self.fields)
        for headers, expected in (({}, 401), (editor, 403)):
            for method, url, body in (
                ("POST", locations, {"name": "Forbidden"}),
                ("PATCH", f"{locations}/1", {"name": "Forbidden"}),
                ("DELETE", f"{locations}/2", None),
                ("PUT", assignment, {"location_id": 2}),
            ):
                with self.subTest(method=method, expected=expected):
                    self.assertEqual(client.request(method, url, json=body, headers=headers).status_code, expected)

        response = client.post(locations, headers=admin, json={"name": "Yard"})
        self.assertEqual(response.status_code, 201)
        created = response.json()
        self.assertEqual(set(created), self.fields)
        self.assertIsNone(created["description"])
        self.assertEqual(created["created_at"], created["updated_at"])
        url = f"{locations}/{created['id']}"
        self.assertEqual(client.patch(url, headers=admin, json={"name": None}).status_code, 422)
        self.assertEqual(client.patch(url, headers=admin, json={"name": "Pantry"}).status_code, 409)
        # Set an earlier update time so the assertion is independent of clock resolution.
        with self.engine.begin() as conn:
            conn.execute(text("UPDATE locations SET updated_at = '2000-01-01' WHERE id = :id"), {"id": created["id"]})
        edited = client.patch(url, headers=admin, json={"description": "Outside"}).json()
        self.assertEqual(edited["description"], "Outside")
        self.assertEqual(edited["created_at"], created["created_at"])
        self.assertGreaterEqual(edited["updated_at"], created["created_at"])
        details = {"zone": "A", "pick_sequence": 0, "location_type": "Store"}
        client.patch(url, headers=admin, json=details).raise_for_status()
        saved = client.get(url).json()
        self.assertEqual({key: saved[key] for key in details}, details)
        renamed = client.patch(url, headers=admin, json={"name": "Courtyard"}).json()
        self.assertEqual((renamed["name"], renamed["description"]), ("Courtyard", "Outside"))
        self.assertIsNone(client.patch(url, headers=admin, json={"description": None}).json()["description"])

        for _ in range(2):
            moved = client.put(assignment, headers=admin, json={"location_id": 2})
            self.assertEqual(moved.status_code, 200)
            self.assertEqual(moved.json(), {"batch_id": 1, "location_id": 2})
        self.assertEqual(client.put(assignment, headers=admin, json={"location_id": 999}).status_code, 404)
        self.assertEqual(client.put("/api/batches/999/location", headers=admin, json={"location_id": 2}).status_code, 404)
        with Session(self.engine) as db:
            self.assertEqual(db.get(Batch, 1).location.name, "Fridge")
            self.assertEqual(db.get(Batch, 2).location.name, "Pantry")
