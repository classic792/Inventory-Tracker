import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.security import create_access_token
from app.db.database import _engine, get_db
from app.db.models import Base, Batch, Category, Item, Role, StockTransaction, User
from app.main import app


class ApiTestCase(unittest.TestCase):
    def isolated_database_url(self):
        # Opt-in MySQL runs use a fresh schema for each case.
        mysql_url = os.environ.get("MASTER_DATA_TEST_MYSQL_URL")
        if mysql_url:
            server_url = make_url(mysql_url).set(database="information_schema")
            admin = create_engine(server_url, isolation_level="AUTOCOMMIT")
            self.addCleanup(admin.dispose)
            schema = "issue5_test_" + uuid4().hex
            with admin.connect() as connection:
                connection.exec_driver_sql(f"CREATE DATABASE `{schema}`")

            def drop_test_schema():
                with admin.connect() as connection:
                    connection.exec_driver_sql(f"DROP DATABASE `{schema}`")

            self.addCleanup(drop_test_schema)
            return server_url.set(database=schema).render_as_string(hide_password=False)
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return "sqlite:///" + (Path(directory.name) / "inventory.db").as_posix()

    def setUp(self):
        environment = patch.dict(os.environ, {
            "DATABASE_URL": self.isolated_database_url(),
            "JWT_SECRET_KEY": "temporary-master-data-test-signing-key",
        })
        environment.start()
        self.addCleanup(environment.stop)
        self.engine = _engine()
        self.addCleanup(self.engine.dispose)
        self.sessions = sessionmaker(self.engine, autoflush=False)

        def test_db():
            with self.sessions() as db:
                yield db

        overrides = patch.dict(app.dependency_overrides, {get_db: test_db})
        overrides.start()
        self.addCleanup(overrides.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def start_api(self):
        Base.metadata.create_all(self.engine)
        with self.sessions.begin() as db:
            for user_id, role_name, can_edit in [(1, "editor", True), (2, "viewer", False), (3, "admin", True)]:
                role = Role(role_name=role_name, can_edit_master_data=can_edit)
                db.add(User(id=user_id, role=role, full_name="Tester",
                            email=f"{user_id}@example.org", password_hash="unused"))
        self.headers = {"Authorization": "Bearer " + create_access_token(1)}
        self.admin_headers = {"Authorization": "Bearer " + create_access_token(3)}
        self.category = self.create("categories", name="Beverages")["id"]

    def create(self, resource, **values):
        headers = self.admin_headers if resource == "locations" else self.headers
        response = self.client.post(f"/api/{resource}", json=values, headers=headers)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def item(self, **values):
        payload = {"category_id": self.category, "name": "Water", "base_uom": "bottle"}
        return self.create("items", **(payload | values))


class MasterDataTests(ApiTestCase):
    def test_sku_allocation(self):
        self.start_api()
        first = self.item()
        self.assertEqual(first["sku"], "BEV-0001")
        self.assertEqual(self.item()["sku"], "BEV-0002")
        other = self.create("categories", name="Bev mixes")["id"]
        self.item(category_id=other, sku="BEV-0007")
        self.assertEqual(self.item()["sku"], "BEV-0008")
        item_path = f"/api/items/{first['id']}"
        for values in ({"category_id": other}, {"name": "Updated"}):
            result = self.client.patch(item_path, json=values, headers=self.headers)
            self.assertEqual(result.json()["sku"], "BEV-0001")
        duplicate = self.client.patch(item_path, json={"sku": "BEV-0007"}, headers=self.headers)
        self.assertEqual(duplicate.status_code, 409)
        changed = self.client.patch(item_path, json={"sku": "BEV-0100"}, headers=self.headers)
        self.assertEqual(changed.json()["sku"], "BEV-0100")
        self.assertEqual(self.item(category_id=other)["sku"], "BEV-0101")

    def test_concurrent_creation(self):
        self.start_api()
        with ThreadPoolExecutor(max_workers=6) as pool:
            codes = list(pool.map(lambda _: self.item()["sku"], range(12)))
        self.assertEqual(sorted(codes), [f"BEV-{i:04d}" for i in range(1, 13)])

    def test_barcode_lookup(self):
        self.start_api()
        variants = [
            self.item(barcode="00042", outer_pack_barcode="00042"),
            self.item(barcode="00042"),
            self.item(outer_pack_barcode="00042"),
        ]
        self.item(barcode="42")
        path = "/api/items/lookup"
        for code, expected in [("00042", variants), (variants[0]["sku"], variants[:1]), ("missing", [])]:
            result = self.client.get(path, params={"code": code})
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json(), expected)
        for params in [{}, {"code": ""}, {"code": "  "}]:
            self.assertEqual(self.client.get(path, params=params).status_code, 422)

    def test_validation(self):
        self.start_api()
        item = self.item(unit_cost="99999999.99", lead_time_days=0, abc_class="A",
                         pack_uom="case", pack_conversion_factor=12)
        self.assertEqual(item["pack_conversion_factor"], 12)
        path = f"/api/items/{item['id']}"
        invalid = [
            {"pack_conversion_factor": 0}, {"pack_conversion_factor": 1.5},
            {"safety_stock": -1}, {"lead_time_days": -1}, {"reorder_point": -1},
            {"unit_cost": -1}, {"selling_price": "0.001"}, {"unit_cost": "100000000"},
            {"abc_class": "D"}, {"second_expiry_alert_days": -1},
            {"first_expiry_alert_days": 14}, {"second_expiry_alert_days": 31},
            {"first_expiry_alert_days": 1, "second_expiry_alert_days": 2},
        ]
        base = {"category_id": self.category, "name": "Water", "base_uom": "bottle"}
        for values in invalid:
            with self.subTest(values=values):
                self.assertEqual(self.client.post("/api/items", json=base | values,
                                                  headers=self.headers).status_code, 422)
                self.assertEqual(self.client.patch(path, json=values, headers=self.headers).status_code, 422)
        for field in ("sku", "category_id", "unit_cost", "first_expiry_alert_days", "name"):
            self.assertEqual(self.client.patch(path, json={field: None}, headers=self.headers).status_code, 422)
        self.assertEqual(self.client.get(path).json(), item)
        result = self.client.patch(path, json={"second_expiry_alert_days": 0,
                                              "first_expiry_alert_days": 1,
                                              "abc_class": None}, headers=self.headers)
        self.assertEqual(result.status_code, 200)
        self.assertIsNone(result.json()["abc_class"])

    def test_crud_and_permissions(self):
        self.start_api()
        cases = [
            ("categories", {"name": "Dry goods"}, {"description": "Pantry"}),
            ("locations", {"name": "Dock"}, {"description": "Receiving area"}),
            ("suppliers", {"name": "Depot"}, {"contact_person": "Alex"}),
            ("items", {"name": "Water", "base_uom": "bottle", "category_id": self.category},
             {"abc_class": "C"}),
        ]
        viewer = {"Authorization": "Bearer " + create_access_token(2)}
        for resource, payload, changes in cases:
            with self.subTest(resource=resource):
                created = self.create(resource, **payload)
                collection = f"/api/{resource}"
                path = f"{collection}/{created['id']}"
                self.assertIn(created, self.client.get(collection).json())
                self.assertEqual(self.client.get(path).json(), created)
                for headers, status in [({}, 401), (viewer, 403)]:
                    self.assertEqual(self.client.post(collection, json=payload, headers=headers).status_code, status)
                    self.assertEqual(self.client.patch(path, json=changes, headers=headers).status_code, status)
                    self.assertEqual(self.client.delete(path, headers=headers).status_code, status)
                writer = self.admin_headers if resource == "locations" else self.headers
                updated = self.client.patch(path, json=changes, headers=writer)
                expected = created | changes
                if resource == "locations":
                    self.assertGreaterEqual(updated.json()["updated_at"], created["updated_at"])
                    expected["updated_at"] = updated.json()["updated_at"]
                self.assertEqual(updated.json(), expected)
                self.assertEqual(self.client.get(path).json(), updated.json())
                deleted = self.client.delete(path, headers=writer)
                self.assertEqual((deleted.status_code, deleted.content), (204, b""))
                self.assertEqual(self.client.get(path).status_code, 404)
                self.assertEqual(self.client.delete(path, headers=writer).status_code, 404)

    def test_linked_deletes_and_unique_conflicts(self):
        self.start_api()
        location = self.create("locations", name="Dock")
        supplier = self.create("suppliers", name="Food bank")
        item = self.item()
        with self.sessions.begin() as db:
            db.add(Batch(item_id=item["id"], location_id=location["id"], supplier_id=supplier["id"],
                         batch_number="lot-1", expiry_date=date(2030, 1, 1),
                         quantity_received=5, quantity_remaining=5))
        for resource, record_id in [("categories", self.category), ("items", item["id"]),
                                    ("locations", location["id"]), ("suppliers", supplier["id"])]:
            writer = self.admin_headers if resource == "locations" else self.headers
            self.assertEqual(self.client.delete(f"/api/{resource}/{record_id}", headers=writer).status_code, 409)
        with self.sessions() as db:
            self.assertEqual(db.query(Batch).one().supplier_id, supplier["id"])
        for resource, values in [("categories", {"name": "Beverages"}),
                                 ("locations", {"name": "Dock"}),
                                 ("items", {"category_id": self.category, "sku": item["sku"],
                                            "name": "Duplicate", "base_uom": "each"})]:
            writer = self.admin_headers if resource == "locations" else self.headers
            self.assertEqual(self.client.post(f"/api/{resource}", json=values, headers=writer).status_code, 409)

    def test_retired_supplier_fields_and_routes(self):
        self.start_api()
        supplier = self.create("suppliers", name="Depot")
        self.assertEqual(set(supplier), {"id", "name", "contact_person", "phone", "email", "address"})
        for field in ("type", "party_type"):
            payload = {"name": "Market", field: "SUPPLIER"}
            self.assertEqual(self.client.post("/api/suppliers", json=payload, headers=self.headers).status_code, 422)
            url = f"/api/suppliers/{supplier['id']}"
            self.assertEqual(self.client.patch(url, json=payload, headers=self.headers).status_code, 422)
        self.assertEqual(self.client.get("/api/parties").status_code, 404)
        self.assertEqual(self.client.get(f"/api/parties/{supplier['id']}").status_code, 404)

    def test_supplier_migration_preserves_contacts_and_links(self):
        config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        command.upgrade(config, "7d58bf921ca4")
        command.upgrade(config, "c7e4105a2d36")
        rows = [(10, "Farm", "SUPPLIER"), (11, "Market", "DONOR"), (12, "Depot", "BOTH")]
        with self.engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO suppliers (id, name, party_type, contact_person, phone, email, address)
                VALUES (:id, :name, :kind, 'Alex', '123', 'orders@example.org', 'Main St')
            """), [dict(id=key, name=name, kind=kind) for key, name, kind in rows])
        received = datetime(2026, 1, 1)
        with self.sessions.begin() as db:
            item = Item(name="Tea", sku="TEA", base_uom="box", category=Category(name="Drinks"))
            # This revision predates the optional storage columns.
            db.execute(text("INSERT INTO locations (id, name) VALUES (1, 'Pantry')"))
            user = User(full_name="Tester", email="user@example.org", role=Role(role_name="staff"),
                        password_hash="unused", created_at=received)
            db.add(Batch(item=item, location_id=1, supplier_id=11, batch_number="T1",
                         expiry_date=date(2030, 1, 1), received_at=received, quantity_received=3, quantity_remaining=3))
            db.add(StockTransaction(reference_number="R1", transaction_type="RECEIVING", supplier_id=12,
                                    performed_by=user, destination_location_id=1, created_at=received))

        command.upgrade(config, "heads")
        suppliers = self.client.get("/api/suppliers").json()
        expected = [dict(id=key, name=name, contact_person="Alex", phone="123",
                         email="orders@example.org", address="Main St") for key, name, _ in rows]
        self.assertEqual(sorted(suppliers, key=lambda record: record["id"]), expected)
        with self.sessions() as db:
            self.assertEqual(db.query(Batch).one().supplier.id, 11)
            self.assertEqual(db.query(StockTransaction).one().supplier.id, 12)
        command.downgrade(config, "7d58bf921ca4")
        with self.engine.connect() as conn:
            restored = conn.execute(text("SELECT id, party_type FROM suppliers ORDER BY id")).all()
            self.assertEqual(restored, [(key, classification) for key, _, classification in rows])

    def test_populated_migration(self):
        config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        command.upgrade(config, "b2c233850af7")
        with self.engine.begin() as db:
            db.execute(text("INSERT INTO categories (id, name) VALUES (1, 'Beverages')"))
            db.execute(text("""
                INSERT INTO items (category_id, sku, name, base_uom, pack_conversion_factor,
                    reorder_point, lead_time_days, safety_stock, unit_cost, selling_price,
                    first_expiry_alert_days, second_expiry_alert_days, is_active)
                VALUES (1, :sku, 'Legacy', 'each', 1, 0, 1, 0, 0, 0, 30, 14, 1)
            """), [{"sku": "BEV-0007"}, {"sku": "legacy-code"}])
        command.upgrade(config, "heads")
        collection = self.client.get("/api/items").json()
        self.assertEqual({item["sku"] for item in collection}, {"BEV-0007", "legacy-code"})
        self.assertTrue(all(item["abc_class"] is None for item in collection))
        with self.engine.connect() as db:
            self.assertEqual(db.execute(text("SELECT prefix, last_number FROM sku_sequences")).one(),
                             ("BEV", "7"))
        command.downgrade(config, "b2c233850af7")
        command.upgrade(config, "heads")
